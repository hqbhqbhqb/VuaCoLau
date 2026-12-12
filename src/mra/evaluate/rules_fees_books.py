"""Nhóm luật B (DEV-09): phí và sổ sách (03 §5.2).

So dòng settlement đã báo có của giao dịch dùng cho forecast với hợp đồng hiệu lực và với sổ phải
thu (``ar_subledger``). Không đọc cột chữ tự do (description, memo, reason_text…) để quyết định.

Chỉ xét đơn **tiền đã về** (có dòng settlement đã báo có đến AS_OF). Tiền còn trong hạn là
IN_TRANSIT: công nợ sổ có thể vẫn mở vì phí chưa ghi, chưa phải lỗi (reconciliation-rules).

Mã có tiền lệch (P2, exposure dương, đề xuất claim):

- FEE_OVERCHARGE: phí thực trừ (dòng ``payment_fee``) > phí hợp đồng hiệu lực tại ngày giao dịch.
  Thẻ không khớp tuyến nào: tính theo tuyến nội địa và ghi rõ "giả định"; phần vượt so với tuyến
  quốc tế để trong ``facts["overcharge_vs_int_vnd"]`` cho người duyệt.
- SHIPPING_OMITTED: khách trả đủ (có phí ship khách trả) nhưng các dòng doanh thu trên settlement
  thiếu đúng phần ship đó.

Mã chỉ sai sổ (P4, exposure 0, bút toán đề xuất nên luôn 2 người duyệt):

- FEE_NOT_ACCRUED: settlement đã trừ phí, sổ ghi phí 0 → Nợ 642 / Có 131.
- STALE_FEE_SCHEDULE: settlement trừ đúng phí hợp đồng mới, sổ ghi phí theo bản hợp đồng liền
  trước (đã hết hạn) → Nợ 642 / Có 131 phần chênh + cập nhật biểu phí nội bộ.
- COMMISSION_NOT_ACCRUED: dòng ``commission`` = hoa hồng hợp đồng, sổ ghi 0 → Nợ 6422 / Có 131.
- WITHHOLDING_NOT_ACCRUED: dòng ``withholding`` = khấu trừ hợp đồng, sổ ghi 0 → Nợ 811 / Có 131.
- PLATFORM_SUBSIDY_MISSING: có dòng ``platform_subsidy``, sổ treo đúng số đó ở 3387 thay vì ghi
  doanh thu → Nợ 3387 / Có 511.
- REFUND_NOT_SYNCED: refund ``completed`` + dòng ``refund`` đã trừ trên settlement, nhưng sổ chưa
  đảo doanh thu (không có dòng Nợ 511 cho đơn) → Nợ 511 + Nợ 3331 / Có 112.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from mra.contracts import Contract, contract_book, contract_for_payment
from mra.evaluate.context import EvalContext
from mra.evaluate.rules_payment import ids, payment_evidence, settlement_evidence, txn_lines
from mra.linking import Record
from mra.types import Forecast, Signal

REVENUE_ACCOUNT = "511"


# ---------------------------------------------------------------------------
# Đơn đã có tiền về
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Settled:
    """Đơn có giao dịch dùng cho forecast và có dòng settlement đã báo có đến AS_OF."""

    order_id: str
    order: Record
    forecast: Forecast
    payment: Record
    contract: Contract | None
    candidates: tuple[Contract, ...]  # hợp đồng hiệu lực tại ngày giao dịch (thẻ: hai tuyến)
    rail_unresolved: bool
    credited: tuple[Record, ...]
    ar: Record

    def total(self, line_type: str) -> int:
        return sum(line["amount_vnd"] for line in self.credited if line["line_type"] == line_type)

    def lines(self, *line_types: str) -> tuple[Record, ...]:
        return tuple(line for line in self.credited if line["line_type"] in line_types)

    @property
    def received_vnd(self) -> int:
        return sum(line["amount_vnd"] for line in self.credited)

    @property
    def charged_fee_vnd(self) -> int:
        """Phí xử lý nhà cung cấp đã trừ trên settlement (dòng ``payment_fee``)."""
        return -self.total("payment_fee")

    @property
    def contract_fee_vnd(self) -> int | None:
        """Phí xử lý theo hợp đồng; thẻ không rõ tuyến → tuyến nội địa (giả định)."""
        if self.forecast.processing_fee_vnd is not None:
            return self.forecast.processing_fee_vnd
        if self.contract is None:
            return None
        return self.contract.processing_fee(self.payment["amount_vnd"])


def _settled(ctx: EvalContext, order_id: str) -> Settled | None:
    fc = ctx.forecast(order_id)
    ar = ctx.ar_by_order.get(order_id)
    if fc.payment_id is None or ar is None:
        return None
    payment = ctx.links.payments[fc.payment_id]
    credited = tuple(
        line
        for line in txn_lines(ctx, payment)
        if ctx.links.is_settlement_credited(line["settlement_id"], ctx.as_of)
    )
    if not credited:
        return None
    match = contract_for_payment(ctx.ds, payment)
    return Settled(
        order_id=order_id,
        order=ctx.order(order_id),
        forecast=fc,
        payment=payment,
        contract=match.contract,
        candidates=match.candidates,
        rail_unresolved=match.rail_unresolved,
        credited=credited,
        ar=ar,
    )


def settled_orders(ctx: EvalContext) -> tuple[Settled, ...]:
    """Mọi đơn đã có tiền về, sắp theo mã đơn (không phụ thuộc thứ tự dòng)."""

    def build() -> tuple[Settled, ...]:
        found = (_settled(ctx, order_id) for order_id in sorted(ctx.links.orders))
        return tuple(s for s in found if s is not None)

    return ctx.ds.cached("evaluate.settled_orders", build)


def _signal(
    ctx: EvalContext,
    code: str,
    s: Settled,
    exposure_vnd: int,
    facts: Mapping[str, Any],
    lines: Iterable[Record] | None = None,
    extra: Iterable[str | None] = (),
) -> Signal:
    """Tín hiệu với bằng chứng: đơn, payment/TXN, hợp đồng, dòng settlement + sao kê, sổ."""
    cited = s.credited if lines is None else tuple(lines)
    return Signal(
        code=code,
        order_id=s.order_id,
        merchant_id=s.order["merchant_id"],
        exposure_vnd=exposure_vnd,
        evidence_ids=ids(
            [s.order_id],
            payment_evidence([s.payment]),
            [s.contract.contract_id if s.contract else s.forecast.contract_id],
            settlement_evidence(ctx, cited),
            extra,
            ctx.journal_ids(s.order_id),
        ),
        facts={
            "payment_id": s.payment["payment_id"],
            "provider_txn_id": s.payment["provider_txn_id"],
            "provider_code": s.payment["provider_code"],
            "settlement_ids": tuple(sorted({line["settlement_id"] for line in cited})),
            "open_ar_vnd": s.ar["open_ar_vnd"],
            **facts,
        },
    )


# ---------------------------------------------------------------------------
# P2: tiền lệch
# ---------------------------------------------------------------------------
def fee_overcharge(ctx: EvalContext) -> list[Signal]:
    out = []
    for s in settled_orders(ctx):
        contract_fee = s.contract_fee_vnd
        charged = s.charged_fee_vnd
        if contract_fee is None or charged <= contract_fee:
            continue
        facts: dict[str, Any] = {
            "amount_vnd": s.payment["amount_vnd"],
            "charged_fee_vnd": charged,
            "contract_fee_vnd": contract_fee,
            "overcharge_vnd": charged - contract_fee,
            "contract_id": s.contract.contract_id if s.contract else s.forecast.contract_id,
            "rail": s.contract.rail_code if s.contract else s.forecast.rail,
            "rail_unresolved": s.rail_unresolved,
            "assumption": None,
        }
        if s.rail_unresolved and s.contract is not None:
            others = [c for c in s.candidates if c.rail_code != s.contract.rail_code]
            facts["assumption"] = (
                f"Phí {charged} không khớp tuyến thẻ nào; tính theo tuyến nội địa "
                f"({s.contract.contract_id}) — giả định, cần người xác nhận tuyến."
            )
            # Vẫn giữ mã chính (03 §5.3 v2) nhưng số tiền dựa trên giả định → cần người xem lại.
            facts["needs_review"] = True
            facts["missing_evidence"] = (
                "tuyến thẻ của giao dịch (nội địa hay quốc tế) — xác nhận với nhà cung cấp",
            )
            if others:
                alt = min(others, key=lambda c: (c.rail_code, c.contract_id))
                alt_fee = alt.processing_fee(s.payment["amount_vnd"])
                facts.update(
                    alt_contract_id=alt.contract_id,
                    alt_rail=alt.rail_code,
                    alt_contract_fee_vnd=alt_fee,
                    overcharge_vs_int_vnd=charged - alt_fee,
                )
        out.append(
            _signal(
                ctx,
                "FEE_OVERCHARGE",
                s,
                charged - contract_fee,
                facts,
                lines=s.lines("sale", "payment_fee"),
            )
        )
    return out


def shipping_omitted(ctx: EvalContext) -> list[Signal]:
    out = []
    for s in settled_orders(ctx):
        order = s.order
        shipping = order["shipping_customer_vnd"]
        if shipping <= 0 or s.payment["amount_vnd"] != order["customer_payable_vnd"]:
            continue
        # Phần dương của net hợp đồng: seller_basis + trợ giá sàn + ship khách trả.
        gross_expected = order["seller_basis_vnd"] + order["discount_platform_vnd"] + shipping
        gross_paid = sum(line["amount_vnd"] for line in s.credited if line["amount_vnd"] > 0)
        if gross_paid != gross_expected - shipping:
            continue
        out.append(
            _signal(
                ctx,
                "SHIPPING_OMITTED",
                s,
                shipping,
                {
                    "customer_payable_vnd": order["customer_payable_vnd"],
                    "paid_vnd": s.payment["amount_vnd"],
                    "shipping_customer_vnd": shipping,
                    "gross_expected_vnd": gross_expected,
                    "gross_paid_vnd": gross_paid,
                    "received_vnd": s.received_vnd,
                    "contractual_net_vnd": s.forecast.contractual_net_vnd,
                },
            )
        )
    return out


# ---------------------------------------------------------------------------
# P4: chỉ sai sổ (exposure 0)
# ---------------------------------------------------------------------------
def fee_not_accrued(ctx: EvalContext) -> list[Signal]:
    out = []
    for s in settled_orders(ctx):
        charged = s.charged_fee_vnd
        if charged <= 0 or s.ar["fee_booked_vnd"] != 0:
            continue
        out.append(
            _signal(
                ctx,
                "FEE_NOT_ACCRUED",
                s,
                0,
                {
                    "charged_fee_vnd": charged,
                    "contract_fee_vnd": s.contract_fee_vnd,
                    "fee_booked_vnd": 0,
                    "accrue_vnd": charged,
                },
                lines=s.lines("sale", "payment_fee"),
            )
        )
    return out


def stale_fee_schedule(ctx: EvalContext) -> list[Signal]:
    out = []
    book = contract_book(ctx.ds)
    for s in settled_orders(ctx):
        charged, booked = s.charged_fee_vnd, s.ar["fee_booked_vnd"]
        if s.contract is None or charged <= 0 or charged != s.contract_fee_vnd:
            continue
        if booked <= 0 or booked == charged:
            continue
        old = book.previous(s.contract)
        if old is None or old.processing_fee(s.payment["amount_vnd"]) != booked:
            continue
        out.append(
            _signal(
                ctx,
                "STALE_FEE_SCHEDULE",
                s,
                0,
                {
                    "charged_fee_vnd": charged,
                    "contract_fee_vnd": charged,
                    "fee_booked_vnd": booked,
                    "accrue_vnd": charged - booked,
                    "contract_id": s.contract.contract_id,
                    "contract_bps": s.contract.percent_bps + s.contract.payment_fee_bps,
                    "effective_from": s.contract.effective_from,
                    "old_contract_id": old.contract_id,
                    "old_contract_bps": old.percent_bps + old.payment_fee_bps,
                    "old_effective_to": old.effective_to,
                },
                lines=s.lines("sale", "payment_fee"),
                extra=[old.contract_id],
            )
        )
    return out


def _accrual_rule(code: str, line_type: str, forecast_field: str, booked_field: str):
    """Dòng ``line_type`` = số theo hợp đồng (> 0) nhưng sổ ghi 0."""

    def rule(ctx: EvalContext) -> list[Signal]:
        out = []
        for s in settled_orders(ctx):
            charged = -s.total(line_type)
            expected = getattr(s.forecast, forecast_field)
            if charged <= 0 or charged != expected or s.ar[booked_field] != 0:
                continue
            out.append(
                _signal(
                    ctx,
                    code,
                    s,
                    0,
                    {
                        "charged_vnd": charged,
                        "contract_vnd": expected,
                        "booked_vnd": 0,
                        "accrue_vnd": charged,
                        "seller_basis_vnd": s.order["seller_basis_vnd"],
                        "contract_id": s.forecast.contract_id,
                    },
                    lines=s.lines("sale", line_type),
                )
            )
        return out

    rule.__name__ = code.lower()
    return rule


commission_not_accrued = _accrual_rule(
    "COMMISSION_NOT_ACCRUED", "commission", "commission_vnd", "commission_booked_vnd"
)
withholding_not_accrued = _accrual_rule(
    "WITHHOLDING_NOT_ACCRUED", "withholding", "withholding_vnd", "withholding_booked_vnd"
)


def platform_subsidy_missing(ctx: EvalContext) -> list[Signal]:
    out = []
    for s in settled_orders(ctx):
        subsidy = s.total("platform_subsidy")
        if subsidy <= 0 or s.ar["liability_3387_vnd"] != subsidy:
            continue
        out.append(
            _signal(
                ctx,
                "PLATFORM_SUBSIDY_MISSING",
                s,
                0,
                {
                    "subsidy_vnd": subsidy,
                    "liability_3387_vnd": s.ar["liability_3387_vnd"],
                    "discount_platform_vnd": s.order["discount_platform_vnd"],
                    "invoice_ar_vnd": s.ar["invoice_ar_vnd"],
                    "revenue_511_vnd": s.ar["revenue_511_vnd"],
                },
                lines=s.lines("sale", "platform_subsidy"),
            )
        )
    return out


def _revenue_reversed(ctx: EvalContext, order_id: str) -> bool:
    return any(
        line["account_code"] == REVENUE_ACCOUNT and line["debit_vnd"] > 0
        for line in ctx.journals_by_order.get(order_id, ())
    )


def refund_not_synced(ctx: EvalContext) -> list[Signal]:
    out = []
    for s in settled_orders(ctx):
        refunds = [
            r for r in ctx.refunds_by_order.get(s.order_id, ()) if r["status"] == "completed"
        ]
        refund_lines = s.lines("refund")
        if not refunds or not refund_lines or _revenue_reversed(ctx, s.order_id):
            continue
        refunded = -sum(line["amount_vnd"] for line in refund_lines)
        if refunded <= 0:
            continue
        ar = s.ar
        invoice, vat = ar["invoice_ar_vnd"], ar["vat_amount_vnd"]
        # Hoàn toàn bộ hóa đơn → đảo đúng số đã ghi; hoàn một phần → chia VAT theo tỷ lệ (giả định).
        vat_part = vat if refunded >= invoice or invoice <= 0 else vat * refunded // invoice
        kept = -sum(
            line["amount_vnd"]
            for line in s.credited
            if line["amount_vnd"] < 0 and line["line_type"] != "refund"
        )
        out.append(
            _signal(
                ctx,
                "REFUND_NOT_SYNCED",
                s,
                0,
                {
                    "refund_ids": tuple(r["refund_id"] for r in refunds),
                    "refund_completed_at": max(r["completed_at"] for r in refunds),
                    "refunded_vnd": refunded,
                    "refund_settlement_ids": tuple(
                        sorted({line["settlement_id"] for line in refund_lines})
                    ),
                    "refund_requested_vnd": sum(r["amount_vnd"] for r in refunds),
                    "invoice_ar_vnd": invoice,
                    "revenue_reverse_vnd": min(refunded, invoice) - vat_part,
                    "vat_reverse_vnd": vat_part,
                    "bank_booked_vnd": ar["bank_booked_vnd"],
                    "received_vnd": s.received_vnd,
                    "kept_deductions_vnd": kept,
                    "partial_refund": refunded < invoice,
                    "oms_payment_status": s.order["oms_payment_status"],
                },
                extra=(r["refund_id"] for r in refunds),
            )
        )
    return out


RULES = (
    fee_overcharge,
    shipping_omitted,
    fee_not_accrued,
    stale_fee_schedule,
    commission_not_accrued,
    withholding_not_accrued,
    platform_subsidy_missing,
    refund_not_synced,
)


def signals(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for rule in RULES:
        out.extend(rule(ctx))
    return out
