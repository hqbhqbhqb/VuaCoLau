"""Đọc SQLite gốc (chỉ đọc) thành DataFrame có kiểu (DEV-02).

- Cột tiền ``*_vnd``, ``*_bps``, ``sla_business_days``, ``cutoff_hour*``,
  ``grace_business_days`` (và các cột đếm/cờ số nguyên) → ``int64``. Không dùng float.
- Cột thời điểm (``*_at``, ``order_time``, ``promise_deliver_by``) → ``datetime`` có múi giờ +07:00.
- Cột ngày (``*_date``, ``effective_from``/``effective_to``) → ``datetime.date``.
- Chuỗi rỗng → ``None`` / ``NaT``.

``Dataset.records(table)`` trả list[dict] thuần Python (datetime, date, int, str, None)
để engine tính toán không phụ thuộc pandas.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable, Iterable
from contextlib import closing
from dataclasses import dataclass, field, fields
from datetime import date, datetime
from pathlib import Path
from typing import Any, TypeVar

import pandas as pd

from mra import config

# 14 bảng trong data/ + 4 bảng trong reference/ (tên bảng = tên file CSV).
DATA_TABLES: tuple[str, ...] = (
    "merchants",
    "sales_orders",
    "order_lines",
    "payments",
    "refunds",
    "cod_shipments",
    "settlements",
    "settlement_lines",
    "bank_statement",
    "bank_accounts",
    "gl_journal",
    "ar_subledger",
    "cash_drawer_daily",
    "ops_tickets",
)
REFERENCE_TABLES: tuple[str, ...] = (
    "merchant_provider_contracts",
    "sla_policies",
    "chart_of_accounts",
    "root_causes",
)
TABLES: tuple[str, ...] = DATA_TABLES + REFERENCE_TABLES

T = TypeVar("T")

_INT_COLUMN = re.compile(
    r"(_vnd|_bps|^sla_business_days|^cutoff_hour.*|^grace_business_days|^qty|^line_no"
    r"|^vat_registered|^is_exception)$"
)
_TIMESTAMP_COLUMN = re.compile(r"(_at|^order_time|^promise_deliver_by)$")
_DATE_COLUMN = re.compile(r"(_date|^effective_from|^effective_to)$")


def column_kind(name: str) -> str:
    """Kiểu của một cột theo tên: int | timestamp | date | text."""
    if _INT_COLUMN.search(name):
        return "int"
    if _TIMESTAMP_COLUMN.search(name):
        return "timestamp"
    if _DATE_COLUMN.search(name):
        return "date"
    return "text"


def connect_ro(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Mở SQLite gốc ở chế độ chỉ đọc (``mode=ro``)."""
    path = Path(db_path or config.DB_PATH)
    if not path.is_file():
        raise FileNotFoundError(
            f"Thiếu {path}. Chạy: make setup ZIP=\"<đường dẫn ZIP chính thức>\""
        )
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def _to_int(series: pd.Series, table: str, column: str) -> pd.Series:
    text = series.astype(object)
    if text.isna().any() or (text == "").any():
        raise ValueError(f"{table}.{column}: có giá trị rỗng, không ép được về int64")
    return pd.to_numeric(text, errors="raise").astype("int64")


def _to_timestamp(series: pd.Series) -> pd.Series:
    text = series.astype(object).where(series.astype(object) != "", None)
    parsed = pd.to_datetime(text, format="ISO8601")
    if parsed.dt.tz is None:  # dữ liệu luôn có +07:00; phòng khi thiếu thì gán giờ VN
        return parsed.dt.tz_localize(config.TZINFO)
    return parsed.dt.tz_convert(config.TZINFO)


def _to_date(series: pd.Series) -> pd.Series:
    return series.astype(object).map(lambda v: date.fromisoformat(v) if v else None)


def _to_text(series: pd.Series) -> pd.Series:
    text = series.astype(object)
    return text.where(text != "", None)


