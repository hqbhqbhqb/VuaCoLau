"""Nối khóa: đơn ↔ payment ↔ settlement line ↔ settlement ↔ sao kê (DEV-05).

Quy tắc ([DATA] docs/reconciliation-rules.md, mục "Nối khóa"):

1. ``settlements.bank_reference`` = ``bank_statement.end_to_end_id``.
2. ``settlement_lines.provider_txn_id`` = ``payments.provider_txn_id``.
3. ``settlement_lines.channel_order_ref`` = ``sales_orders.channel_order_ref`` sau khi bỏ khoảng
   trắng đầu/cuối.
4. ``payments.order_id`` và ``payments.provider_order_ref`` trỏ hai đơn khác nhau → mã phía cổng
   là nguồn đúng (ghi lại thành xung đột mapping).

Dòng ``adjustment`` không có mã đơn lẫn mã giao dịch là chi phí kỳ: không bao giờ gắn vào đơn.
Khóa rỗng/None bị loại trước khi nối (nếu không, mọi payment thiếu TXN sẽ "dính" các dòng đó).
Mọi phép nối đều trong cùng merchant. Kết quả không phụ thuộc thứ tự dòng.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from mra import config
from mra.loader import Dataset

log = logging.getLogger(__name__)

SUCCESS_STATUSES = config.SUCCESS_STATUSES
_FAR_FUTURE = datetime.max.replace(tzinfo=config.TZINFO)

Record = dict[str, Any]


def clean_key(value: Any) -> str | None:
    """Khóa nối đã bỏ khoảng trắng đầu/cuối; rỗng → ``None`` (không bao giờ dùng để nối)."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def payment_time(payment: Mapping[str, Any]) -> datetime:
    """Thời điểm để sắp payment: ``completed_at``, thiếu thì ``initiated_at``."""
    return payment.get("completed_at") or payment.get("initiated_at") or _FAR_FUTURE


def payment_sort_key(payment: Mapping[str, Any]) -> tuple[datetime, str]:
    return payment_time(payment), payment["payment_id"]


@dataclass(frozen=True)
class MappingConflict:
    """Payment mà OMS gắn vào đơn A nhưng mã cổng (``provider_order_ref``) thuộc đơn B."""

    payment_id: str
    merchant_id: str
    oms_order_id: str  # A = payments.order_id (OMS gắn nhầm)
    gateway_order_id: str  # B = đơn theo mã cổng (nguồn đúng)


