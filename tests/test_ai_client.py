import json
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import anthropic
import pytest

from mra.ai import cache
from mra.ai import config as ai
from mra.ai.client import investigate
from mra.ai.schemas import InvestigationResult
from mra.governance.masking import Directory, fold
from mra.store import Store


@pytest.fixture
def situation():
    example = cache.load_prompt().examples[0]
    pack = example["input"]
    merchant = pack["merchant"]["id"]
    pack["order"]["merchant_id"] = merchant
    pack["forecast"]["merchant_id"] = merchant
    return pack, InvestigationResult.model_validate(example["output"])


@pytest.fixture
def response(situation):
    return SimpleNamespace(
        model=ai.MODEL,
        stop_reason="end_turn",
        parsed_output=situation[1],
        usage=SimpleNamespace(
            input_tokens=120,
            output_tokens=34,
            cache_creation_input_tokens=9,
            cache_read_input_tokens=4,
        ),
    )


def _sdk(response):
    sdk = Mock()
    raw = sdk.beta.messages.with_raw_response.parse.return_value
    raw.json.return_value = {
        "id": "msg-test",
        "type": "message",
        "role": "assistant",
        "content": [],
        "model": response.model,
        "stop_reason": response.stop_reason,
        "usage": vars(response.usage),
    }
    raw.parse.return_value = response
    return sdk


def test_off_does_not_load_prompt_or_create_sdk(monkeypatch):
    monkeypatch.setenv("AI_MODE", "off")
    load_prompt = Mock()
    make_client = Mock()
    monkeypatch.setattr(cache, "load_prompt", load_prompt)
    monkeypatch.setattr(ai, "make_client", make_client)
    assert investigate({}).source == "off"
    load_prompt.assert_not_called()
    make_client.assert_not_called()


def test_cache_hit_and_miss_do_not_create_sdk(situation, tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "cache")
    make_client = Mock()
    monkeypatch.setattr(ai, "make_client", make_client)
    pack, result = situation
    identity = cache.load_prompt().identity
    key = identity.key(pack)

    miss = investigate(pack, directory=tmp_path)
    assert miss.source == "fallback"
    assert miss.error == "cache_miss"
    cache.save(tmp_path, key, identity, result)
    hit = investigate(pack, directory=tmp_path)
    assert hit.source == "cache"
    assert hit.result == result.model_dump(mode="json")
    assert make_client.call_count == 0


def test_cache_identity_depends_on_input_and_prompt(situation):
    pack, _ = situation
    identity = cache.load_prompt().identity
    key = identity.key(pack)
    assert key == identity.key(dict(reversed(list(pack.items()))))
    assert key != identity.key({**pack, "as_of": "2026-12-03"})
    assert key != replace(identity, prompt_sha256="different").key(pack)
    assert key != replace(identity, schema_sha256="different").key(pack)


def test_cache_validates_metadata_and_output(situation, tmp_path, capsys):
    pack, result = situation
    identity = cache.load_prompt().identity
    key = identity.key(pack)
    cache.save(tmp_path, key, identity, result)
    entry = tmp_path / f"{key}.json"
    assert cache.main(["--check", "--directory", str(tmp_path)]) == 0
    entry.write_text("[]", encoding="utf-8")
    assert cache.get(tmp_path, key, identity) is None
    assert cache.main(["--check", "--directory", str(tmp_path)]) == 1
    assert entry.name in capsys.readouterr().out
    cache.save(tmp_path, key, replace(identity, schema_sha256="obsolete"), result)
    assert cache.get(tmp_path, key, identity) is None


