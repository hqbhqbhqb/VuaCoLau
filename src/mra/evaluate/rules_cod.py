"""Luật COD (DEV-07): COD_NOT_REMITTED và IN_TRANSIT cho đơn COD (03 §5.2).

COD_NOT_REMITTED — tất cả điều kiện đều phải đúng:

- vận đơn có ``delivered_at``, payment của đơn ở trạng thái ``collected_by_carrier``;
- vận đơn chưa có ``remitted_at``; đơn không có dòng settlement nào đã có báo có;
- ``AS_OF > grace_end_date`` (ngày payout = ngày gốc theo ``order_time`` + 7 ngày làm việc).

Exposure = + net hợp đồng (COD − phí hãng). Cùng điều kiện nhưng còn trong ân hạn → IN_TRANSIT
(exposure 0), ngày kiểm lại = ngày làm việc kế tiếp sau ngày hết ân hạn.

Vận đơn chưa giao (payment COD ``pending``, chưa có ``delivered_at``) và chưa tới hạn nộp
→ IN_TRANSIT với số tham chiếu (forecast công khai vẫn để trống vì hãng chưa thu). Đã quá hạn mà
vẫn chưa giao → không gắn ở đây (cần người xem: hàng thất lạc/hoàn).
"""

from __future__ import annotations

from mra import calendar
from mra.contracts import contract_for_payment
from mra.evaluate.context import EvalContext
from mra.forecast import contract_money, payout_dates
from mra.types import Signal

COD_METHOD = "COD"
COLLECTED = "collected_by_carrier"
PENDING = "pending"


def _evidence(ctx: EvalContext, order_id: str, payment: dict, shipment: dict, contract_id: str):
    ids = [order_id, payment["payment_id"]]
    if payment.get("provider_txn_id"):
        ids.append(payment["provider_txn_id"])
    ids += [shipment["shipment_id"], contract_id, *ctx.journal_ids(order_id)]
    return tuple(dict.fromkeys(ids))


def signals(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for order_id in sorted(ctx.links.orders):
        fc = ctx.forecast(order_id)
        if fc.payment_id is None or fc.grace_end_date is None or fc.contractual_net_vnd is None:
            continue
        payment = ctx.links.payments[fc.payment_id]
        if payment["method_code"] != COD_METHOD or payment["status"] != COLLECTED:
            continue
        delivered = [s for s in ctx.shipments_by_order.get(order_id, ()) if s["delivered_at"]]
        if not delivered:
            continue
        shipment = delivered[0]
        if shipment["remitted_at"] is not None or ctx.links.credited_lines_for_order(order_id):
            continue  # hãng đã nộp hoặc tiền đã về: không thuộc luật này
        order = ctx.order(order_id)
        facts = {
            "carrier": shipment["carrier"],
            "tracking_no": shipment["tracking_no"],
            "delivered_date": calendar.local_time(shipment["delivered_at"]).date(),
            "cod_amount_vnd": shipment["cod_amount_vnd"],
            "carrier_fee_vnd": shipment["carrier_fee_vnd"],
            "contractual_net_vnd": fc.contractual_net_vnd,
            "processing_fee_vnd": fc.processing_fee_vnd,
            "expected_payout_date": fc.expected_payout_date,
            "grace_end_date": fc.grace_end_date,
            "customer_payable_vnd": order["customer_payable_vnd"],
        }
        evidence = _evidence(ctx, order_id, payment, shipment, fc.contract_id)
        if calendar.is_overdue(fc.grace_end_date, ctx.as_of):
            out.append(
                Signal(
                    code="COD_NOT_REMITTED",
                    order_id=order_id,
                    merchant_id=order["merchant_id"],
                    exposure_vnd=fc.contractual_net_vnd,
                    evidence_ids=evidence,
                    facts=facts,
                )
            )
        else:
            out.append(
                Signal(
                    code="IN_TRANSIT",
                    order_id=order_id,
                    merchant_id=order["merchant_id"],
                    exposure_vnd=0,
                    evidence_ids=evidence,
                    facts={**facts, "in_transit_vnd": fc.contractual_net_vnd},
                )
            )
    return out


def undelivered_in_transit(ctx: EvalContext) -> list[Signal]:
    """COD đang giao, hãng chưa thu: IN_TRANSIT nếu chưa quá ân hạn theo lịch COD."""
    out: list[Signal] = []
    for order_id in sorted(ctx.links.orders):
        if ctx.links.successful_payments(order_id):
            continue
        pending = [
            p
            for p in ctx.links.payments_for_order(order_id)
            if p["method_code"] == COD_METHOD and p["status"] == PENDING
        ]
        shipments = ctx.shipments_by_order.get(order_id, ())
        if not pending or not shipments or any(s["delivered_at"] for s in shipments):
            continue
        payment, shipment = pending[0], shipments[0]
        match = contract_for_payment(ctx.ds, payment)
        if match.contract is None:
            continue
        order = ctx.order(order_id)
        money = contract_money(order, match.contract, payment["amount_vnd"])
        expected, grace_end = payout_dates(ctx.ds, order, payment, match.contract)
        if calendar.is_overdue(grace_end, ctx.as_of):
            continue
        facts = {
            "carrier": shipment["carrier"],
            "tracking_no": shipment["tracking_no"],
            "delivered_date": None,
            "cod_amount_vnd": shipment["cod_amount_vnd"],
            "carrier_fee_vnd": shipment["carrier_fee_vnd"],
            "reference_net_vnd": money.net_vnd,
            "expected_payout_date": expected,
            "grace_end_date": grace_end,
            "customer_payable_vnd": order["customer_payable_vnd"],
            "in_transit_vnd": money.net_vnd,
            "not_delivered": True,
        }
        out.append(
            Signal(
                code="IN_TRANSIT",
                order_id=order_id,
                merchant_id=order["merchant_id"],
                exposure_vnd=0,
                evidence_ids=_evidence(
                    ctx, order_id, payment, shipment, match.contract.contract_id
                ),
                facts=facts,
            )
        )
    return out


def all_signals(ctx: EvalContext) -> list[Signal]:
    return signals(ctx) + undelivered_in_transit(ctx)