@dataclass(frozen=True)
class Links:
    orders: Mapping[str, Record]
    payments: Mapping[str, Record]
    settlements: Mapping[str, Record]
    settlement_lines: Mapping[str, Record]
    bank_lines: Mapping[str, Record]
    # (merchant_id, mã đơn kênh đã trim) → order_id
    order_by_ref: Mapping[tuple[str, str], str]
    # đơn có khoảng trắng đầu/cuối trong channel_order_ref (đã chuẩn hóa khi nối)
    trimmed_ref_orders: tuple[str, ...]
    # payment_id → order_id theo mã cổng (không có mã cổng khớp → payments.order_id)
    payment_order: Mapping[str, str]
    # order_id → payment_id, sắp theo (completed_at hoặc initiated_at, payment_id)
    payments_by_order: Mapping[str, tuple[str, ...]]
    mapping_conflicts: tuple[MappingConflict, ...]
    # provider_txn_id → line_id
    txn_lines: Mapping[str, tuple[str, ...]]
    # (merchant_id, mã đơn kênh đã trim) → line_id (dòng sàn: commission, withholding, …)
    order_lines_by_ref: Mapping[tuple[str, str], tuple[str, ...]]
    # dòng adjustment không có mã đơn và mã giao dịch: chi phí kỳ, không phân bổ vào đơn
    period_cost_lines: tuple[str, ...]
    # settlement_id → statement_line_id có end_to_end_id = bank_reference
    settlement_bank: Mapping[str, str]
    bank_settlement: Mapping[str, str]

    # ------------------------------------------------------------------ đơn ↔ payment
    def order_of_payment(self, payment_id: str) -> str:
        return self.payment_order[payment_id]

    def payments_for_order(self, order_id: str) -> list[Record]:
        """``pays(o)``: payment gắn vào đơn theo mã cổng, sắp theo thời gian."""
        return [self.payments[pid] for pid in self.payments_by_order.get(order_id, ())]

    def successful_payments(self, order_id: str) -> list[Record]:
        """``succ(o)``: payment ``success``/``collected_by_carrier`` của đơn, sắp theo thời gian."""
        return [p for p in self.payments_for_order(order_id) if p["status"] in SUCCESS_STATUSES]

    def conflicts_for_order(self, order_id: str) -> list[MappingConflict]:
        return [
            c
            for c in self.mapping_conflicts
            if order_id in (c.oms_order_id, c.gateway_order_id)
        ]

    # ------------------------------------------------------------------ đơn ↔ settlement
    def lines_for_order(self, order_id: str) -> list[Record]:
        """``lines(o)``: dòng settlement theo TXN của ``pays(o)`` hoặc theo mã đơn kênh đã trim."""
        order = self.orders[order_id]
        merchant_id = order["merchant_id"]
        line_ids: set[str] = set()
        for payment in self.payments_for_order(order_id):
            txn = clean_key(payment.get("provider_txn_id"))
            if txn:
                line_ids.update(self.txn_lines.get(txn, ()))
        ref = clean_key(order.get("channel_order_ref"))
        if ref:
            line_ids.update(self.order_lines_by_ref.get((merchant_id, ref), ()))
        lines = [self.settlement_lines[i] for i in line_ids]
        lines = [line for line in lines if line["merchant_id"] == merchant_id]
        return sorted(lines, key=lambda line: (line["settlement_id"], line["line_id"]))

    def bank_line_for_settlement(self, settlement_id: str) -> Record | None:
        line_id = self.settlement_bank.get(settlement_id)
        return self.bank_lines[line_id] if line_id else None

    def is_settlement_credited(self, settlement_id: str, as_of: date = config.AS_OF) -> bool:
        """Settlement đã có báo có (dòng sao kê có e2e = bank_reference) đến hết ngày ``as_of``."""
        bank = self.bank_line_for_settlement(settlement_id)
        if bank is None or bank["booking_date"] is None:
            return False
        return bank["booking_date"] <= as_of

    def credited_lines_for_order(self, order_id: str, as_of: date = config.AS_OF) -> list[Record]:
        return [
            line
            for line in self.lines_for_order(order_id)
            if self.is_settlement_credited(line["settlement_id"], as_of)
        ]

    def received_for_order(self, order_id: str, as_of: date = config.AS_OF) -> int:
        """``received(o)``: tổng ``amount_vnd`` của ``lines(o)`` thuộc settlement đã có báo có."""
        return sum(line["amount_vnd"] for line in self.credited_lines_for_order(order_id, as_of))


def _group(pairs: Iterable[tuple[Any, str]]) -> dict[Any, tuple[str, ...]]:
    grouped: dict[Any, list[str]] = defaultdict(list)
    for key, value in pairs:
        grouped[key].append(value)
    return {key: tuple(sorted(values)) for key, values in grouped.items()}


def _index(records: Iterable[Record], key: str) -> dict[str, Record]:
    out: dict[str, Record] = {}
    for record in records:
        if record[key] in out:
            raise ValueError(f"Trùng khóa {key} = {record[key]}")
        out[record[key]] = record
    return out