def coerce_types(df: pd.DataFrame, table: str) -> pd.DataFrame:
    """Ép kiểu cột theo quy ước của loader (xem docstring module)."""
    out = {}
    for column in df.columns:
        kind = column_kind(column)
        if kind == "int":
            out[column] = _to_int(df[column], table, column)
        elif kind == "timestamp":
            out[column] = _to_timestamp(df[column])
        elif kind == "date":
            out[column] = _to_date(df[column])
        else:
            out[column] = _to_text(df[column])
    return pd.DataFrame(out, index=df.index)


def _python_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return None if pd.isna(value) else value.to_pydatetime()
    if value is pd.NaT:
        return None
    if isinstance(value, float) and value != value:  # NaN
        return None
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        return value.item()  # numpy int64 → int
    return value


@dataclass(frozen=True)
class Dataset:
    """Toàn bộ bảng của gói dữ liệu, đã ép kiểu."""

    merchants: pd.DataFrame
    sales_orders: pd.DataFrame
    order_lines: pd.DataFrame
    payments: pd.DataFrame
    refunds: pd.DataFrame
    cod_shipments: pd.DataFrame
    settlements: pd.DataFrame
    settlement_lines: pd.DataFrame
    bank_statement: pd.DataFrame
    bank_accounts: pd.DataFrame
    gl_journal: pd.DataFrame
    ar_subledger: pd.DataFrame
    cash_drawer_daily: pd.DataFrame
    ops_tickets: pd.DataFrame
    merchant_provider_contracts: pd.DataFrame
    sla_policies: pd.DataFrame
    chart_of_accounts: pd.DataFrame
    root_causes: pd.DataFrame
    source: str = ""
    _records: dict[str, list[dict[str, Any]]] = field(
        default_factory=dict, repr=False, compare=False
    )
    _cache: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @property
    def contracts(self) -> pd.DataFrame:
        return self.merchant_provider_contracts

    def table(self, name: str) -> pd.DataFrame:
        if name not in TABLES:
            raise KeyError(f"Không có bảng {name!r}")
        return getattr(self, name)

    def records(self, name: str) -> list[dict[str, Any]]:
        """Các dòng của bảng dưới dạng dict thuần Python (có cache). Không sửa kết quả trả về."""
        if name not in self._records:
            df = self.table(name)
            columns = list(df.columns)
            rows = [
                {col: _python_value(val) for col, val in zip(columns, row, strict=True)}
                for row in df.itertuples(index=False, name=None)
            ]
            self._records[name] = rows
        return self._records[name]

    def cached(self, key: str, build: Callable[[], T]) -> T:
        """Giá trị dẫn xuất (chỉ mục hợp đồng, liên kết…) tính một lần cho mỗi Dataset."""
        if key not in self._cache:
            self._cache[key] = build()
        return self._cache[key]

    def row_counts(self) -> dict[str, int]:
        return {name: len(self.table(name)) for name in TABLES}

    def replace(self, **tables: pd.DataFrame) -> Dataset:
        """Bản sao với một số bảng được thay (dùng cho test xáo dòng)."""
        values = {f.name: getattr(self, f.name) for f in fields(self) if not f.name.startswith("_")}
        values.update(tables)
        return Dataset(**values)


def read_table(conn: sqlite3.Connection, name: str) -> pd.DataFrame:
    raw = pd.read_sql_query(f'SELECT * FROM "{name}"', conn, dtype=object)
    return coerce_types(raw, name)


def load(db_path: Path | str | None = None, tables: Iterable[str] = TABLES) -> Dataset:
    """Đọc SQLite (chỉ đọc) thành ``Dataset``. Thiếu bảng → lỗi rõ."""
    wanted = tuple(tables)
    path = Path(db_path or config.DB_PATH)
    with closing(connect_ro(path)) as conn:
        present = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = [t for t in TABLES if t not in present]
        if missing:
            raise ValueError(f"{path}: thiếu bảng {', '.join(missing)}")
        frames = {name: read_table(conn, name) for name in wanted}
    empty = {name: pd.DataFrame() for name in TABLES if name not in frames}
    return Dataset(**frames, **empty, source=str(path))


def as_date(value: datetime | date | None) -> date | None:
    """Ngày (giờ Việt Nam) của một thời điểm."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(config.TZINFO)
        return value.date()
    return value
