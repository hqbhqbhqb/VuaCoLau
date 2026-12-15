"""UI-01 · Không phụ thuộc trình duyệt hoặc dữ liệu cuộc thi cho các test phiên."""

from types import SimpleNamespace

import pytest
import session

from mra import api


class Stopped(Exception):
    pass


@pytest.fixture
def ui(monkeypatch):
    def stop():
        raise Stopped

    messages = []
    st = SimpleNamespace(
        session_state={},
        query_params={},
        error=messages.append,
        caption=messages.append,
        switch_page=messages.append,
        stop=stop,
        page_link=lambda *a, **kw: None,
        sidebar=SimpleNamespace(page_link=lambda *a, **kw: None),
        messages=messages,
    )
    monkeypatch.setattr(session, "st", st)
    monkeypatch.setattr(api, "merchant_ids", lambda: ["MCH-018", "MCH-011"])
    return st


@pytest.mark.parametrize("role", ["owner", "accountant"])
def test_overview_uses_selected_shop(ui, role):
    selected = session.start(dict(role=role, merchant_id="MCH-018"))
    assert session.require_scope(overview=True) == selected
    ui.query_params.update(merchant="MCH-011")
    with pytest.raises(Stopped):
        session.require_scope(overview=True)


@pytest.mark.parametrize(
    "role,team,target",
    [("approver", "payment_ops", "pages/5_Phe_duyet.py"), ("bank_rm", None, "Home.py")],
)
def test_overview_denies_other_roles(ui, role, team, target):
    session.start(dict(role=role, team=team, merchant_id="MCH-018"))
    with pytest.raises(Stopped):
        session.require_scope(overview=True)
    assert ui.messages == [target]


def test_direct_access_redirects_home(ui):
    ui.query_params.update(order="ORD-00373", merchant="MCH-011")
    with pytest.raises(Stopped):
        session.require_scope()
    assert ui.messages == ["Home.py"]


def test_scope_cannot_be_overridden_by_url(ui):
    scope = session.start(dict(role="owner", merchant_id="MCH-018"))
    ui.query_params.update(order="ORD-00373", merchant="MCH-011")
    with pytest.raises(Stopped):
        session.require_scope()
    assert ui.session_state["scope"] == scope
    assert "MCH-011" not in ui.messages[0]


@pytest.mark.parametrize("merchant", ["MCH-011", "MCH-018"])
def test_switch_clears_page_data_and_query(ui, merchant):
    session.start(dict(role="approver", team="payment_ops", merchant_id="MCH-018"))
    ui.session_state.update(order="ORD-00047", draft="nháp", results=[1, 2])
    ui.query_params.update(order="ORD-00047")
    scope = session.start(dict(role="accountant", merchant_id=merchant))
    assert session.require_scope() == scope
    assert ui.session_state == dict(
        scope=scope, role="accountant", merchant_id=merchant, approver_team=None
    )
    assert not ui.query_params


@pytest.mark.parametrize("selection", [
    None,
    {"role": "owner", "merchant_id": "MCH-999"},
    {"role": "admin", "merchant_id": "MCH-018"},
    {"role": "approver", "merchant_id": "MCH-018"},
    {"role": "approver", "team": "chu_shop", "merchant_id": "MCH-018"},
    {"role": "bank_rm", "team": "payment_ops", "merchant_id": "MCH-018"},
])
def test_invalid_selection(ui, selection):
    with pytest.raises(ValueError):
        session.start(selection)
    assert not ui.session_state


def test_rm_cannot_open_detail_or_approve(ui):
    scope = session.start(dict(role="bank_rm", merchant_id="MCH-011"))
    assert not scope.approval_teams
    assert not scope.sees_pending({})
    with pytest.raises(Stopped):
        session.require_scope()
    assert ui.messages == ["Home.py"]


def test_approver_team_and_step(ui):
    scope = session.start(dict(role="approver", team="payment_ops", merchant_id="MCH-011"))
    assert scope.approval_teams == ("payment_ops",)
    assert scope.sees_pending(dict(owner_team="payment_ops", approvals_done=0))
    assert not scope.sees_pending(dict(owner_team="carrier_ops", approvals_done=0))
    assert not scope.sees_pending(dict(owner_team="payment_ops", approvals_done=1))


@pytest.mark.data
def test_other_merchants_order_is_rejected():
    with pytest.raises(api.ScopeError):
        api.forecast("ORD-00373", "MCH-018")


@pytest.mark.data
def test_team_filter_preserves_approval_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    merchant = "MCH-011"
    actions = api.case("ORD-00373", merchant)["actions"]
    journal = next(a["action_id"] for a in actions if a["changes_books"])
    assert not api.eligible_approvers(journal, merchant, teams=("carrier_ops",))
    first = api.eligible_approvers(journal, merchant, teams=("payment_ops",))
    assert first == api.eligible_approvers(journal, merchant)
    api.approve(journal, first[0], merchant)
    assert not api.eligible_approvers(journal, merchant, teams=("payment_ops",))
    assert api.eligible_approvers(journal, merchant, teams=("chu_shop",)) == [
        "Chủ shop MCH-011"
    ]