def build_links(ds: Dataset) -> Links:
    orders = _index(ds.records("sales_orders"), "order_id")
    payments = _index(ds.records("payments"), "payment_id")
    settlements = _index(ds.records("settlements"), "settlement_id")
    lines = _index(ds.records("settlement_lines"), "line_id")
    bank_lines = _index(ds.records("bank_statement"), "statement_line_id")

    # Đơn theo mã đơn kênh (đã trim), trong cùng merchant.
    order_by_ref: dict[tuple[str, str], str] = {}
    trimmed: list[str] = []
    for order_id in sorted(orders):
        order = orders[order_id]
        raw = order.get("channel_order_ref")
        ref = clean_key(raw)
        if ref is None:
            continue
        key = (order["merchant_id"], ref)
        if key in order_by_ref:
            raise ValueError(f"Hai đơn cùng mã đơn kênh {ref!r} trong {order['merchant_id']}")
        order_by_ref[key] = order_id
        if raw != ref:
            trimmed.append(order_id)

    # Payment → đơn: mã cổng thắng; ghi xung đột khi khác payments.order_id.
    payment_order: dict[str, str] = {}
    conflicts: list[MappingConflict] = []
    for payment_id in sorted(payments):
        payment = payments[payment_id]
        ref = clean_key(payment.get("provider_order_ref"))
        gateway_order = order_by_ref.get((payment["merchant_id"], ref)) if ref else None
        oms_order = payment.get("order_id")
        # Mã đơn OMS không có hoặc thuộc shop khác: không nối, tránh lẫn tiền hai shop.
        if oms_order and orders.get(oms_order, {}).get("merchant_id") != payment["merchant_id"]:
            log.warning("%s: mã đơn OMS %s không thuộc shop, cần kiểm tra", payment_id, oms_order)
            oms_order = None
        target = gateway_order or oms_order
        if target is None:
            continue
        payment_order[payment_id] = target
        if gateway_order and oms_order and gateway_order != oms_order:
            conflicts.append(
                MappingConflict(payment_id, payment["merchant_id"], oms_order, gateway_order)
            )

    by_order: dict[str, list[Record]] = defaultdict(list)
    for payment_id, order_id in payment_order.items():
        by_order[order_id].append(payments[payment_id])
    payments_by_order = {
        order_id: tuple(p["payment_id"] for p in sorted(items, key=payment_sort_key))
        for order_id, items in by_order.items()
    }

    # Settlement line theo TXN / theo mã đơn kênh; dòng không có khóa nào = chi phí kỳ.
    txn_pairs: list[tuple[str, str]] = []
    ref_pairs: list[tuple[tuple[str, str], str]] = []
    period_costs: list[str] = []
    for line_id, line in lines.items():
        txn = clean_key(line.get("provider_txn_id"))
        ref = clean_key(line.get("channel_order_ref"))
        if txn:
            txn_pairs.append((txn, line_id))
        if ref:
            ref_pairs.append(((line["merchant_id"], ref), line_id))
        if txn is None and ref is None and line["line_type"] == "adjustment":
            period_costs.append(line_id)

    # Settlement ↔ sao kê qua end_to_end_id (cùng merchant).
    bank_by_e2e: dict[tuple[str, str], list[str]] = defaultdict(list)
    for line_id, bank in bank_lines.items():
        e2e = clean_key(bank.get("end_to_end_id"))
        if e2e:
            bank_by_e2e[(bank["merchant_id"], e2e)].append(line_id)
    settlement_bank: dict[str, str] = {}
    for settlement_id in sorted(settlements):
        settlement = settlements[settlement_id]
        ref = clean_key(settlement.get("bank_reference"))
        matches = bank_by_e2e.get((settlement["merchant_id"], ref), []) if ref else []
        if len(matches) == 1:
            settlement_bank[settlement_id] = matches[0]
        elif len(matches) > 1:
            raise ValueError(f"{settlement_id}: {len(matches)} dòng sao kê cùng e2e {ref}")
    bank_settlement = {bank_id: stl_id for stl_id, bank_id in settlement_bank.items()}

    return Links(
        orders=orders,
        payments=payments,
        settlements=settlements,
        settlement_lines=lines,
        bank_lines=bank_lines,
        order_by_ref=order_by_ref,
        trimmed_ref_orders=tuple(trimmed),
        payment_order=payment_order,
        payments_by_order=payments_by_order,
        mapping_conflicts=tuple(conflicts),
        txn_lines=_group(txn_pairs),
        order_lines_by_ref=_group(ref_pairs),
        period_cost_lines=tuple(sorted(period_costs)),
        settlement_bank=settlement_bank,
        bank_settlement=bank_settlement,
    )


def links_for(ds: Dataset) -> Links:
    """``build_links`` một lần cho mỗi Dataset."""
    return ds.cached("linking.links", lambda: build_links(ds))


