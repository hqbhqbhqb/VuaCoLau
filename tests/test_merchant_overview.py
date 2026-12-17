"""UI-03 · Đối chiếu các số hiển thị ở trang Tổng quan."""

import pytest
from case_tips import case_tip

from mra import api

pytestmark = pytest.mark.data


@pytest.mark.parametrize(
    "merchant,cards,first",
    [
        ("MCH-018", (0, 1_853_890, 1, 1_511_869), "ORD-00710"),
        ("MCH-011", (1_720_047, 1_838_585, 3, 3_614_346), "ORD-00373"),
    ],
)
def test_dashboard_scope_and_priority(merchant, cards, first):
    summary = api.merchant_overview(merchant)
    kpis = api.merchant_kpis(merchant)
    queue = api.exception_queue(merchant, include_in_transit=True)
    assert all(row["merchant_id"] == merchant for row in queue)
    assert summary["as_of"] == kpis["as_of"]
    assert summary["merchant_id"] == kpis["merchant_id"] == merchant
    assert (
        summary["customer_money_vnd"],
        summary["at_risk_vnd"],
        summary["books_to_fix_count"],
        summary["in_transit_vnd"],
    ) == cards
    exceptions = [row for row in queue if row["is_exception"]]
    assert len(exceptions) == kpis["overall"]["unresolved_cases"]["value"]
    assert summary["top_actions"] == exceptions[:3]
    assert exceptions[0]["order_id"] == first


def test_separate_period_and_order_deductions():
    overall = api.merchant_kpis("MCH-011")["overall"]
    assert overall["period_adjustments_vnd"]["value"] == -1_800_000
    assert overall["adjustment_count"]["value"] == 2
    assert overall["penalty_count"]["value"] == 1
    assert overall["penalties_vnd"]["value"] == 15_000


def test_unknown_merchant():
    with pytest.raises(api.ScopeError):
        api.merchant_kpis("MCH-INVALID")


def test_case_tips_cover_the_queue():
    for merchant in api.merchant_ids():
        for row in api.exception_queue(merchant):
            assert case_tip(row), row["primary_code"]
    assert "chênh lệch sau phí" in case_tip(api.exception_queue("MCH-011")[0])
    assert "bằng chứng còn thiếu" in case_tip({"needs_review": True})
