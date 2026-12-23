"""DEV-14: dữ liệu cho trang Chi tiết ca và trang Phê duyệt.

Số kỳ vọng của ORD-01319 lấy từ ADR-004 (docs/DECISIONS.md); số người duyệt theo [ĐỀ tr.4 §6.4];
tên người duyệt mô phỏng lấy từ config/users.yaml.
"""

from __future__ import annotations

import py_compile
import sqlite3
from datetime import datetime
from types import SimpleNamespace
from typing import get_args

import overview
import pytest
from case_ui import STALE, decide, detail_session, load_detail
from session import Scope
from streamlit.testing.v1 import AppTest

from mra import api, config
from mra.fmt import (
    ACTION_STATUS_VI,
    ACTION_TYPE_VI,
    action_status,
    action_type,
    event_label,
    when,
)
from mra.governance.masking import Directory, Masker, directory_for, find_leaks, fold
from mra.types import ActionStatus, ActionType, ScopeError


def test_every_action_type_has_a_plain_label():
    assert set(ACTION_TYPE_VI) == set(get_args(ActionType))
    assert action_type("claim") == "Đòi tiền"
    assert action_type("mã lạ") == "mã lạ"


def test_every_action_status_has_a_plain_label():
    assert set(ACTION_STATUS_VI) == set(get_args(ActionStatus))
    assert action_status("proposed") == "Chờ duyệt"


def test_history_uses_plain_words_and_local_time():
    assert event_label("approve") == "Đã duyệt đề xuất"
    assert event_label("mã lạ") == "mã lạ"
    assert when("2026-12-22T22:55:20+07:00") == "22:55 22/12/2026"


@pytest.mark.parametrize(
    "page", ["3_Chi_tiet_ca.py", "5_Phe_duyet.py", "6_Audit.py", "7_Dong_y.py"]
)
def test_pages_compile(page):
    py_compile.compile(str(config.ROOT / "app" / "pages" / page), doraise=True)


@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


# ---------------------------------------------------------------------------
# Đường đi của tiền: báo có ứng viên cho TRANSFER_UNMATCHED (ca demo 4, ADR-004)
# ---------------------------------------------------------------------------
@pytest.mark.data
def test_transfer_unmatched_shows_the_bank_candidate(rapi):
    path = rapi.money_path("ORD-01319", "MCH-005")
    assert path["bank_lines"] == []  # chưa gắn vào đơn
    assert path["bank_candidates"] == [
        {
            "statement_line_id": "BNK-000234",
            "booking_date": "2026-10-19",
            "amount_vnd": 178_000,
            "shared": False,
        }
    ]
    # Đơn đặt thứ Hai 19/10/2026; cộng 3 ngày làm việc là thứ Năm 22/10/2026.
    assert path["transfer_window"] == {"start": "2026-10-19", "end": "2026-10-22"}
    # Bẫy ADR-004: dòng của MCH-037 trùng tên người chuyển không bao giờ hiện ở view MCH-005.
    assert "BNK-001855" not in repr(path)


@pytest.mark.data
def test_orders_without_pending_transfer_have_no_candidates(rapi):
    path = rapi.money_path("ORD-00047", "MCH-018")
    assert path["bank_candidates"] == [] and path["transfer_window"] is None


# ---------------------------------------------------------------------------
# Trang Phê duyệt: đề xuất đang chờ
# ---------------------------------------------------------------------------
def _of_order(rows, order_id):
    return {row["type"]: row for row in rows if row["order_id"] == order_id}


@pytest.mark.data
def test_pending_actions_follow_the_approval_state(rapi):
    mine = _of_order(rapi.pending_actions("MCH-011"), "ORD-00373")
    assert set(mine) == {"refund", "book_correction", "claim"}
    assert all(r["status"] == "proposed" and r["approvals_done"] == 0 for r in mine.values())
    book = mine["book_correction"]
    assert (book["required_approvals"], book["changes_books"]) == (2, True)  # đổi sổ → 2 người

    rapi.approve(mine["refund"]["action_id"], "Ops thanh toán 2", "MCH-011")  # 1 người là đủ
    rapi.approve(book["action_id"], "Ops thanh toán 1", "MCH-011")  # người 1 trên 2
    rapi.approve(mine["claim"]["action_id"], "Ops thanh toán 1", "MCH-011", decision="reject",
                 comment="Thiếu biên bản đối soát")

    after = _of_order(rapi.pending_actions("MCH-011"), "ORD-00373")
    assert set(after) == {"book_correction"}
    assert (after["book_correction"]["approvals_done"], after["book_correction"]["status"]) == (
        1,
        "approved_1",
    )


