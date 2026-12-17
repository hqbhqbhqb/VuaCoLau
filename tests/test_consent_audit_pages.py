"""UI-06: trang Đồng ý chia sẻ và trang Nhật ký audit chạy thật bằng Streamlit AppTest."""

from __future__ import annotations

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


def _share_button(at: AppTest):
    return next(b for b in at.button if b.label == "Tạo bản chia sẻ doanh thu")


@pytest.mark.data
def test_share_locked_until_owner_consents(rapi):
    at = _run("7_Dong_y.py", "owner")
    assert not at.exception
    assert _share_button(at).disabled  # chưa đồng ý → khóa

    at.checkbox[0].check()
    at.button(key="FormSubmitter:consent-Ghi đồng ý").click().run()
    assert rapi.consents("MCH-018")[0]["active"]
    assert not _share_button(at).disabled

    _share_button(at).click().run()
    assert at.metric[0].label == "Doanh thu đã xác minh"
    events = {e["event"]: e for e in rapi.audit_log("MCH-018")}
    assert {"consent_granted", "verified_revenue_shared"} <= set(events)
    shared = events["verified_revenue_shared"]
    assert (shared["actor"], shared["role"]) == ("Chủ shop MCH-018", "chu_shop")


@pytest.mark.data
def test_accountant_cannot_grant_consent(rapi):
    at = _run("7_Dong_y.py", "accountant")
    assert not at.exception
    assert not at.checkbox  # không có form đồng ý
    assert _share_button(at).disabled


@pytest.mark.data
def test_audit_page_lists_and_filters(rapi):
    at = _run("6_Audit.py", "owner")
    assert at.info  # chưa có sự kiện
    rapi.record_consent("MCH-018", "Chủ shop MCH-018")
    at = _run("6_Audit.py", "owner")
    assert not at.exception
    assert len(at.dataframe) == 1
    assert at.dataframe[0].value["Việc"].tolist() == ["consent_granted"]


@pytest.mark.data
def test_approver_role_is_kept_out(rapi):
    for page in ("6_Audit.py", "7_Dong_y.py"):
        at = _run(page, "approver", "payment_ops")
        assert at.warning and not at.dataframe
