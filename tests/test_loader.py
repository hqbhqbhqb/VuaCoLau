"""DEV-02: kiểm setup_data (md5 + số dòng + SQLite) và loader có kiểu.

Phần đầu chạy trên dữ liệu tổng hợp nhỏ (chạy được trên CI). Phần ``@pytest.mark.data``
chạy trên SQLite thật trong ``data/work/`` và tự skip khi thiếu.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import sqlite3
import sys
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from mra import config, loader

ROOT = Path(__file__).resolve().parents[1]


def _load_setup_module():
    spec = importlib.util.spec_from_file_location("setup_data", ROOT / "scripts" / "setup_data.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclass cần module đã đăng ký
    spec.loader.exec_module(module)
    return module


setup_data = _load_setup_module()

# ---------------------------------------------------------------------------
# Dữ liệu tổng hợp: 1 file có BOM + 1 file có xuống dòng trong ô có ngoặc kép
# ---------------------------------------------------------------------------
ROWS_A = [["order_id", "amount_vnd", "order_time"], ["O-1", "100", "2026-09-01T09:00:00+07:00"]]
ROWS_B = [["line_id", "description"], ["L-1", "dòng 1\ndòng 2"], ["L-2", ""]]


def _write_csv(path: Path, rows, bom: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as stream:
        csv.writer(stream, lineterminator="\r\n").writerows(rows)


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


@pytest.fixture()
def synthetic_zip(tmp_path: Path) -> Path:
    root = tmp_path / "src" / setup_data.DATASET_DIRNAME
    a = root / "data" / "orders.csv"
    b = root / "reference" / "lines.csv"
    _write_csv(a, ROWS_A, bom=True)
    _write_csv(b, ROWS_B, bom=False)
    manifest = {
        "files": {
            "data/orders.csv": {"rows": 1, "md5": _md5(a)},
            "reference/lines.csv": {"rows": 2, "md5": _md5(b)},
        }
    }
    (root / "data" / "_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with closing(sqlite3.connect(root / "data" / setup_data.DB_NAME)) as conn:
        conn.execute("CREATE TABLE orders (order_id TEXT, amount_vnd TEXT, order_time TEXT)")
        conn.execute("INSERT INTO orders VALUES ('O-1', '100', '2026-09-01T09:00:00+07:00')")
        conn.execute("CREATE TABLE lines (line_id TEXT, description TEXT)")
        conn.executemany("INSERT INTO lines VALUES (?, ?)", ROWS_B[1:])
        conn.commit()
    zip_path = tmp_path / "H4B dataset.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for path in sorted(root.rglob("*")):
            zf.write(path, path.relative_to(tmp_path / "src").as_posix())
    return zip_path


def test_count_csv_rows_handles_bom_and_quoted_newlines(tmp_path):
    path = tmp_path / "x.csv"
    _write_csv(path, ROWS_B, bom=True)
    assert setup_data.count_csv_rows(path) == 2


def test_setup_extracts_checks_and_installs_work_db(synthetic_zip, tmp_path):
    messages: list[str] = []
    target = setup_data.run(
        synthetic_zip, tmp_path / "raw", tmp_path / "work", expected_counts=None,
        echo=messages.append,
    )
    assert target == tmp_path / "work" / setup_data.DB_NAME
    assert "2/2 file khớp md5 + số dòng" in messages
    with closing(sqlite3.connect(f"{target.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM lines").fetchone()[0] == 2
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM lines")  # bản làm việc mở chỉ đọc


def test_setup_stops_when_one_byte_changes(synthetic_zip, tmp_path):
    raw = tmp_path / "raw"
    setup_data.safe_extract(synthetic_zip, raw)
    victim = raw / setup_data.DATASET_DIRNAME / "data" / "orders.csv"
    data = bytearray(victim.read_bytes())
    data[-3] = ord("9") if data[-3] != ord("9") else ord("8")
    victim.write_bytes(bytes(data))
    with pytest.raises(setup_data.SetupError) as err:
        setup_data.run(None, raw, tmp_path / "work", expected_counts=None, echo=lambda _: None)
    message = str(err.value)
    assert "data/orders.csv" in message and "md5 kỳ vọng" in message
    assert not (tmp_path / "work" / setup_data.DB_NAME).exists()


def test_setup_reports_row_count_mismatch_in_sqlite(synthetic_zip, tmp_path):
    raw = tmp_path / "raw"
    setup_data.safe_extract(synthetic_zip, raw)
    db = raw / setup_data.DATASET_DIRNAME / "data" / setup_data.DB_NAME
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DELETE FROM lines WHERE line_id = 'L-2'")
        conn.commit()
    with pytest.raises(setup_data.SetupError, match="bảng lines số dòng kỳ vọng 2, thực tế 1"):
        setup_data.run(None, raw, tmp_path / "work", expected_counts=None, echo=lambda _: None)


def test_setup_requires_14_data_and_4_reference_files(synthetic_zip, tmp_path):
    with pytest.raises(setup_data.SetupError, match="14 file data/"):
        setup_data.run(synthetic_zip, tmp_path / "raw", tmp_path / "work", echo=lambda _: None)


def test_safe_extract_rejects_path_traversal(tmp_path):
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../outside.txt", "x")
    with pytest.raises(setup_data.SetupError, match="không an toàn"):
        setup_data.safe_extract(evil, tmp_path / "raw")
    assert not (tmp_path / "outside.txt").exists()


def test_missing_raw_data_gives_clear_instruction(tmp_path):
    with pytest.raises(setup_data.SetupError, match="make setup ZIP="):
        setup_data.find_dataset_root(tmp_path / "raw")


# ---------------------------------------------------------------------------
# Ép kiểu
# ---------------------------------------------------------------------------
def test_column_kinds():
    assert loader.column_kind("amount_vnd") == "int"
    assert loader.column_kind("percent_bps") == "int"
    assert loader.column_kind("cutoff_hour_local") == "int"
    assert loader.column_kind("sla_business_days") == "int"
    assert loader.column_kind("grace_business_days") == "int"
    assert loader.column_kind("completed_at") == "timestamp"
    assert loader.column_kind("order_time") == "timestamp"
    assert loader.column_kind("promise_deliver_by") == "timestamp"
    assert loader.column_kind("booking_date") == "date"
    assert loader.column_kind("effective_to") == "date"
    assert loader.column_kind("description") == "text"


def test_coerce_types_ints_timestamps_dates_and_empty_strings():
    raw = pd.DataFrame(
        {
            "amount_vnd": ["931000", "-8193"],
            "completed_at": ["2026-09-14T11:12:56+07:00", ""],
            "effective_to": ["2026-10-14", ""],
            "description": ["x", ""],
        },
        dtype=object,
    )
    df = loader.coerce_types(raw, "t")
    assert str(df["amount_vnd"].dtype) == "int64"
    assert df["amount_vnd"].tolist() == [931000, -8193]
    ts = df["completed_at"].iloc[0]
    assert ts.utcoffset() == timedelta(hours=7) and (ts.hour, ts.minute) == (11, 12)
    assert pd.isna(df["completed_at"].iloc[1])
    assert df["effective_to"].tolist() == [date(2026, 10, 14), None]
    assert df["description"].tolist() == ["x", None]


def test_coerce_types_refuses_empty_money():
    with pytest.raises(ValueError, match="amount_vnd"):
        loader.coerce_types(pd.DataFrame({"amount_vnd": ["1", ""]}, dtype=object), "t")


def test_as_date_uses_vietnam_time():
    utc = datetime(2026, 9, 1, 18, 30, tzinfo=UTC)  # = 02/09 01:30 giờ VN
    assert loader.as_date(utc) == date(2026, 9, 2)
    assert loader.as_date(date(2026, 9, 3)) == date(2026, 9, 3)
    assert loader.as_date(None) is None


# ---------------------------------------------------------------------------
# Dữ liệu thật
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def ds(db_path):
    return loader.load(db_path)


@pytest.mark.data
def test_row_counts_match_manifest(ds):
    counts = ds.row_counts()
    assert counts["sales_orders"] == 2400
    assert counts["payments"] == 2397
    assert counts["settlement_lines"] == 4668
    assert counts["bank_statement"] == 2019
    assert counts["merchant_provider_contracts"] == 465
    assert sum(counts.values()) == 36705  # README gói dữ liệu: tổng dòng public


@pytest.mark.data
def test_money_columns_are_int64(ds):
    for name in loader.TABLES:
        df = ds.table(name)
        for column in df.columns:
            if loader.column_kind(column) == "int":
                assert str(df[column].dtype) == "int64", f"{name}.{column}"


@pytest.mark.data
def test_timestamps_are_vietnam_time_and_empty_is_missing(ds):
    payments = ds.payments
    assert str(payments["completed_at"].dt.tz) == str(config.TZINFO)
    assert payments["completed_at"].isna().sum() == 68  # pending, failed, COD chưa xác nhận…
    assert payments["provider_txn_id"].isna().sum() == 25  # chuyển khoản pending
    rec = next(r for r in ds.records("payments") if r["payment_id"] == "PAY-000368")
    assert rec["amount_vnd"] == 931000 and type(rec["amount_vnd"]) is int
    assert isinstance(rec["completed_at"], datetime)
    assert rec["completed_at"].utcoffset() == timedelta(hours=7)
    assert rec["failure_reason"] is None


@pytest.mark.data
def test_dates_and_open_ended_contracts(ds):
    contracts = {r["contract_id"]: r for r in ds.records("merchant_provider_contracts")}
    assert contracts["CTR-0169"]["effective_to"] == date(2026, 10, 14)
    assert contracts["CTR-0170"]["effective_to"] is None  # trống = còn hiệu lực
    assert contracts["CTR-0170"]["effective_from"] == date(2026, 10, 15)


@pytest.mark.data
def test_source_database_is_read_only(db_path):
    with closing(loader.connect_ro(db_path)) as conn:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("UPDATE payments SET amount_vnd = '0'")
