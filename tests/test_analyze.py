"""UI-02 · KPI của hai kênh giả lập và đối chiếu dữ liệu H4B khi có."""

import json
from dataclasses import replace
from datetime import date, datetime

import pandas as pd
import pytest

from mra import config, loader, pipeline
from mra.analyze import bank_signals, merchant_kpis
from mra.evaluate.classifier import aging_bucket
from mra.types import CaseResult, ScopeError


def _case(oid, code="NONE", exposure=0, days=None):
    return CaseResult(
        case_id=f"case-{oid}",
        merchant_id="A",
        order_ids=(oid,),
        primary_code=code,
        secondary_codes=(),
        is_exception=code not in ("NONE", "IN_TRANSIT"),
        loss_stage="none",
        exposure_vnd=exposure,
        owner_team=None,
        priority="P6",
        days_overdue=days,
        aging_bucket=aging_bucket(days),
        next_check_date=None,
        evidence_ids=(),
        actions=[],
    )


@pytest.fixture
def sample():
    # Ba báo có sau 1, 2, 9 ngày làm việc. Hai đơn cuối có lịch trả 02 và 03/12.
    rows = [
        ("x", "WEB", "09-01", "09-03", 100_000),
        ("y", "WEB", "09-04", "09-08", 200_000),
        ("z", "POS", "09-01", "09-15", 700_000),
        ("a", "POS", "12-01", None, 400_000),
        ("b", "APP", "12-02", None, 500_000),
    ]
    tables = {name: [] for name in loader.TABLES}
    tables["merchants"] = [
        dict(merchant_id=m, bank_name="BANK", bank_account_name=m) for m in ["A", "B"]
    ]
    base = dict(merchant_id="A", provider_code="P")
    tables["merchant_provider_contracts"] = [
        dict(
            **base,
            method_code="TRANSFER",
            contract_id="C",
            rail_code="TRANSFER",
            effective_from=date(2026, 1, 1),
            effective_to=None,
            percent_bps=0,
            fixed_fee_vnd=0,
            commission_bps=0,
            payment_fee_bps=0,
            withholding_bps=0,
            sla_business_days=1,
            cutoff_hour=24,
        )
    ]
    for oid, channel, start, end, amount in rows:
        tables["sales_orders"].append(
            dict(
                merchant_id="A",
                order_id=oid,
                channel_code=channel,
                channel_order_ref=oid,
                customer_payable_vnd=amount,
                seller_basis_vnd=amount,
                discount_platform_vnd=0,
                shipping_customer_vnd=0,
                shipping_merchant_vnd=0,
            )
        )
        tables["payments"].append(
            dict(
                **base,
                order_id=oid,
                payment_id=oid,
                provider_txn_id=oid,
                method_code="TRANSFER",
                completed_at=datetime.fromisoformat("2026-" + start),
                amount_vnd=amount,
                status="success",
            )
        )
        if not end:
            continue
        booking = date.fromisoformat("2026-" + end)
        tables["settlements"].append(
            dict(
                **base,
                settlement_id=oid,
                bank_reference=oid,
                status="paid",
                settlement_date=booking,
            )
        )
        lines = {"sale": amount}
        if oid == "x":
            lines.update(
                payment_fee=-1000,
                commission=-2000,
                penalty=-3000,
                withholding=-4000,
                shipping_fee=-5000,
                refund=-6000,
                platform_subsidy=7000,
            )
        for kind, value in lines.items():
            tables["settlement_lines"].append(
                dict(
                    **base,
                    line_id=oid + kind,
                    settlement_id=oid,
                    provider_txn_id=oid,
                    channel_order_ref=oid,
                    line_type=kind,
                    amount_vnd=value,
                )
            )
        tables["bank_statement"].append(
            dict(
                merchant_id="A",
                statement_line_id=oid,
                end_to_end_id=oid,
                booking_date=booking,
                amount_vnd=sum(lines.values()),
            )
        )
    # Cùng mã đối soát ở cửa hàng khác không được làm thay đổi báo có của A.
    tables["bank_statement"].append(
        dict(
            merchant_id="B",
            statement_line_id="other",
            end_to_end_id="x",
            booking_date=date(2026, 9, 3),
            amount_vnd=999_999,
        )
    )
    ds = loader.Dataset(**{k: pd.DataFrame(v) for k, v in tables.items()})
    cases = [
        _case("x", "FEE_OVERCHARGE", 10, 7),
        _case("y"),
        _case("z"),
        _case("a", "DUPLICATE_CAPTURE", -6),
        _case("b", "IN_TRANSIT", days=0),
    ]
    return ds, cases