# ---------------------------------------------------------------------------
# Phân loại dòng sao kê (03 §5.4)
# ---------------------------------------------------------------------------
PAYOUT = "payout"  # có e2e khớp settlements.bank_reference
INTEREST = "interest"  # ghi có, không e2e, đối tác = ngân hàng của merchant
ACCOUNT_FEE = "account_fee"  # ghi nợ, không e2e, đối tác = ngân hàng của merchant
OWNER_CAPITAL = "owner_capital"  # ghi có, không e2e, đối tác = chủ tài khoản của merchant (AML)
CHARGEBACK_DEBIT = "chargeback_debit"  # ghi nợ, không e2e, đối tác = nhà cung cấp thẻ
UNAPPLIED_CREDIT = "unapplied_credit"  # ghi có, không e2e, đối tác khác → TRANSFER_UNMATCHED
UNKNOWN = "unknown"  # còn lại (e2e không khớp settlement, ghi nợ lạ…): cần người xem

BANK_LINE_KINDS = (
    PAYOUT, INTEREST, ACCOUNT_FEE, OWNER_CAPITAL, CHARGEBACK_DEBIT, UNAPPLIED_CREDIT, UNKNOWN
)
CARD_METHOD = "CARD"


@dataclass(frozen=True)
class BankLineClass:
    kind: str
    revenue: bool  # chỉ payout là tiền bán hàng; lãi, phí TK, góp vốn… không phải doanh thu
    aml_flag: bool = False  # "tiền vào lớn từ chính chủ" [ĐỀ tr.11]


def _norm(value: Any) -> str:
    return " ".join(str(value or "").split()).casefold()


def classify_bank_lines(ds: Dataset) -> dict[str, BankLineClass]:
    """Loại của mọi dòng sao kê theo dấu số tiền, có/không e2e và đối tác so với dữ liệu chủ.

    Không đọc ``description`` hay tiền tố ``bank_ref`` (03 §5.4) — chúng chỉ để hiển thị.
    Đối tác so (không phân biệt hoa thường, khoảng trắng) với: ``merchants.bank_name`` (ngân
    hàng), ``bank_accounts.account_name`` / ``merchants.bank_account_name`` (chính chủ), và nhà
    cung cấp của hợp đồng thẻ của merchant (``merchant_provider_contracts``).
    """

    def build() -> dict[str, BankLineClass]:
        links = links_for(ds)
        banks: dict[str, str] = {}
        owners: dict[str, set[str]] = defaultdict(set)
        for m in ds.records("merchants"):
            banks[m["merchant_id"]] = _norm(m.get("bank_name"))
            if m.get("bank_account_name"):
                owners[m["merchant_id"]].add(_norm(m["bank_account_name"]))
        for account in ds.records("bank_accounts"):
            owners[account["merchant_id"]].add(_norm(account.get("account_name")))
        card_providers: dict[str, set[str]] = defaultdict(set)
        for c in ds.records("merchant_provider_contracts"):
            if c["method_code"] == CARD_METHOD:
                card_providers[c["merchant_id"]].add(_norm(c["provider_code"]))
        out: dict[str, BankLineClass] = {}
        for line_id in sorted(links.bank_lines):
            line = links.bank_lines[line_id]
            merchant, amount = line["merchant_id"], line["amount_vnd"]
            party = _norm(line.get("counterparty"))
            if line_id in links.bank_settlement:
                out[line_id] = BankLineClass(PAYOUT, revenue=True)
            elif clean_key(line.get("end_to_end_id")):
                out[line_id] = BankLineClass(UNKNOWN, revenue=False)
            elif party and party == banks.get(merchant):
                out[line_id] = BankLineClass(INTEREST if amount > 0 else ACCOUNT_FEE, False)
            elif amount > 0 and party in owners[merchant]:
                out[line_id] = BankLineClass(OWNER_CAPITAL, revenue=False, aml_flag=True)
            elif amount < 0 and party in card_providers[merchant]:
                out[line_id] = BankLineClass(CHARGEBACK_DEBIT, revenue=False)
            elif amount > 0:
                out[line_id] = BankLineClass(UNAPPLIED_CREDIT, revenue=False)
            else:
                out[line_id] = BankLineClass(UNKNOWN, revenue=False)
        return out

    return ds.cached("linking.bank_line_classes", build)
