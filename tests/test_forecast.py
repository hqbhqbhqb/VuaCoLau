"""DEV-06: forecast net hợp đồng + ngày payout.

Số kỳ vọng lấy từ bảng ví dụ 03 §4, oracle QA (demo_cases / edge_cases của Hiếu) và
``practice_t2_payouts.csv`` của BTC — không lấy từ output của code.
"""

import csv
import time
from datetime import date

import pytest

from mra import api, cli, loader
from mra.contracts import Contract
from mra.forecast import (
    check_practice,
    contract_money,
    forecast_all,
    practice_path,
    read_practice,
)
from mra.linking import build_links
from mra.types import ScopeError


# ---------------------------------------------------------------------------
# Công thức tiền (không cần dữ liệu)
# ---------------------------------------------------------------------------
def test_contract_money_follows_appendix_a():
    order = {
        "seller_basis_vnd": 495000,
        "discount_platform_vnd": 0,
        "shipping_customer_vnd": 20000,
        "shipping_merchant_vnd": 20000,
    }
    contract = Contract(
        contract_id="C",
        merchant_id="M",
        rail_code="GRAB",
        provider_code="GRABFOOD",
        method_code="ESCROW",
        effective_from=date(2026, 1, 1),
        effective_to=None,
        percent_bps=0,
        fixed_fee_vnd=2500,
        commission_bps=500,
        payment_fee_bps=100,
        withholding_bps=150,
        sla_business_days=7,
        cutoff_hour=17,
    )
    money = contract_money(order, contract, 515000)
    assert money.processing_fee_vnd == 2500 + 5150
    assert money.commission_vnd == 24750
    assert money.withholding_vnd == 7425
    assert money.net_vnd == 495000 + 20000 - 7650 - 24750 - 7425 - 20000


# ---------------------------------------------------------------------------
# Dữ liệu thật
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def ds(db_path):
    return loader.load(db_path)


@pytest.fixture(scope="module")
def forecasts(ds):
    return forecast_all(ds, build_links(ds))


EXAMPLES = [
    # (đơn, net, ngày payout, hết ân hạn) — 03 §4 + oracle QA-01/QA-04
    ("ORD-00047", 418460, date(2026, 9, 14), date(2026, 9, 15)),  # COD, đặt đúng ngày lễ
    ("ORD-02186", 120990, date(2026, 12, 2), date(2026, 12, 3)),  # COD, đặt thứ Bảy 18:58
    ("ORD-00373", 922807, date(2026, 9, 15), date(2026, 9, 16)),  # VNPAY 88 bps, lần thu đầu
    ("ORD-01193", 403512, date(2026, 10, 15), date(2026, 10, 16)),  # MoMo 14/10 vẫn 110 bps
    ("ORD-00049", 123507, date(2026, 9, 7), date(2026, 9, 8)),  # thẻ khớp tuyến quốc tế
    ("ORD-02304", 387000, date(2026, 12, 1), date(2026, 12, 2)),  # chuyển khoản sau 15h, SLA 0
    ("ORD-00029", 52765, date(2026, 9, 14), date(2026, 9, 15)),  # GrabFood: hoa hồng + khấu trừ
    ("ORD-00782", 68393, date(2026, 10, 1), date(2026, 10, 2)),  # hoàn tất 17:00:31
    ("ORD-01483", 1889230, date(2026, 10, 27), date(2026, 10, 28)),  # đơn B của xung đột mapping
]


@pytest.mark.data
@pytest.mark.parametrize(("order_id", "net", "payout", "grace"), EXAMPLES, ids=lambda v: str(v))
def test_worked_examples(forecasts, order_id, net, payout, grace):
    fc = forecasts[order_id]
    assert fc.contractual_net_vnd == net
    assert fc.expected_payout_date == payout
    assert fc.grace_end_date == grace
    assert not fc.rail_unresolved


@pytest.mark.data
def test_card_rail_resolved_by_fee(forecasts):
    assert forecasts["ORD-00049"].rail == "CARD_INT"


@pytest.mark.data
def test_unresolved_card_keeps_date_but_not_net(forecasts):
    fc = forecasts["ORD-00223"]
    assert fc.rail_unresolved
    assert fc.contractual_net_vnd is None
    assert fc.expected_payout_date == date(2026, 9, 11)
    assert fc.reference_net_vnd == 280966  # 286.000 − phí nội địa 5.034 (CARD_DOM)


