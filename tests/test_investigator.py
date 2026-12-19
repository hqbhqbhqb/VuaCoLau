import json
from unittest.mock import Mock

import pytest

from mra import api, cli, config
from mra.ai import cache, investigator
from mra.ai import config as ai_config
from mra.ai.schemas import InvestigationResult
from mra.governance.masking import Directory
from mra.store import Store
from mra.types import ScopeError


def _output(pack):
    rule = pack["rule_result"]
    action = (rule["actions"] or [{"type": "wait", "owner_team": "none"}])[0]
    waiting = rule["primary_code"] in ("IN_TRANSIT", "NONE")
    record_id = pack["records"][0]["id"]
    return {
        "primary_root_cause": rule["primary_code"],
        "secondary_root_causes": [],
        "is_exception": rule["is_exception"],
        "loss_stage": rule["loss_stage"],
        "exposure_vnd": rule["exposure_vnd"],
        "customer_money_first": rule["customer_money_first"],
        "status": "wait" if waiting else "act",
        "reasoning_steps": [
            {"text_vi": "Đối chiếu bản ghi trong phiên.", "evidence_ids": [record_id]}
        ],
        "evidence_ids": [record_id],
        "proposed_action": {
            "type": "wait" if waiting else action["type"],
            "owner_team": "none" if waiting else action.get("owner_team", rule["owner_team"]),
            "recipient": "",
            "draft_text_vi": "Theo dõi ca theo kết quả đối soát.",
            "required_approvals": rule["required_approvals"],
            "next_check_date": rule["next_check_date"],
        },
        "confidence": "high",
        "questions_for_human": [],
        "evidence_requests": ["ledger"],
        "owner_summary_vi": "Xem lại kết quả đối soát của đơn và bằng chứng kèm theo.",
    }


def _sdk(make_output=_output, *, stop_reason="end_turn"):
    sdk = Mock()
    sdk.__enter__ = Mock(return_value=sdk)
    sdk.__exit__ = Mock(return_value=False)

    def parse(**args):
        pack = json.loads(args["messages"][-1]["content"])
        raw = Mock()
        raw.json.return_value = {
            "id": "message-test",
            "role": "assistant",
            "type": "message",
            "content": [],
            "stop_reason": stop_reason,
            "model": ai_config.MODEL,
            "usage": {"input_tokens": 90, "output_tokens": 20},
        }
        if stop_reason == "end_turn":
            raw.parse.return_value.parsed_output = InvestigationResult.model_validate(
                make_output(pack)
            )
        return raw

    sdk.beta.messages.with_raw_response.parse.side_effect = parse
    return sdk


@pytest.fixture
def demo_paths(db_path, monkeypatch, tmp_path):
    results = tmp_path / "results.sqlite"
    dest = tmp_path / "cache"
    monkeypatch.setattr(config, "DB_PATH", db_path)
    monkeypatch.setattr(config, "RESULTS_DB_PATH", results)
    monkeypatch.setattr(config, "AI_CACHE_DIR", dest)
    api.reset()
    yield results, dest
    api.reset()


@pytest.mark.data
def test_demo_cli_live_and_offline_cache_round_trip(demo_paths, monkeypatch, capsys):
    results, dest = demo_paths
    sdk = _sdk()
    make_client = Mock(return_value=sdk)
    monkeypatch.setattr(ai_config, "make_client", make_client)
    args = ["ai", "--cases", "demo", "--results-db", str(results), "--cache-dir", str(dest)]
    assert cli.main([*args, "--mode", "live"]) == 0
    live_report = capsys.readouterr().out
    assert "4/4 ca có kết quả" in live_report
    assert "0.003040 USD" in live_report
    assert len(list(dest.glob("*.json"))) == 4
    assert sdk.beta.messages.with_raw_response.parse.call_count == 4
    assert make_client.call_count == 1

    make_client.side_effect = AssertionError("cache mode must never initialize the SDK")
    assert cli.main([*args, "--mode", "cache"]) == 0
    assert "0.000000 USD" in capsys.readouterr().out
    assert sdk.beta.messages.with_raw_response.parse.call_count == 4
    with Store(results).connect() as connection:
        assert connection.execute("SELECT count(*) FROM ai_runs").fetchone()[0] == 4
        stored = connection.execute(
            "SELECT source, result_json FROM ai_results ORDER BY mode, order_id"
        ).fetchall()
    assert len(stored) == 8
    assert {row["source"] for row in stored} == {"live", "cache"}
    assert all(json.loads(row["result_json"])["evidence_requests"] == ["ledger"] for row in stored)

    monkeypatch.setenv("AI_MODE", "cache")
    shown = api.ai_analysis("ORD-01319", "MCH-005")
    assert shown["source"] == "cache"
    assert shown["result"]["evidence_requests"] == ["ledger"]
    with pytest.raises(ScopeError):
        api.ai_analysis("ORD-01319", "MCH-037")


@pytest.mark.data
def test_ui_missing_cache_keeps_rule_evidence(demo_paths, monkeypatch):
    monkeypatch.setenv("AI_MODE", "cache")
    initialized = Mock(side_effect=AssertionError("UI must not initialize a client"))
    monkeypatch.setattr(ai_config, "make_client", initialized)
    assert api.ai_analysis("ORD-01319", "MCH-005")["result"] is None
    assert "BNK-000234" in api.case("ORD-01319", "MCH-005")["evidence_ids"]
    initialized.assert_not_called()


