"""DEV-13: duyệt 1/2 người, maker ≠ checker, audit nối nguồn, đồng ý của merchant.

Kỳ vọng lấy từ brief DEV-13 (03 §7), 03 §5.5 và ĐỀ tr.4 §6.4 / tr.11 — không lấy từ kết quả code:

- ``required_approvals`` = 2 khi số tiền > 1.000.000 (lớn hơn hẳn) hoặc đổi sổ: 1.000.000 → 1,
  1.000.001 → 2.
- ORD-00373 (MCH-011): đề xuất bút toán cần 2 người; cùng một tên duyệt lần 2 → bị từ chối.
- Người duyệt 1 thuộc owner_team; người duyệt 2 là chủ shop / kế toán trưởng / kế toán dịch vụ,
  khác người 1 và khác người sửa nháp. Đủ người → ``ready_manual``. Không có hàm thực hiện.
- Mỗi bước ghi audit: thời điểm, người, vai trò, việc, ca, bằng chứng, trạng thái trước/sau.
- Đồng ý: merchant, người đồng ý, thời điểm, mục đích, thu hồi được; ``verified_revenue_share``
  ``raise`` khi chưa có đồng ý. Góp vốn của MCH-018 (04 §5: 80.000.000 ngày 15/09) không phải
  doanh thu.
"""

from __future__ import annotations

import json
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from mra import api, config, loader
from mra.governance import approvals, audit
from mra.governance.approvals import ApprovalError
from mra.governance.consent import ConsentError
from mra.governance.masking import Directory, Masker, fold
from mra.store import Store, content_hash
from mra.types import CaseResult, ProposedAction

SRC = Path(__file__).resolve().parents[1] / "src"
FORBIDDEN_DEF = re.compile(r"def\s+(execute|send|post_journal|refund_now)\w*\s*\(", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Luật thuần (không cần dataset)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("amount", "books", "expected"),
    [(1_000_000, False, 1), (1_000_001, False, 2), (0, True, 2), (8_193, False, 1)],
)
def test_required_approvals_threshold(amount, books, expected):
    assert approvals.required_approvals(amount, books) == expected


def test_no_function_executes_anything():
    hits = [
        f"{path.relative_to(SRC)}:{n}"
        for path in SRC.rglob("*.py")
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if FORBIDDEN_DEF.search(line)
    ]
    assert hits == []


def _action(owner="payment_ops", amount=931_000, books=True, status="proposed", needed=None):
    return {
        "owner_team": owner,
        "amount_vnd": amount,
        "changes_books": int(books),
        "required_approvals": needed or approvals.required_approvals(amount, books),
        "status": status,
    }


def _vote(name, decision="approve"):
    return {"approver": name, "decision": decision}


def test_first_approver_must_belong_to_owner_team():
    with pytest.raises(ApprovalError, match="Người duyệt 1 phải thuộc đội"):
        approvals.check_decision(_action(), "Tài chính shop 1", "MCH-011", "approve", [])
    with pytest.raises(ApprovalError, match="Người duyệt 1"):
        approvals.check_decision(_action(), "Chủ shop MCH-011", "MCH-011", "approve", [])
    first = approvals.check_decision(_action(), "ops thanh toán 1", "MCH-011", "approve", [])
    assert (first.step, first.new_status, first.user.name) == (1, "approved_1", "Ops thanh toán 1")


def test_second_approver_is_a_different_checker():
    votes = [_vote("Ops thanh toán 1")]
    with pytest.raises(ApprovalError, match="người duyệt tiếp theo phải là người khác"):
        approvals.check_decision(_action(), "Ops thanh toán 1", "MCH-011", "approve", votes)
    with pytest.raises(ApprovalError, match="Người duyệt 2 phải là chủ shop"):
        approvals.check_decision(_action(), "Ops thanh toán 2", "MCH-011", "approve", votes)
    for name in ("Chủ shop MCH-011", "Kế toán trưởng MCH-011", "Kế toán dịch vụ 1"):
        second = approvals.check_decision(_action(), name, "MCH-011", "approve", votes)
        assert (second.step, second.new_status) == (2, "ready_manual")


