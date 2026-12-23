"""EXT-06: tóm tắt AI cho chủ shop chỉ hiện khi số tiền, mã đơn và từ ngữ qua kiểm tra."""

import json
import unicodedata
from unittest.mock import Mock

import pytest

from mra import api, config
from mra.ai import cache, owner_summary
from mra.ai import config as ai_config
from mra.governance.masking import Directory, directory_for, find_leaks, fold
from mra.store import Store
from mra.types import ScopeError

FACTS = {
    "merchant_id": "SHOP-1",
    "as_of": "2026-11-30",
    "order_count": 60,
    "customer_money_count": 1,
    "customer_money_vnd": 250000,
    "at_risk_count": 2,
    "at_risk_vnd": 1387000,
    "in_transit_count": 3,
    "in_transit_vnd": 920000,
    "books_to_fix_count": 1,
    "matched_count": 50,
    "unclassified_count": 0,
    "refund_proposed_vnd": 260000,
    "settled_sales_vnd": 9172000,
    "bank_sales_credits_vnd": None,
    "top_actions": [
        {
            "order_id": "ORD-00373",
            "primary_name": "Khách bị trừ tiền hai lần",
            "priority": "P1",
            "exposure_vnd": -250000,
            "in_transit_vnd": 0,
            "days_overdue": 0,
            "next_check_date": None,
            "needs_review": False,
            "refund_proposed_vnd": 260000,
        }
    ],
}
GOOD = {
    "title_vi": "Đề xuất hoàn 260.000 đ cho khách",
    "summary_vi": "Shop đang giữ thừa 250.000 đ của khách ở đơn ORD-00373. "
    "Còn 920.000 đ đang về trong hạn.",
    "first_step_vi": "Bạn mở đơn ORD-00373 và gửi đề xuất hoàn tiền để người có thẩm quyền duyệt.",
}


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({}, None),
        ({"summary_vi": "Shop đang giữ thừa 251.000 đ của khách."}, "S1"),
        ({"summary_vi": "Có 9 triệu đồng rủi ro."}, "S1"),
        ({"first_step_vi": "Lộc đã hoàn tiền cho khách."}, "S2"),
        ({"first_step_vi": "Shop vừa trả lại tiền cho khách."}, "S2"),
        ({"summary_vi": "Khách Tên Người Mua đang chờ."}, "S3"),
        ({"summary_vi": "Tiền đang về, chưa mất đồng nào."}, "S4"),
        ({"first_step_vi": "Bạn mở đơn ORD-09999 trước nhé."}, "S5"),
        ({"first_step_vi": "Mỗi đề xuất cần 2 người có thẩm quyền duyệt."}, "S6"),
        ({"first_step_vi": "Việc sửa sổ cần hai người duyệt."}, "S6"),
        ({"first_step_vi": "Hoàn tiền thành công."}, "S2"),
        ({"title_vi": "Việc hôm nay cần", "summary_vi": "Hoàn tiền thành công."}, "S2"),
        ({"first_step_vi": unicodedata.normalize("NFD", "Hoàn tiền thành công.")}, "S2"),
        ({"first_step_vi": "Cần hai chữ ký duyệt."}, "S6"),
        ({"first_step_vi": "Đề xuất cần duyệt hai cấp."}, "S6"),
        # 2 là số đơn (at_risk_count), không phải số tiền.
        ({"summary_vi": "Cần hoàn 2 đ."}, "S1"),
        ({"summary_vi": "Có 2 đơn rủi ro trong 60 đơn."}, None),
        ({"summary_vi": "Có 260.000 đơn rủi ro."}, "S1"),
        ({"summary_vi": "Có 7 đơn rủi ro."}, "S1"),
        ({"first_step_vi": "Bạn mở đơn ord-09999 trước nhé."}, "S5"),
        ({"first_step_vi": "Bạn mở đơn ORD\u201109999 trước nhé."}, "S5"),
        ({"first_step_vi": "Bạn mở đơn ord-00373 trước nhé."}, None),
    ],
)
def test_check_blocks_each_kind_of_bad_text(change, code):
    directory = Directory(people=frozenset({fold("Tên Người Mua")}))
    found = owner_summary.check({**GOOD, **change}, FACTS, directory)
    assert found == (() if code is None else (code,))


