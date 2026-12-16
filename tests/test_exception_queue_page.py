"""UI-04 · Truy cập trang, chuyển ca và đối chiếu tiêu chí nghiệm thu."""

import runpy
from pathlib import Path

import overview
import pytest
import session
import streamlit as st

from mra import api

PAGE = Path(__file__).parents[1] / "app" / "pages" / "2_Ngoai_le.py"


class Redirect(Exception):
    pass


@pytest.fixture
def workspace(monkeypatch):
    def switch(page, *, query_params=None):
        raise Redirect(page, query_params)

    monkeypatch.setattr(st, "session_state", {})
    monkeypatch.setattr(st, "query_params", {})
    monkeypatch.setattr(st, "switch_page", switch)
    monkeypatch.setattr(st, "markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr(st, "set_page_config", lambda **kwargs: None)
    monkeypatch.setattr(st, "error", pytest.fail)
    monkeypatch.setattr(api, "merchant_ids", lambda: ["A", "B"])
    return st.session_state


@pytest.mark.parametrize(
    "role,target",
    [(None, "Home.py"), ("bank_rm", "Home.py"), ("approver", "pages/5_Phe_duyet.py")],
)
def test_queue_blocks_restricted_roles_before_loading(workspace, monkeypatch, role, target):
    if role:
        workspace["scope"] = session.Scope("A", role)
    monkeypatch.setattr(api, "exception_queue", lambda *a, **kw: pytest.fail("Đã đọc ca"))
    with pytest.raises(Redirect) as redirect:
        runpy.run_path(str(PAGE))
    assert redirect.value.args[0] == target


@pytest.mark.parametrize("role", ["owner", "accountant"])
def test_only_scoped_orders_and_clear_filters_on_switch(workspace, monkeypatch, role):
    scope = session.start({"merchant_id": "A", "role": role})
    calls = []
    monkeypatch.setattr(api, "merchant_overview", lambda mid: {"merchant_id": mid})

    def load(mid, include_in_transit):
        calls.append((mid, include_in_transit))
        return [{"order_ids": ["A1", "A2"]}]

    def select(**props):
        assert props["summary"]["merchant_id"] == scope.merchant_id
        assert props["screen"] == "queue"
        return {"action": "case", "order": "A2", "filters": {"search": "A2"}}

    monkeypatch.setattr(api, "exception_queue", load)
    monkeypatch.setattr(overview, "overview", select)
    with pytest.raises(Redirect) as redirect:
        runpy.run_path(str(PAGE))
    assert calls == [("A", True)]
    assert redirect.value.args == (
        "pages/3_Chi_tiet_ca.py",
        {"merchant": "A", "order": "A2", "source": "queue"},
    )
    assert workspace["queue_filters"] == {"search": "A2"}
    session.start({"merchant_id": "B", "role": role})
    assert "queue_filters" not in workspace


def test_forged_order_cannot_leave_merchant_scope(workspace, monkeypatch):
    errors = []
    monkeypatch.setattr(st, "error", errors.append)
    monkeypatch.setattr(
        overview, "overview", lambda **kwargs: {"action": "case", "order": "B1", "merchant": "B"}
    )
    overview.render_workspace(session.Scope("A", "owner"), [{"order_ids": ["A1"]}], screen="queue")
    assert len(errors) == 1
    assert "queue_filters" not in workspace


@pytest.mark.data
def test_customer_money_first():
    queue = api.exception_queue("MCH-011")
    assert [(row["priority"], row["order_id"]) for row in queue[:2]] == [
        ("P1", "ORD-00373"),
        ("P1", "ORD-00700"),
    ]
    assert sum(r["priority"] == "P1" for r in queue) == 2


@pytest.mark.data
def test_cod_and_in_transit_cutoff():
    base = api.exception_queue("MCH-018")
    shown = api.exception_queue("MCH-018", include_in_transit=True)
    assert [row for row in shown if row["is_exception"]] == base
    assert any(r["order_id"] == "ORD-00047" and r["priority"] == "P2" for r in base)
    assert all(r["order_id"] != "ORD-02186" for r in base)
    pending = [r for r in shown if r["primary_code"] == "IN_TRANSIT"]
    assert len(pending) == 6
    assert sum(r["in_transit_vnd"] for r in pending) == 1_511_869
    assert all(r["next_check_date"] and r["priority"] == "P5" for r in pending)
    assert (
        next(r for r in pending if r["order_id"] == "ORD-02186")["next_check_date"] == "2026-12-04"
    )
