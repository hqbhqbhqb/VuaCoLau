"""Chọn 1 mã chính cho mỗi ca, exposure, nhóm ưu tiên, tuổi nợ, ngày kiểm lại (03 §5.3).

1. Gom tín hiệu của đơn; tín hiệu cùng ``case_key`` gộp thành một ca.
2. Mã chính: nhóm ưu tiên nhỏ nhất (P1 trước) → |exposure| lớn hơn → thứ tự ``CODE_PRECEDENCE``.
   Các mã còn lại vào ``secondary_codes``.
3. Đơn không có tín hiệu: NONE nếu đã khớp (tiền về = net hợp đồng và sổ khớp); không thì
   ``UNCLASSIFIED`` để người xem (mục tiêu 0 — QA-08 kiểm). IN_TRANSIT do các luật phát ra.
4. Hàng đợi: nhóm ưu tiên → |exposure| giảm dần → ``days_overdue`` giảm dần → ``case_id``.
5. Tuổi nợ: ``days_overdue = (AS_OF − grace_end_date).days`` cho mã có hạn; nhóm ``trong_han``,
   ``1-7``, ``8-30``, ``>30``; mã không có hạn ghi ``-``.

Nhóm ưu tiên, ``is_exception``, owner lấy từ ``reference/root_causes.csv``.
Tín hiệu nào còn thiếu bằng chứng (``facts["needs_review"]``) thì cả ca gắn ``needs_review`` và
gom ``missing_evidence``; mã chính vẫn giữ nguyên theo bảng, không ép về NONE.

Luật: COD (DEV-07), nhóm A thanh toán (DEV-08), nhóm B phí & sổ (DEV-09), nhóm C ngân hàng,
tiền mặt, sàn (DEV-10). Đơn tiền mặt: NONE khi ngày quỹ đối chiếu được và sổ khớp. Đơn có dấu hiệu
mà luật chưa kết luận được (ghi nợ tranh chấp nhiều ứng viên, chuyển khoản chưa có báo có, phạt khi
giao trễ, báo có khác net settlement, đã hoàn tiền mà sổ chưa đảo doanh thu…) không bao giờ thành
NONE: để ``UNCLASSIFIED`` kèm lý do (``needs_human_reason``).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from datetime import date

from mra import calendar, config
from mra.evaluate import rules_bank_cash_mkt, rules_cod, rules_fees_books, rules_payment
from mra.evaluate.context import EvalContext
from mra.fmt import vnd
from mra.recommend.actions import propose
from mra.types import AgingBucket, CaseResult, Signal

RULES: tuple[Callable[[EvalContext], list[Signal]], ...] = (
    rules_cod.all_signals,
    rules_payment.signals,
    rules_fees_books.signals,
    rules_bank_cash_mkt.signals,
)

# Mã gắn với hạn tiền về: tuổi nợ tính từ ngày hết ân hạn (IN_TRANSIT luôn 0).
DEADLINE_CODES = frozenset({"COD_NOT_REMITTED", "SETTLEMENT_LATE", "PROVIDER_HOLD", "IN_TRANSIT"})
PRIORITY_RANK = {f"P{i}": i for i in range(1, 7)}
UNCLASSIFIED = "UNCLASSIFIED"
CASH_METHOD = "CASH"


def priority_of(ctx: EvalContext, code: str) -> str:
    return config.PRIORITY_BY_LOSS_STAGE[ctx.root_cause(code)["loss_stage"]]


def primary_sort_key(ctx: EvalContext, signal: Signal) -> tuple[int, int, int]:
    return (
        PRIORITY_RANK[priority_of(ctx, signal.code)],
        -abs(signal.exposure_vnd),
        config.CODE_PRECEDENCE.index(signal.code),
    )


def queue_sort_key(case: CaseResult) -> tuple[int, int, int, str]:
    """Thứ tự hàng đợi (03 §5.3.4); ``case_id`` chỉ để hiển thị ổn định."""
    return (
        PRIORITY_RANK[case.priority],
        -abs(case.exposure_vnd),
        -(case.days_overdue or 0),
        case.case_id,
    )


def aging_bucket(days_overdue: int | None) -> AgingBucket:
    if days_overdue is None:
        return "-"
    if days_overdue <= 0:
        return "trong_han"
    if days_overdue <= 7:
        return "1-7"
    if days_overdue <= 30:
        return "8-30"
    return ">30"


def _days_overdue(ctx: EvalContext, signal: Signal) -> int | None:
    if signal.code not in DEADLINE_CODES:
        return None
    if signal.code == "IN_TRANSIT":
        return 0
    return calendar.days_overdue(signal.facts.get("grace_end_date"), ctx.as_of)


def _next_check(signal: Signal) -> date | None:
    if signal.code == "IN_TRANSIT" and signal.facts.get("grace_end_date"):
        return calendar.next_business_day(signal.facts["grace_end_date"])
    return signal.facts.get("next_check_date")


def case_id_for(key: str) -> str:
    return f"CASE-{key}"


def build_case(ctx: EvalContext, signals: Sequence[Signal]) -> CaseResult:
    """Một ca từ các tín hiệu của nó (cùng đơn hoặc cùng ``case_key``)."""
    ranked = sorted(signals, key=lambda s: primary_sort_key(ctx, s))
    primary = ranked[0]
    root = ctx.root_cause(primary.code)
    loss_stage = root["loss_stage"]
    owner = root["default_owner"]
    case_id = case_id_for(primary.case_key or primary.order_id)
    order_ids = tuple(sorted({s.order_id for s in signals}))
    secondary = tuple(dict.fromkeys(s.code for s in ranked[1:] if s.code != primary.code))
    evidence = tuple(dict.fromkeys(i for s in ranked for i in s.evidence_ids))
    days = _days_overdue(ctx, primary)
    in_transit = primary.facts.get("in_transit_vnd", 0) if primary.code == "IN_TRANSIT" else 0
    order_exposures = {
        order_id: min(
            (s for s in ranked if s.order_id == order_id), key=lambda s: primary_sort_key(ctx, s)
        ).exposure_vnd
        for order_id in order_ids
    }
    return CaseResult(
        case_id=case_id,
        merchant_id=primary.merchant_id,
        order_ids=order_ids,
        primary_code=primary.code,
        secondary_codes=secondary,
        is_exception=bool(root["is_exception"]),
        loss_stage=loss_stage,
        exposure_vnd=primary.exposure_vnd,
        owner_team=owner,
        priority=config.PRIORITY_BY_LOSS_STAGE[loss_stage],
        days_overdue=days,
        aging_bucket=aging_bucket(days),
        next_check_date=_next_check(primary),
        evidence_ids=evidence,
        # Đơn đã có khoản hoàn (đang chạy hoặc đã xong): không đề xuất hoàn lần nữa.
        actions=[
            a
            for a in propose(ctx, case_id, owner, primary, ranked)
            if a.type != "refund" or not primary.facts.get("existing_refund_ids")
        ],
        # Ca cần người xem lại nếu BẤT KỲ tín hiệu nào của ca còn thiếu bằng chứng (03 §3.3 v2).
        needs_review=any(bool(s.facts.get("needs_review")) for s in ranked),
        missing_evidence=tuple(
            dict.fromkeys(m for s in ranked for m in s.facts.get("missing_evidence", ()))
        ),
        in_transit_vnd=in_transit,
        order_exposures=order_exposures,
    )


def all_signals(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for rule in RULES:
        out.extend(rule(ctx))
    return out


def group_signals(signals: Iterable[Signal]) -> dict[str, list[Signal]]:
    """Khóa ca → tín hiệu (``case_key`` nếu có, không thì ``order_id``).

    Đơn đã thuộc một ca nhiều đơn (``case_key``) thì mọi tín hiệu khác của đơn cũng vào ca đó:
    mỗi đơn nằm trong đúng một ca.
    """
    signals = list(signals)
    key_of_order: dict[str, str] = {}
    for signal in signals:
        if signal.case_key:
            key_of_order.setdefault(signal.order_id, signal.case_key)
    groups: dict[str, list[Signal]] = defaultdict(list)
    for signal in signals:
        key = signal.case_key or key_of_order.get(signal.order_id) or signal.order_id
        groups[key].append(signal)
    return dict(groups)


# ---------------------------------------------------------------------------
# §5.3.3 — đơn không có tín hiệu: NONE (đã khớp) hoặc UNCLASSIFIED
# ---------------------------------------------------------------------------
def needs_human_reason(ctx: EvalContext, order_id: str) -> str | None:
    """Lý do đơn chưa thể kết luận (None nếu không vướng). Chỉ xét khi đơn không có tín hiệu.

    Đơn có các dấu hiệu dưới đây không bao giờ được kết luận NONE: luật chưa đủ bằng chứng để
    chọn, người phải xem.
    """
    refunds = [r for r in ctx.refunds_by_order.get(order_id, ()) if r["status"] == "completed"]
    if refunds:
        refunded = sum(r["amount_vnd"] for r in refunds)
        ar = ctx.ar_by_order.get(order_id)
        needed = min(refunded, ar["invoice_ar_vnd"]) if ar else refunded
        # shortcut: chỉ cộng bên Nợ, bút toán đảo bị ghi ngược lại vẫn được tính; cần chặt hơn thì
        # tách bút toán bán hàng gốc rồi trừ bên Có.
        reversed_vnd = sum(
            line["debit_vnd"]
            for line in ctx.journals_by_order.get(order_id, ())
            if line["account_code"] in (rules_fees_books.REVENUE_ACCOUNT, "3331")
        )
        if reversed_vnd < needed or not rules_fees_books.revenue_reversed(ctx, order_id):
            return (
                f"đã hoàn tiền {', '.join(r['refund_id'] for r in refunds)} nhưng sổ chưa đảo "
                f"doanh thu và thuế GTGT đủ (Nợ 511 + Nợ 3331 của đơn mới có {vnd(reversed_vnd)}, "
                f"cần {vnd(needed)})"
            )
    cash = rules_bank_cash_mkt.cash_issue(ctx, order_id)
    if cash:
        return cash
    if ctx.links.conflicts_for_order(order_id):
        return "xung đột mapping payment ↔ đơn nhưng giao dịch không thành công"
    ambiguous = rules_bank_cash_mkt.ambiguous_chargebacks(ctx).get(order_id)
    if ambiguous:
        return (
            f"ghi nợ tranh chấp {', '.join(ambiguous)} khớp nhiều payment thẻ — người chọn "
            "(CHARGEBACK)"
        )
    transfer = rules_bank_cash_mkt.transfer_matches(ctx).get(order_id)
    if transfer is not None and not transfer.candidates:
        return (
            "chuyển khoản pending chưa có báo có cùng shop, đúng số tiền từ "
            f"{transfer.window_start.isoformat()} đến {transfer.window_end.isoformat()}"
        )
    penalties = rules_bank_cash_mkt.credited_penalties(ctx, order_id)
    if penalties and not rules_bank_cash_mkt.on_time(ctx.order(order_id)):
        line_ids = ", ".join(line["line_id"] for line in penalties)
        return f"dòng phạt sàn {line_ids}: giao trễ hẹn hoặc thiếu mốc giao — phạt có thể đúng"
    credited = ctx.links.credited_lines_for_order(order_id, ctx.as_of)
    for settlement_id in sorted({line["settlement_id"] for line in credited}):
        bank = ctx.links.bank_line_for_settlement(settlement_id)
        net = ctx.links.settlements[settlement_id]["net_vnd"]
        if bank["amount_vnd"] != net:
            return (
                f"báo có {bank['statement_line_id']} {vnd(bank['amount_vnd'])} khác net "
                f"{vnd(net)} của {settlement_id}"
            )
    return None


def books_match(ctx: EvalContext, order_id: str, received_vnd: int) -> bool:
    """Sổ khớp: AR đóng, phí/hoa hồng/khấu trừ/ship ghi đúng hợp đồng, tiền ghi = tiền về."""
    ar = ctx.ar_by_order.get(order_id)
    fc = ctx.forecast(order_id)
    if ar is None:
        return False
    return (
        ar["open_ar_vnd"] == 0
        and ar["liability_3387_vnd"] == 0
        and ar["fee_booked_vnd"] == fc.processing_fee_vnd
        and ar["commission_booked_vnd"] == fc.commission_vnd
        and ar["withholding_booked_vnd"] == fc.withholding_vnd
        and ar["shipping_expense_booked_vnd"] == ctx.order(order_id)["shipping_merchant_vnd"]
        and ar["bank_booked_vnd"] == received_vnd
    )


def matched_signal(ctx: EvalContext, order_id: str) -> Signal | None:
    """NONE (03 §5.2): net hợp đồng = ``received(o)``, sổ khớp, không vướng dấu hiệu chưa rõ.

    Tiền mặt không qua settlement: NONE khi ngày quỹ đối chiếu được và sổ khớp (DEV-10).
    """
    fc = ctx.forecast(order_id)
    if fc.payment_id is None or fc.contractual_net_vnd is None:
        return None
    if needs_human_reason(ctx, order_id):
        return None
    if ctx.links.payments[fc.payment_id]["method_code"] == CASH_METHOD:
        return rules_bank_cash_mkt.cash_matched(ctx, order_id)
    received = ctx.links.received_for_order(order_id, ctx.as_of)
    if received != fc.contractual_net_vnd or not books_match(ctx, order_id, received):
        return None
    credited = ctx.links.credited_lines_for_order(order_id, ctx.as_of)
    payments = ctx.links.successful_payments(order_id)
    settlement_ids = sorted({line["settlement_id"] for line in credited})
    evidence = rules_payment.ids(
        [order_id],
        rules_payment.payment_evidence(payments),
        [fc.contract_id],
        rules_payment.settlement_evidence(ctx, credited),
        ctx.journal_ids(order_id),
    )
    order = ctx.order(order_id)
    return Signal(
        code="NONE",
        order_id=order_id,
        merchant_id=order["merchant_id"],
        exposure_vnd=0,
        evidence_ids=evidence,
        facts={
            "contractual_net_vnd": fc.contractual_net_vnd,
            "received_vnd": received,
            "expected_payout_date": fc.expected_payout_date,
            "settlement_ids": tuple(settlement_ids),
        },
    )


# ---------------------------------------------------------------------------
# Chạy toàn bộ
# ---------------------------------------------------------------------------
def classify_all(ctx: EvalContext) -> tuple[dict[str, CaseResult], tuple[str, ...]]:
    """(ca theo ``case_id``, các đơn ``UNCLASSIFIED``) cho toàn bộ đơn."""
    groups = group_signals(all_signals(ctx))
    covered = {s.order_id for signals in groups.values() for s in signals}
    unclassified: list[str] = []
    for order_id in sorted(ctx.links.orders):
        if order_id in covered:
            continue
        signal = matched_signal(ctx, order_id)
        if signal is None:
            unclassified.append(order_id)
        else:
            groups[order_id] = [signal]
    cases = {}
    for _key, signals in sorted(groups.items()):
        case = build_case(ctx, signals)
        cases[case.case_id] = case
    return cases, tuple(unclassified)


def _classified(ctx: EvalContext) -> tuple[dict[str, CaseResult], tuple[str, ...]]:
    return ctx.ds.cached("evaluate.classified", lambda: classify_all(ctx))


def cases_for(ctx: EvalContext) -> dict[str, CaseResult]:
    return _classified(ctx)[0]


def unclassified_orders(ctx: EvalContext) -> tuple[str, ...]:
    return _classified(ctx)[1]


def case_index(ctx: EvalContext) -> dict[str, str]:
    """``order_id`` → ``case_id``."""

    def build() -> dict[str, str]:
        return {o: c.case_id for c in cases_for(ctx).values() for o in c.order_ids}

    return ctx.ds.cached("evaluate.case_index", build)


def merchant_cases(ctx: EvalContext, merchant_id: str) -> list[CaseResult]:
    """Các ca của một merchant, theo thứ tự hàng đợi."""
    cases = [c for c in cases_for(ctx).values() if c.merchant_id == merchant_id]
    return sorted(cases, key=queue_sort_key)


def case_for_order(ctx: EvalContext, order_id: str) -> CaseResult:
    """Ca chứa ``order_id``. Đơn ``UNCLASSIFIED`` → ``NotImplementedError`` kèm lý do."""
    case_id = case_index(ctx).get(order_id)
    if case_id is not None:
        return cases_for(ctx)[case_id]
    reason = needs_human_reason(ctx, order_id) or "chưa luật nào giải thích được, cần người xem"
    raise NotImplementedError(f"{order_id}: {UNCLASSIFIED} — {reason}")
