"""DEV-14: dữ liệu cho trang Chi tiết ca và trang Phê duyệt.

Số kỳ vọng của ORD-01319 lấy từ ADR-004 (docs/DECISIONS.md); số người duyệt theo [ĐỀ tr.4 §6.4];
tên người duyệt mô phỏng lấy từ config/users.yaml.
"""

from __future__ import annotations

import py_compile
from typing import get_args

import pytest

from mra import api, config
from mra.fmt import ACTION_STATUS_VI, ACTION_TYPE_VI, action_status, action_type
from mra.types import ActionStatus, ActionType


def test_every_action_type_has_a_plain_label():
    assert set(ACTION_TYPE_VI) == set(get_args(ActionType))
    assert action_type("claim") == "Đòi tiền"
    assert action_type("mã lạ") == "mã lạ"


def test_every_action_status_has_a_plain_label():
    assert set(ACTION_STATUS_VI) == set(get_args(ActionStatus))
    assert action_status("proposed") == "Chờ duyệt"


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
