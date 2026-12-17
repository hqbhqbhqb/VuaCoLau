"""Load local QA evidence and invoke only the documented engine facade."""

import csv
import sqlite3
from contextlib import closing
from datetime import date
from importlib import import_module
from os import environ
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
DATASET_NAME = "ai-merchant-revenue-assurance"
DB_NAME = "revenue_assurance.sqlite"


def practice_rows():
    raw = ROOT / "data" / "raw"
    dataset_dir = environ.get("MRA_QA_DATASET_DIR")
    roots = [Path(dataset_dir)] if dataset_dir else [raw / DATASET_NAME, raw]
    for root in roots:
        path = root / "practice_set" / "practice_t2_payouts.csv"
        if path.is_file():
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            ids = {row["order_id"] for row in rows}
            assert len(rows) == len(ids) == 50 and "" not in ids, (
                "Practice CSV must contain 50 distinct nonempty order IDs"
            )
            return rows
    return None


def demo_rows():
    path = Path(__file__).with_name("demo_cases.yaml")
    with path.open(encoding="utf-8") as stream:
        rows = yaml.safe_load(stream)
    assert len(rows) == 3 and {row["order_id"] for row in rows} == {
        "ORD-00047", "ORD-00373", "ORD-02186",
    }, "QA-01 oracle must contain exactly the three mandatory demo cases"
    return rows


def order_merchants():
    db_path = Path(environ.get("MRA_DATA_DIR", ROOT / "data" / "work")) / DB_NAME
    if not db_path.is_file():
        pytest.skip(f"Thiếu SQLite: {db_path}")
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        return dict(conn.execute("SELECT order_id, merchant_id FROM sales_orders"))


def engine_result(operation, order_id, merchant_id, dependency):
    try:
        api = import_module("mra.api")
    except ModuleNotFoundError as error:
        if error.name not in {"mra", "mra.api"}:
            raise
        pytest.xfail(f"Chờ {dependency}: chưa có mra.api")
    handler = getattr(api, operation, None)
    if handler is None:
        pytest.xfail(f"Chờ {dependency}: chưa có mra.api.{operation}")
    try:
        return handler(order_id, merchant_id)
    except NotImplementedError:
        pytest.xfail(f"Chờ {dependency}: mra.api.{operation} chưa triển khai")


def check_fields(actual, expected):
    for field, value in expected.items():
        if isinstance(value, date):
            value = value.isoformat()
        assert field in actual, f"API thiếu trường {field}"
        assert actual[field] == value, f"{field}: nhận {actual[field]!r}, cần {value!r}"
