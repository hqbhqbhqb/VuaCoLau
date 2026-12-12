"""Tra hợp đồng phí theo ngày hiệu lực + chọn tuyến thẻ theo phí thực thu (DEV-04).

- Hợp đồng áp dụng = cùng merchant, provider, method và ``effective_from ≤ ngày ≤ effective_to``
  (``effective_to`` trống = còn hiệu lực). Ngày giao dịch = ngày (giờ Việt Nam) của
  ``completed_at``, thiếu thì ``initiated_at``.
- Thẻ (ONEPAY CARD) có hai tuyến CARD_DOM / CARD_INT: chọn tuyến có phí cổng
  ``fee(amount, percent_bps) + fixed_fee_vnd`` bằng ``payments.fee_vnd``. Không tuyến nào khớp →
  ``rail_unresolved = True``, dùng CARD_DOM làm số tham chiếu.
- Tiền là số nguyên VND; ``fee`` làm tròn nửa lên bằng phép chia nguyên, không dùng float.
"""

from __future__ import annotations

import operator
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, fields
from datetime import date, datetime
from typing import Any

from mra.loader import Dataset, as_date

CARD_METHOD = "CARD"
DEFAULT_CARD_RAIL = "CARD_DOM"


def fee(amount_vnd: int, bps: int) -> int:
    """Phí theo basis point, làm tròn nửa lên: ``(amount * bps + 5000) // 10000``.

    Chỉ nhận số nguyên (int hoặc numpy int); float bị từ chối để tiền không bị sai số.
    """
    amount = operator.index(amount_vnd)
    rate = operator.index(bps)
    return (amount * rate + 5000) // 10000


@dataclass(frozen=True)
class Contract:
    contract_id: str
    merchant_id: str
    rail_code: str
    provider_code: str
    method_code: str
    effective_from: date
    effective_to: date | None
    percent_bps: int
    fixed_fee_vnd: int
    commission_bps: int
    payment_fee_bps: int
    withholding_bps: int
    sla_business_days: int
    cutoff_hour: int

    @classmethod
    def from_record(cls, record: Mapping[str, Any]) -> Contract:
        """Từ một dòng ``merchant_provider_contracts`` (bỏ cột ghi chú tự do)."""
        return cls(**{f.name: record[f.name] for f in fields(cls)})

    def covers(self, day: date) -> bool:
        """Hợp đồng có hiệu lực vào ``day`` (hai đầu đều tính)."""
        if day < self.effective_from:
            return False
        return self.effective_to is None or day <= self.effective_to

    def gateway_fee(self, paid_vnd: int) -> int:
        """Phí cổng thu trên giao dịch: ``fee(paid, percent_bps) + fixed_fee_vnd``."""
        return fee(paid_vnd, self.percent_bps) + self.fixed_fee_vnd

    def processing_fee(self, paid_vnd: int) -> int:
        """Phí xử lý theo Phụ lục A: phí cổng + ``fee(paid, payment_fee_bps)``."""
        return self.gateway_fee(paid_vnd) + fee(paid_vnd, self.payment_fee_bps)

    def commission(self, seller_basis_vnd: int) -> int:
        return fee(seller_basis_vnd, self.commission_bps)

    def withholding(self, seller_basis_vnd: int) -> int:
        return fee(seller_basis_vnd, self.withholding_bps)


@dataclass(frozen=True)
class ContractMatch:
    """Kết quả tra hợp đồng cho một payment."""

    contract: Contract | None
    candidates: tuple[Contract, ...]
    rail_unresolved: bool = False
    ambiguous: bool = False  # >1 hợp đồng không phải thẻ cùng hiệu lực (dữ liệu hiện không có)

    @property
    def found(self) -> bool:
        return self.contract is not None