@pytest.mark.data
def test_held_payment_has_reference_only(forecasts):
    fc = forecasts["ORD-00380"]  # QA-04 E19: held, tham chiếu 61.000 − 671
    assert (fc.contractual_net_vnd, fc.expected_payout_date, fc.grace_end_date) == (None,) * 3
    assert fc.reference_net_vnd == 60329
    assert fc.reference_payout_date is not None


@pytest.mark.data
def test_partial_payment_has_no_forecast(forecasts):
    fc = forecasts["ORD-00060"]  # QA-04 E18
    assert (fc.contractual_net_vnd, fc.expected_payout_date) == (None, None)
    assert fc.reference_net_vnd is not None


@pytest.mark.data
@pytest.mark.parametrize("order_id", ["ORD-01482", "ORD-01236", "ORD-00408", "ORD-00010"])
def test_orders_without_successful_capture_are_blank(forecasts, order_id):
    fc = forecasts[order_id]  # phía A của xung đột mapping + OMS báo paid không có payment
    assert (fc.contractual_net_vnd, fc.expected_payout_date, fc.grace_end_date) == (None,) * 3


@pytest.mark.data
def test_practice_set_50_of_50(forecasts):
    path = practice_path()
    if not path.is_file():
        pytest.skip("Thiếu practice_t2_payouts.csv (chạy make setup)")
    matched, total, mismatches = check_practice(forecasts, read_practice(path))
    assert (matched, total) == (50, 50), mismatches


@pytest.mark.data
def test_every_order_has_a_forecast_and_money_is_int(forecasts):
    assert len(forecasts) == 2400
    for fc in forecasts.values():
        for value in (fc.contractual_net_vnd, fc.reference_net_vnd, fc.processing_fee_vnd):
            assert value is None or type(value) is int
        if fc.contractual_net_vnd is not None:
            assert fc.expected_payout_date is not None


@pytest.mark.data
def test_shuffled_rows_give_identical_forecasts(ds, forecasts):
    shuffled = ds.replace(
        **{
            name: ds.table(name).sample(frac=1, random_state=1)
            for name in ("sales_orders", "payments", "merchant_provider_contracts",
                         "settlement_lines", "sla_policies")
        }
    )
    assert forecast_all(shuffled, build_links(shuffled)) == forecasts


# ---------------------------------------------------------------------------
# Facade + CLI
# ---------------------------------------------------------------------------
@pytest.fixture()
def live_api(db_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    api.reset()
    yield api
    api.reset()


@pytest.mark.data
def test_api_forecast_returns_plain_dict(live_api):
    result = live_api.forecast("ORD-00047", "MCH-018")
    assert result["contractual_net_vnd"] == 418460
    assert result["expected_payout_date"] == "2026-09-14"
    assert result["grace_end_date"] == "2026-09-15"
    assert result["rail_unresolved"] is False
    assert result["reference_net_vnd"] is None
    assert live_api.forecast("ORD-00223", merchant_id="MCH-028")["reference_net_vnd"] == 280966


@pytest.mark.data
def test_api_forecast_rejects_other_merchant(live_api):
    with pytest.raises(ScopeError):
        live_api.forecast("ORD-00373", "MCH-018")  # đơn của MCH-011
    with pytest.raises(ScopeError):
        live_api.forecast("ORD-99999", "MCH-018")  # không tồn tại: cùng một lỗi


@pytest.mark.data
def test_cli_forecast_check_practice(db_path, tmp_path, capsys):
    if not practice_path().exists():
        pytest.skip("Thiếu practice_t2_payouts.csv (chạy make setup)")
    out = tmp_path / "forecast.csv"
    started = time.perf_counter()
    status = cli.main(["--db", str(db_path), "forecast", "--check-practice", "--out", str(out)])
    elapsed = time.perf_counter() - started
    printed = capsys.readouterr().out
    assert status == 0
    assert "practice match: 50/50" in printed
    assert elapsed < 10
    with out.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 2400
    assert list(rows[0]) == ["order_id", "contractual_net_vnd", "expected_payout_date"]