def test_match_rate_uses_due_orders_including_cutoff_day(sample):
    k = merchant_kpis(*sample, "A")
    rate = k["overall"]["match_rate"]
    assert (rate["numerator"], rate["denominator"], rate["value"]) == (2, 4, 50)
    assert k["overall"]["unresolved_cases"]["value"] == 2
    assert k["overall"]["open_exposure_positive_vnd"]["value"] == 10
    assert k["overall"]["open_exposure_negative_vnd"]["value"] == -6


def test_rates_use_settled_sales_not_average_of_channel_rates(sample):
    k = merchant_kpis(*sample, "A")
    total = k["overall"]
    assert total["settled_sales_vnd"]["value"] == 1_000_000
    assert total["fees_vnd"]["value"] == 3000
    assert total["effective_fee_pct"]["value"] == 0.3
    assert total["deductions_vnd"]["value"] == 15_000
    assert total["deduction_pct"]["value"] == 1.5
    assert k["by_channel"]["WEB"]["effective_fee_pct"]["value"] == 1
    # Refund và trợ giá ảnh hưởng báo có, không phải phí.
    assert k["bank"]["sales_credits_vnd"]["value"] == 986_000


def test_business_day_median_excludes_holiday_and_weekend(sample):
    k = merchant_kpis(*sample, "A")
    speed = k["overall"]["settlement_speed_days"]
    assert (speed["value"], speed["denominator"]) == (2, 3)
    assert k["by_channel"]["WEB"]["settlement_speed_days"]["value"] == 1.5
    assert k["by_channel"]["POS"]["settlement_speed_days"]["value"] == 9


def test_missing_data_is_not_zero(sample):
    k = merchant_kpis(*sample, "A")["by_channel"]
    for key in ("match_rate", "effective_fee_pct", "settlement_speed_days", "deductions_vnd"):
        missing = k["APP"][key]
        assert missing["value"] is None
        assert missing["status"] == "missing_data" and missing["reason"]
    assert k["POS"]["effective_fee_pct"]["value"] == 0
    assert k["POS"]["effective_fee_pct"]["status"] == "available"
    assert k["APP"]["unresolved_cases"]["value"] == 0
    assert k["APP"]["exception_rate"]["value"] == 0


def test_exception_rate_requires_classification_of_every_order(sample):
    ds, cases = sample
    k = merchant_kpis(ds, cases[1:], "A")["by_channel"]["WEB"]
    assert k["exception_rate"]["status"] == "missing_data"
    assert k["exception_rate"]["value"] is None
    assert k["order_share"]["value"] == 40


def test_missing_evidence_does_not_invent_credits(sample):
    ds, cases = sample
    bank = ds.bank_statement.copy()
    bank.loc[bank.merchant_id == "A", "booking_date"] = date(2026, 12, 3)
    k = merchant_kpis(ds.replace(bank_statement=bank), cases, "A")
    assert k["bank"]["sales_credits_vnd"]["value"] is None
    assert k["overall"]["settlement_speed_days"]["value"] is None
    assert k["overall"]["fees_vnd"]["value"] == 3000


def test_future_batches_are_not_zero_cost_periods(sample):
    ds, cases = sample
    later = ds.settlements.assign(settlement_date=date(2026, 12, 3))
    total = merchant_kpis(ds.replace(settlements=later), cases, "A")["overall"]
    for key in ("period_adjustments_vnd", "deductions_vnd", "settlement_speed_days"):
        assert total[key]["value"] is None
        assert total[key]["status"] == "missing_data"


def test_zero_sales_has_no_rate(sample):
    ds, cases = sample
    lines = ds.settlement_lines.copy()
    lines.loc[lines.line_type == "sale", "amount_vnd"] = 0
    total = merchant_kpis(ds.replace(settlement_lines=lines), cases, "A")["overall"]
    assert total["settled_sales_vnd"]["value"] == 0
    assert total["effective_fee_pct"]["denominator"] == 0
    assert total["effective_fee_pct"]["value"] is None
    assert total["deduction_pct"]["status"] == "missing_data"


def test_case_count_and_order_exposure_are_different_grains(sample):
    ds, cases = sample
    pair = replace(
        _case("x", "ORDER_MAPPING_ERROR", 70),
        order_ids=("x", "y"),
        order_exposures={"x": 70, "y": 0},
    )
    k = merchant_kpis(ds, [pair, pair, *cases[2:]], "A")["by_channel"]["WEB"]
    assert k["unresolved_cases"]["value"] == 1
    assert k["exception_rate"]["numerator"] == k["exception_rate"]["denominator"] == 2
    assert k["exception_rate"]["value"] == 100
    assert k["order_share"]["value"] == 40
    assert k["match_rate"]["denominator"] == 2
    assert k["open_exposure_positive_vnd"]["value"] == 70