@pytest.mark.data
def test_pending_actions_follow_the_queue_order(rapi):
    rows = rapi.pending_actions("MCH-011")
    cases = list(dict.fromkeys(row["case_id"] for row in rows))
    queue = [q["case_id"] for q in rapi.exception_queue("MCH-011", include_in_transit=True)]
    assert set(cases) <= set(queue)
    assert cases == [case_id for case_id in queue if case_id in set(cases)]


@pytest.mark.data
def test_pending_actions_are_scoped_to_the_merchant(rapi):
    with pytest.raises(api.ScopeError):
        rapi.pending_actions("MCH-999")
    rows = rapi.pending_actions("MCH-005")
    for row in rows:
        rapi.require_order(row["order_id"], "MCH-005")  # đơn của merchant khác sẽ báo ScopeError
    book = _of_order(rows, "ORD-01319")["book_correction"]
    assert (book["amount_vnd"], book["required_approvals"]) == (178_000, 2)  # ADR-004


# ---------------------------------------------------------------------------
# EXT-03: ticket vận hành của ca
# ---------------------------------------------------------------------------
def test_case_tickets_cover_every_order_of_the_case_masked_and_scoped(monkeypatch):
    owner = "SHOP-1"

    def ticket(ticket_id, order_id, day, merchant=owner, note="Chờ kiểm tra hồ sơ."):
        opened = datetime(2026, 10, day, 9, 30)
        return {
            "ticket_id": ticket_id,
            "merchant_id": merchant,
            "order_id": order_id,
            "opened_at": opened,
            "updated_at": opened,
            "status": "open",
            "priority": "low",
            "assigned_team": "merchant_finance",
            "symptom": "Kiểm tra đơn",
            "amount_claimed_vnd": 150_000,
            "latest_note": note,
        }

    tickets = [
        ticket("TKT-A", "ORD-A", 5, note="Nguyễn Văn Mẫu đã gửi chứng từ"),
        ticket("TKT-B", "ORD-B", 1, note="Gọi lại số 0912345678"),
        ticket("TKT-OTHER-ORDER", "ORD-C", 2),
        ticket("TKT-FOREIGN", "ORD-A", 3, merchant="SHOP-2"),
    ]

    def case_result(order_id, merchant_id):
        if merchant_id != owner or order_id not in ("ORD-A", "ORD-B"):
            raise ScopeError("Sai merchant")
        return SimpleNamespace(order_ids=("ORD-A", "ORD-B"))

    directory = Directory(people=frozenset({fold("Nguyễn Văn Mẫu")}))
    ds = SimpleNamespace(records={"ops_tickets": tickets}.__getitem__)
    monkeypatch.setattr(api, "_case_result", case_result)
    monkeypatch.setattr(api, "dataset", lambda: ds)
    monkeypatch.setattr(api, "masker_for", lambda _, shop: Masker(shop, directory))

    rows = api.case_tickets("ORD-B", owner)
    assert [r["ticket_id"] for r in rows] == ["TKT-B", "TKT-A"]  # cả 2 đơn, mở trước lên trước
    assert rows[0]["opened_at"] == "2026-10-01T09:30:00"
    assert rows[0]["latest_note"] == "(đã ẩn vì có thông tin cá nhân)"  # còn số điện thoại
    assert rows[1]["latest_note"].startswith("KH-") and "Mẫu" not in repr(rows)
    assert rows[1]["amount_claimed_vnd"] == 150_000
    with pytest.raises(ScopeError):
        api.case_tickets("ORD-A", "SHOP-2")