def test_live_uses_prompt_schema_and_logs_usage(situation, response, tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "live")
    pack, result = situation
    sdk = _sdk(response)
    db = Store(tmp_path / "results.sqlite")
    outcome = investigate(pack, pii_directory=Directory(), directory=tmp_path, client=sdk, store=db)
    assert outcome.source == "live"
    assert outcome.result == result.model_dump(mode="json")
    kwargs = sdk.beta.messages.with_raw_response.parse.call_args.kwargs
    assert kwargs["output_format"] is InvestigationResult
    assert "trợ lý" in kwargs["system"].lower()
    assert len(kwargs["messages"]) == 7
    assert json.loads(kwargs["messages"][-1]["content"]) == pack
    assert not {"temperature", "thinking", "top_p", "top_k", "tool_choice"} & kwargs.keys()

    with db.connect() as conn:
        row = conn.execute("SELECT * FROM ai_runs").fetchone()
    assert (row["input_tokens"], row["output_tokens"]) == (120, 34)
    assert (row["cache_write_tokens"], row["cache_read_tokens"]) == (9, 4)
    assert row["model"] == ai.MODEL
    assert row["estimated_cost_usd"] == ai.estimate_usd(response.usage)
    assert row["error"] is None
    entry = next(tmp_path.glob("*.json"))
    assert set(json.loads(entry.read_text(encoding="utf-8"))) == {"key", "identity", "result"}


@pytest.mark.parametrize(
    "stop_reason,error",
    [
        ("refusal", "refusal"),
        ("max_tokens", "max_tokens"),
        ("end_turn", "invalid_output"),
    ],
)
def test_live_bad_response_logs_safe_fallback(
    stop_reason,
    error,
    situation,
    response,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setenv("AI_MODE", "live")
    pack, _ = situation
    response.stop_reason = stop_reason
    response.parsed_output = None
    sdk = _sdk(response)
    db = Store(tmp_path / "results.sqlite")
    outcome = investigate(pack, pii_directory=Directory(), directory=tmp_path, client=sdk, store=db)
    assert outcome.source == "fallback"
    assert outcome.error == error
    assert outcome.result["status"] == "human_review"
    if stop_reason != "end_turn":
        sdk.beta.messages.with_raw_response.parse.return_value.parse.assert_not_called()
    assert list(tmp_path.glob("*.json")) == []
    with db.connect() as conn:
        assert conn.execute("SELECT error FROM ai_runs").fetchone()["error"] == error


def test_live_timeout_uses_rule_and_logs_only_error_code(situation, tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "live")
    sdk = Mock()
    sdk.beta.messages.with_raw_response.parse.side_effect = anthropic.APITimeoutError(
        request=Mock()
    )
    db = Store(tmp_path / "results.sqlite")
    outcome = investigate(
        situation[0], pii_directory=Directory(), directory=tmp_path, client=sdk, store=db
    )
    assert outcome.error == "timeout"
    with db.connect() as conn:
        assert conn.execute("SELECT error FROM ai_runs").fetchone()["error"] == "timeout"


def test_live_blocks_foreign_record_before_client(situation, monkeypatch):
    monkeypatch.setenv("AI_MODE", "live")
    pack, _ = situation
    pack["records"][0]["fields"]["merchant_id"] = "FOREIGN"
    sdk = Mock()
    outcome = investigate(pack, pii_directory=Directory(), client=sdk)
    assert outcome.error == "unsafe_evidence"
    sdk.beta.messages.with_raw_response.parse.assert_not_called()


def test_live_blocks_pii_before_client(situation, monkeypatch):
    monkeypatch.setenv("AI_MODE", "live")
    pack, _ = situation
    pack["order"]["note"] = "Tên người mua chưa được che."
    sdk = Mock()
    outcome = investigate(
        pack, pii_directory=Directory(people=frozenset({fold("Tên người mua")})), client=sdk
    )
    assert outcome.error == "unsafe_evidence"
    sdk.beta.messages.with_raw_response.parse.assert_not_called()


def test_live_does_not_cache_guardrail_failure(situation, response, tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "live")
    pack, _ = situation
    response.parsed_output.proposed_action.draft_text_vi = "Đã hoàn tiền."
    sdk = _sdk(response)
    outcome = investigate(
        pack,
        pii_directory=Directory(),
        directory=tmp_path,
        client=sdk,
        store=Store(tmp_path / "results.sqlite"),
    )
    assert outcome.source == "fallback"
    assert outcome.violations == ("G4",)
    assert "Đã hoàn" not in outcome.result["proposed_action"]["draft_text_vi"]
    assert list(tmp_path.glob("*.json")) == []
