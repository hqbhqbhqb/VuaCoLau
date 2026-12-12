"""Mẫu hành động đề xuất theo mã chính (03 §5.2, §5.5). Chỉ là ĐỀ XUẤT: không có hàm thực hiện.

- ``required_approvals = 2`` khi ``amount_vnd > 1.000.000`` (lớn hơn hẳn) hoặc ``changes_books``;
  ngược lại 1.
- Nháp không chứa tên người mua, tên người trả hay số tài khoản; luôn ghi
  "đây là đề xuất, chưa gửi".
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date

from mra import config
from mra.evaluate.context import EvalContext
from mra.fmt import dmy, vnd
from mra.types import ProposedAction, Signal

PROPOSAL_NOTICE = (
    "Lưu ý: đây là đề xuất, chưa gửi. Người duyệt kiểm tra số liệu rồi tự gửi thủ công."
)


def required_approvals(amount_vnd: int, changes_books: bool) -> int:
    """Số người duyệt (03 §5.5)."""
    return 2 if changes_books or amount_vnd > config.APPROVAL_THRESHOLD_VND else 1


def action_id(case_id: str, index: int) -> str:
    return f"{case_id}-A{index}"


def _cod_claim(ctx: EvalContext, case_id: str, owner: str, primary: Signal) -> list[ProposedAction]:
    f = primary.facts
    carrier = config.provider_name(f["carrier"])
    amount = primary.exposure_vnd
    expected: date = f["expected_payout_date"]
    draft = "\n".join(
        [
            f"Kính gửi {carrier},",
            "",
            f"Shop mã {primary.merchant_id} đề nghị đối soát và nộp tiền thu hộ (COD) "
            f"cho vận đơn {f['tracking_no']}:",
            f"- Ngày giao thành công: {dmy(f['delivered_date'])}",
            f"- Tiền COD hãng đã thu: {vnd(f['cod_amount_vnd'])}",
            f"- Phí hãng theo hợp đồng: {vnd(f['carrier_fee_vnd'])}",
            f"- Số tiền cần nộp về: {vnd(amount)}",
            f"- Hạn nộp theo hợp đồng: {dmy(expected)} (hết ân hạn {dmy(f['grace_end_date'])})",
            "",
            f"Đến hết ngày {dmy(ctx.as_of)}, shop chưa nhận được khoản này: chưa có bảng kê nộp "
            "tiền và chưa có báo có ngân hàng. Đề nghị hãng gửi bảng kê đối soát vận đơn và "
            "chuyển số tiền trên vào tài khoản shop đã đăng ký.",
            "",
            PROPOSAL_NOTICE,
        ]
    )
    return [
        ProposedAction(
            action_id=action_id(case_id, 1),
            case_id=case_id,
            type="claim",
            owner_team=owner,
            recipient=carrier,
            amount_vnd=amount,
            changes_books=False,
            required_approvals=required_approvals(amount, False),
            draft_text=draft,
        )
    ]


Builder = Callable[[EvalContext, str, str, Signal], list[ProposedAction]]

BUILDERS: dict[str, Builder] = {
    "COD_NOT_REMITTED": _cod_claim,
}


def propose(
    ctx: EvalContext,
    case_id: str,
    owner_team: str | None,
    primary: Signal,
    signals: Sequence[Signal] = (),
) -> list[ProposedAction]:
    """Đề xuất cho mã chính. IN_TRANSIT / NONE và mã chưa có mẫu → không có đề xuất."""
    builder = BUILDERS.get(primary.code)
    if builder is None or owner_team is None:
        return []
    return builder(ctx, case_id, owner_team, primary)