@pytest.mark.data
def test_case_tickets_of_a_two_order_case_are_scoped(rapi):
    tickets = rapi.case_tickets("ORD-00219", "MCH-015")  # cặp ORDER_MAPPING_ERROR
    assert tickets and tickets == rapi.case_tickets("ORD-00220", "MCH-015")
    assert all(t["merchant_id"] == "MCH-015" for t in tickets)
    assert not find_leaks(tickets, directory_for(rapi.dataset()))
    with pytest.raises(ScopeError):
        rapi.case_tickets("ORD-00219", "MCH-018")


@pytest.fixture
def component(monkeypatch):
    props, clicks = {}, []

    def render(**kwargs):
        props.update(kwargs)
        if clicks:
            return clicks.pop(0)

    monkeypatch.setattr(overview, "overview", render)
    return props, clicks


def _case_page(merchant_id, order_id, role="owner", team=None):
    at = AppTest.from_file(str(config.ROOT / "app" / "Home.py"), default_timeout=60)
    at.session_state["scope"] = Scope(merchant_id, role, team)
    at.query_params["order"] = order_id
    return at.switch_page("pages/3_Chi_tiet_ca.py").run()


@pytest.mark.data
def test_selected_proposal_comes_first_without_changing_rights(rapi, component):
    at = AppTest.from_file(str(config.ROOT / "app" / "Home.py"), default_timeout=60)
    at.session_state["scope"] = Scope("MCH-011", "owner")
    entries = rapi.pending_actions("MCH-011")
    target = _of_order(entries, "ORD-00373")["book_correction"]["action_id"]
    at.query_params.update(order="ORD-00373", source="approval", proposal=target)
    page = at.switch_page("pages/3_Chi_tiet_ca.py").run()
    assert not page.exception
    view = component[0]["detail"]
    assert view["selected"] == target
    proposals = view["actions"]
    assert proposals[0]["label"] == "Điều chỉnh sổ"
    assert len(proposals) == 3
    assert not any(a["names"] for a in proposals)


@pytest.mark.data
def test_case_page_lists_tickets_and_warns_against_a_duplicate_claim(rapi, component):
    at = _case_page("MCH-001", "ORD-01219")  # ca có đề xuất chờ duyệt và ticket đang mở
    assert not at.exception
    assert component[0]["detail"]["tickets"]
    assert component[0]["detail"]["duplicate_warning"]

    at = _case_page("MCH-018", "ORD-00047")  # ca demo không có ticket
    assert not at.exception
    assert not component[0]["detail"]["tickets"]
    assert not component[0]["detail"]["duplicate_warning"]


@pytest.mark.data
def test_case_page_says_the_system_approver_count_applies(rapi, monkeypatch, component):
    result = {
        "primary_root_cause": "DUPLICATE_CAPTURE", "status": "ok", "questions_for_human": [],
        "owner_summary_vi": "Khách bị thu hai lần. Các việc này chờ hai người duyệt.",
        "reasoning_steps": [
            {"text_vi": "Hoàn tiền cần hai người duyệt.", "evidence_ids": ["ORD-00373"]}
        ],
        "proposed_action": {"draft_text_vi": "Việc sửa sổ cần hai người duyệt."},
    }
    monkeypatch.setattr(api, "ai_analysis", lambda *_: {
        "result": result, "violations": [], "round": 1, "requested": [], "added": [],
    })
    at = _case_page("MCH-011", "ORD-00373")
    assert not at.exception
    view = component[0]["detail"]
    # Câu trái với số của hệ thống bị ẩn và có báo; câu đúng vẫn hiện.
    ai = view["analysis"]
    assert (ai["summary"], ai["steps"][0]["text_vi"], ai["draft"], ai["hidden"]) == (
        "Khách bị thu hai lần.", "(câu đã ẩn)", "Việc sửa sổ cần hai người duyệt.", True
    )
    assert ai["approvers"] == (
        "Hoàn tiền cho khách 1 người · Điều chỉnh sổ 2 người · Đòi tiền 1 người"
    )
    assert ai["name"] == "Bị trừ tiền hai lần"
    assert [a["required_approvals"] for a in view["actions"]] == [1, 2, 1]


