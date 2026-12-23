"""REC-01: luật gợi ý kênh (unit, không cần dữ liệu) + 3 merchant của plan (cần dữ liệu)."""

from __future__ import annotations

from collections import Counter

import pytest

from mra.recommend.channels import recommend


def _facts(orders, methods, codes=(), fee=None, gateway_fee=None):
    return {
        "orders": orders,
        "methods": Counter(methods),
        "codes": Counter(codes),
        "kpi": {"effective_fee_pct": {"value": fee}, "gateway_fee_pct": {"value": gateway_fee}},
    }


def test_cod_heavy_channel_gets_prepaid_qr():
    [rec] = recommend({"WEB": _facts(10, {"COD": 3, "CARD": 7})})
    assert (rec["action"], rec["option_rank"]) == ("add", 1)
    assert rec["vpbank_option"]["service"].startswith("MerchantQR")
    assert rec["vpbank_option"]["fee_source"]["url"].startswith("https://www.vpbank.com.vn/")
    assert "3/10" in rec["reason_vi"]


def test_channel_without_problems_is_kept_and_compared():
    recs = recommend({
        "WEB": _facts(10, {"COD": 1, "CARD": 9}),
        "POS": _facts(10, {"CARD": 10}, fee=0.77),
    })
    assert [r["action"] for r in recs] == ["keep", "keep"]
    assert "Giữ nguyên" in recs[0]["reason_vi"] and "0,77%" in recs[0]["reason_vi"]
    assert recs[0]["vpbank_option"]["service"].startswith("SoftPOS")
    assert "Chỉ đáng đổi khi" in recs[0]["vpbank_option"]["condition"]


def test_channel_without_problems_ranks_last():
    recs = recommend({
        "POS": _facts(10, {"CARD": 10}),
        "SFOOD": _facts(30, {"ESCROW": 30}),
    })
    assert [r["channel"] for r in recs] == ["SFOOD", "POS"]


def test_late_cod_always_counts_even_when_share_is_low():
    [rec] = recommend({"WEB": _facts(10, {"COD": 1, "CARD": 9}, {"COD_NOT_REMITTED": 1})})
    assert "chưa nộp" in rec["reason_vi"]


def test_marketplace_is_kept_and_vpbank_is_only_compared():
    [rec] = recommend({"SHOPEE": _facts(5, {"ESCROW": 5}, {"PAYOUT_NETTING": 1}, fee=9.97)})
    assert rec["action"] == "keep"
    assert "không thu được đơn đặt trong sàn" in rec["vpbank_option"]["comparison"]
    assert "9,97%" in rec["reason_vi"]


def test_one_gateway_error_does_not_mean_switch():
    one = recommend({"WEB": _facts(10, {"CARD": 10}, {"DUPLICATE_CAPTURE": 1})})
    two = recommend({"WEB": _facts(10, {"CARD": 10}, {"DUPLICATE_CAPTURE": 2})})
    assert [r["action"] for r in one] == ["keep"]
    assert [r["action"] for r in two] == ["switch"]
    assert "EcomPay" in two[0]["vpbank_option"]["service"]


def test_gateway_card_quotes_the_gateway_fee_not_the_channel_fee():
    codes = {"DUPLICATE_CAPTURE": 1}
    [rec] = recommend({"WEB": _facts(10, {"CARD": 10}, codes, fee=2.56, gateway_fee=1.73)})
    assert "1,73%" in rec["reason_vi"] and "2,56%" not in rec["reason_vi"]
    assert "700.000 đ/tháng" in rec["vpbank_option"]["comparison"]


def test_pos_gateway_error_compares_with_softpos_not_web_gateway():
    [rec] = recommend({"POS": _facts(10, {"CARD": 10}, {"FALSE_PAYMENT_SUCCESS": 2})})
    assert rec["vpbank_option"]["service"].startswith("SoftPOS")


def test_unmatched_transfers_rank_before_marketplace():
    recs = recommend({
        "POS": _facts(10, {"TRANSFER": 4, "CASH": 6}, {"TRANSFER_UNMATCHED": 2}),
        "SFOOD": _facts(30, {"ESCROW": 30}, {"COMMISSION_NOT_ACCRUED": 3}),
    })
    assert [(r["channel"], r["option_rank"]) for r in recs] == [("POS", 1), ("SFOOD", 2)]


@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    from mra import api

    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


@pytest.mark.data
@pytest.mark.parametrize("merchant", ["MCH-018", "MCH-011", "MCH-005"])
def test_plan_merchants_get_a_vpbank_card(rapi, merchant):
    recs = rapi.channel_recommendations(merchant)
    assert all(r["vpbank_option"] for r in recs)
    orders = rapi.merchant_kpis(merchant)["by_channel"]
    assert {r["channel"] for r in recs} == set(orders)  # kênh nào cũng có lời khuyên
    assert [r["option_rank"] for r in recs] == list(range(1, len(recs) + 1))
    assert all(r["merchant_id"] == merchant for r in recs)


@pytest.mark.data
@pytest.mark.parametrize(("merchant", "fee"), [("MCH-018", (61_405, 3_559_000)),
                                               ("MCH-011", (152_531, 10_175_000))])
def test_gateway_fee_counts_only_gateway_payments(rapi, merchant, fee):
    m = rapi.merchant_kpis(merchant)["by_channel"]["WEB"]["gateway_fee_pct"]
    assert (m["numerator"], m["denominator"]) == fee


@pytest.mark.data
def test_mch005_unmatched_transfer_comes_first(rapi):
    first = rapi.channel_recommendations("MCH-005")[0]
    assert (first["channel"], first["action"]) == ("POS", "add")
    assert "2 khoản tiền đã về" in first["reason_vi"]
