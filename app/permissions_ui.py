"""UI-06 · Dữ liệu được phép đưa vào component và các lệnh của chủ shop."""

from __future__ import annotations

import re
from secrets import token_urlsafe

from session import Scope

from mra import api
from mra.governance import approvals, audit, consent, masking

PURPOSE = consent.PURPOSE_FINANCING
PACKAGE_FIELDS = (
    "merchant_id",
    "as_of",
    "purpose",
    "verified_orders",
    "verified_net_vnd",
    "by_month",
    "definition",
    "consent_id",
    "audit_event_id",
)


def audit_data(scope: Scope, queue: list[dict]) -> tuple[list, list]:
    """Lọc phía máy chủ trước khi chuyển dữ liệu cho trình duyệt."""
    if scope.role not in ("owner", "accountant"):
        raise api.ScopeError("Không có quyền xem nhật ký")
    cases = {c["case_id"]: c for c in queue if c["merchant_id"] == scope.merchant_id}
    events = []
    links = {}
    masker = None
    for row in reversed(api.audit_log(scope.merchant_id)):
        if row["merchant_id"] != scope.merchant_id:
            continue
        case = cases.get(row["case_id"])
        if case:
            links[case["case_id"]] = {"order_ids": [case["order_id"]]}
        comment = row.get("comment") or ""
        if comment:
            masker = masker or masking.masker_for(api.dataset(), scope.merchant_id)
            comment = re.sub(
                r"\S+@\S+|(?<!\w)\+?\d(?:[ .-]?\d){8,}(?!\w)", "[đã ẩn]", masker.text(comment)
            )
        role = row["role"]
        events.append(
            {
                "id": row["event_id"],
                "ts": row["ts"],
                "event": row["event"],
                "actor": row["actor"],
                "role": {"engine": "Hệ thống", "bank_rm": "RM ngân hàng"}.get(
                    role, approvals.team_label(role)
                ),
                "case": row["case_id"],
                "action": row["action_id"],
                "order": case["order_id"] if case else None,
                "sources": row.get("source_ids") or [],
                "before": (row["before"] or {}).get("status"),
                "after": (row["after"] or {}).get("status"),
                "comment": comment,
                "issues": audit.problems(row),
            }
        )
    return events, list(links.values())


def history(merchant: str) -> list[dict]:
    return [
        c
        for c in api.consents(merchant)
        if c["merchant_id"] == merchant and c["purpose"] == PURPOSE
    ]


def owners(merchant: str) -> list[str]:
    return [u.name for u in approvals.users_for(merchant) if u.team in consent.GRANTOR_TEAMS]


def consent_view(scope: Scope, state) -> dict:
    """Mỗi lần render kiểm tra lại quyền. Không tự ghi audit hoặc tạo gói."""
    if scope.role not in ("owner", "accountant"):
        raise api.ScopeError("Không có quyền xem trang chia sẻ")
    merchant = scope.merchant_id
    rows = history(merchant)
    active = next((r for r in reversed(rows) if r["active"]), None)
    current = active or (rows[-1] if rows else None)
    owner = scope.role == "owner"
    package = state.get("local_package")
    if not (
        owner
        and active
        and package
        and package["merchant_id"] == merchant
        and package["consent_id"] == active["consent_id"]
    ):
        state.pop("local_package", None)
        package = None
    return {
        "owner": owner,
        "names": owners(merchant) if owner else [],
        "current": current,
        "history": list(reversed(rows)),
        "package": package,
        "notice": state.pop("permission_notice", ""),
        "download": state.pop("download_once", False) and bool(package),
        "ticket": state.setdefault("permission_ticket", token_urlsafe(18)),
    }


def handle_permission(scope: Scope, event: dict, state) -> bool:
    """Streamlit giữ giá trị cuối của component. Mỗi lần bấm chỉ xử lý một lần."""
    if (
        scope.role != "owner"
        or not event.get("ticket")
        or event["ticket"] != state.get("permission_ticket")
    ):
        return False
    state.pop("permission_ticket")
    merchant = scope.merchant_id
    op = event.get("op")
    state.pop("download_once", None)
    try:
        grants = [r for r in history(merchant) if r["active"]]
        current = grants[-1] if grants else None
        if event.get("merchant") != merchant or event.get("consentId") != (
            current["consent_id"] if current else None
        ):
            raise ValueError
        if op == "grant" and not current:
            by = event.get("by")
            if event.get("checked") is not True or by not in owners(merchant):
                raise ValueError
            api.record_consent(merchant, by, PURPOSE)
            message = "Đã ghi nhận đồng ý. Bạn có thể thu hồi bất cứ lúc nào."
        elif op == "revoke" and current and event.get("confirmed") is True:
            state.pop("local_package", None)
            # Dữ liệu cũ có thể có nhiều bản ghi còn hiệu lực cho cùng mục đích.
            for row in grants:
                api.revoke_consent(merchant, row["consent_id"], current["granted_by"])
            message = "Đã thu hồi quyền. Các yêu cầu xem và tải mới sẽ bị chặn."
        elif op == "prepare" and current:
            result = api.verified_revenue_share(
                merchant, requested_by=current["granted_by"], owner_consent_id=current["consent_id"]
            )
            state["local_package"] = {k: result[k] for k in PACKAGE_FIELDS}
            message = "Đã chuẩn bị bản tóm tắt trong phiên này. Chưa gửi dữ liệu đi đâu."
        elif op == "download" and current:
            package = state.get("local_package")
            if (
                not package
                or package["consent_id"] != current["consent_id"]
                or package["merchant_id"] != merchant
            ):
                raise ValueError
            state["download_once"] = True
            message = "Đã yêu cầu tải bản tóm tắt xuống thiết bị của bạn."
        else:
            raise ValueError
    except (ValueError, api.ConsentError, api.ScopeError):
        state.pop("local_package", None)
        message = "Không thể thực hiện yêu cầu. Hãy kiểm tra lại quyền hiện tại và người xác nhận."
    state["permission_notice"] = message
    return True
