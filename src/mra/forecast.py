"""Forecast theo Phụ lục A (DEV-06): net hợp đồng, ngày payout, ngày hết ân hạn cho mọi đơn.

Làm đúng từng dòng thuật toán 03 §4 (đã kiểm 50/50 với tập luyện tập):

- Payment để tính: thu thành công (``success`` / ``collected_by_carrier``) sớm nhất theo
  (``completed_at`` hoặc ``initiated_at``, ``payment_id``), sau khi gắn payment vào đơn
  theo mã cổng.
- Tiền: ``net = seller_basis + discount_platform + shipping_customer − phí_xử_lý − hoa_hồng
  − khấu_trừ − shipping_merchant`` với ``phí_xử_lý = fee(paid, percent_bps) + fixed_fee_vnd
  + fee(paid, payment_fee_bps)``; hoa hồng/khấu trừ tính trên ``seller_basis_vnd``.
- Ngày: COD tính từ ``order_time`` + 7 ngày làm việc; phương thức khác từ ``completed_at``
  (thiếu thì ``initiated_at``) + SLA hợp đồng; giờ chốt theo hợp đồng; ân hạn +1 ngày làm việc.
- Không có thu thành công → net và ngày để trống. Thẻ không rõ tuyến → net để trống, ngày vẫn có.
- Số tham chiếu (``reference_*``, không xuất ra cột forecast) cho payment held, partial và thẻ
  không rõ tuyến (dùng CARD_DOM): chỉ để định mức exposure ở bước đánh giá.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

from mra import calendar, config
from mra.contracts import Contract, contract_for_payment
from mra.linking import Links, links_for
from mra.loader import Dataset
from mra.types import Forecast

COD_METHOD = "COD"
REFERENCE_STATUSES = ("held", "partial")  # theo thứ tự ưu tiên khi đơn không có thu thành công

FORECAST_COLUMNS = ("order_id", "contractual_net_vnd", "expected_payout_date")


@dataclass(frozen=True)
class Money:
    processing_fee_vnd: int
    commission_vnd: int
    withholding_vnd: int
    net_vnd: int


def contract_money(order: Mapping[str, Any], contract: Contract, paid_vnd: int) -> Money:
    """Net theo hợp đồng cho số tiền khách đã trả ``paid_vnd`` (Phụ lục A)."""
    seller_basis = order["seller_basis_vnd"]
    processing = contract.processing_fee(paid_vnd)
    commission = contract.commission(seller_basis)
    withholding = contract.withholding(seller_basis)
    net = (
        seller_basis
        + order["discount_platform_vnd"]
        + order["shipping_customer_vnd"]
        - processing
        - commission
        - withholding
        - order["shipping_merchant_vnd"]
    )
    return Money(processing, commission, withholding, net)


def grace_days(ds: Dataset, provider_code: str, method_code: str) -> int:
    """``sla_policies.grace_business_days`` của (provider, method); thiếu thì mặc định config."""
    table = ds.cached(
        "forecast.grace",
        lambda: {
            (r["provider_code"], r["method_code"]): r["grace_business_days"]
            for r in ds.records("sla_policies")
        },
    )
    return table.get((provider_code, method_code), config.GRACE_BUSINESS_DAYS)


def payout_dates(
    ds: Dataset, order: Mapping[str, Any], payment: Mapping[str, Any], contract: Contract
) -> tuple[date, date]:
    """(ngày payout kỳ vọng, ngày hết ân hạn)."""
    if payment["method_code"] == COD_METHOD:
        start = calendar.base_date(order["order_time"], contract.cutoff_hour)
        sla = config.COD_SLA_BUSINESS_DAYS
    else:
        start = calendar.base_date(
            payment["completed_at"] or payment["initiated_at"], contract.cutoff_hour
        )
        sla = contract.sla_business_days
    expected = calendar.add_business_days(start, sla)
    grace = grace_days(ds, payment["provider_code"], payment["method_code"])
    return expected, calendar.grace_end(expected, grace)


def _empty(order: Mapping[str, Any]) -> Forecast:
    return Forecast(
        order_id=order["order_id"],
        merchant_id=order["merchant_id"],
        payment_id=None,
        contract_id=None,
        rail=None,
        rail_unresolved=False,
        customer_payable_vnd=order["customer_payable_vnd"],
        seller_basis_vnd=order["seller_basis_vnd"],
        processing_fee_vnd=None,
        commission_vnd=None,
        withholding_vnd=None,
        contractual_net_vnd=None,
        expected_payout_date=None,
        grace_end_date=None,
        reference_net_vnd=None,
        reference_payout_date=None,
    )


def forecast_order(ds: Dataset, links: Links, order_id: str) -> Forecast:
    order = links.orders[order_id]
    payments = links.payments_for_order(order_id)  # đã sắp theo thời gian, payment_id
    successful = [p for p in payments if p["status"] in config.SUCCESS_STATUSES]

    if successful:
        payment = successful[0]
        match = contract_for_payment(ds, payment)
        if match.contract is None:  # không có hợp đồng hiệu lực: không đủ căn cứ để tính
            return _empty(order)
        contract = match.contract
        money = contract_money(order, contract, payment["amount_vnd"])
        expected, grace_end = payout_dates(ds, order, payment, contract)
        unresolved = match.rail_unresolved
        return Forecast(
            order_id=order_id,
            merchant_id=order["merchant_id"],
            payment_id=payment["payment_id"],
            contract_id=contract.contract_id,
            rail=None if unresolved else contract.rail_code,
            rail_unresolved=unresolved,
            customer_payable_vnd=order["customer_payable_vnd"],
            seller_basis_vnd=order["seller_basis_vnd"],
            processing_fee_vnd=None if unresolved else money.processing_fee_vnd,
            commission_vnd=money.commission_vnd,
            withholding_vnd=money.withholding_vnd,
            contractual_net_vnd=None if unresolved else money.net_vnd,
            expected_payout_date=expected,
            grace_end_date=grace_end,
            reference_net_vnd=money.net_vnd if unresolved else None,
            reference_payout_date=expected if unresolved else None,
        )

    # Không có thu thành công: forecast để trống; held/partial vẫn có số tham chiếu nội bộ.
    for status in REFERENCE_STATUSES:
        candidates = [p for p in payments if p["status"] == status]
        if not candidates:
            continue
        payment = candidates[0]
        match = contract_for_payment(ds, payment)
        if match.contract is None:
            break
        money = contract_money(order, match.contract, payment["amount_vnd"])
        expected, _ = payout_dates(ds, order, payment, match.contract)
        base = _empty(order)
        return Forecast(
            **{
                **asdict(base),
                "payment_id": payment["payment_id"],
                "contract_id": match.contract.contract_id,
                "rail": None if match.rail_unresolved else match.contract.rail_code,
                "rail_unresolved": match.rail_unresolved,
                "reference_net_vnd": money.net_vnd,
                "reference_payout_date": expected,
            }
        )
    return _empty(order)


def forecast_all(ds: Dataset, links: Links | None = None) -> dict[str, Forecast]:
    """Forecast cho mọi đơn (2.400 đơn), khóa theo ``order_id``."""
    links = links or links_for(ds)
    return {order_id: forecast_order(ds, links, order_id) for order_id in sorted(links.orders)}


def forecasts_for(ds: Dataset) -> dict[str, Forecast]:
    """``forecast_all`` một lần cho mỗi Dataset."""
    return ds.cached("forecast.all", lambda: forecast_all(ds))


# ---------------------------------------------------------------------------
# Xuất file + so với tập luyện tập
# ---------------------------------------------------------------------------
def forecast_row(fc: Forecast) -> dict[str, str]:
    """Một dòng theo đúng định dạng ``practice_t2_payouts.csv`` (trống = chuỗi rỗng)."""
    net = fc.contractual_net_vnd
    payout = fc.expected_payout_date
    return {
        "order_id": fc.order_id,
        "contractual_net_vnd": "" if net is None else str(net),
        "expected_payout_date": "" if payout is None else payout.isoformat(),
    }


def write_forecast_csv(forecasts: Iterable[Forecast], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FORECAST_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for fc in sorted(forecasts, key=lambda f: f.order_id):
            writer.writerow(forecast_row(fc))
    return path


def read_practice(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [
            {k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(stream)
        ]


@dataclass(frozen=True)
class PracticeMismatch:
    order_id: str
    column: str
    expected: str
    actual: str


def check_practice(
    forecasts: Mapping[str, Forecast], rows: Iterable[Mapping[str, str]]
) -> tuple[int, int, list[PracticeMismatch]]:
    """So forecast với tập luyện tập → (số đơn khớp, tổng số đơn, danh sách lệch)."""
    total = matched = 0
    mismatches: list[PracticeMismatch] = []
    for row in rows:
        total += 1
        fc = forecasts.get(row["order_id"])
        actual = forecast_row(fc) if fc else {c: "" for c in FORECAST_COLUMNS}
        problems = [
            PracticeMismatch(row["order_id"], column, row[column], actual[column])
            for column in FORECAST_COLUMNS[1:]
            if row[column] != actual[column]
        ]
        if fc is None:
            problems.insert(0, PracticeMismatch(row["order_id"], "order_id", row["order_id"], ""))
        mismatches.extend(problems)
        matched += not problems
    return matched, total, mismatches


def practice_path() -> Path:
    return config.DATASET_DIR / "practice_set" / "practice_t2_payouts.csv"
