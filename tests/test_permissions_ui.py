"""UI-06 · Kiểm tra quyền, nhật ký và phát lại sự kiện Streamlit."""

import runpy
from pathlib import Path

import pytest
import session
import streamlit as st
from permissions_ui import audit_data, consent_view, handle_permission, owners

from mra import api
from mra.governance import consent

MID = "MCH-018"
OWNER = session.Scope(MID, "owner")
BOOKS = session.Scope(MID, "accountant")
PAGES = Path(__file__).parents[1] / "app/pages"


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    monkeypatch.setattr(api, "require_merchant", lambda m: None)
    api.reset()
    yield {}
    api.reset()


def request(state, op, scope=OWNER, **props):
    data = consent_view(scope, state)
    active = data["current"]
    return dict(
        ticket=data["ticket"],
        merchant=scope.merchant_id,
        op=op,
        consentId=active["consent_id"] if active and active["active"] else None,
        **props,
    )


def grant(state):
    click = request(state, "grant", checked=True, by=owners(MID)[0])
    assert handle_permission(OWNER, click, state)
    assert not handle_permission(OWNER, click, state)
    return api.consents(MID)[0]


@pytest.mark.parametrize(
    "props",
    [
        {"checked": False, "by": "Chủ shop MCH-018"},
        {"checked": True, "by": "Chủ shop MCH-011"},
        {"checked": True, "by": ""},
        {"checked": "true", "by": "Chủ shop MCH-018"},
    ],
)
def test_explicit_grant_only(local, props):
    handle_permission(OWNER, request(local, "grant", **props), local)
    assert api.consents(MID) == api.audit_log(MID) == []


def test_replayed_double_click_and_other_merchant(local):
    click = request(local, "grant", checked=True, by=owners(MID)[0])
    click["merchant"] = "MCH-011"
    handle_permission(OWNER, click, local)
    assert not api.consents(MID)
    grant(local)
    with pytest.raises(ValueError):
        api.record_consent(MID, owners(MID)[0])
    assert len(api.audit_log(MID)) == 1


@pytest.mark.parametrize("op", ["grant", "prepare", "revoke", "download"])
def test_accountant_is_read_only(local, op):
    click = request(local, op, checked=True, confirmed=True, by=owners(MID)[0])
    assert not handle_permission(BOOKS, click, local)
    assert consent_view(BOOKS, local)["names"] == []
    assert not api.audit_log(MID)


def test_only_owner_and_accountant_can_access_shop_audit(local):
    # Dùng sự kiện không có ghi chú để kiểm tra phân quyền độc lập với bộ dữ liệu che PII.
    api.store().log_event(
        merchant_id=MID,
        actor="operator",
        role="carrier_ops",
        event="approve",
        case_id="C",
        action_id="A",
        source_ids=["PAY-1"],
        before={"status": "proposed"},
        after={"status": "ready_manual"},
    )
    for scope in (session.Scope(MID, "approver", "carrier_ops"), session.Scope(MID, "bank_rm")):
        with pytest.raises(api.ScopeError):
            audit_data(scope, [])
        with pytest.raises(api.ScopeError):
            consent_view(scope, local)
    events, _ = audit_data(OWNER, [])
    assert [row["actor"] for row in events] == ["operator"]
    assert events == audit_data(BOOKS, [])[0]


def test_revoke_legacy_duplicates_and_regrant(local):
    first = grant(local)
    with api.store().connect() as conn:
        conn.execute(
            "INSERT INTO consents (merchant_id,granted_by,purpose,granted_at) "
            "SELECT merchant_id,granted_by,purpose,granted_at FROM consents"
        )
    handle_permission(OWNER, request(local, "revoke", confirmed=True), local)
    assert not any(c["active"] for c in api.consents(MID))
    grant(local)
    assert consent_view(OWNER, local)["current"]["consent_id"] != first["consent_id"]


def test_revoke_while_preparing(local, monkeypatch):
    row = grant(local)

    def revoke(ctx, merchant):
        api.revoke_consent(merchant, row["consent_id"], row["granted_by"])
        return {"verified_net_vnd": 100}

    monkeypatch.setattr(api, "dataset", lambda: None)
    monkeypatch.setattr(api, "context_for", lambda _: None)
    monkeypatch.setattr(consent, "verified_revenue", revoke)
    with pytest.raises(api.ConsentError):
        api.verified_revenue_share(MID)
    assert not api.audit_log(MID, event="verified_revenue_shared")


@pytest.mark.parametrize(
    "page,role,target",
    [
        ("6_Audit.py", "bank_rm", "Home.py"),
        ("7_Dong_y.py", "bank_rm", "Home.py"),
        ("6_Audit.py", "approver", "pages/5_Phe_duyet.py"),
        ("7_Dong_y.py", "approver", "pages/5_Phe_duyet.py"),
    ],
)
def test_restricted_page(monkeypatch, page, role, target):
    monkeypatch.setattr(st, "session_state", dict(scope=session.Scope(MID, role)))
    monkeypatch.setattr(st, "query_params", {})
    monkeypatch.setattr(st, "set_page_config", lambda **kw: None)

    def switch(path):
        raise RuntimeError(path)

    monkeypatch.setattr(st, "switch_page", switch)
    with pytest.raises(RuntimeError, match=target):
        runpy.run_path(str(PAGES / page))


@pytest.mark.data
def test_round_trip_without_leaking_across_merchants(tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    state = {}
    with pytest.raises(api.ConsentError):
        api.verified_revenue_share(MID)
    handle_permission(OWNER, request(state, "prepare"), state)
    assert not api.audit_log(MID)
    row = grant(state)
    assert consent_view(BOOKS, {})["current"]["active"]
    with pytest.raises(api.ConsentError):
        api.verified_revenue_share("MCH-011")
    handle_permission(OWNER, request(state, "prepare"), state)
    view = consent_view(OWNER, state)
    assert view["package"]["verified_orders"] > 0
    assert not {"actor", "granted_by", "order_ids", "excluded_non_revenue"} & view["package"].keys()
    handle_permission(OWNER, request(state, "download"), state)
    assert consent_view(OWNER, state)["download"]
    assert not consent_view(OWNER, state)["download"]
    assert (
        api.verified_revenue_share(MID)["verified_net_vnd"] == view["package"]["verified_net_vnd"]
    )
    assert not consent_view(BOOKS, state.copy())["package"]
    handle_permission(OWNER, request(state, "revoke", confirmed=True), state)
    assert not consent_view(OWNER, state)["package"]
    with pytest.raises(api.ConsentError):
        api.verified_revenue_share(MID)
    events, _ = audit_data(OWNER, [])
    assert [e["event"] for e in reversed(events)] == [
        "consent_granted",
        "verified_revenue_shared",
        "verified_revenue_shared",
        "consent_revoked",
    ]
    assert events[2]["role"] == "chủ shop"
    assert events[1]["role"] == "RM ngân hàng"
    assert all(e["sources"] == [f"consent:{row['consent_id']}"] for e in events)
    assert not api.audit_log("MCH-011")
