"""UI-05 · Tách đề xuất minh họa, phạm vi phiên và dữ liệu thật."""

import runpy
from pathlib import Path

import overview
import pytest
import session
import streamlit as st
from channel_advice import recommendations

from mra import api

PAGE = Path(__file__).parents[1] / "app" / "pages" / "4_Kenh.py"


class Redirect(Exception):
    pass


@pytest.fixture
def workspace(monkeypatch):
    def switch(page):
        raise Redirect(page)

    monkeypatch.setattr(st, "session_state", {})
    monkeypatch.setattr(st, "query_params", {})
    monkeypatch.setattr(st, "switch_page", switch)
    monkeypatch.setattr(st, "set_page_config", lambda **kwargs: None)
    monkeypatch.setattr(st, "markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr(st, "error", pytest.fail)
    return st.session_state


@pytest.mark.parametrize(
    "role,target",
    [(None, "Home.py"), ("bank_rm", "Home.py"), ("approver", "pages/5_Phe_duyet.py")],
)
def test_restricted_roles(workspace, monkeypatch, role, target):
    if role:
        workspace["scope"] = session.Scope("A", role)
    monkeypatch.setattr(api, "merchant_kpis", lambda m: pytest.fail("Đã đọc KPI"))
    with pytest.raises(Redirect) as exc:
        runpy.run_path(str(PAGE))
    assert exc.value.args == (target,)


def test_wrong_merchant_is_blocked(workspace, monkeypatch):
    workspace["scope"] = session.Scope("A", "owner")
    st.query_params["merchant"] = "B"
    monkeypatch.setattr(api, "merchant_kpis", lambda m: pytest.fail("Đã đọc KPI"))
    monkeypatch.setattr(st, "error", lambda msg: None)
    monkeypatch.setattr(st, "page_link", lambda *a, **kw: None)
    monkeypatch.setattr(st, "stop", _stop)
    with pytest.raises(Redirect):
        runpy.run_path(str(PAGE))


def _stop():
    raise Redirect("stop")


@pytest.mark.parametrize("role", ["owner", "accountant"])
def test_scoped_page(workspace, monkeypatch, role):
    workspace["scope"] = session.Scope("A", role)
    seen = []
    rendered = {}

    def kpis(merchant):
        seen.append(merchant)
        return {
            "as_of": "2026-12-02",
            "by_channel": {"WEB": {}},
            "overall": {"unresolved_cases": {"value": 1}},
        }

    def suggest(merchant):
        seen.append(merchant)
        return []

    monkeypatch.setattr(api, "merchant_kpis", kpis)
    monkeypatch.setattr(api, "exception_queue", lambda m: pytest.fail("Đã đọc chi tiết ca"))
    monkeypatch.setattr(api, "channel_recommendations", suggest, raising=False)
    monkeypatch.setattr(overview, "overview", lambda **kw: rendered.update(kw))
    runpy.run_path(str(PAGE))
    assert seen == ["A"] * 2
    assert rendered["channels"] == {"WEB": {}}
    assert rendered["summary"]["exception_count"] == 1
    assert rendered["queue"] == []
    assert rendered["advice"] == {"state": "live", "items": []}
    assert rendered["screen"] == "channels"


def test_nav(workspace, monkeypatch):
    monkeypatch.setattr(overview, "overview", lambda **kw: {"action": "channels"})
    with pytest.raises(Redirect) as exc:
        overview.render_workspace(session.Scope("A", "owner"), [], screen="overview")
    assert exc.value.args == ("pages/4_Kenh.py",)


def test_examples_only_when_api_absent(monkeypatch):
    monkeypatch.delattr(api, "channel_recommendations", raising=False)
    data = recommendations("A", {"WEB": {}, "POS": {}})
    assert data["state"] == "sample"
    first, second = data["items"]
    assert first["vpbank_option"]["fee_source"] == "ASSUMPTION"
    assert second["vpbank_option"]["fee_source"]["url"].startswith("https://")
    assert recommendations("B", {})["items"] == []


def test_real_recommendations_and_invalid_payload(monkeypatch):
    monkeypatch.delattr(api, "channel_recommendations", raising=False)
    first, second = recommendations("A", {"WEB": {}, "POS": {}})["items"]
    second["action"] = "drop"
    monkeypatch.setattr(api, "channel_recommendations", lambda m: [second, first], raising=False)
    assert recommendations("A", {}) == {"state": "live", "items": [first, second]}
    first["merchant_id"] = "B"
    assert recommendations("A", {"WEB": {}}) == {"state": "error", "items": []}
    first["merchant_id"] = "A"
    second["vpbank_option"]["fee_source"]["url"] = "javascript:bad()"
    assert recommendations("A", {})["state"] == "error"


def test_failure_never_falls_back_to_examples(monkeypatch):
    def broken(m):
        raise RuntimeError("internal")

    monkeypatch.setattr(api, "channel_recommendations", broken, raising=False)
    assert recommendations("A", {"WEB": {}}) == {"state": "error", "items": []}


@pytest.mark.data
@pytest.mark.parametrize("merchant", ["MCH-018", "MCH-011", "MCH-005"])
def test_demo_merchants(monkeypatch, merchant):
    monkeypatch.delattr(api, "channel_recommendations", raising=False)
    kpis = api.merchant_kpis(merchant)
    channels = kpis["by_channel"]
    assert sum(r["order_share"]["value"] for r in channels.values()) == pytest.approx(100, abs=0.03)
    queue = api.exception_queue(merchant)
    assert kpis["overall"]["unresolved_cases"]["value"] == len(queue)
    assert sum(r["exception_rate"]["numerator"] for r in channels.values()) == sum(
        len(r["order_ids"]) for r in queue if r["is_exception"]
    )
    assert any(o["vpbank_option"] for o in recommendations(merchant, channels)["items"])
