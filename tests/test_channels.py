"""REC-01: luật gợi ý kênh (unit, không cần dữ liệu) + 3 merchant của plan (cần dữ liệu)."""

from __future__ import annotations

from collections import Counter

import pytest

from mra.recommend.channels import recommend


def _facts(orders, methods, codes=(), fee=None):
    return {
        "orders": orders,
        "methods": Counter(methods),
        "codes": Counter(codes),
        "kpi": {"effective_fee_pct": {"value": fee}},
    }


def test_cod_heavy_channel_gets_prepaid_qr():
    [rec] = recommend({"WEB": _facts(10, {"COD": 3, "CARD": 7})})
    assert (rec["action"], rec["option_rank"]) == ("add", 1)
    assert rec["vpbank_option"]["service"].startswith("MerchantQR")
    assert rec["vpbank_option"]["fee_source"]["url"].startswith("https://www.vpbank.com.vn/")
    assert "3/10" in rec["reason_vi"]


def test_little_cod_without_late_cases_gets_nothing():
    assert recommend({"WEB": _facts(10, {"COD": 1, "CARD": 9})}) == []


def test_late_cod_always_counts_even_when_share_is_low():
    [rec] = recommend({"WEB": _facts(10, {"COD": 1, "CARD": 9}, {"COD_NOT_REMITTED": 1})})
    assert "chưa nộp" in rec["reason_vi"]


def test_marketplace_is_kept_without_a_vpbank_card():
    [rec] = recommend({"SHOPEE": _facts(5, {"ESCROW": 5}, {"PAYOUT_NETTING": 1}, fee=9.97)})
    assert (rec["action"], rec["vpbank_option"]) == ("keep", None)
    assert "9,97%" in rec["reason_vi"]


def test_one_gateway_error_does_not_mean_switch():
    one = recommend({"WEB": _facts(10, {"CARD": 10}, {"DUPLICATE_CAPTURE": 1})})
    two = recommend({"WEB": _facts(10, {"CARD": 10}, {"DUPLICATE_CAPTURE": 2})})
    assert [r["action"] for r in one] == ["keep"]
    assert [r["action"] for r in two] == ["switch"]
    assert "EcomPay" in two[0]["vpbank_option"]["service"]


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
    assert any(r["vpbank_option"] for r in recs)
    assert [r["option_rank"] for r in recs] == list(range(1, len(recs) + 1))
    assert all(r["merchant_id"] == merchant for r in recs)


@pytest.mark.data
def test_mch005_unmatched_transfer_comes_first(rapi):
    first = rapi.channel_recommendations("MCH-005")[0]
    assert (first["channel"], first["action"]) == ("POS", "add")
    assert "2 khoản tiền đã về" in first["reason_vi"]
