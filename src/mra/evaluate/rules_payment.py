"""Nhóm luật A (DEV-08): tiền của khách và trạng thái thanh toán (03 §5.2).

Chỉ dựa vào trạng thái, số tiền, ngày và khóa nối (payment ↔ settlement ↔ sao kê ↔ sổ). Không đọc
cột chữ tự do (description, note, memo, failure_reason, reason_text…) để quyết định.

- DUPLICATE_CAPTURE (P1): ≥ 2 payment thu thành công (không phải COD) sau khi gắn theo mã cổng.
  Lần thu thừa = mọi lần trừ lần sớm nhất theo ``completed_at`` (không theo thứ tự dòng).
  Exposure = − tổng net các lần thu thừa. Các lần thu cộng lại chưa quá số phải trả (khách trả làm
  nhiều lần) thì không phải thu trùng. Tổng vượt số phải trả nhưng lần đầu chưa trả đủ: chưa biết
  phần dư thuộc giao dịch nào → ``surplus_unallocated`` + ``needs_review``, exposure = − phần
  vượt, không có đề xuất hoàn tiền; người đối soát phân bổ.
- CANCEL_NOT_REFUNDED (P1): ``fulfillment_status = cancelled``, có thu thành công, tiền
  đã hoàn xong chưa đủ số đã thu. Exposure = − net đã về (chưa về: − net hợp đồng).
- Hai mã trên, khi đơn đã có khoản hoàn: trừ phần đã hoàn xong khỏi exposure, gắn ``needs_review``
  và ``existing_refund_ids`` (bộ phân loại bỏ đề xuất hoàn tiền: không hoàn hai lần).
- PARTIAL_PAYMENT (P2): ``delivered``, có payment ``partial``, không có thu thành công nào khác.
  Exposure = net(số phải trả) − net(số đã thu).
- FALSE_PAYMENT_SUCCESS (P2): OMS ``paid``, không có thu thành công sau khi gắn theo mã cổng,
  ``ar.bank_booked_vnd > 0``, không có báo có quy về đơn. Phía A của xung đột mapping thuộc
  ORDER_MAPPING_ERROR (DEV-10), không gắn ở đây. Exposure = + ``customer_payable_vnd``.
- PROVIDER_HOLD (P2): payment ``held``, hết ân hạn theo lịch dự kiến nội bộ < AS_OF.
  Exposure = + net tham chiếu. Chưa quá hạn → IN_TRANSIT.
- SETTLEMENT_LATE (P2): payment ``success`` dùng cho forecast (không COD, không tiền mặt), TXN chưa
  có dòng settlement đã báo có, AS_OF > ngày hết ân hạn. Exposure = + net hợp đồng. Chưa quá hạn
  → IN_TRANSIT.

IN_TRANSIT có exposure 0; số tiền đang về nằm ở ``facts["in_transit_vnd"]``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from mra import calendar
from mra.contracts import contract_for_payment
from mra.evaluate.context import EvalContext
from mra.fmt import vnd
from mra.forecast import grace_days
from mra.linking import Record, clean_key
from mra.types import Signal

COD_METHOD = "COD"
CASH_METHOD = "CASH"
NOT_SETTLED_HERE = (COD_METHOD, CASH_METHOD)  # COD: rules_cod; tiền mặt: quỹ (DEV-10)


# ---------------------------------------------------------------------------
# Tiện ích chung
# ---------------------------------------------------------------------------
def ids(*groups: Iterable[str | None]) -> tuple[str, ...]:
    """Gộp mã bằng chứng theo thứ tự xuất hiện, bỏ rỗng và trùng."""
    out: dict[str, None] = {}
    for group in groups:
        for item in group:
            if item:
                out[item] = None
    return tuple(out)


def _txn(payment: Mapping[str, Any]) -> str | None:
    return clean_key(payment.get("provider_txn_id"))


def txn_lines(ctx: EvalContext, payment: Mapping[str, Any]) -> list[Record]:
    """Dòng settlement của đúng giao dịch này (cùng merchant), sắp theo mã dòng."""
    txn = _txn(payment)
    if txn is None:
        return []
    lines = [ctx.links.settlement_lines[i] for i in ctx.links.txn_lines.get(txn, ())]
    lines = [line for line in lines if line["merchant_id"] == payment["merchant_id"]]
    return sorted(lines, key=lambda line: line["line_id"])


def _credited(ctx: EvalContext, lines: Iterable[Record]) -> list[Record]:
    return [
        line for line in lines if ctx.links.is_settlement_credited(line["settlement_id"], ctx.as_of)
    ]


def settlement_evidence(ctx: EvalContext, lines: Iterable[Record]) -> tuple[str, ...]:
    """Dòng settlement + settlement + dòng sao kê báo có tương ứng."""
    lines = list(lines)
    settlement_ids = sorted({line["settlement_id"] for line in lines})
    bank_ids = [ctx.links.settlement_bank.get(s) for s in settlement_ids]
    return ids((line["line_id"] for line in lines), settlement_ids, bank_ids)


def payment_evidence(payments: Iterable[Mapping[str, Any]]) -> tuple[str, ...]:
    payments = list(payments)
    return ids((p["payment_id"] for p in payments), (_txn(p) for p in payments))


def _signal(
    ctx: EvalContext,
    code: str,
    order_id: str,
    exposure_vnd: int,
    evidence: Iterable[str | None],
    facts: Mapping[str, Any],
) -> Signal:
    order = ctx.order(order_id)
    return Signal(
        code=code,
        order_id=order_id,
        merchant_id=order["merchant_id"],
        exposure_vnd=exposure_vnd,
        evidence_ids=ids([order_id], evidence, ctx.journal_ids(order_id)),
        facts=facts,
    )


def _processing_fee(ctx: EvalContext, payment: Mapping[str, Any], amount_vnd: int) -> int:
    """Phí xử lý theo hợp đồng hiệu lực của payment; không có hợp đồng → ``fee_vnd`` của cổng."""
    match = contract_for_payment(ctx.ds, payment)
    if match.contract is None:
        return int(payment["fee_vnd"] or 0)
    return match.contract.processing_fee(amount_vnd)


def _existing_refunds(ctx: EvalContext, order_id: str) -> tuple[int, dict[str, Any]]:
    """Số đã hoàn xong và facts khi đơn đã có khoản hoàn (dòng refund mọi trạng thái, hoặc dòng
    trừ trên settlement): người xem trước, không đề xuất hoàn nữa."""
    refunds = ctx.refunds_by_order.get(order_id, ())
    lines = [i for i in ctx.links.lines_for_order(order_id) if i["line_type"] == "refund"]
    if not refunds and not lines:
        return 0, {}
    completed = sum(r["amount_vnd"] for r in refunds if r["status"] == "completed")
    found = [(r["refund_id"], r["amount_vnd"], f"trạng thái {r['status']}") for r in refunds] or [
        (i["line_id"], -i["amount_vnd"], "đã trừ trên settlement") for i in lines
    ]
    notes = tuple(
        f"đã có {found_id} {vnd(amount)}, {state}: kiểm tra khoản hoàn này trước khi hoàn thêm"
        for found_id, amount, state in found
    )
    # Refund completed và dòng trừ trên settlement là cùng một khoản: lấy số lớn hơn, không cộng.
    return max(completed, -sum(i["amount_vnd"] for i in lines)), {
        "existing_refund_ids": tuple(found_id for found_id, _, _ in found),
        "needs_review": True,
        "existing_refund_notes": notes,
        "missing_evidence": notes,
    }


# ---------------------------------------------------------------------------
# DUPLICATE_CAPTURE (P1)
# ---------------------------------------------------------------------------
def _captures(payments: Iterable[Mapping[str, Any]]) -> tuple[tuple[str, int], ...]:
    """(mã giao dịch, số tiền) của từng lần thu, để nháp liệt kê đủ."""
    return tuple((_txn(p) or p["payment_id"], p["amount_vnd"]) for p in payments)


def _surplus_capture(ctx: EvalContext, payment: Record) -> dict[str, Any]:
    """Số liệu của một lần thu thừa: net đã/ sẽ về, phần cổng giữ lại (phí), đã báo có chưa."""
    amount = payment["amount_vnd"]
    lines = txn_lines(ctx, payment)
    # Bỏ dòng refund: khoản đã hoàn không phải phí cổng giữ lại.
    credited = [line for line in _credited(ctx, lines) if line["line_type"] != "refund"]
    if credited:
        net = sum(line["amount_vnd"] for line in credited)
    else:
        net = amount - _processing_fee(ctx, payment, amount)
    settlement_ids = sorted({line["settlement_id"] for line in credited})
    return {
        "payment_id": payment["payment_id"],
        "provider_txn_id": _txn(payment),
        "provider_code": payment["provider_code"],
        "completed_at": payment["completed_at"],
        "amount_vnd": amount,
        "net_vnd": net,
        "fee_vnd": amount - net,  # phần cổng giữ lại trên lần thu thừa
        "credited": bool(credited),
        "settlement_ids": tuple(settlement_ids),
        "bank_line_ids": tuple(
            b for b in (ctx.links.settlement_bank.get(s) for s in settlement_ids) if b
        ),
    }


def duplicate_capture(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for order_id in sorted(ctx.links.orders):
        captures = [
            p for p in ctx.links.successful_payments(order_id) if p["method_code"] != COD_METHOD
        ]
        payable = ctx.order(order_id)["customer_payable_vnd"]
        if len(captures) < 2 or sum(p["amount_vnd"] for p in captures) <= payable:
            continue
        # successful_payments đã sắp theo (completed_at hoặc initiated_at, payment_id).
        first, *rest = captures
        excess = sum(p["amount_vnd"] for p in captures) - payable
        unallocated = first["amount_vnd"] < payable
        surplus = [] if unallocated else [_surplus_capture(ctx, p) for p in rest]
        lines = [line for p in captures for line in txn_lines(ctx, p)]
        refunded, refund_facts = _existing_refunds(ctx, order_id)
        # Chưa phân bổ được thì chưa biết phí của phần dư: lấy số gộp vượt số phải trả.
        gross = excess if unallocated else sum(s["amount_vnd"] for s in surplus)
        net = excess if unallocated else sum(s["net_vnd"] for s in surplus)
        refunded = min(refunded, gross)
        fc = ctx.forecast(order_id)
        facts = {
            "kept_payment_id": first["payment_id"],
            "kept_txn_id": _txn(first),
            "kept_completed_at": first["completed_at"],
            "surplus": tuple(surplus),
            "capture_count": len(captures),
            "customer_payable_vnd": payable,
            "contractual_net_vnd": fc.contractual_net_vnd,
            "received_vnd": ctx.links.received_for_order(order_id, ctx.as_of),
            **refund_facts,
        }
        if unallocated:
            facts |= {
                "surplus_unallocated": True,
                "captures": _captures(captures),
                "excess_vnd": excess,
                "needs_review": True,
                "missing_evidence": (
                    f"khách trả {len(captures)} lần, lần đầu chưa đủ, tổng vượt số phải trả "
                    f"{vnd(excess)}: chưa xác định phần dư thuộc giao dịch nào",
                    *facts.get("missing_evidence", ()),
                ),
            }
        out.append(
            _signal(
                ctx,
                "DUPLICATE_CAPTURE",
                order_id,
                refunded - net,
                ids(
                    payment_evidence(captures),
                    settlement_evidence(ctx, lines),
                    [fc.contract_id],
                    refund_facts.get("existing_refund_ids", ()),
                ),
                facts,
            )
        )
    return out


# ---------------------------------------------------------------------------
# CANCEL_NOT_REFUNDED (P1)
# ---------------------------------------------------------------------------
def cancel_not_refunded(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for order_id in sorted(ctx.links.orders):
        order = ctx.order(order_id)
        if order["fulfillment_status"] != "cancelled":
            continue
        captures = ctx.links.successful_payments(order_id)
        if not captures:
            continue
        refunded, refund_facts = _existing_refunds(ctx, order_id)
        if refunded >= sum(p["amount_vnd"] for p in captures):
            continue
        fc = ctx.forecast(order_id)
        credited = ctx.links.credited_lines_for_order(order_id, ctx.as_of)
        received = sum(line["amount_vnd"] for line in credited)
        expected = fc.contractual_net_vnd if fc.contractual_net_vnd is not None else 0
        # Tính trước khi hoàn: dòng refund trên settlement đã nằm trong ``refunded``.
        gross = sum(line["amount_vnd"] for line in credited if line["line_type"] != "refund")
        held = (gross if credited else expected) - refunded
        ar = ctx.ar_by_order.get(order_id) or {}
        payment = captures[0]
        deductions = -sum(
            line["amount_vnd"]
            for line in credited
            if line["amount_vnd"] < 0 and line["line_type"] != "refund"
        )
        facts = {
            "payment_id": payment["payment_id"],
            "provider_txn_id": _txn(payment),
            "provider_code": payment["provider_code"],
            "captures": _captures(captures),
            "cancelled_date": calendar.local_time(order["cancelled_at"]).date()
            if order["cancelled_at"]
            else None,
            "customer_payable_vnd": order["customer_payable_vnd"],
            "contractual_net_vnd": fc.contractual_net_vnd,
            "received_vnd": received,
            "money_arrived": bool(credited),
            "deductions_vnd": deductions,  # phí/hoa hồng/ship sàn đã trừ trên payout
            "revenue_511_vnd": ar.get("revenue_511_vnd", 0),
            "vat_amount_vnd": ar.get("vat_amount_vnd", 0),
            "invoice_ar_vnd": ar.get("invoice_ar_vnd", 0),
            **refund_facts,
        }
        out.append(
            _signal(
                ctx,
                "CANCEL_NOT_REFUNDED",
                order_id,
                -held,
                ids(
                    payment_evidence(captures),
                    [fc.contract_id],
                    settlement_evidence(ctx, ctx.links.lines_for_order(order_id)),
                    refund_facts.get("existing_refund_ids", ()),
                ),
                facts,
            )
        )
    return out


# ---------------------------------------------------------------------------
# PARTIAL_PAYMENT (P2)
# ---------------------------------------------------------------------------
def vat_part(amount_vnd: int, vat_rate_bps: int) -> int:
    """Phần thuế GTGT trong một số tiền đã gồm thuế, làm tròn xuống như sổ của bộ dữ liệu."""
    if vat_rate_bps <= 0:
        return 0
    return amount_vnd * vat_rate_bps // (10_000 + vat_rate_bps)


def partial_payment(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for order_id in sorted(ctx.links.orders):
        order = ctx.order(order_id)
        if order["fulfillment_status"] != "delivered":
            continue
        payments = ctx.links.payments_for_order(order_id)
        partials = [p for p in payments if p["status"] == "partial"]
        if not partials or ctx.links.successful_payments(order_id):
            continue
        payable = order["customer_payable_vnd"]
        paid = sum(p["amount_vnd"] for p in partials)
        shortfall = payable - paid
        if shortfall <= 0:
            continue
        first = partials[0]
        fee_on_payable = _processing_fee(ctx, first, payable)
        fee_on_paid = sum(_processing_fee(ctx, p, p["amount_vnd"]) for p in partials)
        exposure = shortfall - (fee_on_payable - fee_on_paid)
        fc = ctx.forecast(order_id)
        lines = [line for p in partials for line in txn_lines(ctx, p)]
        facts = {
            "payment_ids": tuple(p["payment_id"] for p in partials),
            "provider_code": first["provider_code"],
            "customer_payable_vnd": payable,
            "paid_vnd": paid,
            "shortfall_vnd": shortfall,
            "fee_on_payable_vnd": fee_on_payable,
            "fee_on_paid_vnd": fee_on_paid,
            "received_vnd": ctx.links.received_for_order(order_id, ctx.as_of),
            "vat_rate_bps": order["vat_rate_bps"],
            "shortfall_vat_vnd": vat_part(shortfall, order["vat_rate_bps"]),
            "reference_payout_date": fc.reference_payout_date,
        }
        out.append(
            _signal(
                ctx,
                "PARTIAL_PAYMENT",
                order_id,
                exposure,
                ids(payment_evidence(partials), [fc.contract_id], settlement_evidence(ctx, lines)),
                facts,
            )
        )
    return out


# ---------------------------------------------------------------------------
# FALSE_PAYMENT_SUCCESS (P2)
# ---------------------------------------------------------------------------
def false_payment_success(ctx: EvalContext) -> list[Signal]:
    oms_side = {c.oms_order_id for c in ctx.links.mapping_conflicts}  # phía A → DEV-10
    out: list[Signal] = []
    for order_id in sorted(ctx.links.orders):
        order = ctx.order(order_id)
        if order["oms_payment_status"] != "paid" or order_id in oms_side:
            continue
        if ctx.links.successful_payments(order_id):
            continue
        ar = ctx.ar_by_order.get(order_id)
        if ar is None or ar["bank_booked_vnd"] <= 0:
            continue
        if ctx.links.credited_lines_for_order(order_id, ctx.as_of):
            continue
        payments = ctx.links.payments_for_order(order_id)
        facts = {
            "customer_payable_vnd": order["customer_payable_vnd"],
            "bank_booked_vnd": ar["bank_booked_vnd"],
            "channel_code": order["channel_code"],
            "payment_statuses": tuple((p["payment_id"], p["status"]) for p in payments),
            "provider_code": payments[0]["provider_code"] if payments else None,
        }
        out.append(
            _signal(
                ctx,
                "FALSE_PAYMENT_SUCCESS",
                order_id,
                order["customer_payable_vnd"],
                payment_evidence(payments),
                facts,
            )
        )
    return out


# ---------------------------------------------------------------------------
# PROVIDER_HOLD (P2) / IN_TRANSIT cho payment held
# ---------------------------------------------------------------------------
def provider_hold(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for order_id in sorted(ctx.links.orders):
        if ctx.links.successful_payments(order_id):
            continue
        held = [p for p in ctx.links.payments_for_order(order_id) if p["status"] == "held"]
        fc = ctx.forecast(order_id)
        if not held or fc.reference_payout_date is None or fc.reference_net_vnd is None:
            continue
        payment = held[0]  # forecast lấy đúng payment held đầu tiên làm tham chiếu
        grace_end = calendar.grace_end(
            fc.reference_payout_date,
            grace_days(ctx.ds, payment["provider_code"], payment["method_code"]),
        )
        facts = {
            "payment_id": payment["payment_id"],
            "provider_txn_id": _txn(payment),
            "provider_code": payment["provider_code"],
            "held_amount_vnd": payment["amount_vnd"],
            "reference_net_vnd": fc.reference_net_vnd,
            "reference_payout_date": fc.reference_payout_date,
            "grace_end_date": grace_end,
            "internal_schedule": True,  # lịch dự kiến nội bộ, không phải ngày cổng cam kết
        }
        evidence = ids(payment_evidence(held), [fc.contract_id])
        if calendar.is_overdue(grace_end, ctx.as_of):
            out.append(
                _signal(ctx, "PROVIDER_HOLD", order_id, fc.reference_net_vnd, evidence, facts)
            )
        else:
            facts = {**facts, "in_transit_vnd": fc.reference_net_vnd}
            out.append(_signal(ctx, "IN_TRANSIT", order_id, 0, evidence, facts))
    return out


# ---------------------------------------------------------------------------
# SETTLEMENT_LATE (P2) / IN_TRANSIT cho thanh toán không phải COD
# ---------------------------------------------------------------------------
def settlement_late(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for order_id in sorted(ctx.links.orders):
        fc = ctx.forecast(order_id)
        if fc.payment_id is None or fc.grace_end_date is None:
            continue
        payment = ctx.links.payments[fc.payment_id]
        if payment["status"] != "success" or payment["method_code"] in NOT_SETTLED_HERE:
            continue
        lines = txn_lines(ctx, payment)
        if _credited(ctx, lines):
            continue
        amount = fc.contractual_net_vnd
        if amount is None:  # thẻ không rõ tuyến: định mức theo net tham chiếu
            amount = fc.reference_net_vnd or 0
        facts = {
            "payment_id": payment["payment_id"],
            "provider_txn_id": _txn(payment),
            "provider_code": payment["provider_code"],
            "paid_vnd": payment["amount_vnd"],
            "contractual_net_vnd": fc.contractual_net_vnd,
            "expected_net_vnd": amount,
            "expected_payout_date": fc.expected_payout_date,
            "grace_end_date": fc.grace_end_date,
            "settlement_lines_uncredited": tuple(line["line_id"] for line in lines),
        }
        evidence = ids(
            payment_evidence([payment]), [fc.contract_id], settlement_evidence(ctx, lines)
        )
        if calendar.is_overdue(fc.grace_end_date, ctx.as_of):
            out.append(_signal(ctx, "SETTLEMENT_LATE", order_id, amount, evidence, facts))
        else:
            facts = {**facts, "in_transit_vnd": amount}
            out.append(_signal(ctx, "IN_TRANSIT", order_id, 0, evidence, facts))
    return out


RULES = (
    duplicate_capture,
    cancel_not_refunded,
    partial_payment,
    false_payment_success,
    provider_hold,
    settlement_late,
)


def signals(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for rule in RULES:
        out.extend(rule(ctx))
    return out
