"""Facade cho UI và test (03 §3.3). UI và test chỉ gọi tầng này.

- Hàm trả ``dict`` thuần (ngày dạng ``YYYY-MM-DD``) để so thẳng với YAML oracle.
- Mọi hàm nhận ``merchant_id`` và ``raise ScopeError`` khi bản ghi hỏi tới không thuộc merchant đó
  (kể cả mã không tồn tại: cùng một lỗi, không tiết lộ bản ghi thuộc shop nào).
- Hàm của task chưa làm ``raise NotImplementedError`` để harness QA đánh dấu xfail.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date
from functools import lru_cache
from typing import Any

from mra import config, loader
from mra.forecast import forecasts_for
from mra.linking import Links, links_for
from mra.loader import Dataset
from mra.types import Forecast, ScopeError

__all__ = ["ScopeError", "forecast", "reset"]


@lru_cache(maxsize=1)
def _dataset() -> Dataset:
    return loader.load(config.DB_PATH)


def dataset() -> Dataset:
    """Dataset dùng chung của phiên (đọc SQLite chỉ đọc một lần)."""
    return _dataset()


def reset() -> None:
    """Bỏ cache (dùng khi đổi ``MRA_DATA_DIR`` trong test)."""
    _dataset.cache_clear()


def _links() -> Links:
    return links_for(dataset())


def require_order(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Dòng ``sales_orders`` của đơn nếu thuộc ``merchant_id``; ngược lại ``ScopeError``."""
    order = _links().orders.get(order_id)
    if order is None or order["merchant_id"] != merchant_id:
        raise ScopeError(f"Đơn {order_id} không thuộc merchant {merchant_id}")
    return order


def _plain(value: Any) -> Any:
    if isinstance(value, date):
        return value.isoformat()
    return value


def forecast_to_dict(fc: Forecast) -> dict[str, Any]:
    return {key: _plain(value) for key, value in asdict(fc).items()}


def forecast(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Forecast của một đơn (Phụ lục A).

    Gồm ``contractual_net_vnd``, ``expected_payout_date``, ``grace_end_date``, ``rail``,
    ``rail_unresolved``, ``reference_net_vnd`` (+ phí, payment, hợp đồng dùng để tính).
    """
    require_order(order_id, merchant_id)
    return forecast_to_dict(forecasts_for(dataset())[order_id])
