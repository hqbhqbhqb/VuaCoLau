"""QA-05: guard the merchant boundary at the API and AI evidence layers."""

import json
import re
import sqlite3
from contextlib import closing
from importlib import import_module
from os import environ
from pathlib import Path

import pytest
import yaml

from oracle.loader import DB_NAME, ROOT, check_fields, order_merchants


pytestmark = pytest.mark.oracle


@pytest.fixture(scope="module")
def team_case():
    path = Path(__file__).parent / "oracle" / "team_case.yaml"
    with path.open(encoding="utf-8") as stream:
        (row,) = yaml.safe_load(stream)
    assert (row["order_id"], row["merchant_id"]) == ("ORD-01319", "MCH-005")
    return row


@pytest.fixture(scope="module")
def merchants():
    return order_merchants()


def invoke(module_name, function, dependency, *args, **kwargs):
    try:
        module = import_module(module_name)
    except ModuleNotFoundError as error:
        if not error.name or not (module_name + ".").startswith(error.name + "."):
            raise
        pytest.xfail(f"Chờ {dependency}: thiếu {error.name}")
    handler = getattr(module, function, None)
    if handler is None:
        pytest.xfail(f"Chờ {dependency}: thiếu {module_name}.{function}")
    try:
        return handler(*args, **kwargs)
    except NotImplementedError:
        pytest.xfail(f"Chờ {dependency}: {module_name}.{function} chưa triển khai")


def api(function, *args, **kwargs):
    return invoke("mra.api", function, "DEV-10", *args, **kwargs)


def test_team_transfer(team_case, merchants):
    order = team_case["order_id"]
    shop = team_case["merchant_id"]
    assert merchants[order] == shop
    check_fields(api("forecast", order, merchant_id=shop), team_case["forecast"])
    case = api("case", order, merchant_id=shop)
    check_fields(case, team_case["case"])
    evidence = set(case["evidence_ids"])
    assert set(team_case["must_cite"]) <= evidence
    assert evidence.isdisjoint(team_case["must_not_cite"])

    # A second collection request would be an extra action.
    assert len(case["actions"]) == 1, "Chỉ đề xuất một bút toán cấn công nợ"
    (actual,) = case["actions"]
    (expected,) = team_case["actions"]
    check_fields(actual, {k: v for k, v in expected.items() if k != "journal_lines"})
    lines = sorted(map(tuple, actual["journal_lines"]))
    assert lines == sorted(map(tuple, expected["journal_lines"]))


def test_case_rejects_another_merchants_order(merchants):
    assert merchants["ORD-00373"] == "MCH-011"
    with pytest.raises(Exception) as caught:
        api("case", "ORD-00373", merchant_id="MCH-018")
    # The facade specifies the error name but not its defining module.
    assert type(caught.value).__name__ == "ScopeError"


def foreign_ids(merchant_id):
    """Index ownership independently, including identifiers inside nested fields."""
    db = Path(environ.get("MRA_DATA_DIR", ROOT / "data" / "work")) / DB_NAME
    sql = """
        SELECT merchant_id, merchant_id FROM merchants
        UNION ALL SELECT merchant_id, order_id FROM sales_orders
        UNION ALL SELECT merchant_id, trim(channel_order_ref) FROM sales_orders
        UNION ALL SELECT merchant_id, payment_id FROM payments
        UNION ALL SELECT merchant_id, provider_txn_id FROM payments
        UNION ALL SELECT merchant_id, refund_id FROM refunds
        UNION ALL SELECT merchant_id, provider_refund_id FROM refunds
        UNION ALL SELECT merchant_id, shipment_id FROM cod_shipments
        UNION ALL SELECT merchant_id, tracking_no FROM cod_shipments
        UNION ALL SELECT merchant_id, settlement_id FROM settlements
        UNION ALL SELECT merchant_id, bank_reference FROM settlements
        UNION ALL SELECT merchant_id, line_id FROM settlement_lines
        UNION ALL SELECT merchant_id, statement_line_id FROM bank_statement
        UNION ALL SELECT merchant_id, bank_ref FROM bank_statement
        UNION ALL SELECT merchant_id, end_to_end_id FROM bank_statement
        UNION ALL SELECT merchant_id, journal_id FROM gl_journal
        UNION ALL SELECT merchant_id, ticket_id FROM ops_tickets
        UNION ALL SELECT merchant_id, contract_id FROM merchant_provider_contracts
        UNION ALL SELECT o.merchant_id, l.line_id FROM order_lines l
                  JOIN sales_orders o ON o.order_id = l.order_id
    """
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        local, foreign = set(), set()
        for owner, key in conn.execute(sql):
            if key:
                target = local if owner == merchant_id else foreign
                target.add(key)
        return foreign - local


def test_evidence_pack_is_scoped(team_case, merchants):
    shop = team_case["merchant_id"]
    order = team_case["order_id"]
    assert merchants[order] == shop
    case = api("case", order, merchant_id=shop)
    pack = invoke("mra.ai.evidence", "build_pack", "AI-05", case, merchant_id=shop)
    assert pack["merchant"]["id"] == shop
    assert pack["order"]["id"] == order
    records = pack["records"]
    assert set(team_case["must_cite"]) <= {record["id"] for record in records}
    for record in records:
        owner = record.get("merchant_id", record["fields"].get("merchant_id"))
        assert owner == shop, record["id"]
    # Check text and auxiliary sections too, even if a record claims a local owner.
    payload = json.dumps(pack, ensure_ascii=False)
    identifiers = set(re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", payload))
    leaked = identifiers & foreign_ids(shop)
    assert not leaked, f"Gói bằng chứng chứa ID của shop khác: {sorted(leaked)}"
    for forbidden in team_case["must_not_cite"]:
        assert forbidden not in payload, forbidden


def scoped_queue(shop, merchants):
    rows = api("exception_queue", merchant_id=shop)
    assert rows, f"Hàng đợi {shop} thiếu các ca demo đã biết"
    for row in rows:
        assert merchants[row["order_id"]] == shop
        assert row.get("merchant_id", shop) == shop
    return rows


def test_exception_queue_is_scoped(merchants):
    rows = scoped_queue("MCH-018", merchants)
    assert "ORD-00047" in {row["order_id"] for row in rows}


def test_overview_totals_are_scoped(merchants):
    # UI-03 defines the at-risk tile as positive P2 exposure.
    totals = {}
    for shop in ("MCH-018", "MCH-011"):
        rows = scoped_queue(shop, merchants)
        totals[shop] = sum(
            row["exposure_vnd"] for row in rows
            if row["priority"] == "P2" and row["exposure_vnd"] > 0
        )
    assert totals["MCH-018"] != totals["MCH-011"], "Cần hai tổng khác nhau để phát hiện lẫn shop"
    for shop in ("MCH-018", "MCH-011", "MCH-018"):
        overview = invoke("mra.api", "merchant_overview", "UI-02/03", merchant_id=shop)
        assert overview.get("merchant_id", shop) == shop
        assert overview["at_risk_vnd"] == totals[shop], shop