def test_maker_cannot_approve_and_users_are_scoped_to_their_merchant():
    votes = [_vote("Ops thanh toán 1")]
    with pytest.raises(ApprovalError, match="sửa nháp"):
        approvals.check_decision(
            _action(), "Chủ shop MCH-011", "MCH-011", "approve", votes, makers=["chủ shop mch-011"]
        )
    with pytest.raises(ApprovalError, match="không có trong danh sách"):
        approvals.check_decision(_action(), "Chủ shop MCH-018", "MCH-011", "approve", votes)
    with pytest.raises(ApprovalError, match="không có trong danh sách"):
        approvals.check_decision(_action(), "Người lạ", "MCH-011", "approve", [])
    with pytest.raises(ApprovalError, match="Cần ghi tên"):
        approvals.check_decision(_action(), "  ", "MCH-011", "approve", [])
    with pytest.raises(ApprovalError, match="decision"):
        approvals.check_decision(_action(), "Ops thanh toán 1", "MCH-011", "execute", [])


def test_one_approval_actions_close_after_the_owner_team_and_rules_cannot_be_weakened():
    small = _action(amount=1_000_000, books=False)
    done = approvals.check_decision(small, "Ops thanh toán 2", "MCH-001", "approve", [])
    assert done.new_status == "ready_manual"
    closed = _action(amount=1_000_000, books=False, status="ready_manual")
    with pytest.raises(ApprovalError, match="ready_manual"):
        approvals.check_decision(closed, "Kế toán dịch vụ 1", "MCH-001", "approve", [])
    # Dòng lưu ghi 1 người nhưng số tiền > 1.000.000: luật §5.5 vẫn đòi người thứ hai.
    tampered = _action(amount=1_000_001, books=False, needed=1)
    assert approvals.check_decision(
        tampered, "Ops thanh toán 1", "MCH-001", "approve", []
    ).new_status == "approved_1"
    rejected = approvals.check_decision(_action(), "Ops thanh toán 1", "MCH-011", "reject", [])
    assert rejected.new_status == "rejected"


def test_eligible_approvers_follow_the_step():
    first = approvals.eligible_approvers(_action(owner="carrier_ops"), "MCH-018", [])
    assert first == ["Ops vận chuyển 1", "Ops vận chuyển 2"]
    second = approvals.eligible_approvers(
        _action(owner="carrier_ops"), "MCH-018", [_vote("Ops vận chuyển 1")],
        makers=["Kế toán trưởng MCH-018"],
    )
    assert second == ["Kế toán dịch vụ 1", "Chủ shop MCH-018"]
    assert approvals.eligible_approvers(_action(status="rejected"), "MCH-018", []) == []