@pytest.fixture
def example_pack(monkeypatch, tmp_path):
    pack = cache.load_prompt().examples[0]["input"]
    merchant = pack["merchant"]["id"]
    order_id = pack["order"]["id"]
    pack["order"]["merchant_id"] = pack["forecast"]["merchant_id"] = merchant
    pack["rule_result"].update(
        case_id="CASE-SYNTHETIC",
        customer_money_first=False,
        candidate_codes=["COD_NOT_REMITTED", "SETTLEMENT_LATE"],
    )
    pack["catalogue"].append({"code": "SETTLEMENT_LATE"})
    monkeypatch.setattr(investigator, "build_pack", lambda *_, **__: pack)
    monkeypatch.setattr(investigator, "directory_for", lambda _: Directory())
    monkeypatch.setattr(api, "dataset", lambda: object())
    monkeypatch.setattr(api, "require_order", lambda *_: pack["order"])
    monkeypatch.setattr(config, "AI_CACHE_DIR", tmp_path / "cache")
    store = Store(tmp_path / "results.sqlite")
    monkeypatch.setattr(api, "store", lambda: store)
    return pack, order_id, merchant, store


def test_rule_disagreement_is_saved_replayed_and_shown_for_review(example_pack, monkeypatch):
    pack, order_id, merchant, store = example_pack
    monkeypatch.setenv("AI_MODE", "live")

    def different_code(data):
        return {**_output(data), "primary_root_cause": "SETTLEMENT_LATE"}

    result = investigator.run_case(order_id, merchant, store=store, client=_sdk(different_code))
    assert result.source == "live"
    assert result.violations == ("G7",)
    assert result.result["status"] == "human_review"
    assert pack["rule_result"]["primary_code"] == "COD_NOT_REMITTED"
    monkeypatch.setattr(ai_config, "make_client", Mock(side_effect=AssertionError("UI called SDK")))
    saved = api.ai_analysis(order_id, merchant)
    assert saved["result"]["primary_root_cause"] == "SETTLEMENT_LATE"
    assert saved["violations"] == ("G7",)

    monkeypatch.setenv("AI_MODE", "cache")
    cached = investigator.run_case(order_id, merchant, store=store)
    assert cached.source == "cache"
    assert cached.result["status"] == "human_review"
    assert cached.result["evidence_requests"] == ["ledger"]


def test_refusal_does_not_persist_or_show_a_fallback_as_ai(example_pack, monkeypatch):
    _, order_id, merchant, store = example_pack
    monkeypatch.setenv("AI_MODE", "live")
    result = investigator.run_case(
        order_id, merchant, store=store, client=_sdk(stop_reason="refusal")
    )
    assert result.source == "fallback"
    assert api.ai_analysis(order_id, merchant)["result"] is None
    with store.connect() as connection:
        row = connection.execute("SELECT source, result_json, error FROM ai_results").fetchone()
    assert tuple(row) == ("fallback", None, "refusal")
    assert not list(config.AI_CACHE_DIR.glob("*.json"))


def test_ui_does_not_show_an_analysis_after_the_evidence_changes(example_pack, monkeypatch):
    pack, order_id, merchant, store = example_pack
    monkeypatch.setenv("AI_MODE", "live")
    investigator.run_case(order_id, merchant, store=store, client=_sdk())
    assert api.ai_analysis(order_id, merchant)["result"] is not None
    pack["as_of"] = "2026-12-03"
    assert api.ai_analysis(order_id, merchant)["result"] is None


def test_second_round_fetches_requested_records_once(example_pack, monkeypatch):
    """EXT-01: AI xin thêm 1 nhóm → app lấy bản ghi cùng merchant → hỏi lượt 2, không có lượt 3."""
    pack, order_id, merchant, store = example_pack
    extra = {**pack["records"][0], "id": "JRN-EXTRA-1", "type": "gl_journal"}
    second = {**pack, "records": [*pack["records"], extra], "round": 2,
              "requested_layers": ["ledger"]}
    calls = []

    def fake_build(_order, _merchant, extra_layers=()):
        calls.append(tuple(extra_layers))
        return second if extra_layers else pack

    monkeypatch.setattr(investigator, "build_pack", fake_build)
    monkeypatch.setenv("AI_MODE", "live")
    sdk = _sdk()
    outcome = investigator.run_case(order_id, merchant, store=store, client=sdk)
    assert sdk.beta.messages.with_raw_response.parse.call_count == 2
    assert (outcome.source, outcome.round) == ("live", 2)
    assert outcome.requested == ("ledger",) and outcome.added == ("JRN-EXTRA-1",)
    assert calls == [(), ("ledger",)]

    monkeypatch.setattr(ai_config, "make_client", Mock(side_effect=AssertionError("UI called SDK")))
    shown = api.ai_analysis(order_id, merchant)
    assert (shown["round"], shown["added"]) == (2, ["JRN-EXTRA-1"])
    monkeypatch.setenv("AI_MODE", "cache")
    assert api.ai_analysis(order_id, merchant)["round"] == 2


def test_no_second_round_without_new_records(example_pack, monkeypatch):
    _, order_id, merchant, store = example_pack
    monkeypatch.setenv("AI_MODE", "live")
    sdk = _sdk()
    outcome = investigator.run_case(order_id, merchant, store=store, client=sdk)
    assert sdk.beta.messages.with_raw_response.parse.call_count == 1
    assert (outcome.round, outcome.requested, outcome.added) == (1, ("ledger",), ())
