"""UI-03 · Đối chiếu các số hiển thị ở trang Tổng quan."""

from collections import Counter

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


def test_bank_signals_reconcile_with_own_records_only():
    """EXT-05: mỗi bản ghi nguồn được đếm đúng một lần, cho đúng cửa hàng của nó."""
    kinds = {
        "chargebacks": {"chargeback_debit"},
        "owner_topups": {"owner_capital"},
        "unknown_credits": {"unapplied_credit", "unknown"},
    }
    totals = Counter()
    for merchant in api.merchant_ids():
        out = api.bank_signals(merchant)
        assert out["merchant_id"] == merchant and out["as_of"] == "2026-12-02"
        signals = out["signals"]
        own = api.bank_lines(merchant)
        for key, wanted in kinds.items():
            rows = [
                r
                for r in own
                if r["kind"] in wanted and (key == "chargebacks" or r["amount_vnd"] > 0)
            ]
            assert signals[key]["records"] == len(rows)
            assert signals[key]["value"] == abs(sum(r["amount_vnd"] for r in rows))
        mapping = [
            r for r in api.exception_queue(merchant) if r["primary_code"] == "ORDER_MAPPING_ERROR"
        ]
        assert bool(signals["unmatched_payments"]["records"]) == bool(mapping)
        for key, metric in signals.items():
            totals[key] += metric["records"]
    ds = api.dataset()
    assert totals["refunds"] == sum(r["status"] == "completed" for r in ds.records("refunds"))
    classes = Counter(line["kind"] for m in api.merchant_ids() for line in api.bank_lines(m))
    assert totals["chargebacks"] == classes["chargeback_debit"]
    assert totals["owner_topups"] == classes["owner_capital"]
    with pytest.raises(api.ScopeError):
        api.bank_signals("MCH-INVALID")