@pytest.mark.data
@pytest.mark.parametrize(("exc", "text"), [
    (RuntimeError("Đề xuất vừa thay đổi, hãy mở lại ca trước khi duyệt"), "vừa thay đổi"),
    (sqlite3.OperationalError("database is locked"), "Chưa lưu được quyết định"),
])
def test_case_page_shows_a_failed_vote_instead_of_crashing(
    rapi, monkeypatch, component, exc, text
):
    def changed(*_, **__):
        raise exc

    monkeypatch.setattr(api, "approve", changed)
    at = _case_page("MCH-011", "ORD-00373", "approver", "payment_ops")
    props, clicks = component
    action = props["detail"]["actions"][0]
    clicks.append(dict(action="decision", ticket=props["detail_key"], decision="approve",
                       name=action["names"][0], proposal=action["action_id"]))
    at.run()
    assert not at.exception
    assert props["notice"]["error"] and text in props["notice"]["text"]


@pytest.mark.data
def test_detail_cannot_reuse_another_team_or_merchants_case(rapi):
    for scope in (Scope("MCH-011", "approver", "carrier_ops"), Scope("MCH-018", "owner")):
        with pytest.raises(ScopeError):
            load_detail(scope, "ORD-00373")


@pytest.mark.data
def test_decision_requires_the_viewed_proposal_and_valid_actor(rapi):
    state = {}
    scope = Scope("MCH-011", "approver", "payment_ops")
    view = load_detail(scope, "ORD-00373")
    target = view["actions"][0]
    event = dict(proposal=target["action_id"], name=target["names"][0], decision="approve")
    for change in ({"name": "không hợp lệ"}, {"proposal": "CASE-ORD-00047-A1"},
                   {"decision": "reject", "comment": "  "}):
        event["ticket"] = detail_session(scope, "ORD-00373", view, state)["ticket"]
        assert decide(scope, event | change, state)["error"]
    assert not rapi.audit_log(scope.merchant_id, view["case"]["case_id"])

    event["ticket"] = detail_session(scope, "ORD-00373", view, state)["ticket"]
    assert decide(Scope("MCH-011", "owner"), event, state) is None
    assert decide(scope, event | {"ticket": "old"}, state) is None
    assert not decide(scope, event, state)["error"]
    assert decide(scope, event, state) is None
    assert len(rapi.audit_log(scope.merchant_id, view["case"]["case_id"])) == 1


@pytest.mark.data
def test_detail_uses_original_snapshot_when_another_user_approved(rapi):
    state = {}
    scope = Scope("MCH-018", "approver", "carrier_ops")
    view = load_detail(scope, "ORD-00047")
    session = detail_session(scope, "ORD-00047", view, state)
    [target] = view["actions"]
    name = target["names"][0]
    rapi.approve(target["action_id"], name, scope.merchant_id)
    detail_session(scope, "ORD-00047", load_detail(scope, "ORD-00047"), state)
    event = dict(ticket=session["ticket"], proposal=target["action_id"], name=name,
                 decision="reject", comment="Kiểm tra lại")
    assert decide(scope, event, state) == {"error": True, "text": STALE}


@pytest.mark.data
def test_case_page_after_approval_reads_in_plain_words(rapi, component):
    [action] = rapi.case("ORD-00047", "MCH-018")["actions"]
    [name, *_] = rapi.eligible_approvers(action["action_id"], "MCH-018")
    rapi.approve(action["action_id"], name, "MCH-018")

    page = _case_page("MCH-018", "ORD-00047")
    assert not page.exception
    view = component[0]["detail"]
    assert view["case"]["follow_up"]["recheck_date"] == "2026-12-11"
    [trail] = view["actions"][0]["history"]
    assert trail.startswith(f"Đã duyệt đề xuất: {name} (vận hành vận chuyển), lúc ")
    [row] = view["history"]
    assert row["label"] == "Đã duyệt đề xuất"
    assert row["change"] == "Chờ duyệt → Sẵn sàng xử lý thủ công"
