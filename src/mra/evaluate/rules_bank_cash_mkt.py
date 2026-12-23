"""Nhóm luật C (DEV-10): ngân hàng, tiền mặt, sàn (03 §5.2, §5.4, quyết định tạm D-07).

Chỉ dựa vào dấu và số tiền, ngày, khóa nối và loại dòng sao kê (``linking.classify_bank_lines``:
đối tác chỉ được so với dữ liệu chủ). Các cột chữ tự do của sao kê, quỹ, đơn chỉ để hiển thị,
không bao giờ nằm trong điều kiện.

- TRANSFER_UNMATCHED (P3, exposure 0): đơn có payment chuyển khoản ``pending`` và chưa có thu
  thành công. Ứng viên = báo có chưa đối ứng (``UNAPPLIED_CREDIT``) **cùng merchant**, số tiền =
  số phải trả, ngày báo có từ ngày đặt đơn đến + ``TRANSFER_MATCH_WINDOW_BD`` ngày làm việc.
  Đúng 1 ứng viên và ứng viên đó không thuộc đơn nào khác → đề xuất cấn công nợ. Nhiều ứng viên
  → vẫn là mã này nhưng ``needs_review``: người chọn dòng sao kê.
- CHARGEBACK (P2): dòng ghi nợ tranh chấp (``CHARGEBACK_DEBIT``) = payment thẻ thành công cùng
  merchant + ``CHARGEBACK_FEE_VND``, ngày ghi nợ sau ngày payout của payment đó. Đúng 1 ứng viên
  → tín hiệu; nhiều → để người chọn (``ambiguous_chargebacks``). Exposure = + |số bị trừ|.
  Ngày kiểm lại = ngày ghi nợ + ``CHARGEBACK_RESPONSE_DAYS`` (giả định GĐ-8).
- ORDER_MAPPING_ERROR (P3, D-07): payment OMS gắn đơn A nhưng mã cổng thuộc đơn B. Các đơn dính
  xung đột gộp một ca (cùng ``case_key``). B: exposure 0 (tiền đã về đúng B). A: +
  ``customer_payable`` nếu A không có thu thành công nào (công nợ A bị đóng nhầm), không thì 0.
- PAYOUT_NETTING (P2): dòng ``penalty`` đã báo có gắn đơn, đơn giao không trễ hẹn
  (``delivered_at ≤ promise_deliver_by``) → exposure + |phạt|.
- CASH_DRAWER_SHORT (P2): ngày quỹ ``variance_vnd < 0`` và ``expected_cash_vnd`` = tổng payment
  CASH thành công cùng merchant, cùng ngày. Gán cho đơn tiền mặt có ``customer_payable_vnd`` lớn
  nhất trong ngày; bằng nhau lấy ``order_id`` lớn nhất [DATA]. Exposure = + |variance|.

Đơn tiền mặt còn lại: NONE khi ngày quỹ đã đối chiếu được và sổ khớp (``cash_matched``); không
thì ``cash_issue`` nêu lý do để người xem.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Any

from mra import calendar, config
from mra.contracts import contract_for_payment
from mra.evaluate.context import EvalContext
from mra.evaluate.rules_payment import ids, payment_evidence, settlement_evidence, txn_lines
from mra.linking import (
    CHARGEBACK_DEBIT,
    UNAPPLIED_CREDIT,
    Record,
    classify_bank_lines,
    payment_time,
)
from mra.types import Signal

TRANSFER_METHOD = "TRANSFER"
CARD_METHOD = "CARD"
CASH_METHOD = "CASH"
PENDING_STATUS = "pending"
PENALTY_LINE = "penalty"
BANK_ACCOUNT = "112"
UNEARNED_ACCOUNT = "3387"
CHARGEBACK_DEADLINE_NOTE = (
    "Hạn chuẩn bị hồ sơ = ngày ghi nợ + {days} ngày (CHARGEBACK_RESPONSE_DAYS) — giả định GĐ-8, "
    "chờ xác minh quy định của tổ chức thẻ."
)


def _order_date(order: Mapping[str, Any]) -> date:
    return calendar.local_time(order["order_time"]).date()


def _bank_lines(ctx: EvalContext, kind: str) -> tuple[Record, ...]:
    """Dòng sao kê thuộc một loại (03 §5.4), sắp theo (ngày ghi sổ, mã dòng)."""

    def build() -> tuple[Record, ...]:
        classes = classify_bank_lines(ctx.ds)
        lines = [ctx.links.bank_lines[i] for i, c in classes.items() if c.kind == kind]
        return tuple(sorted(lines, key=lambda b: (b["booking_date"], b["statement_line_id"])))

    return ctx.ds.cached(f"evaluate.bank_lines.{kind}", build)


def _contract_id(ctx: EvalContext, payment: Mapping[str, Any]) -> str | None:
    match = contract_for_payment(ctx.ds, payment)
    return match.contract.contract_id if match.contract else None


def _signal(
    ctx: EvalContext,
    code: str,
    order_id: str,
    exposure_vnd: int,
    evidence: Iterable[str | None],
    facts: Mapping[str, Any],
    case_key: str | None = None,
) -> Signal:
    order = ctx.order(order_id)
    return Signal(
        code=code,
        order_id=order_id,
        merchant_id=order["merchant_id"],
        exposure_vnd=exposure_vnd,
        evidence_ids=ids([order_id], evidence, ctx.journal_ids(order_id)),
        facts=facts,
        case_key=case_key,
    )


def _ar_facts(ctx: EvalContext, order_id: str) -> dict[str, int]:
    ar = ctx.ar_by_order.get(order_id) or {}
    return {
        "open_ar_vnd": ar.get("open_ar_vnd", 0),
        "liability_3387_vnd": ar.get("liability_3387_vnd", 0),
        "bank_booked_vnd": ar.get("bank_booked_vnd", 0),
        "cash_booked_vnd": ar.get("cash_booked_vnd", 0),
    }


# ---------------------------------------------------------------------------
# TRANSFER_UNMATCHED (P3)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TransferMatch:
    """Đơn chờ chuyển khoản và các báo có ứng viên của nó (chỉ trong cùng merchant)."""

    order_id: str
    payment: Record  # payment chuyển khoản ``pending`` sớm nhất của đơn
    window_start: date
    window_end: date
    candidates: tuple[str, ...]  # dòng sao kê ứng viên, sắp theo (ngày, mã dòng)
    shared: tuple[str, ...]  # ứng viên đồng thời là ứng viên của đơn khác

    @property
    def unique(self) -> str | None:
        """Dòng sao kê khớp duy nhất (một ứng viên, không đơn nào khác tranh)."""
        if len(self.candidates) == 1 and not self.shared:
            return self.candidates[0]
        return None


def transfer_matches(ctx: EvalContext) -> dict[str, TransferMatch]:
    """``order_id`` → ứng viên báo có, cho mọi đơn có chuyển khoản ``pending`` chưa thu được."""

    def build() -> dict[str, TransferMatch]:
        credits: dict[str, list[Record]] = defaultdict(list)
        for line in _bank_lines(ctx, UNAPPLIED_CREDIT):
            credits[line["merchant_id"]].append(line)
        found: list[tuple[str, Record, date, date, tuple[str, ...]]] = []
        for order_id in sorted(ctx.links.orders):
            if ctx.links.successful_payments(order_id):
                continue
            pending = [
                p
                for p in ctx.links.payments_for_order(order_id)
                if p["method_code"] == TRANSFER_METHOD and p["status"] == PENDING_STATUS
            ]
            if not pending:
                continue
            order = ctx.order(order_id)
            start = _order_date(order)
            end = calendar.add_business_days(start, config.TRANSFER_MATCH_WINDOW_BD)
            amount = order["customer_payable_vnd"]
            candidates = tuple(
                line["statement_line_id"]
                for line in credits[order["merchant_id"]]
                if line["amount_vnd"] == amount
                and line["booking_date"] is not None
                and start <= line["booking_date"] <= end
            )
            found.append((order_id, pending[0], start, end, candidates))
        users = Counter(c for *_, candidates in found for c in candidates)
        return {
            order_id: TransferMatch(
                order_id=order_id,
                payment=payment,
                window_start=start,
                window_end=end,
                candidates=candidates,
                shared=tuple(c for c in candidates if users[c] > 1),
            )
            for order_id, payment, start, end, candidates in found
        }

    return ctx.ds.cached("evaluate.transfer_matches", build)


def transfer_unmatched(ctx: EvalContext) -> list[Signal]:
    out = []
    for order_id, match in sorted(transfer_matches(ctx).items()):
        if not match.candidates:
            continue  # chưa có báo có nào khớp: để người xem (classifier.needs_human_reason)
        order = ctx.order(order_id)
        amount = order["customer_payable_vnd"]
        ar = _ar_facts(ctx, order_id)
        line_id = match.unique
        facts: dict[str, Any] = {
            "payment_id": match.payment["payment_id"],
            "provider_code": match.payment["provider_code"],
            "customer_payable_vnd": amount,
            "order_date": match.window_start,
            "window_start": match.window_start,
            "window_end": match.window_end,
            "window_business_days": config.TRANSFER_MATCH_WINDOW_BD,
            "candidate_line_ids": match.candidates,
            "shared_line_ids": match.shared,
            "needs_review": line_id is None,
            **ar,
        }
        if line_id is not None:
            line = ctx.links.bank_lines[line_id]
            facts.update(
                bank_line_id=line_id,
                booking_date=line["booking_date"],
                bank_amount_vnd=line["amount_vnd"],
                # báo có đã treo 3387 thì cấn từ 3387, không thì ghi nhận vào 112 (03 §5.2)
                debit_account=UNEARNED_ACCOUNT
                if ar["liability_3387_vnd"] >= amount
                else BANK_ACCOUNT,
            )
        else:
            facts["missing_evidence"] = ("chọn đúng một dòng báo có trong các ứng viên",)
        out.append(
            _signal(
                ctx,
                "TRANSFER_UNMATCHED",
                order_id,
                0,
                ids(
                    payment_evidence([match.payment]),
                    [_contract_id(ctx, match.payment)],
                    [line_id] if line_id else match.candidates,
                ),
                facts,
            )
        )
    return out


# ---------------------------------------------------------------------------
# CHARGEBACK (P2)
# ---------------------------------------------------------------------------
def _payout_date(ctx: EvalContext, payment: Mapping[str, Any]) -> date | None:
    """Ngày tiền của payment về tài khoản: báo có sớm nhất của dòng settlement theo TXN.

    Chưa có báo có → ngày payout theo hợp đồng (nếu payment là giao dịch dùng cho forecast).
    """
    dates = []
    for line in txn_lines(ctx, payment):
        bank = ctx.links.bank_line_for_settlement(line["settlement_id"])
        if bank is not None and bank["booking_date"] is not None:
            if bank["booking_date"] <= ctx.as_of:
                dates.append(bank["booking_date"])
    if dates:
        return min(dates)
    order_id = ctx.links.payment_order.get(payment["payment_id"])
    if order_id is None:  # chưa biết đơn nào: lấy ngày thu để vẫn là một ứng viên
        paid = payment["completed_at"] or payment["initiated_at"]
        return calendar.local_time(paid).date() if paid else date.min
    fc = ctx.forecast(order_id)
    return fc.expected_payout_date if fc.payment_id == payment["payment_id"] else None


def chargeback_candidates(ctx: EvalContext) -> dict[str, tuple[Record, ...]]:
    """Dòng ghi nợ tranh chấp → payment thẻ khớp (cùng merchant, số tiền, sau payout)."""

    def build() -> dict[str, tuple[Record, ...]]:
        cards: dict[tuple[str, int], list[Record]] = defaultdict(list)
        for payment_id in sorted(ctx.links.payments):
            payment = ctx.links.payments[payment_id]
            if payment["method_code"] != CARD_METHOD or payment["status"] != "success":
                continue
            key = (payment["merchant_id"], payment["amount_vnd"] + config.CHARGEBACK_FEE_VND)
            cards[key].append(payment)
        out: dict[str, tuple[Record, ...]] = {}
        for line in _bank_lines(ctx, CHARGEBACK_DEBIT):
            debited = line["booking_date"]
            matches = []
            for payment in cards.get((line["merchant_id"], -line["amount_vnd"]), ()):
                payout = _payout_date(ctx, payment)
                if payout is not None and debited is not None and debited > payout:
                    matches.append(payment)
            out[line["statement_line_id"]] = tuple(matches)
        return out

    return ctx.ds.cached("evaluate.chargeback_candidates", build)


def ambiguous_chargebacks(ctx: EvalContext) -> dict[str, tuple[str, ...]]:
    """``order_id`` → dòng ghi nợ tranh chấp có nhiều ứng viên mà đơn là một trong số đó."""
    out: dict[str, list[str]] = defaultdict(list)
    for line_id, payments in chargeback_candidates(ctx).items():
        if len(payments) > 1:
            for payment in payments:
                order_id = ctx.links.payment_order.get(payment["payment_id"])
                if order_id is not None:
                    out[order_id].append(line_id)
    return {order_id: tuple(lines) for order_id, lines in out.items()}


def chargeback(ctx: EvalContext) -> list[Signal]:
    by_order: dict[str, list[tuple[Record, Record]]] = defaultdict(list)
    for line_id, payments in chargeback_candidates(ctx).items():
        order_id = ctx.links.payment_order.get(payments[0]["payment_id"]) if payments else None
        if len(payments) == 1 and order_id is not None:
            by_order[order_id].append((ctx.links.bank_lines[line_id], payments[0]))
    out = []
    for order_id, pairs in sorted(by_order.items()):
        pairs.sort(key=lambda pair: (pair[0]["booking_date"], pair[0]["statement_line_id"]))
        debits = [
            {
                "bank_line_id": line["statement_line_id"],
                "booking_date": line["booking_date"],
                "debit_vnd": -line["amount_vnd"],
                "payment_id": payment["payment_id"],
                "provider_txn_id": payment["provider_txn_id"],
                "provider_code": payment["provider_code"],
                "payment_amount_vnd": payment["amount_vnd"],
                "dispute_fee_vnd": config.CHARGEBACK_FEE_VND,
                "payout_date": _payout_date(ctx, payment),
            }
            for line, payment in pairs
        ]
        payments = list({p["payment_id"]: p for _, p in pairs}.values())
        lines = [line for p in payments for line in txn_lines(ctx, p)]
        # Nhiều lần ghi nợ: hạn sớm nhất quyết định, không để lần sau che hạn đã qua.
        first_debit = min(d["booking_date"] for d in debits)
        next_check = first_debit + timedelta(days=config.CHARGEBACK_RESPONSE_DAYS)
        fc = ctx.forecast(order_id)
        facts = {
            "debits": tuple(debits),
            "bank_line_ids": tuple(d["bank_line_id"] for d in debits),
            "debit_total_vnd": sum(d["debit_vnd"] for d in debits),
            "payment_id": debits[0]["payment_id"],
            "provider_txn_id": debits[0]["provider_txn_id"],
            "provider_code": debits[0]["provider_code"],
            "customer_payable_vnd": ctx.order(order_id)["customer_payable_vnd"],
            "contractual_net_vnd": fc.contractual_net_vnd,
            "received_vnd": ctx.links.received_for_order(order_id, ctx.as_of),
            "settlement_ids": tuple(sorted({line["settlement_id"] for line in lines})),
            "response_days": config.CHARGEBACK_RESPONSE_DAYS,
            "next_check_date": next_check,
            "next_check_assumption": CHARGEBACK_DEADLINE_NOTE.format(
                days=config.CHARGEBACK_RESPONSE_DAYS
            ),
            "deadline_passed": next_check < ctx.as_of,
        }
        out.append(
            _signal(
                ctx,
                "CHARGEBACK",
                order_id,
                facts["debit_total_vnd"],
                ids(
                    payment_evidence(payments),
                    [fc.contract_id],
                    settlement_evidence(ctx, lines),
                    facts["bank_line_ids"],
                ),
                facts,
            )
        )
    return out


# ---------------------------------------------------------------------------
# ORDER_MAPPING_ERROR (P3, D-07)
# ---------------------------------------------------------------------------
def _mapping_groups(ctx: EvalContext) -> dict[str, str]:
    """``order_id`` → khóa ca: các đơn dính xung đột mapping (nối bắc cầu) chung một ca."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.setdefault(x, x) != x:
            x = parent[x]
        return x

    for c in ctx.links.mapping_conflicts:
        a, b = find(c.oms_order_id), find(c.gateway_order_id)
        if a != b:
            parent[max(a, b)] = min(a, b)
    members: dict[str, list[str]] = defaultdict(list)
    for order_id in sorted(parent):
        members[find(order_id)].append(order_id)
    return {o: "+".join(group) for group in members.values() for o in group}


