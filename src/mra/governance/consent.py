"""Đồng ý của merchant trước khi dùng doanh thu đã xác minh (ĐỀ tr.4 §6.4, tr.11; 03 §7 DEV-13).

- Ghi: merchant, người đồng ý (chủ shop của chính merchant trong ``config/users.yaml``), thời điểm,
  mục đích. Thu hồi được; sau khi thu hồi thì mọi lần dùng tiếp theo bị chặn.
- ``require`` (và ``api.verified_revenue_share``) ``raise ConsentError`` khi chưa có đồng ý còn
  hiệu lực cho đúng mục đích.
- Có đồng ý: chỉ trả bản tóm tắt số tổng hợp (không tên người, không số tài khoản), không gửi đi
  đâu. Cấp vốn từ doanh thu đã xác minh là ý tưởng lộ trình, không thuộc MVP [ĐỀ tr.11].

"Doanh thu đã xác minh" = net hợp đồng của các đơn đã đối chiếu khớp đầu-cuối (mã chính NONE:
tiền về đúng net hợp đồng và sổ khớp). Không gồm góp vốn của chủ, lãi tiền gửi hay tiền chưa về.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mra.evaluate.classifier import merchant_cases
from mra.evaluate.context import EvalContext
from mra.governance.approvals import require_user, team_label
from mra.linking import INTEREST, OWNER_CAPITAL, classify_bank_lines
from mra.store import Store

PURPOSE_FINANCING = "chia_se_doanh_thu_xac_minh"
PURPOSES: dict[str, str] = {
    PURPOSE_FINANCING: "Chia sẻ doanh thu đã xác minh cho ngân hàng để đánh giá hạn mức "
    "(mô phỏng, không gửi đi đâu)",
}
GRANTOR_TEAMS = ("chu_shop",)  # chỉ chủ shop của chính merchant được đồng ý / thu hồi
VERIFIED_CODE = "NONE"


class ConsentError(PermissionError):
    """Chưa có đồng ý còn hiệu lực của merchant cho mục đích này."""


def check_purpose(purpose: str) -> str:
    if purpose not in PURPOSES:
        raise ValueError(f"Mục đích không hợp lệ: {purpose!r}; chọn một trong {list(PURPOSES)}")
    return purpose


def _grantor(by: str, merchant_id: str, path: Path | None) -> Any:
    user = require_user(by, merchant_id, path)
    if user.team not in GRANTOR_TEAMS:
        raise ValueError(
            f"Chỉ chủ shop của {merchant_id} được đồng ý hoặc thu hồi; "
            f"{user.name} thuộc {team_label(user.team)}"
        )
    return user


def record(
    store: Store, merchant_id: str, by: str, purpose: str, path: Path | None = None
) -> dict[str, Any]:
    """Ghi đồng ý (kèm 1 audit_event ``consent_granted``)."""
    check_purpose(purpose)
    user = _grantor(by, merchant_id, path)
    return store.add_consent(merchant_id=merchant_id, by=user.name, role=user.team, purpose=purpose)


def revoke(
    store: Store, merchant_id: str, consent_id: int, by: str, path: Path | None = None
) -> dict[str, Any]:
    """Thu hồi đồng ý (kèm 1 audit_event ``consent_revoked``)."""
    user = _grantor(by, merchant_id, path)
    return store.revoke_consent(
        merchant_id=merchant_id, consent_id=int(consent_id), by=user.name, role=user.team
    )


def require(store: Store, merchant_id: str, purpose: str) -> dict[str, Any]:
    """Đồng ý còn hiệu lực; chưa có hoặc đã thu hồi → ``ConsentError``."""
    check_purpose(purpose)
    grant = store.active_consent(merchant_id, purpose)
    if grant is None:
        raise ConsentError(
            f"{merchant_id} chưa đồng ý (hoặc đã thu hồi) cho mục đích: {PURPOSES[purpose]}"
        )
    return grant


def verified_revenue(ctx: EvalContext, merchant_id: str) -> dict[str, Any]:
    """Bản tóm tắt doanh thu đã xác minh của một merchant (chỉ số tổng hợp, không PII)."""
    cases = merchant_cases(ctx, merchant_id)
    by_month: dict[str, dict[str, int]] = {}
    verified_orders = 0
    verified_net = 0
    for case in cases:
        if case.primary_code != VERIFIED_CODE:
            continue
        for order_id in case.order_ids:
            fc = ctx.forecast(order_id)
            if fc.contractual_net_vnd is None or fc.expected_payout_date is None:
                continue
            month = fc.expected_payout_date.strftime("%Y-%m")
            bucket = by_month.setdefault(month, {"orders": 0, "net_vnd": 0})
            bucket["orders"] += 1
            bucket["net_vnd"] += fc.contractual_net_vnd
            verified_orders += 1
            verified_net += fc.contractual_net_vnd
    exceptions = [c for c in cases if c.is_exception]
    owner_capital = interest = owner_lines = 0
    for line_id, kind in classify_bank_lines(ctx.ds).items():
        line = ctx.links.bank_lines[line_id]
        if line["merchant_id"] != merchant_id:
            continue
        if kind.kind == OWNER_CAPITAL:
            owner_capital += line["amount_vnd"]
            owner_lines += 1
        elif kind.kind == INTEREST:
            interest += line["amount_vnd"]
    return {
        "merchant_id": merchant_id,
        "as_of": ctx.as_of.isoformat(),
        "verified_orders": verified_orders,
        "verified_net_vnd": verified_net,
        "by_month": dict(sorted(by_month.items())),
        "in_transit_vnd": sum(c.in_transit_vnd for c in cases if c.primary_code == "IN_TRANSIT"),
        "open_exception_cases": len(exceptions),
        "open_exposure_positive_vnd": sum(c.exposure_vnd for c in exceptions if c.exposure_vnd > 0),
        "open_exposure_negative_vnd": sum(c.exposure_vnd for c in exceptions if c.exposure_vnd < 0),
        "excluded_non_revenue": {
            "owner_capital_vnd": owner_capital,
            "owner_capital_lines": owner_lines,  # cờ AML: không tính là doanh thu
            "interest_vnd": interest,
        },
        "definition": "Net hợp đồng của các đơn đã đối chiếu khớp đầu-cuối (NONE); không gồm góp "
        "vốn, lãi tiền gửi và tiền chưa về.",
    }
