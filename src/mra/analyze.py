"""UI-02 · KPI tại ngày chốt cho một merchant và từng kênh bán hàng.

Đơn đến hạn theo ngày payout, còn tuổi nợ tính từ cuối ân hạn theo engine.
Đếm ca ngoại lệ một lần, nhưng cộng exposure theo từng đơn như pipeline.
Doanh số quyết toán là tổng dòng sale, không phải doanh thu kế toán hay net
báo có. Phí hiệu dụng và khấu trừ dùng cùng tập quyết toán. Chi phí kỳ,
góp vốn và lãi không phân bổ xuống kênh.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from statistics import median
from typing import Any

from mra import calendar, linking
from mra.evaluate.context import EvalContext, context_for
from mra.loader import Dataset
from mra.pipeline import RunResult
from mra.types import CaseResult, ScopeError

Metric = dict[str, Any]
_FEES = ("payment_fee", "commission")
GATEWAY_METHODS = frozenset({"CARD", "QR_GATEWAY", "EWALLET"})
_DEDUCTIONS = (*_FEES, "shipping_fee", "withholding", "penalty")


def _metric(
    value: int | float | None,
    unit: str,
    formula: str,
    *,
    numerator: int | None = None,
    denominator: int | None = None,
    missing: str = "",
) -> Metric:
    """Tổng không có mẫu số. Với trung vị, denominator là số quan sát."""
    if missing:
        value = None
    return {
        "value": value,
        "unit": unit,
        "formula": formula,
        "numerator": numerator,
        "denominator": denominator,
        "status": "missing_data" if value is None else "available",
        "reason": f"Thiếu dữ liệu: {missing}" if missing else None,
    }


def _percent(n: int, d: int, formula: str, missing: str = "") -> Metric:
    return _metric(
        round(100 * n / d, 2) if d else None,
        "%",
        formula,
        numerator=n,
        denominator=d,
        missing=missing or ("mẫu số bằng 0" if not d else ""),
    )


def _case_metrics(ctx: EvalContext, orders: list[str], index: dict[str, CaseResult]) -> dict:
    cases = {index[o].case_id: index[o] for o in orders if o in index}
    incomplete = "chưa phân loại đủ đơn" if any(o not in index for o in orders) else ""
    if not orders:
        incomplete = "không có đơn"
    due = [o for o in orders if (d := ctx.forecast(o).expected_payout_date) and d <= ctx.as_of]
    matched = sum(o in index and index[o].primary_code == "NONE" for o in due)
    amounts = []
    for order_id in orders:
        case = index.get(order_id)
        if case and case.is_exception:
            if len(case.order_ids) > 1 and order_id not in case.order_exposures:
                raise ValueError("Thiếu exposure từng đơn trong ca nhiều đơn")
            amounts.append(case.order_exposures.get(order_id, case.exposure_vnd))
    # IN_TRANSIT có tuổi trong hạn nhưng không phải chênh lệch.
    ages = Counter(c.aging_bucket for c in cases.values() if c.primary_code != "NONE")
    exceptions = sum(c.is_exception for c in cases.values())
    return {
        "order_count": _metric(len(orders), "đơn", "Số đơn của phạm vi đang xem"),
        "match_rate": _percent(
            matched,
            len(due),
            "100 × đơn NONE đến hạn / đơn có ngày payout ≤ ngày chốt",
            incomplete or ("chưa có đơn đến hạn" if not due else ""),
        ),
        "unresolved_cases": _metric(
            exceptions,
            "ca",
            "Số case_id khác nhau có is_exception tại ngày chốt",
            missing=incomplete,
        ),
        "open_exposure_positive_vnd": _metric(
            sum(a for a in amounts if a > 0),
            "đ",
            "Tổng exposure dương của đơn ngoại lệ",
            missing=incomplete,
        ),
        "open_exposure_negative_vnd": _metric(
            sum(a for a in amounts if a < 0),
            "đ",
            "Tổng exposure âm của đơn ngoại lệ, giữ dấu",
            missing=incomplete,
        ),
        "ageing": {
            bucket: _metric(
                ages[bucket],
                "ca",
                "Số ca chưa khớp không có hạn"
                if bucket == "-"
                else f"Số ca khác NONE, ngày lịch sau ân hạn thuộc nhóm {bucket}",
                missing=incomplete,
            )
            for bucket in ("trong_han", "1-7", "8-30", ">30", "-")
        },
    }


def _elapsed(start: date, end: date) -> int:
    return sum(
        calendar.is_business_day(start + timedelta(days=i))
        for i in range(1, (end - start).days + 1)
    )


def _settlement_metrics(ctx: EvalContext, orders: list[str], paid: set[str]) -> dict:
    totals: Counter[str] = Counter()
    gateway: Counter[str] = Counter()
    penalty_count = 0
    times = []
    seen = set()
    for oid in orders:
        merchant = ctx.order(oid)["merchant_id"]
        payments = {
            (p["provider_code"], linking.clean_key(p["provider_txn_id"])): p
            for p in ctx.links.payments_for_order(oid)
            if p["merchant_id"] == merchant and linking.clean_key(p["provider_txn_id"])
        }
        for line in ctx.links.lines_for_order(oid):
            if line["settlement_id"] not in paid:
                continue
            if line["line_id"] in seen:
                raise ValueError("Dòng quyết toán gắn với nhiều đơn")
            seen.add(line["line_id"])
            kind = line["line_type"]
            if kind == "penalty":
                penalty_count += 1
            totals[kind] += line["amount_vnd"]
            payment = payments.get(
                (line["provider_code"], linking.clean_key(line["provider_txn_id"]))
            )
            if payment and payment["method_code"] in GATEWAY_METHODS:
                gateway[kind] += line["amount_vnd"]
            if kind != "sale":
                continue
            bank = ctx.links.bank_line_for_settlement(line["settlement_id"])
            if (
                not bank
                or bank["merchant_id"] != merchant
                or bank["amount_vnd"] <= 0
                or not bank["booking_date"]
                or not payment
            ):
                continue
            ts = payment.get("completed_at") or payment.get("initiated_at")
            if ts:
                start = calendar.local_time(ts).date()
                if start <= bank["booking_date"] <= ctx.as_of:
                    times.append(_elapsed(start, bank["booking_date"]))

    sales = totals["sale"]
    fees = -sum(totals[k] for k in _FEES)
    deductions = -sum(totals[k] for k in _DEDUCTIONS)
    missing = "" if "sale" in totals else "không có dòng bán hàng đã quyết toán"
    return {
        "settled_sales_vnd": _metric(
            sales, "đ", "Tổng dòng sale đã quyết toán đến ngày chốt", missing=missing
        ),
        "fees_vnd": _metric(fees, "đ", "Phí thanh toán + hoa hồng thực trừ", missing=missing),
        "penalty_count": _metric(penalty_count, "dòng", "Số dòng phạt theo đơn", missing=missing),
        "penalties_vnd": _metric(
            -totals["penalty"], "đ", "Tiền phạt đã tính trong khấu trừ theo đơn", missing=missing
        ),
        "effective_fee_pct": _percent(
            fees, sales, "100 × (phí thanh toán + hoa hồng) / doanh số quyết toán", missing
        ),
        "gateway_fee_pct": _percent(
            -sum(gateway[k] for k in _FEES),
            gateway["sale"],
            "100 × phí / doanh số quyết toán, chỉ tính thẻ, ví và QR qua cổng",
            "" if gateway["sale"] else "chưa có giao dịch qua cổng đã quyết toán",
        ),
        "deductions_vnd": _metric(
            deductions,
            "đ",
            "Phí + hoa hồng + vận chuyển + khấu trừ payout + phạt theo đơn",
            missing=missing,
        ),
        "deduction_pct": _percent(
            deductions, sales, "100 × khấu trừ theo đơn / doanh số quyết toán", missing
        ),
        "settlement_speed_days": _metric(
            median(times) if times else None,
            "ngày làm việc",
            "Trung vị số ngày làm việc sau giao dịch đến hết ngày báo có của dòng sale",
            denominator=len(times),
            missing="" if times else "chưa có giao dịch ghép được báo có",
        ),
    }


def _bank_metrics(ctx: EvalContext, merchant: str) -> dict:
    amounts: Counter[str] = Counter()
    flags = 0
    for line_id, kind in linking.classify_bank_lines(ctx.ds).items():
        line = ctx.links.bank_lines[line_id]
        if line["merchant_id"] != merchant or not line["booking_date"]:
            continue
        if line["booking_date"] > ctx.as_of:
            continue
        if kind.kind == linking.PAYOUT and line["amount_vnd"] <= 0:
            continue
        amounts[kind.kind] += line["amount_vnd"]
        flags += int(kind.aml_flag)
    missing = "" if amounts else "không có sao kê đến ngày chốt"
    return {
        "sales_credits_vnd": _metric(
            amounts[linking.PAYOUT], "đ", "Tổng báo có khớp kỳ quyết toán", missing=missing
        ),
        "owner_capital_vnd": _metric(
            amounts[linking.OWNER_CAPITAL], "đ", "Tổng tiền góp vốn chính chủ", missing=missing
        ),
        "aml_flags": _metric(flags, "dòng", "Số dòng sao kê góp vốn chính chủ", missing=missing),
        "interest_vnd": _metric(
            amounts[linking.INTEREST], "đ", "Tổng lãi tiền gửi", missing=missing
        ),
        "account_fees_vnd": _metric(
            amounts[linking.ACCOUNT_FEE], "đ", "Phí tài khoản, giữ dấu ghi nợ", missing=missing
        ),
        "unapplied_credit_vnd": _metric(
            amounts[linking.UNAPPLIED_CREDIT], "đ", "Báo có chưa gắn đơn", missing=missing
        ),
    }


def merchant_kpis(
    ds: Dataset,
    results: Iterable[CaseResult] | Mapping[str, CaseResult] | RunResult,
    merchant_id: str,
) -> dict[str, Any]:
    """Nhận kết quả pipeline hoặc danh sách ca của classifier tại ngày chốt.

    Dùng pipeline.run, cases_for hoặc merchant_cases. Không lấy trung bình tỷ lệ kênh.
    Số tiền và ca là ảnh chụp tại ngày chốt, không suy ra đã xử lý từ phiếu duyệt.
    Số ca tính riêng trong từng phạm vi, không cộng số ca giữa các kênh.
    """
    if not any(m["merchant_id"] == merchant_id for m in ds.records("merchants")):
        raise ScopeError("Không có cửa hàng trong phiên")
    ctx = context_for(ds)
    if isinstance(results, RunResult):
        if results.merchant_id not in (None, merchant_id):
            raise ScopeError("Kết quả không thuộc cửa hàng đang chọn")
        if results.as_of != ctx.as_of:
            raise ValueError("Ngày chốt của kết quả không khớp dữ liệu")
        results = results.cases
    elif isinstance(results, Mapping):
        results = results.values()
    orders = ctx.merchant_orders(merchant_id)
    scoped = set(orders)
    index = {}
    for case in results:
        if case.merchant_id != merchant_id:
            continue
        for oid in case.order_ids:
            if oid not in scoped:
                raise ScopeError("Ca chứa đơn ngoài cửa hàng đang chọn")
            if oid in index and index[oid] != case:
                raise ValueError("Một đơn có nhiều kết quả khác nhau")
            index[oid] = case

    groups = defaultdict(list)
    for oid in orders:
        groups[ctx.order(oid)["channel_code"]].append(oid)

    paid = {
        sid
        for sid, batch in ctx.links.settlements.items()
        if batch["merchant_id"] == merchant_id
        and batch["status"] == "paid"
        and batch["settlement_date"] is not None
        and batch["settlement_date"] <= ctx.as_of
    }

    def summarize(ids: list[str]) -> dict:
        metrics = _case_metrics(ctx, ids, index) | _settlement_metrics(ctx, ids, paid)
        # Một ca sai ánh xạ có thể chứa hai đơn. Đếm từng đơn của đúng kênh.
        metrics["exception_rate"] = _percent(
            sum(oid in index and index[oid].is_exception for oid in ids),
            len(ids),
            "100 × số đơn có ngoại lệ / tổng số đơn (không tính đơn đang về là lỗi)",
            "chưa phân loại đủ đơn" if any(oid not in index for oid in ids) else "",
        )
        return metrics

    overall = summarize(orders)
    adjustments = 0
    adjustment_count = 0
    for line_id in ctx.links.period_cost_lines:
        line = ctx.links.settlement_lines[line_id]
        if line["merchant_id"] == merchant_id and line["settlement_id"] in paid:
            adjustments += line["amount_vnd"]
            adjustment_count += 1
    overall["adjustment_count"] = _metric(
        adjustment_count,
        "dòng",
        "Số điều chỉnh không gắn đơn",
        missing="" if paid else "chưa có kỳ đã quyết toán đến ngày chốt",
    )
    overall["period_adjustments_vnd"] = _metric(
        adjustments,
        "đ",
        "Tổng adjustment không gắn đơn, giữ dấu quyết toán",
        missing="" if paid else "chưa có kỳ đã quyết toán đến ngày chốt",
    )
    return {
        "merchant_id": merchant_id,
        "as_of": ctx.as_of.isoformat(),
        "overall": overall,
        "by_channel": {
            k: {
                **summarize(v),
                "order_share": _percent(
                    len(v), len(orders), "100 × số đơn của kênh / tổng số đơn của cửa hàng"
                ),
            }
            for k, v in sorted(groups.items())
        },
        "bank": _bank_metrics(ctx, merchant_id),
    }


def _signal(metric: Metric, source: str, records: int, amount_vnd: int | None = None) -> Metric:
    """Thêm bảng nguồn và số bản ghi nguồn để giải thích từng số trên thẻ ngân hàng."""
    return metric | {"source": source, "records": records, "amount_vnd": amount_vnd}


def bank_signals(ds: Dataset, cases: Iterable[CaseResult], merchant_id: str) -> dict[str, Any]:
    """EXT-05 · Tín hiệu ngân hàng quan tâm [ĐỀ tr.11], chỉ từ bản ghi của ``merchant_id``.

    Dùng lại phân loại sao kê (DEV-10) và ca ORDER_MAPPING_ERROR của engine, không thêm luật.
    Tiền chủ nạp và tiền không rõ nguồn là việc cần chủ shop giải thích, không phải kết luận.
    """
    if not any(m["merchant_id"] == merchant_id for m in ds.records("merchants")):
        raise ScopeError("Không có cửa hàng trong phiên")
    ctx = context_for(ds)
    orders = ctx.merchant_orders(merchant_id)
    paid = sum(bool(ctx.links.successful_payments(o)) for o in orders)
    refunds = [
        r["amount_vnd"]
        for o in orders
        for r in ctx.refunds_by_order.get(o, ())
        if r["merchant_id"] == merchant_id and r["status"] == "completed"
    ]
    lines: dict[str, list[int]] = defaultdict(list)
    for line_id, kind in linking.classify_bank_lines(ds).items():
        line = ctx.links.bank_lines[line_id]
        if line["merchant_id"] == merchant_id and line["booking_date"]:
            if line["booking_date"] <= ctx.as_of:
                lines[kind.kind].append(line["amount_vnd"])
    missing = "" if lines else "không có sao kê đến ngày chốt"
    chargebacks = lines[linking.CHARGEBACK_DEBIT]
    owner = lines[linking.OWNER_CAPITAL]
    unknown = lines[linking.UNAPPLIED_CREDIT] + [a for a in lines[linking.UNKNOWN] if a > 0]
    cited = {
        e
        for c in cases
        if c.merchant_id == merchant_id
        and "ORDER_MAPPING_ERROR" in (c.primary_code, *c.secondary_codes)
        for e in c.evidence_ids
    }
    mismatched = [
        ctx.links.payments[c.payment_id]["amount_vnd"]
        for c in ctx.links.mapping_conflicts
        if c.merchant_id == merchant_id and c.payment_id in cited
    ]
    return {
        "merchant_id": merchant_id,
        "as_of": ctx.as_of.isoformat(),
        "signals": {
            "refunds": _signal(
                _percent(
                    len(refunds),
                    paid,
                    "100 × số lần hoàn tiền đã xong / số đơn có thu tiền thành công",
                ),
                "refunds (status completed), payments thành công",
                len(refunds),
                sum(refunds),
            ),
            "chargebacks": _signal(
                _metric(
                    -sum(chargebacks), "đ", "Tổng ghi nợ tranh chấp thẻ, đổi dấu", missing=missing
                ),
                "bank_statement loại chargeback_debit",
                len(chargebacks),
            ),
            "unmatched_payments": _signal(
                _metric(
                    sum(mismatched),
                    "đ",
                    "Tổng tiền payment có mã cổng thuộc đơn khác, nằm trong ca ORDER_MAPPING_ERROR",
                ),
                "payments, ca ORDER_MAPPING_ERROR",
                len(mismatched),
            ),
            "owner_topups": _signal(
                _metric(sum(owner), "đ", "Tổng báo có từ chính chủ", missing=missing),
                "bank_statement loại owner_capital",
                len(owner),
            ),
            "unknown_credits": _signal(
                _metric(
                    sum(unknown), "đ", "Tổng báo có chưa gắn đơn hoặc chưa rõ loại", missing=missing
                ),
                "bank_statement loại unapplied_credit, unknown (ghi có)",
                len(unknown),
            ),
        },
    }