BOOKED_RECEIPTS = (  # cột sổ phải thu → tài khoản đã ghi Có 131 khi OMS coi là đã thu
    ("bank_booked_vnd", "112"),
    ("cash_booked_vnd", "111"),
    ("fee_booked_vnd", "642"),
    ("commission_booked_vnd", "6422"),
    ("withholding_booked_vnd", "811"),
    ("shipping_expense_booked_vnd", "641"),
)


def order_mapping_error(ctx: EvalContext) -> list[Signal]:
    groups = _mapping_groups(ctx)
    out = []
    for c in sorted(ctx.links.mapping_conflicts, key=lambda c: c.payment_id):
        payment = ctx.links.payments[c.payment_id]
        if payment["status"] not in config.SUCCESS_STATUSES:
            continue  # giao dịch không thành công: không có tiền đi sai đơn
        a, b = c.oms_order_id, c.gateway_order_id
        order_a, order_b = ctx.order(a), ctx.order(b)
        lines_b = txn_lines(ctx, payment)
        credited_b = [
            line
            for line in lines_b
            if ctx.links.is_settlement_credited(line["settlement_id"], ctx.as_of)
        ]
        ar_a = ctx.ar_by_order.get(a) or {}
        booked_a = tuple(
            (account, ar_a.get(column, 0)) for column, account in BOOKED_RECEIPTS
            if ar_a.get(column, 0)
        )
        a_has_success = bool(ctx.links.successful_payments(a))
        settlement_ids = tuple(sorted({line["settlement_id"] for line in credited_b}))
        pair = {
            "payment_id": c.payment_id,
            "provider_txn_id": payment["provider_txn_id"],
            "provider_code": payment["provider_code"],
            "payment_amount_vnd": payment["amount_vnd"],
            "oms_order_id": a,  # A: OMS gắn payment vào đây (nhầm)
            "gateway_order_id": b,  # B: đơn theo mã cổng (nguồn đúng)
            "a_customer_payable_vnd": order_a["customer_payable_vnd"],
            "a_oms_payment_status": order_a["oms_payment_status"],
            "a_has_own_success": a_has_success,
            "a_open_ar_vnd": ar_a.get("open_ar_vnd", 0),
            "a_booked_receipts": booked_a,
            "b_customer_payable_vnd": order_b["customer_payable_vnd"],
            "b_oms_payment_status": order_b["oms_payment_status"],
            "b_received_vnd": sum(line["amount_vnd"] for line in credited_b),
            "b_open_ar_vnd": (ctx.ar_by_order.get(b) or {}).get("open_ar_vnd", 0),
            "b_settlement_ids": settlement_ids,
            "b_bank_line_ids": tuple(
                x for x in (ctx.links.settlement_bank.get(s) for s in settlement_ids) if x
            ),
            "b_expected_payout_date": ctx.forecast(b).expected_payout_date,
        }
        key = groups.get(a) or f"{a}+{b}"
        exposure_a = 0 if a_has_success else order_a["customer_payable_vnd"]
        out.append(
            _signal(
                ctx,
                "ORDER_MAPPING_ERROR",
                b,
                0,
                ids(
                    payment_evidence([payment]),
                    [ctx.forecast(b).contract_id or _contract_id(ctx, payment)],
                    settlement_evidence(ctx, credited_b or lines_b),
                ),
                {"role": "B", **pair},
                case_key=key,
            )
        )
        out.append(
            _signal(
                ctx,
                "ORDER_MAPPING_ERROR",
                a,
                exposure_a,
                payment_evidence([payment]),
                {"role": "A", **pair},
                case_key=key,
            )
        )
    return out


