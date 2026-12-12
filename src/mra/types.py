"""Kiểu dữ liệu chung giữa engine, UI và test (03 §3.3).

Quy ước: tiền là ``int`` VND, ngày là ``datetime.date``. Dataclass của kết quả tính
toán là frozen để không ai sửa số sau khi engine đã tính.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

ActionType = Literal["claim", "refund", "book_correction", "wait", "investigate", "collect"]
ActionStatus = Literal["proposed", "approved_1", "approved", "rejected", "ready_manual"]
Priority = Literal["P1", "P2", "P3", "P4", "P5", "P6"]
AgingBucket = Literal["trong_han", "1-7", "8-30", ">30", "-"]
LossStage = Literal[
    "none", "in_transit", "accounting", "at_risk", "unapplied", "excess", "realized", "allocation"
]


class ScopeError(PermissionError):
    """Hỏi một bản ghi không thuộc merchant của phiên (03 §3.2 quy ước 5)."""


@dataclass(frozen=True)
class Forecast:
    order_id: str
    merchant_id: str
    # payment dùng để tính: thu thành công sớm nhất theo
    # (completed_at hoặc initiated_at, payment_id)
    payment_id: str | None
    contract_id: str | None
    rail: str | None
    rail_unresolved: bool
    customer_payable_vnd: int
    seller_basis_vnd: int
    processing_fee_vnd: int | None
    commission_vnd: int | None
    withholding_vnd: int | None
    # None khi: không có thu thành công / COD chưa xác nhận thu, hoặc thẻ không rõ tuyến
    contractual_net_vnd: int | None
    # None khi không có thu thành công / COD chưa xác nhận thu
    expected_payout_date: date | None
    grace_end_date: date | None  # = expected_payout_date + 1 ngày làm việc
    # chỉ để định mức exposure (held, partial, thẻ không rõ tuyến → CARD_DOM)
    reference_net_vnd: int | None
    reference_payout_date: date | None  # "lịch dự kiến nội bộ" cho held


@dataclass(frozen=True)
class Signal:
    code: str
    order_id: str
    merchant_id: str
    exposure_vnd: int  # + shop thiếu, − shop giữ thừa, 0 = chỉ sai sổ / đang về
    # PAY-, TXN-, STL-, STL-xxxxx-nnn, BNK-, SHP-, JNL-, RFD-…, cash_drawer_daily:<merchant>/<date>
    evidence_ids: tuple[str, ...]
    facts: Mapping[str, Any]  # số liệu để giải thích (không chứa PII)
    case_key: str | None = None  # gom nhiều đơn vào 1 case (vd. cặp ORDER_MAPPING_ERROR)


@dataclass
class ProposedAction:
    action_id: str
    case_id: str
    type: ActionType
    owner_team: str
    recipient: str
    amount_vnd: int
    changes_books: bool
    required_approvals: Literal[1, 2]
    # (account_code, debit, credit) — chỉ là ĐỀ XUẤT, hệ thống không ghi sổ
    journal_lines: list[tuple[str, int, int]] = field(default_factory=list)
    draft_text: str = ""  # đã che PII; mẫu soạn sẵn hoặc từ AI (sau guardrail)
    status: ActionStatus = "proposed"


@dataclass
class CaseResult:
    case_id: str
    merchant_id: str
    order_ids: tuple[str, ...]
    primary_code: str
    secondary_codes: tuple[str, ...]
    is_exception: bool
    loss_stage: str  # none|in_transit|accounting|at_risk|unapplied|excess|realized|allocation
    exposure_vnd: int
    owner_team: str | None
    priority: Priority
    days_overdue: int | None  # ngày lịch sau grace_end_date, tính đến AS_OF
    aging_bucket: AgingBucket
    next_check_date: date | None
    evidence_ids: tuple[str, ...]
    actions: list[ProposedAction]
    # v2: cờ báo cần người xem lại; vẫn giữ đúng 1 mã chính, không ép về NONE
    needs_review: bool = False
    missing_evidence: tuple[str, ...] = ()
    # IN_TRANSIT: số tiền đang về (exposure vẫn 0); mã khác: 0
    in_transit_vnd: int = 0
    # exposure của từng đơn trong ca (ca nhiều đơn, vd. ORDER_MAPPING_ERROR: B 0, A + phải trả)
    order_exposures: dict[str, int] = field(default_factory=dict)
