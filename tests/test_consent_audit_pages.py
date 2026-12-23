"""UI-06: trang Đồng ý chia sẻ và trang Nhật ký audit chạy thật bằng Streamlit AppTest."""

from __future__ import annotations

import overview
import pytest
from session import Scope
from streamlit.testing.v1 import AppTest

from mra import api, config

HOME = str(config.ROOT / "app" / "Home.py")


@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


def _run(page: str, role: str, team: str | None = None) -> AppTest:
    # Mở qua Home.py để page_link("Home.py") của require_scope tìm được trang gốc.
    at = AppTest.from_file(HOME, default_timeout=60)
    at.session_state["scope"] = Scope("MCH-018", role, team)
    return at.switch_page(f"pages/{page}").run()


@pytest.fixture()
def component(monkeypatch):
    """Mô phỏng nút JS, giữ trang Streamlit và API thật."""
    props = {}
    clicks = []

    def render(**kwargs):
        props.update(kwargs)
        if clicks:
            return clicks.pop(0)
        return None

    monkeypatch.setattr(overview, "overview", render)

    def click(at, op, **fields):
        view = props["permission"]
        current = view["current"]
        clicks.append(
            dict(
                action="permission",
                op=op,
                ticket=view["ticket"],
                merchant="MCH-018",
                consentId=current["consent_id"] if current and current["active"] else None,
                **fields,
            )
        )
        at.run()
        assert not at.exception and not clicks

    return props, click


@pytest.mark.data
def test_overview_bank_card_follows_consent(rapi, component):
    props, _ = component
    at = _run("1_Tong_quan.py", "owner")
    assert not at.exception
    bank = props["bankSignals"]
    assert bank == rapi.bank_signals("MCH-018") and not bank["consent_active"]
    rapi.record_consent("MCH-018", "Chủ shop MCH-018")
    at.run()
    assert not at.exception and props["bankSignals"]["consent_active"]
    assert props["bankSignals"]["signals"] == bank["signals"]


@pytest.mark.data
def test_share_locked_until_owner_consents(rapi, component):
    props, click = component
    at = _run("7_Dong_y.py", "owner")
    assert not at.exception
    assert props["screen"] == "consent"
    click(at, "prepare")
    assert not props["permission"]["package"] and not rapi.audit_log("MCH-018")
    click(at, "grant", checked=True, by="Chủ shop MCH-018")
    assert rapi.consents("MCH-018")[0]["active"]
    assert props["permission"]["current"]["active"]
    click(at, "prepare")
    assert props["permission"]["package"]["verified_net_vnd"] > 0
    events = {e["event"]: e for e in rapi.audit_log("MCH-018")}
    assert {"consent_granted", "verified_revenue_shared"} <= set(events)
    shared = events["verified_revenue_shared"]
    assert (shared["actor"], shared["role"]) == ("Chủ shop MCH-018", "chu_shop")
    click(at, "revoke", confirmed=True)
    assert not props["permission"]["history"][0]["active"]
    assert not props["permission"]["package"]


@pytest.mark.data
def test_accountant_cannot_grant_consent(rapi, component):
    props, click = component
    at = _run("7_Dong_y.py", "accountant")
    assert not at.exception
    assert not props["permission"]["owner"] and not props["permission"]["names"]
    click(at, "grant", checked=True, by="Chủ shop MCH-018")
    assert not rapi.consents("MCH-018")


@pytest.mark.data
def test_audit_page_lists_and_filters(rapi, component):
    props, _ = component
    at = _run("6_Audit.py", "owner")
    assert not at.exception
    assert props["screen"] == "audit" and not props["events"]
    rapi.record_consent("MCH-018", "Chủ shop MCH-018")
    rapi.record_consent("MCH-011", "Chủ shop MCH-011")
    at.run()
    assert not at.exception
    assert [row["event"] for row in props["events"]] == ["consent_granted"]
    assert props["events"][0]["actor"] == "Chủ shop MCH-018"


@pytest.mark.data
def test_approver_role_is_kept_out(rapi, component):
    props, _ = component
    for page in ("6_Audit.py", "7_Dong_y.py"):
        props.clear()
        at = _run(page, "approver", "payment_ops")
        assert not at.exception
        assert props["screen"] == "approval"  # Redirect vào khung chung của đội duyệt.
        assert "events" not in props and "permission" not in props
        assert all(
            a["team"] == "Vận hành thanh toán" and a["done"] == 0
            for row in props["queue"]
            for a in row["actions"]
        )