def test_age_buckets_and_no_deadline(sample):
    ds, _ = sample
    cases = [
        _case(oid, "FEE_OVERCHARGE", 1, days)
        for oid, days in zip("xyzab", [0, 7, 30, 31, None], strict=True)
    ]
    ages = merchant_kpis(ds, cases, "A")["overall"]["ageing"]
    assert {k: v["value"] for k, v in ages.items()} == {
        "trong_han": 1,
        "1-7": 1,
        "8-30": 1,
        ">30": 1,
        "-": 1,
    }


def test_scope_and_input_order(sample):
    ds, cases = sample
    other = replace(_case("x", "FEE_OVERCHARGE", 99999), merchant_id="B")
    assert merchant_kpis(ds, [other, *reversed(cases)], "A") == merchant_kpis(ds, cases, "A")
    shuffled = ds.replace(
        settlement_lines=ds.settlement_lines.iloc[::-1],
        payments=ds.payments.iloc[::-1],
        sales_orders=ds.sales_orders.iloc[::-1],
        bank_statement=ds.bank_statement.iloc[::-1],
    )
    by_id = {case.case_id: case for case in reversed(cases)}
    assert merchant_kpis(shuffled, by_id, "A") == merchant_kpis(ds, cases, "A")
    with pytest.raises(ScopeError):
        merchant_kpis(ds, cases, "unknown")
    with pytest.raises(ScopeError):
        merchant_kpis(ds, [_case("foreign")], "A")


def test_partial_classification_and_tooltips(sample):
    ds, cases = sample
    k = merchant_kpis(ds, cases[:-1], "A")
    assert k["overall"]["unresolved_cases"]["value"] is None
    assert k["by_channel"]["WEB"]["unresolved_cases"]["value"] == 1
    json.dumps(k, allow_nan=False)
    for group in (k["bank"], k["overall"], *k["by_channel"].values()):
        for key, metric in group.items():
            for m in metric.values() if key == "ageing" else [metric]:
                assert m["formula"] and m["unit"]
                assert {"value", "numerator", "denominator", "status", "reason"} <= m.keys()


def _with_bank_records(ds):
    """A có hoàn tiền, ghi nợ thẻ, tiền chủ nạp, tiền lạ, payment gắn nhầm đơn; B có số rất lớn."""
    contracts = ds.records("merchant_provider_contracts")
    card = {**contracts[0], "method_code": "CARD", "provider_code": "CARDCO", "contract_id": "C2"}
    refunds = [
        dict(refund_id="r1", order_id="x", merchant_id="A", status="completed", amount_vnd=50_000),
        dict(refund_id="r2", order_id="y", merchant_id="A", status="failed", amount_vnd=70_000),
        dict(refund_id="r3", order_id="z", merchant_id="B", status="completed", amount_vnd=999),
    ]
    lines = [
        ("A", "A", 5_000_000, "11-02"),  # chính chủ A nạp
        ("A", "Người lạ", 300_000, "11-03"),  # không rõ nguồn
        ("A", "CARDCO", -150_000, "11-04"),  # ghi nợ tranh chấp thẻ
        ("A", "BANK", 1_000, "11-30"),  # lãi, không phải tín hiệu
        ("A", "A", 7, "12-03"),  # sau ngày chốt
        ("B", "B", 80_000_000, "11-02"),
        ("B", "Người lạ", 1, "11-03"),
    ]
    bank = pd.DataFrame(
        [
            dict(
                merchant_id=m,
                statement_line_id=f"s{i}",
                counterparty=party,
                end_to_end_id=None,
                booking_date=date.fromisoformat("2026-" + day),
                amount_vnd=amount,
            )
            for i, (m, party, amount, day) in enumerate(lines)
        ]
    )
    # OMS gắn payment m vào đơn a, mã cổng lại thuộc đơn b.
    moved = dict(
        merchant_id="A",
        provider_code="P",
        order_id="a",
        provider_order_ref="b",
        payment_id="m",
        provider_txn_id="m",
        method_code="TRANSFER",
        completed_at=datetime(2026, 12, 1),
        amount_vnd=123_000,
        status="success",
    )
    return ds.replace(
        merchant_provider_contracts=pd.DataFrame([*contracts, card]),
        refunds=pd.DataFrame(refunds),
        bank_statement=pd.concat([ds.bank_statement, bank], ignore_index=True),
        payments=pd.concat([ds.payments, pd.DataFrame([moved])], ignore_index=True),
    )