# ---------------------------------------------------------------------------
# PAYOUT_NETTING (P2)
# ---------------------------------------------------------------------------
def credited_penalties(ctx: EvalContext, order_id: str) -> list[Record]:
    return [
        line
        for line in ctx.links.credited_lines_for_order(order_id, ctx.as_of)
        if line["line_type"] == PENALTY_LINE and line["amount_vnd"] < 0
    ]


def on_time(order: Mapping[str, Any]) -> bool | None:
    """Giao không trễ hẹn? ``None`` khi thiếu mốc giao hoặc mốc hẹn (không kết luận được)."""
    delivered, promise = order.get("delivered_at"), order.get("promise_deliver_by")
    if delivered is None or promise is None:
        return None
    return delivered <= promise


def payout_netting(ctx: EvalContext) -> list[Signal]:
    out = []
    for order_id in sorted(ctx.links.orders):
        penalties = credited_penalties(ctx, order_id)
        order = ctx.order(order_id)
        if not penalties or not on_time(order):
            continue  # giao trễ / thiếu mốc: phạt có thể đúng → classifier để người xem
        credited = ctx.links.credited_lines_for_order(order_id, ctx.as_of)
        fc = ctx.forecast(order_id)
        payments = ctx.links.successful_payments(order_id)
        early = order["promise_deliver_by"] - order["delivered_at"]
        facts = {
            "penalty_line_ids": tuple(line["line_id"] for line in penalties),
            "penalty_vnd": -sum(line["amount_vnd"] for line in penalties),
            "delivered_at": order["delivered_at"],
            "promise_deliver_by": order["promise_deliver_by"],
            "minutes_early": int(early.total_seconds() // 60),
            "channel_code": order["channel_code"],
            "payment_id": payments[0]["payment_id"] if payments else None,
            "provider_code": payments[0]["provider_code"] if payments else None,
            "settlement_ids": tuple(sorted({line["settlement_id"] for line in credited})),
            "contractual_net_vnd": fc.contractual_net_vnd,
            "received_vnd": sum(line["amount_vnd"] for line in credited),
            **_ar_facts(ctx, order_id),
        }
        out.append(
            _signal(
                ctx,
                "PAYOUT_NETTING",
                order_id,
                facts["penalty_vnd"],
                ids(
                    payment_evidence(payments),
                    [fc.contract_id],
                    settlement_evidence(ctx, credited),
                ),
                facts,
            )
        )
    return out


# ---------------------------------------------------------------------------
# CASH_DRAWER_SHORT (P2) + đối chiếu quỹ cho đơn tiền mặt
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DrawerDay:
    merchant_id: str
    business_date: date
    expected_vnd: int
    counted_vnd: int
    variance_vnd: int
    payments: tuple[Record, ...]  # payment CASH thành công cùng merchant, cùng ngày
    assigned_order: str | None  # đơn nhận phần thiếu quỹ (variance < 0 và đối chiếu được)

    @property
    def evidence_id(self) -> str:
        return f"cash_drawer_daily:{self.merchant_id}/{self.business_date.isoformat()}"

    @property
    def paid_vnd(self) -> int:
        return sum(p["amount_vnd"] for p in self.payments)

    @property
    def reconciles(self) -> bool:
        """``expected_cash_vnd`` = tổng payment CASH thành công của ngày (03 §5.2)."""
        return self.expected_vnd == self.paid_vnd


def _cash_day(payment: Mapping[str, Any]) -> date:
    return calendar.local_time(payment_time(payment)).date()


def _day_orders(ctx: EvalContext, payments: Iterable[Record]) -> set[str]:
    """Đơn của các payment trong ngày; payment chưa nối được đơn vẫn tính vào tổng quỹ."""
    order_of = ctx.links.payment_order
    return {order_of[p["payment_id"]] for p in payments if p["payment_id"] in order_of}


def drawer_days(ctx: EvalContext) -> dict[tuple[str, date], DrawerDay]:
    """(merchant, ngày) → ngày quỹ đã gắn các payment tiền mặt của ngày đó."""

    def build() -> dict[tuple[str, date], DrawerDay]:
        cash: dict[tuple[str, date], list[Record]] = defaultdict(list)
        for payment_id in sorted(ctx.links.payments):
            payment = ctx.links.payments[payment_id]
            if payment["method_code"] == CASH_METHOD and payment["status"] == "success":
                cash[(payment["merchant_id"], _cash_day(payment))].append(payment)
        out: dict[tuple[str, date], DrawerDay] = {}
        for row in ctx.ds.records("cash_drawer_daily"):
            key = (row["merchant_id"], row["business_date"])
            if key in out:
                raise ValueError(f"cash_drawer_daily có hai dòng cho {key}")
            payments = tuple(sorted(cash.get(key, ()), key=lambda p: p["payment_id"]))
            day = DrawerDay(
                merchant_id=row["merchant_id"],
                business_date=row["business_date"],
                expected_vnd=row["expected_cash_vnd"],
                counted_vnd=row["counted_cash_vnd"],
                variance_vnd=row["variance_vnd"],
                payments=payments,
                assigned_order=None,
            )
            orders = _day_orders(ctx, payments)
            if day.variance_vnd < 0 and day.reconciles and orders:
                # [DATA] đơn có customer_payable lớn nhất; bằng nhau → order_id lớn nhất
                assigned = max(orders, key=lambda o: (ctx.order(o)["customer_payable_vnd"], o))
                day = replace(day, assigned_order=assigned)
            out[key] = day
        return out

    return ctx.ds.cached("evaluate.drawer_days", build)


def _cash_payment(ctx: EvalContext, order_id: str) -> Record | None:
    fc = ctx.forecast(order_id)
    if fc.payment_id is None:
        return None
    payment = ctx.links.payments[fc.payment_id]
    return payment if payment["method_code"] == CASH_METHOD else None


def drawer_day_for(ctx: EvalContext, order_id: str) -> DrawerDay | None:
    payment = _cash_payment(ctx, order_id)
    if payment is None:
        return None
    return drawer_days(ctx).get((payment["merchant_id"], _cash_day(payment)))


def _cash_facts(day: DrawerDay) -> dict[str, Any]:
    return {
        "business_date": day.business_date,
        "expected_cash_vnd": day.expected_vnd,
        "counted_cash_vnd": day.counted_vnd,
        "variance_vnd": day.variance_vnd,
        "day_payment_ids": tuple(p["payment_id"] for p in day.payments),
        "day_paid_vnd": day.paid_vnd,
        "drawer_id": day.evidence_id,
    }


def cash_drawer_short(ctx: EvalContext) -> list[Signal]:
    out = []
    for _key, day in sorted(drawer_days(ctx).items()):
        if day.assigned_order is None:
            continue
        order_id = day.assigned_order
        payment = _cash_payment(ctx, order_id)
        if payment is None:
            continue
        fc = ctx.forecast(order_id)
        facts = {
            **_cash_facts(day),
            "shortage_vnd": -day.variance_vnd,
            "day_order_ids": tuple(sorted(_day_orders(ctx, day.payments))),
            "assignment_rule": "đơn tiền mặt có số phải trả lớn nhất trong ngày; bằng nhau lấy "
            "mã đơn lớn nhất [DATA]",
            "payment_id": payment["payment_id"],
            "customer_payable_vnd": ctx.order(order_id)["customer_payable_vnd"],
            **_ar_facts(ctx, order_id),
        }
        unlinked = [
            p["payment_id"] for p in day.payments if p["payment_id"] not in ctx.links.payment_order
        ]
        if unlinked:  # đơn chưa nối được có thể mới là đơn lớn nhất ngày
            facts["needs_review"] = True
            facts["missing_evidence"] = (
                f"{', '.join(unlinked)} chưa nối được đơn; kiểm lại khoản thiếu thuộc đơn nào",
            )
        out.append(
            _signal(
                ctx,
                "CASH_DRAWER_SHORT",
                order_id,
                -day.variance_vnd,
                ids(payment_evidence([payment]), [fc.contract_id], [day.evidence_id]),
                facts,
            )
        )
    return out


def _cash_books_match(ctx: EvalContext, order_id: str) -> bool:
    ar = ctx.ar_by_order.get(order_id)
    fc = ctx.forecast(order_id)
    if ar is None or fc.contractual_net_vnd is None:
        return False
    return (
        ar["open_ar_vnd"] == 0
        and ar["liability_3387_vnd"] == 0
        and ar["bank_booked_vnd"] == 0
        and ar["cash_booked_vnd"] == fc.contractual_net_vnd
        and ar["fee_booked_vnd"] == fc.processing_fee_vnd
    )


def cash_issue(ctx: EvalContext, order_id: str) -> str | None:
    """Lý do đơn tiền mặt chưa kết luận NONE được (None nếu không phải tiền mặt hoặc đã khớp)."""
    payment = _cash_payment(ctx, order_id)
    if payment is None:
        return None
    day = drawer_day_for(ctx, order_id)
    if day is None:
        return f"tiền mặt: không có biên bản quỹ ngày {_cash_day(payment).isoformat()}"
    if not day.reconciles:
        return (
            f"tiền mặt: quỹ {day.evidence_id} ghi phải có {day.expected_vnd} nhưng tổng payment "
            f"tiền mặt của ngày là {day.paid_vnd}"
        )
    if day.variance_vnd > 0:
        return f"tiền mặt: quỹ {day.evidence_id} thừa {day.variance_vnd}"
    if day.assigned_order == order_id:
        return None  # đã có tín hiệu CASH_DRAWER_SHORT
    if not _cash_books_match(ctx, order_id):
        return "tiền mặt: sổ phải thu/quỹ của đơn chưa khớp"
    return None


def cash_matched(ctx: EvalContext, order_id: str) -> Signal | None:
    """NONE cho đơn tiền mặt: ngày quỹ đối chiếu được, đơn không nhận phần thiếu, sổ khớp."""
    payment = _cash_payment(ctx, order_id)
    day = drawer_day_for(ctx, order_id)
    if payment is None or day is None or cash_issue(ctx, order_id) is not None:
        return None
    if day.assigned_order == order_id:
        return None
    fc = ctx.forecast(order_id)
    return _signal(
        ctx,
        "NONE",
        order_id,
        0,
        ids(payment_evidence([payment]), [fc.contract_id], [day.evidence_id]),
        {
            "contractual_net_vnd": fc.contractual_net_vnd,
            "received_vnd": payment["amount_vnd"],
            "expected_payout_date": fc.expected_payout_date,
            **_cash_facts(day),
        },
    )


RULES = (
    transfer_unmatched,
    chargeback,
    order_mapping_error,
    payout_netting,
    cash_drawer_short,
)


def signals(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for rule in RULES:
        out.extend(rule(ctx))
    return out
