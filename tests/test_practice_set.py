"""Forecast oracle for the 50 published practice orders."""

import pytest

from oracle.loader import check_fields, engine_result, order_merchants, practice_rows


pytestmark = pytest.mark.oracle

ROWS = practice_rows()
PRACTICE = ROWS if ROWS is not None else [
    pytest.param(None, marks=pytest.mark.skip(reason="Thiếu practice_t2_payouts.csv"))
]


@pytest.fixture(scope="module")
def merchants():
    return order_merchants()


@pytest.mark.parametrize(
    "row", PRACTICE, ids=lambda row: row["order_id"] if row else "missing-practice"
)
def test_practice_forecast(row, merchants):
    order_id = row["order_id"]
    net = row["contractual_net_vnd"].strip()
    payout = row["expected_payout_date"].strip()
    actual = engine_result("forecast", order_id, merchants[order_id], "DEV-06")
    check_fields(actual, {
        "contractual_net_vnd": int(net) if net else None,
        "expected_payout_date": payout or None,
    })
    if not net and payout:
        assert actual["rail_unresolved"] is True


def test_unresolved_card_uses_domestic_reference_for_exposure(merchants):
    order_id = "ORD-00223"
    merchant_id = merchants[order_id]
    forecast = engine_result("forecast", order_id, merchant_id, "DEV-06")
    check_fields(forecast, {
        "contractual_net_vnd": None,
        "rail_unresolved": True,
        # 286,000 VND gross less domestic fee of 5,034 VND (CTR-0324).
        "reference_net_vnd": 280966,
    })
    actual = engine_result("case", order_id, merchant_id, "DEV-09")
    check_fields(actual, {"primary_code": "FEE_OVERCHARGE", "exposure_vnd": 20000})