def test_bank_signals_explain_each_number(sample):
    ds, cases = sample
    ds = _with_bank_records(ds)
    mapping = replace(_case("a", "ORDER_MAPPING_ERROR"), order_ids=("a", "b"), evidence_ids=("m",))
    out = bank_signals(ds, [mapping, *cases], "A")
    s = out["signals"]
    assert (s["refunds"]["value"], s["refunds"]["records"], s["refunds"]["amount_vnd"]) == (
        20,
        1,
        50_000,
    )
    assert (s["refunds"]["numerator"], s["refunds"]["denominator"]) == (1, 5)
    assert (s["chargebacks"]["value"], s["chargebacks"]["records"]) == (150_000, 1)
    assert (s["unmatched_payments"]["value"], s["unmatched_payments"]["records"]) == (123_000, 1)
    assert (s["owner_topups"]["value"], s["owner_topups"]["records"]) == (5_000_000, 1)
    assert (s["unknown_credits"]["value"], s["unknown_credits"]["records"]) == (300_000, 1)
    json.dumps(out, allow_nan=False)
    assert all(m["formula"] and m["source"] and m["status"] == "available" for m in s.values())
    # Chỉ ca của engine mới biến xung đột mapping thành tín hiệu.
    assert bank_signals(ds, cases, "A")["signals"]["unmatched_payments"]["records"] == 0


def test_bank_signals_never_show_another_merchant(sample):
    ds, cases = sample
    ds = _with_bank_records(ds)
    foreign = replace(_case("a", "ORDER_MAPPING_ERROR"), merchant_id="B", evidence_ids=("m",))
    a = bank_signals(ds, [foreign, *cases], "A")["signals"]
    assert a["unmatched_payments"]["value"] == 0
    assert a["owner_topups"]["value"] == 5_000_000
    b = bank_signals(ds, [], "B")["signals"]
    assert b["refunds"]["records"] == 0 and b["refunds"]["status"] == "missing_data"
    assert (b["owner_topups"]["value"], b["unknown_credits"]["value"]) == (80_000_000, 1_000_000)
    assert b["chargebacks"]["value"] == 0
    with pytest.raises(ScopeError):
        bank_signals(ds, cases, "unknown")


def test_bank_signals_without_statement_are_missing(sample):
    ds, cases = sample
    empty = ds.bank_statement.iloc[0:0]
    s = bank_signals(ds.replace(bank_statement=empty), cases, "A")["signals"]
    for key in ("chargebacks", "owner_topups", "unknown_credits"):
        assert s[key]["value"] is None and s[key]["status"] == "missing_data"


@pytest.fixture(scope="module")
def live():
    ds = loader.load(config.DB_PATH)
    return ds, pipeline.run(ds)


@pytest.mark.data
def test_owner_capital_is_not_sales(live):
    bank = merchant_kpis(*live, "MCH-018")["bank"]
    assert bank["owner_capital_vnd"]["value"] == 80_000_000
    assert bank["aml_flags"]["value"] == 1
    assert bank["interest_vnd"]["value"] == 235_000
    assert bank["sales_credits_vnd"]["value"] == 8_993_640


@pytest.mark.data
def test_period_costs_are_not_allocated_to_orders(live):
    k = merchant_kpis(*live, "MCH-011")
    assert k["overall"]["period_adjustments_vnd"]["value"] == -1_800_000
    assert k["overall"]["deductions_vnd"]["value"] == 4_001_781
    assert all("period_adjustments_vnd" not in ch for ch in k["by_channel"].values())


@pytest.mark.data
def test_all_channels_reconcile_with_pipeline(live):
    ds, run = live
    for merchant in ds.records("merchants"):
        mid = merchant["merchant_id"]
        k = merchant_kpis(ds, run, mid)
        total = k["overall"]
        cases = [c for c in run.cases if c.merchant_id == mid]
        orders = [o for o in run.orders if o.merchant_id == mid]
        assert total["unresolved_cases"]["value"] == sum(c.is_exception for c in cases)
        assert total["open_exposure_positive_vnd"]["value"] == sum(
            max(o.exposure_vnd, 0) for o in orders
        )
        assert total["open_exposure_negative_vnd"]["value"] == sum(
            min(o.exposure_vnd, 0) for o in orders
        )
        for key in (
            "order_count",
            "open_exposure_positive_vnd",
            "open_exposure_negative_vnd",
            "fees_vnd",
            "deductions_vnd",
            "settled_sales_vnd",
        ):
            assert total[key]["value"] == sum(
                ch[key]["value"] or 0 for ch in k["by_channel"].values()
            )