class ContractBook:
    """Chỉ mục hợp đồng theo (merchant, provider, method); kết quả không phụ thuộc thứ tự dòng."""

    def __init__(self, contracts: Iterable[Contract]):
        grouped: dict[tuple[str, str, str], list[Contract]] = defaultdict(list)
        by_id: dict[str, Contract] = {}
        for contract in contracts:
            grouped[(contract.merchant_id, contract.provider_code, contract.method_code)].append(
                contract
            )
            by_id[contract.contract_id] = contract
        self._index = {
            key: tuple(sorted(items, key=lambda c: (c.effective_from, c.rail_code, c.contract_id)))
            for key, items in grouped.items()
        }
        self._by_id = by_id

    @classmethod
    def from_dataset(cls, ds: Dataset) -> ContractBook:
        return cls(Contract.from_record(r) for r in ds.records("merchant_provider_contracts"))

    def get(self, contract_id: str) -> Contract:
        return self._by_id[contract_id]

    def find(
        self, merchant_id: str, provider_code: str, method_code: str, day: date | datetime
    ) -> list[Contract]:
        d = as_date(day)
        candidates = self._index.get((merchant_id, provider_code, method_code), ())
        return [c for c in candidates if c.covers(d)]

    def previous(self, contract: Contract) -> Contract | None:
        """Bản hợp đồng liền trước của cùng merchant, provider, method và tuyến (đã hết hạn
        trước ngày ``contract`` bắt đầu); không có thì ``None``. Dùng để nhận ra sổ còn ghi
        theo biểu phí cũ (STALE_FEE_SCHEDULE)."""
        key = (contract.merchant_id, contract.provider_code, contract.method_code)
        older = [
            c
            for c in self._index.get(key, ())
            if c.rail_code == contract.rail_code
            and c.effective_to is not None
            and c.effective_to < contract.effective_from
        ]
        return max(older, key=lambda c: (c.effective_to, c.contract_id), default=None)


def contract_book(ds: Dataset) -> ContractBook:
    return ds.cached("contracts.book", lambda: ContractBook.from_dataset(ds))


def find_contracts(
    ds: Dataset, merchant_id: str, provider_code: str, method_code: str, day: date | datetime
) -> list[Contract]:
    """Các hợp đồng có hiệu lực vào ``day`` (thẻ: một hợp đồng cho mỗi tuyến)."""
    return contract_book(ds).find(merchant_id, provider_code, method_code, day)


def select_card_rail(
    candidates: Sequence[Contract], amount_vnd: int, fee_vnd: int
) -> tuple[Contract | None, bool]:
    """Chọn tuyến thẻ theo phí thực thu → ``(hợp đồng, rail_unresolved)``.

    Đúng một tuyến khớp phí → tuyến đó. Không tuyến nào khớp → CARD_DOM và ``True``.
    Nhiều tuyến cùng khớp (phí như nhau) → lấy tuyến đầu theo mã tuyến, coi như đã xác định.
    """
    if not candidates:
        return None, True
    ordered = sorted(candidates, key=lambda c: (c.rail_code, c.contract_id))
    matched = [c for c in ordered if c.gateway_fee(amount_vnd) == fee_vnd]
    if matched:
        return matched[0], False
    default = next((c for c in ordered if c.rail_code == DEFAULT_CARD_RAIL), ordered[0])
    return default, True


def transaction_day(payment: Mapping[str, Any]) -> date | None:
    """Ngày giao dịch dùng để tra hợp đồng: ``completed_at``, thiếu thì ``initiated_at``."""
    return as_date(payment.get("completed_at") or payment.get("initiated_at"))


def contract_for_payment(ds: Dataset, payment: Mapping[str, Any]) -> ContractMatch:
    """Hợp đồng áp dụng cho một payment (đã chọn tuyến nếu là thẻ)."""
    day = transaction_day(payment)
    if day is None:
        return ContractMatch(None, ())
    candidates = tuple(
        find_contracts(
            ds, payment["merchant_id"], payment["provider_code"], payment["method_code"], day
        )
    )
    if payment["method_code"] == CARD_METHOD:
        contract, unresolved = select_card_rail(
            candidates, payment["amount_vnd"], payment["fee_vnd"]
        )
        return ContractMatch(contract, candidates, rail_unresolved=unresolved)
    if not candidates:
        return ContractMatch(None, ())
    # Chồng lấn (không có trong dữ liệu hiện tại): lấy hợp đồng hiệu lực gần nhất, gắn cờ.
    latest = max(candidates, key=lambda c: (c.effective_from, c.contract_id))
    return ContractMatch(latest, candidates, ambiguous=len(candidates) > 1)