def test_users_file_is_generic_and_validated(tmp_path):
    names = [u.name for u in approvals.users_for("MCH-018")]
    assert len(names) == len({n.casefold() for n in names})
    teams = {u.team for u in approvals.users_for("MCH-018")}
    assert set(approvals.OWNER_TEAMS) | set(approvals.CHECKER_TEAMS) == teams
    bad = tmp_path / "users.yaml"
    bad.write_text("users:\n  - {name: A, team: hacker, merchants: ['*']}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="đội không hợp lệ"):
        approvals.users_for("MCH-001", bad)
    dup = tmp_path / "dup.yaml"
    dup.write_text(
        "users:\n  - {name: A, team: payment_ops, merchants: ['*']}\n"
        "  - {name: a, team: payment_ops, merchants: ['*']}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="trùng"):
        approvals.users_for("MCH-001", dup)


def test_audit_problems_flags_missing_fields():
    good = {
        "ts": "2026-12-13T09:00:00+07:00", "merchant_id": "MCH-011", "actor": "Ops thanh toán 1",
        "role": "payment_ops", "event": "approve", "case_id": "CASE-ORD-00373",
        "action_id": "CASE-ORD-00373-A2", "source_ids": ["PAY-000375"],
        "before": {"status": "proposed"}, "after": {"status": "approved_1"},
    }
    assert audit.problems(good) == []
    assert "thiếu bản ghi nguồn (source_ids)" in audit.problems({**good, "source_ids": []})
    assert "thiếu actor" in audit.problems({**good, "actor": ""})
    assert audit.problems({**good, "event": "consent_granted", "source_ids": ["PAY-1"]}) == [
        "thiếu mã đồng ý (consent:<id>)"]


# ---------------------------------------------------------------------------
# Kho kết quả: nháp đã sửa, maker, migrate file cũ (không cần dataset)
# ---------------------------------------------------------------------------
def _case(amount=931_000, draft="nháp engine") -> CaseResult:
    action = ProposedAction(
        action_id="CASE-ORD-9-A1", case_id="CASE-ORD-9", type="book_correction",
        owner_team="payment_ops", recipient="Kế toán", amount_vnd=amount, changes_books=True,
        required_approvals=2, journal_lines=[("112", amount, 0), ("131", 0, amount)],
        draft_text=draft,
    )
    return CaseResult(
        case_id="CASE-ORD-9", merchant_id="MCH-011", order_ids=("ORD-9",),
        primary_code="DUPLICATE_CAPTURE", secondary_codes=(), is_exception=True,
        loss_stage="excess", exposure_vnd=-amount, owner_team="payment_ops", priority="P1",
        days_overdue=None, aging_bucket="-", next_check_date=None, evidence_ids=("PAY-9",),
        actions=[action], order_exposures={"ORD-9": -amount},
    )


def test_edited_draft_survives_recompute_until_the_engine_changes(tmp_path):
    store = Store(tmp_path / "r.sqlite")
    store.sync_case(_case())
    row = store.action("CASE-ORD-9-A1")
    store.record_decision(
        action=row, approver="Ops thanh toán 1", role="payment_ops", decision="approve",
        comment="", new_status="approved_1", source_ids=["PAY-9"],
    )
    row = store.action("CASE-ORD-9-A1")
    result = store.edit_draft(
        action=row, editor="Kế toán trưởng MCH-011", role="ke_toan_truong",
        draft_text="nháp đã sửa", source_ids=["PAY-9"],
    )
    assert result["status"] == "proposed" and result["makers"] == ["Kế toán trưởng MCH-011"]
    row = store.action("CASE-ORD-9-A1")
    assert row["draft_override"] == "nháp đã sửa" and store.approvals("CASE-ORD-9-A1") == []
    assert len(store.approvals("CASE-ORD-9-A1", current_only=False)) == 1  # còn để tra
    store.sync_case(_case())  # engine soạn lại y hệt → giữ nháp đã sửa + maker
    kept = store.action("CASE-ORD-9-A1")
    assert (kept["draft_override"], json.loads(kept["makers"])) == (
        "nháp đã sửa", ["Kế toán trưởng MCH-011"])
    store.sync_case(_case(amount=931_001))  # engine đổi số → bỏ nháp đã sửa, về proposed
    reset = store.action("CASE-ORD-9-A1")
    assert reset["draft_override"] is None and json.loads(reset["makers"]) == []
    assert reset["content_hash"] == content_hash(_case(amount=931_001).actions[0])
    events = [e["event"] for e in store.audit_events("MCH-011", "CASE-ORD-9")]
    assert events == ["approve", "draft_edited", "action_reset"]
    assert all(audit.problems(e) == [] for e in store.audit_events("MCH-011"))


def _cast(store, approver="Ops thanh toán 1", new_status="approved_1"):
    store.record_decision(
        action=store.action("CASE-ORD-9-A1"), approver=approver, role="payment_ops",
        decision="approve", comment="", new_status=new_status, source_ids=["PAY-9"],
    )


def _edit(store, text, row=None):
    store.edit_draft(
        action=row or store.action("CASE-ORD-9-A1"), editor="Kế toán trưởng MCH-011",
        role="ke_toan_truong", draft_text=text, source_ids=["PAY-9"],
    )


def test_old_votes_never_come_back(tmp_path):
    """Phiếu cũ hết hiệu lực hẳn, kể cả khi nội dung quay về như lúc được duyệt."""
    store = Store(tmp_path / "r.sqlite")
    votes = lambda: len(store.approvals("CASE-ORD-9-A1"))  # noqa: E731
    store.sync_case(_case())
    _cast(store)
    store.sync_case(_case())  # tính lại y hệt → giữ phiếu
    assert (votes(), store.action("CASE-ORD-9-A1")["status"]) == (1, "approved_1")
    _edit(store, "nháp khác")  # A → B → A
    _edit(store, "nháp engine")
    assert votes() == 0
    _cast(store)
    assert votes() == 1  # phiếu mới sau lần sửa vẫn tính
    moved = _case()
    moved.actions = [replace(moved.actions[0], owner_team="carrier_ops")]
    store.sync_case(moved)  # đổi bộ phận duyệt
    assert (votes(), store.action("CASE-ORD-9-A1")["status"]) == (0, "proposed")
    matched = replace(moved, primary_code="NONE", actions=[])
    for withdraw in (  # đề xuất bị rút rồi xuất hiện lại y hệt: cả ba đường ghi
        lambda: store.sync_cases([matched], prune=True),
        lambda: store.sync_cases([matched]),
        lambda: store.sync_case(matched),
    ):
        _cast(store, new_status="ready_manual")
        withdraw()
        assert store.action("CASE-ORD-9-A1") is None
        store.sync_case(moved)
        assert (votes(), store.action("CASE-ORD-9-A1")["status"]) == (0, "proposed")
        event = store.audit_events("MCH-011")[-1]  # follow-up đọc trạng thái cuối từ đây
        assert (event["event"], event["after"]) == ("action_reset", {"status": "proposed"})
        assert audit.problems(event) == []
    assert len(store.approvals("CASE-ORD-9-A1", current_only=False)) == 5  # còn để tra


@pytest.mark.parametrize("change", ["team", "maker"])
def test_a_vote_on_an_old_page_is_refused(tmp_path, change):
    store = Store(tmp_path / "r.sqlite")
    store.sync_case(_case())
    seen = store.action("CASE-ORD-9-A1")
    if change == "team":
        moved = _case()
        moved.actions = [replace(moved.actions[0], owner_team="carrier_ops")]
        store.sync_case(moved)
    else:  # lưu nháp không đổi chữ: người lưu thành maker
        _edit(store, "nháp engine")
    with pytest.raises(RuntimeError):
        store.record_decision(
            action=seen, approver="Ops thanh toán 1", role="payment_ops", decision="approve",
            comment="", new_status="approved_1", source_ids=["PAY-9"],
        )


@pytest.mark.parametrize(
    ("status", "team", "expected"),
    [("proposed", "payment_ops", ("proposed", 0)), ("approved_1", "carrier_ops", ("proposed", 0)),
     ("approved_1", "payment_ops", ("approved_1", 1))],
)
def test_votes_revived_by_the_old_version_are_dropped_on_upgrade(tmp_path, status, team, expected):
    path = tmp_path / "r.sqlite"
    store = Store(path)
    store.sync_case(_case())
    _cast(store)
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE actions SET status = ?, owner_team = ?", (status, team))
        conn.execute("ALTER TABLE actions DROP COLUMN votes_after")
    conn.close()
    store = Store(path)
    row = store.action("CASE-ORD-9-A1")
    assert (row["status"], len(store.approvals("CASE-ORD-9-A1"))) == expected


def test_upgrade_resets_an_approval_whose_draft_was_edited_after_the_first_vote(tmp_path):
    path = tmp_path / "r.sqlite"
    store = Store(path)
    store.sync_case(_case())
    _cast(store)
    row = store.action("CASE-ORD-9-A1")
    _edit(store, "nháp khác")
    with sqlite3.connect(path) as conn:  # bản cũ: nháp quay về như cũ thì phiếu đầu sống lại
        conn.execute(
            "UPDATE actions SET status = 'ready_manual', content_hash = ?, draft_override = NULL",
            (row["content_hash"],),
        )
        conn.execute("ALTER TABLE actions DROP COLUMN votes_after")
    conn.close()
    with ThreadPoolExecutor(8) as pool:  # nhiều phiên cùng mở file cũ
        stores = list(pool.map(lambda _: Store(path), range(8)))
    assert stores[0].action("CASE-ORD-9-A1")["status"] == "proposed"
    assert stores[0].approvals("CASE-ORD-9-A1") == []
    last = stores[0].audit_events("MCH-011")
    assert last[-1]["source_ids"]
    assert [e["event"] for e in last] == ["approve", "draft_edited", "action_reset"]


def test_withdraw_missing_only_touches_the_given_merchant(tmp_path):
    store = Store(tmp_path / "r.sqlite")
    store.sync_case(_case())
    _cast(store)
    assert store.withdraw_missing("MCH-012", []) == 0
    assert store.withdraw_missing("MCH-011", [_case()]) == 0
    with ThreadPoolExecutor(4) as pool:  # ca đã tách hoặc không còn phân loại được; bốn trang mở
        gone = list(pool.map(lambda _: store.withdraw_missing("MCH-011", []), range(4)))
    assert sum(gone) == 1
    events = [e["event"] for e in store.audit_events("MCH-011")]
    assert events == ["approve", "action_withdrawn"]
    store.sync_case(_case())
    assert store.action("CASE-ORD-9-A1")["status"] == "proposed"
    assert store.approvals("CASE-ORD-9-A1") == []


def test_a_stale_draft_cannot_reopen_a_decided_action(tmp_path):
    store = Store(tmp_path / "r.sqlite")
    store.sync_case(_case())
    _cast(store)
    seen = store.action("CASE-ORD-9-A1")  # phiên khác đọc lúc còn 1/2 người
    _cast(store, "Kế toán dịch vụ 1", "ready_manual")
    with pytest.raises(RuntimeError, match="vừa thay đổi"):
        _edit(store, "nháp cũ", row=seen)
    assert store.action("CASE-ORD-9-A1")["status"] == "ready_manual"
    assert [e["event"] for e in store.audit_events("MCH-011")] == ["approve", "approve"]


@pytest.fixture()
def seeded(tmp_path, monkeypatch):
    """``api`` trên kho tạm có một ca tổng hợp; không cần dataset."""
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    api.store().sync_case(_case())
    yield api
    api.reset()


def test_buyer_data_in_a_comment_is_masked_before_it_is_stored(seeded, monkeypatch):
    directory = Directory(people=frozenset({fold("Nguyễn Văn Mẫu")}))
    monkeypatch.setattr(api, "dataset", lambda: None)
    monkeypatch.setattr(api, "masker_for", lambda _, shop: Masker(shop, directory))
    done = seeded.approve(
        "CASE-ORD-9-A1", "Ops thanh toán 1", "MCH-011",
        comment="Khách Nguyen Van Mau 0901 234 567, mau@example.com xác nhận PAY-000375 931.000 đ",
    )
    stored = seeded.store().approvals("CASE-ORD-9-A1")[0]["comment"]
    assert re.fullmatch(
        r"Khách KH-\w{4} \[đã ẩn\], \[đã ẩn\] xác nhận PAY-000375 931\.000 đ", stored
    )
    assert done["action"]["approvals"][0]["comment"] == stored
    assert [e["comment"] for e in seeded.store().audit_events("MCH-011")] == [stored]


def test_partial_payment_alternatives_cannot_both_be_approved(seeded):
    case = _case()
    collect = replace(
        case.actions[0], action_id="CASE-ORD-9-A2", type="collect", changes_books=False,
        required_approvals=1, journal_lines=[],
    )
    pair = replace(case, primary_code="PARTIAL_PAYMENT", actions=[*case.actions, collect])
    seeded.store().sync_case(pair)
    seeded.approve("CASE-ORD-9-A1", "Ops thanh toán 1", "MCH-011")  # mới 1/2 người đã chặn
    with pytest.raises(ApprovalError, match="hai phương án thay thế nhau"):
        seeded.approve("CASE-ORD-9-A2", "Ops thanh toán 1", "MCH-011")
    assert seeded.store().action("CASE-ORD-9-A2")["status"] == "proposed"
    # Từ chối phương án kia thì vẫn duyệt được; phương án đang duyệt đi tiếp bình thường.
    rejected = seeded.store().action("CASE-ORD-9-A2")
    seeded.store().record_decision(
        action=rejected, approver="Ops thanh toán 1", role="payment_ops", decision="reject",
        comment="Chọn giảm công nợ", new_status="rejected", source_ids=["PAY-9"],
    )
    done = seeded.approve("CASE-ORD-9-A1", "Kế toán trưởng MCH-011", "MCH-011")
    assert done["status"] == "ready_manual"


def test_only_one_of_two_simultaneous_decisions_is_accepted(seeded):
    kb = seeded.store()
    row = kb.action("CASE-ORD-9-A1")  # hai phiên cùng đọc trạng thái "proposed"
    vote = dict(action=row, role="payment_ops", comment="", source_ids=["PAY-9"])
    kb.record_decision(
        **vote, approver="Ops thanh toán 1", decision="approve", new_status="approved_1"
    )
    with pytest.raises(RuntimeError, match="vừa thay đổi"):
        kb.record_decision(
            **vote, approver="Ops thanh toán 2", decision="reject", new_status="rejected"
        )
    assert kb.action("CASE-ORD-9-A1")["status"] == "approved_1"
    assert [e["event"] for e in kb.audit_events("MCH-011")] == ["approve"]


def test_old_results_file_is_migrated(tmp_path):
    path = tmp_path / "old.sqlite"
    with sqlite3.connect(path) as conn:  # bảng actions của DEV-07 (chưa có cột nháp/maker)
        conn.execute(
            """CREATE TABLE actions (action_id TEXT PRIMARY KEY, case_id TEXT NOT NULL,
               merchant_id TEXT NOT NULL, type TEXT NOT NULL, owner_team TEXT NOT NULL,
               recipient TEXT NOT NULL, amount_vnd INTEGER NOT NULL,
               changes_books INTEGER NOT NULL, required_approvals INTEGER NOT NULL,
               journal_lines TEXT NOT NULL, draft_text TEXT NOT NULL,
               content_hash TEXT NOT NULL, status TEXT NOT NULL, updated_at TEXT NOT NULL)"""
        )
        action = _case().actions[0]
        conn.execute(
            "INSERT INTO actions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (action.action_id, action.case_id, "MCH-011", action.type, action.owner_team,
             action.recipient, action.amount_vnd, 1, 2, '[["112", 931000, 0], ["131", 0, 931000]]',
             action.draft_text, content_hash(action), "approved_1", "2026-12-12T10:00:00+07:00"),
        )
    store = Store(path)
    row = store.action("CASE-ORD-9-A1")
    assert row["engine_hash"] == row["content_hash"] and json.loads(row["makers"]) == []
    store.sync_case(_case())  # cùng nội dung → trạng thái cũ được giữ
    assert store.action("CASE-ORD-9-A1")["status"] == "approved_1"


# ---------------------------------------------------------------------------
# Qua api với dữ liệu thật
# ---------------------------------------------------------------------------
@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


def _ord_00373(rapi):
    case = rapi.case("ORD-00373", "MCH-011")
    by_type = {a["type"]: a for a in case["actions"]}
    return case, by_type


@pytest.mark.data
def test_ord_00373_journal_needs_two_different_approvers(rapi):
    case, by_type = _ord_00373(rapi)
    book = by_type["book_correction"]
    assert (book["required_approvals"], book["changes_books"]) == (2, True)
    first = rapi.approve(book["action_id"], "Ops thanh toán 1", "MCH-011")
    assert (first["status"], first["step"]) == ("approved_1", 1)
    with pytest.raises(ApprovalError, match="người khác"):
        rapi.approve(book["action_id"], "Ops thanh toán 1", "MCH-011")  # cùng tên lần 2
    with pytest.raises(ApprovalError, match="Người duyệt 2"):
        rapi.approve(book["action_id"], "Ops thanh toán 2", "MCH-011")  # không phải checker
    done = rapi.approve(book["action_id"], "Kế toán trưởng MCH-011", "MCH-011", comment="ok")
    assert done["status"] == "ready_manual"
    events = rapi.audit_log("MCH-011", case["case_id"])
    assert [(e["actor"], e["role"], e["event"], e["before"], e["after"]) for e in events] == [
        ("Ops thanh toán 1", "payment_ops", "approve", {"status": "proposed"},
         {"status": "approved_1"}),
        ("Kế toán trưởng MCH-011", "ke_toan_truong", "approve", {"status": "approved_1"},
         {"status": "ready_manual"}),
    ]
    for event in events:
        assert event["action_id"] == book["action_id"] and event["ts"]
        assert event["source_ids"] == case["evidence_ids"]
        assert audit.problems(event) == []
    refund = by_type["refund"]  # 931.000 ≤ 1.000.000, không đổi sổ → 1 người
    assert refund["required_approvals"] == 1
    assert rapi.approve(refund["action_id"], "Ops thanh toán 2", "MCH-011")["status"] == (
        "ready_manual")


@pytest.mark.data
def test_draft_editor_becomes_maker_and_cannot_approve(rapi):
    case, by_type = _ord_00373(rapi)
    book = by_type["book_correction"]
    rapi.approve(book["action_id"], "Ops thanh toán 1", "MCH-011")
    edited = rapi.edit_draft(
        book["action_id"], "Chủ shop MCH-011", "MCH-011", book["draft_text"] + "\nGhi chú thêm."
    )
    assert edited["status"] == "proposed"  # phiếu duyệt cũ không còn áp dụng cho nháp mới
    assert edited["action"]["makers"] == ["Chủ shop MCH-011"]
    assert edited["action"]["draft_edited"] and edited["action"]["approvals"] == []
    assert rapi.case("ORD-00373", "MCH-011")["actions"][1]["draft_text"].endswith("Ghi chú thêm.")
    rapi.approve(book["action_id"], "Ops thanh toán 1", "MCH-011")  # duyệt lại nội dung mới
    with pytest.raises(ApprovalError, match="sửa nháp"):
        rapi.approve(book["action_id"], "Chủ shop MCH-011", "MCH-011")
    assert rapi.eligible_approvers(book["action_id"], "MCH-011") == [
        "Kế toán dịch vụ 1", "Kế toán trưởng MCH-011"]
    assert rapi.approve(book["action_id"], "Kế toán dịch vụ 1", "MCH-011")["status"] == (
        "ready_manual")
    with pytest.raises(ApprovalError, match="ready_manual"):
        rapi.edit_draft(book["action_id"], "Chủ shop MCH-011", "MCH-011", "sửa nữa")
    events = rapi.audit_log("MCH-011", case["case_id"], event="draft_edited")
    assert [(e["actor"], e["before"], e["after"]) for e in events] == [
        ("Chủ shop MCH-011", {"status": "approved_1"}, {"status": "proposed"})]


@pytest.mark.data
def test_reject_closes_the_action(rapi):
    _, by_type = _ord_00373(rapi)
    claim = by_type["claim"]
    with pytest.raises(ApprovalError, match="lý do"):
        rapi.approve(claim["action_id"], "Ops thanh toán 1", "MCH-011", decision="reject")
    result = rapi.approve(
        claim["action_id"], "Ops thanh toán 1", "MCH-011", decision="reject", comment="Sai số"
    )
    assert result["status"] == "rejected"
    assert rapi.eligible_approvers(claim["action_id"], "MCH-011") == []
    with pytest.raises(ApprovalError, match="rejected"):
        rapi.approve(claim["action_id"], "Ops thanh toán 2", "MCH-011")


@pytest.mark.data
def test_governance_respects_merchant_scope(rapi):
    _, by_type = _ord_00373(rapi)
    action_id = by_type["refund"]["action_id"]
    for call in (
        lambda: rapi.approve(action_id, "Ops thanh toán 1", "MCH-018"),
        lambda: rapi.edit_draft(action_id, "Chủ shop MCH-018", "MCH-018", "x"),
        lambda: rapi.eligible_approvers(action_id, "MCH-018"),
        lambda: rapi.audit_log("MCH-999"),
        lambda: rapi.consents("MCH-999"),
    ):
        with pytest.raises(api.ScopeError):
            call()


@pytest.mark.data
def test_verified_revenue_needs_an_active_consent(rapi, db_path):
    with pytest.raises(ConsentError):
        rapi.verified_revenue_share("MCH-018")
    with pytest.raises(ValueError, match="Chỉ chủ shop"):
        rapi.record_consent("MCH-018", "Kế toán trưởng MCH-018")
    with pytest.raises(ValueError, match="không có trong danh sách"):
        rapi.record_consent("MCH-018", "Chủ shop MCH-011")
    with pytest.raises(ValueError, match="Mục đích"):
        rapi.record_consent("MCH-018", "Chủ shop MCH-018", purpose="quảng cáo")
    grant = rapi.record_consent("MCH-018", "Chủ shop MCH-018")
    assert (grant["merchant_id"], grant["granted_by"], grant["purpose"]) == (
        "MCH-018", "Chủ shop MCH-018", "chia_se_doanh_thu_xac_minh")
    assert grant["granted_at"] and grant["revoked_at"] is None
    with pytest.raises(ConsentError):
        rapi.verified_revenue_share("MCH-011")  # đồng ý của shop này không mở shop khác

    share = rapi.verified_revenue_share("MCH-018", requested_by="RM thử")
    assert share["consent_id"] == grant["consent_id"]
    assert share["excluded_non_revenue"]["owner_capital_vnd"] == 80_000_000  # 04 §5, E29
    assert share["excluded_non_revenue"]["owner_capital_lines"] == 1
    assert share["verified_orders"] > 0
    assert share["verified_net_vnd"] == sum(m["net_vnd"] for m in share["by_month"].values())
    text = json.dumps(share, ensure_ascii=False)
    ds = loader.load(db_path)
    names = set(ds.table("sales_orders")["customer_name"].dropna().astype(str))
    names |= set(ds.table("bank_accounts")["account_no"].dropna().astype(str))
    leaks = sum(1 for n in names if len(n) >= 6 and n in text)  # chỉ đếm, không in giá trị
    assert leaks == 0

    revoked = rapi.revoke_consent("MCH-018", grant["consent_id"], "Chủ shop MCH-018")
    assert revoked["revoked_at"] and revoked["revoked_by"] == "Chủ shop MCH-018"
    with pytest.raises(ConsentError):
        rapi.verified_revenue_share("MCH-018")
    with pytest.raises(ValueError, match="đã bị thu hồi"):
        rapi.revoke_consent("MCH-018", grant["consent_id"], "Chủ shop MCH-018")
    with pytest.raises(api.ScopeError):
        rapi.revoke_consent("MCH-011", grant["consent_id"], "Chủ shop MCH-011")
    assert [c["active"] for c in rapi.consents("MCH-018")] == [False]

    events = rapi.audit_log("MCH-018")
    assert [e["event"] for e in events] == [
        "consent_granted", "verified_revenue_shared", "consent_revoked"]
    assert all(audit.problems(e) == [] for e in events)
    assert all(f"consent:{grant['consent_id']}" in e["source_ids"] for e in events)
    assert rapi.audit_log("MCH-018", actor="rm thử")[0]["event"] == "verified_revenue_shared"
    today = events[0]["ts"][:10]
    assert len(rapi.audit_log("MCH-018", date_from=today, date_to=today)) == 3
    assert rapi.audit_log("MCH-018", date_to="2026-01-01") == []
    assert rapi.audit_log("MCH-011") == []  # không lẫn audit của merchant khác


def test_config_has_no_real_people():
    text = (config.CONFIG_DIR / "users.yaml").read_text(encoding="utf-8")
    assert "@" not in text  # không email
    assert not re.search(r"\d{9,}", text)  # không số điện thoại / tài khoản
