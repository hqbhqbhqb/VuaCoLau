"""Regression oracle for the three mandatory demo cases."""

from collections import Counter

import pytest

from oracle.loader import check_fields, demo_rows, engine_result, order_merchants


pytestmark = pytest.mark.oracle
ACTION_FIELDS = ("type", "amount_vnd", "required_approvals", "changes_books")


@pytest.fixture(scope="module")
def merchants():
    return order_merchants()


@pytest.mark.parametrize("row", demo_rows(), ids=lambda row: row["order_id"])
def test_demo_case(row, merchants):
    order_id = row["order_id"]
    merchant_id = row["merchant_id"]
    assert merchants[order_id] == merchant_id

    forecast = engine_result("forecast", order_id, merchant_id, "DEV-06")
    check_fields(forecast, row["forecast"])

    actual = engine_result("case", order_id, merchant_id, "DEV-07/DEV-12")
    check_fields(actual, row["case"])

    def action_keys(actions):
        return Counter(tuple(action[field] for field in ACTION_FIELDS) for action in actions)

    assert action_keys(actual["actions"]) == action_keys(row["actions"])
    evidence = set(actual["evidence_ids"])
    assert not (set(row["must_cite"]) - evidence), "Thiếu bằng chứng bắt buộc"
    assert not (set(row["must_not_cite"]) & evidence), "Có bằng chứng bị cấm"