def _sdk(output):
    sdk = Mock()

    def parse(**args):
        assert json.loads(args["messages"][-1]["content"]) == FACTS
        raw = Mock()
        raw.json.return_value = {
            "id": "message-test",
            "role": "assistant",
            "type": "message",
            "content": [],
            "stop_reason": "end_turn",
            "model": ai_config.MODEL,
            "usage": {"input_tokens": 50, "output_tokens": 30},
        }
        raw.parse.return_value.parsed_output = owner_summary.OwnerSummary.model_validate(output)
        return raw

    sdk.beta.messages.with_raw_response.parse.side_effect = parse
    return sdk


@pytest.fixture
def offline(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "AI_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(owner_summary, "facts", lambda merchant: FACTS)
    monkeypatch.setattr(owner_summary, "directory_for", lambda _: Directory())
    monkeypatch.setattr(api, "require_merchant", lambda merchant: merchant)
    monkeypatch.setattr(api, "dataset", lambda: object())
    return Store(tmp_path / "results.sqlite")


def test_live_result_is_cached_and_read_back_without_network(offline, monkeypatch):
    result, violations, cost, error = owner_summary.generate(
        "SHOP-1", client=_sdk(GOOD), store=offline
    )
    assert (result, violations, error) == (GOOD, (), None) and cost > 0
    monkeypatch.setattr(ai_config, "make_client", Mock(side_effect=AssertionError("network")))
    monkeypatch.setenv("AI_MODE", "cache")
    assert owner_summary.summary("SHOP-1") == GOOD
    monkeypatch.setenv("AI_MODE", "off")
    assert owner_summary.summary("SHOP-1") is None
    assert cache.main(["--check", "--directory", str(config.AI_CACHE_DIR)]) == 0


def test_blocked_text_is_never_cached_or_shown(offline, monkeypatch):
    bad = {**GOOD, "first_step_vi": "Lộc đã chuyển tiền cho khách."}
    result, violations, _, error = owner_summary.generate("SHOP-1", client=_sdk(bad), store=offline)
    assert (result, violations, error) == (None, ("S2",), "guardrail")
    monkeypatch.setenv("AI_MODE", "cache")
    assert owner_summary.summary("SHOP-1") is None
    with offline.connect() as connection:
        assert connection.execute("SELECT error FROM ai_runs").fetchone()[0] == "guardrail"


@pytest.mark.data
def test_facts_stay_inside_one_merchant_without_customer_data(db_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", db_path)
    api.reset()
    try:
        data = owner_summary.facts("MCH-018")
        assert data["merchant_id"] == "MCH-018"
        for row in data["top_actions"]:
            api.require_order(row["order_id"], "MCH-018")
            assert "max_required_approvals" not in row  # số cả ca, AI từng đọc nhầm
        assert not find_leaks(data, directory_for(api.dataset()))
        with pytest.raises(ScopeError):
            owner_summary.facts("MCH-999")
    finally:
        api.reset()


@pytest.mark.data
@pytest.mark.parametrize(
    ("merchant_id", "held", "refund"),
    [("MCH-011", 1_720_047, 1_854_000), ("MCH-018", 0, 0), ("MCH-005", 0, 0)],
)
def test_saved_summary_loads_and_never_calls_held_money_the_refund(
    db_path, monkeypatch, merchant_id, held, refund
):
    monkeypatch.setattr(config, "DB_PATH", db_path)
    monkeypatch.setenv("AI_MODE", "cache")
    monkeypatch.setattr(ai_config, "make_client", Mock(side_effect=AssertionError("network")))
    api.reset()
    try:
        data = owner_summary.facts(merchant_id)
        assert (data["customer_money_vnd"], data["refund_proposed_vnd"]) == (held, refund)
        saved = owner_summary.summary(merchant_id)
        assert saved is not None
        assert "cần trả lại" not in str(saved)
        if refund:
            assert "hoàn 1.854.000 đ" in saved["title_vi"]
    finally:
        api.reset()
