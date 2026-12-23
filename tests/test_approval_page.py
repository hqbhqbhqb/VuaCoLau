"""Phê duyệt: lọc trên máy chủ trước khi chuyển dữ liệu vào component."""

import runpy
from pathlib import Path

import overview
import pytest
import session
import streamlit as st

from mra import api

PAGE = Path(__file__).parents[1] / "app" / "pages" / "5_Phe_duyet.py"


class Redirect(Exception):
    pass


@pytest.fixture
def ui(monkeypatch):
    def switch(page, *, query_params=None):
        raise Redirect(page, query_params)

    monkeypatch.setattr(st, "session_state", {})
    monkeypatch.setattr(st, "query_params", {})
    monkeypatch.setattr(st, "switch_page", switch)
    monkeypatch.setattr(st, "set_page_config", lambda **kwargs: None)
    monkeypatch.setattr(st, "markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr(st, "error", pytest.fail)
    monkeypatch.setattr(api, "merchant_ids", lambda: ["A", "B"])
    return st.session_state


@pytest.mark.parametrize("role", [None, "bank_rm"])
def test_refuse_before_reading_data(ui, monkeypatch, role):
    if role:
        ui["scope"] = session.Scope("A", role)
    monkeypatch.setattr(api, "exception_queue", lambda *a, **kw: pytest.fail("Đã đọc ca"))
    with pytest.raises(Redirect) as redirect:
        runpy.run_path(str(PAGE))
    assert redirect.value.args[0] == "Home.py"


@pytest.fixture
def rows(monkeypatch):
    base = {
        "case_id": "C1", "order_id": "O1", "priority": "P1", "primary_name": "Thu trùng",
        "primary_code": "DUPLICATE_CAPTURE", "owner_team": "payment_ops",
    }
    proposed = {
        **base, "recipient": "Khách hàng", "type": "refund", "amount_vnd": 50000,
        "required_approvals": 1, "approvals_done": 0, "changes_books": False,
    }
    pending = [
        {**proposed, "action_id": "A1"},
        {**proposed, "action_id": "A2", "type": "book_correction", "changes_books": True,
         "required_approvals": 2, "approvals_done": 1},
        {**proposed, "case_id": "C2", "order_id": "O2", "action_id": "A3",
         "owner_team": "bank_recon"},
    ]
    closed = {
        **base, "case_id": "C3", "order_id": "O3", "exposure_vnd": 0,
        "follow_up": {"state": "da_dong", "recheck_date": None},
    }
    followed = [closed, {**closed, "case_id": "C4", "order_id": "O4", "owner_team": "bank_recon"}]
    calls = []

    def eligible(action, merchant, *, teams):
        calls.append((action, merchant, teams))
        return ["Tên chỉ dùng khi duyệt"] if action == "A2" else []

    monkeypatch.setattr(api, "exception_queue", lambda mid, **kw: [])
    monkeypatch.setattr(api, "pending_actions", lambda mid: pending)
    monkeypatch.setattr(api, "follow_up_cases", lambda mid: followed)
    monkeypatch.setattr(api, "eligible_approvers", eligible)
    return calls


@pytest.mark.parametrize("role", ["owner", "accountant"])
def test_group_preserves_actions_and_per_action_eligibility(ui, rows, role, monkeypatch):
    scope = session.start({"merchant_id": "A", "role": role})
    payload = {}
    monkeypatch.setattr(overview, "overview", lambda **kw: payload.update(kw))
    runpy.run_path(str(PAGE))
    assert [r["case_id"] for r in payload["queue"]] == ["C1", "C2", "C3", "C4"]
    first, second = payload["queue"][0]["actions"]
    assert not first["eligible"] and first["required"] == 1
    assert second["eligible"] and second["books"] and second["done"] == 1
    assert "Tên chỉ dùng khi duyệt" not in str(payload)
    assert rows == [(a, "A", scope.approval_teams) for a in ("A1", "A2", "A3")]


def test_team_gets_only_own_first_step_and_followed_cases(ui, rows, monkeypatch):
    ui["scope"] = session.Scope("A", "approver", "payment_ops")
    payload = {}
    monkeypatch.setattr(overview, "overview", lambda **kw: payload.update(kw))
    runpy.run_path(str(PAGE))
    assert rows == [("A1", "A", ("payment_ops",))]
    assert [r["order_id"] for r in payload["queue"]] == ["O1", "O3"]
    assert payload["queue"][1]["state"] == "da_dong"
    assert "A2" not in str(payload)
    assert payload["summary"]["exception_count"] is None


def test_go_to_exact_proposal_and_reset_on_merchant_change(ui, rows, monkeypatch):
    ui["scope"] = session.Scope("A", "owner")
    filters = {"tab": "pending", "step": "mine", "search": "O1", "order": "O1"}
    event = dict(action="case", order="O1", proposal="A2", filters=filters, merchant="B")
    monkeypatch.setattr(overview, "overview", lambda **kw: event)
    with pytest.raises(Redirect) as redirect:
        runpy.run_path(str(PAGE))
    assert redirect.value.args == (
        "pages/3_Chi_tiet_ca.py",
        dict(source="approval", order="O1", merchant="A", proposal="A2"),
    )
    assert ui["approval_filters"] == filters
    session.start({"merchant_id": "B", "role": "owner"})
    assert "approval_filters" not in ui


@pytest.mark.parametrize("event", [
    dict(action="case", order="O2"),
    dict(action="case", order="O1", proposal="A3"),
    dict(action="audit"),
])
def test_team_cannot_open_other_teams_order_or_proposal_or_audit(ui, rows, event, monkeypatch):
    ui["scope"] = session.Scope("A", "approver", "payment_ops")
    monkeypatch.setattr(overview, "overview", lambda **kw: event)
    errors = []
    monkeypatch.setattr(st, "error", errors.append)
    runpy.run_path(str(PAGE))
    assert bool(errors) == (event["action"] == "case")
    assert "approval_filters" not in ui
