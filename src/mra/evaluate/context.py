"""Ngữ cảnh đánh giá: dữ liệu đã nối + forecast + các chỉ mục theo đơn (03 §5.1).

Luật (``rules_*.py``) chỉ đọc ngữ cảnh này; không tự mở SQLite, không đọc cột chữ tự do để
quyết định (description, note, memo, latest_note, reason_text, symptom, notes, rule_vi).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from mra import config
from mra.forecast import forecasts_for
from mra.linking import Links, Record, links_for
from mra.loader import Dataset
from mra.types import Forecast


def _group_by(
    records: Iterable[Record], key: str, sort_key: Callable[[Record], Any]
) -> dict[str, tuple[Record, ...]]:
    """Gom bản ghi theo ``key`` (bỏ khóa rỗng), sắp theo ``sort_key`` (không phụ thuộc thứ tự)."""
    grouped: dict[str, list[Record]] = defaultdict(list)
    for record in records:
        if record.get(key):
            grouped[record[key]].append(record)
    return {k: tuple(sorted(v, key=sort_key)) for k, v in grouped.items()}


@dataclass(frozen=True)
class EvalContext:
    ds: Dataset
    links: Links
    forecasts: Mapping[str, Forecast]
    as_of: date
    shipments_by_order: Mapping[str, tuple[Record, ...]]
    ar_by_order: Mapping[str, Record]
    journals_by_order: Mapping[str, tuple[Record, ...]]
    refunds_by_order: Mapping[str, tuple[Record, ...]]
    root_causes: Mapping[str, Record]

    def order(self, order_id: str) -> Record:
        return self.links.orders[order_id]

    def forecast(self, order_id: str) -> Forecast:
        return self.forecasts[order_id]

    def root_cause(self, code: str) -> Record:
        return self.root_causes[code]

    def journal_ids(self, order_id: str) -> tuple[str, ...]:
        lines = self.journals_by_order.get(order_id, ())
        return tuple(dict.fromkeys(r["journal_id"] for r in lines))

    def merchant_orders(self, merchant_id: str) -> list[str]:
        return sorted(o for o, r in self.links.orders.items() if r["merchant_id"] == merchant_id)


def build_context(ds: Dataset, as_of: date = config.AS_OF) -> EvalContext:
    ar_by_order: dict[str, Any] = {}
    for row in ds.records("ar_subledger"):
        if row["order_id"] in ar_by_order:
            raise ValueError(f"ar_subledger có hai dòng cho {row['order_id']}")
        ar_by_order[row["order_id"]] = row
    return EvalContext(
        ds=ds,
        links=links_for(ds),
        forecasts=forecasts_for(ds),
        as_of=as_of,
        shipments_by_order=_group_by(
            ds.records("cod_shipments"), "order_id", lambda r: r["shipment_id"]
        ),
        ar_by_order=ar_by_order,
        journals_by_order=_group_by(
            ds.records("gl_journal"), "order_id", lambda r: (r["journal_id"], r["line_no"])
        ),
        refunds_by_order=_group_by(ds.records("refunds"), "order_id", lambda r: r["refund_id"]),
        root_causes={r["root_cause_code"]: r for r in ds.records("root_causes")},
    )


def context_for(ds: Dataset) -> EvalContext:
    """Ngữ cảnh đánh giá một lần cho mỗi Dataset (ngày chốt ``config.AS_OF``)."""
    return ds.cached("evaluate.context", lambda: build_context(ds))
