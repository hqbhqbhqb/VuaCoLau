"""EXT-04: theo dõi ca sau khi duyệt đến khi tiền về, cảnh báo hạn khiếu nại tranh chấp thẻ.

Phần đầu dùng ca tổng hợp (không cần dữ liệu). Phần ``data`` chạy trên bộ dữ liệu: ngày chốt
02/12/2026 (thứ Tư), hạn khiếu nại = ngày ghi nợ + ``CHARGEBACK_RESPONSE_DAYS`` (giả định GĐ-8).
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import date, timedelta
from typing import get_args

import overview
import pytest
from fastapi.testclient import TestClient
from session import Scope
from streamlit.testing.v1 import AppTest

from mra import api, config, loader, pipeline, server
from mra.followup import CLOSED, FOLLOWING, deadline_status, deadline_text, follow_up
from mra.types import ActionType, CaseResult, ProposedAction

AS_OF = date(2026, 12, 2)  # thứ Tư
HOME = str(config.ROOT / "app" / "Home.py")


def _case(
    code: str = "SETTLEMENT_LATE",
    exposure: int = 500_000,
    types: tuple[str, ...] = ("claim",),
    next_check: date | None = None,
    in_transit: int = 0,
) -> CaseResult:
    return CaseResult(
        case_id="CASE-X",
        merchant_id="M",
        order_ids=("X",),
        primary_code=code,
        secondary_codes=(),
        is_exception=code not in ("IN_TRANSIT", "NONE"),
        loss_stage="at_risk",
        exposure_vnd=exposure,
        owner_team="payment_ops",
        priority="P2",
        days_overdue=None,
        aging_bucket="-",
        next_check_date=next_check,
        evidence_ids=(),
        actions=[
            ProposedAction(f"A{i}", "CASE-X", t, "payment_ops", "bên nhận", 1, False, 1)
            for i, t in enumerate(types)
        ],
        in_transit_vnd=in_transit,
    )


def _done(case: CaseResult) -> dict[str, str]:
    return {a.action_id: "ready_manual" for a in case.actions}


def test_every_action_type_has_a_recheck_rule():
    assert set(config.FOLLOW_UP_BUSINESS_DAYS) == set(get_args(ActionType))


@pytest.mark.parametrize(
    "statuses",
    [{}, {"A0": "proposed"}, {"A0": "approved_1"}, {"A0": "rejected"}, {"A0": "ready_manual"}],
)
def test_not_followed_until_every_proposal_is_approved(statuses):
    case = _case(types=("claim", "book_correction"))
    assert follow_up(case, statuses, AS_OF) is None


def test_approved_case_is_followed_with_a_recheck_date():
    claim = _case()
    assert follow_up(claim, {"A0": "approved"}, AS_OF) == {
        "state": FOLLOWING,
        "label": "Đang theo dõi",
        "recheck_date": date(2026, 12, 11),  # + 7 ngày làm việc, bỏ thứ Bảy, Chủ nhật
    }
    both = _case(types=("claim", "book_correction"))
    assert follow_up(both, _done(both), AS_OF)["recheck_date"] == date(2026, 12, 3)  # sớm nhất
    engine = _case(next_check=date(2026, 11, 20))  # engine hẹn ngày thì dùng ngày của engine
    assert follow_up(engine, _done(engine), AS_OF)["recheck_date"] == date(2026, 11, 20)
    refund = _case(exposure=-200_000, types=("refund",))  # shop còn giữ tiền của khách
    assert follow_up(refund, _done(refund), AS_OF)["state"] == FOLLOWING


def test_rejected_side_proposal_keeps_the_case_followed():
    case = _case(types=("claim", "book_correction"))
    state = follow_up(case, {"A0": "ready_manual", "A1": "rejected"}, AS_OF)
    # Ngày kiểm lại theo claim đã duyệt (+7 ngày làm việc), không theo bút toán bị từ chối (+1).
    assert (state["state"], state["recheck_date"]) == (FOLLOWING, date(2026, 12, 11))
    assert follow_up(case, {"A0": "rejected", "A1": "rejected"}, AS_OF) is None


def test_closed_only_when_engine_no_longer_flags_the_case():
    still_owed = _case(exposure=1)
    assert follow_up(still_owed, _done(still_owed), AS_OF)["state"] == FOLLOWING
    approved_books = _case("ORDER_MAPPING_ERROR", exposure=0, types=("book_correction",))
    assert follow_up(approved_books, _done(approved_books), AS_OF)["state"] == FOLLOWING
    arrived = _case("NONE", exposure=0, types=("book_correction",))
    closed = {"state": CLOSED, "label": "Đã đóng", "recheck_date": None}
    assert follow_up(arrived, _done(arrived), AS_OF) == closed
    # Ca đã khớp thật thì engine không còn đề xuất: xét trạng thái cuối của đề xuất cũ.
    matched = _case("NONE", exposure=0, types=())
    assert follow_up(matched, {"A0": "ready_manual", "A1": "rejected"}, AS_OF) == closed
    for old in ({}, {"A0": "proposed"}, {"A0": "approved_1"}, {"A0": "rejected"}):
        assert follow_up(matched, old, AS_OF) is None


def test_in_transit_is_never_closed_or_shown_as_lost():
    for old in ({}, {"A0": "ready_manual"}):  # đã duyệt trước đó cũng không đóng
        assert follow_up(_case("IN_TRANSIT", exposure=0, types=()), old, AS_OF) is None
    for in_transit in (300_000, 0):
        case = _case("IN_TRANSIT", exposure=0, types=("wait",), in_transit=in_transit)
        state = follow_up(case, _done(case), AS_OF)
        assert state["state"] == FOLLOWING and "mất" not in state["label"].lower()


@pytest.mark.parametrize(
    "offset,level,text",
    [
        (0, "soon", "Hôm nay (02/12/2026) là hạn cuối khiếu nại tranh chấp thẻ"),
        (1, "soon", "Sắp hết hạn khiếu nại tranh chấp thẻ: còn 1 ngày (hạn 03/12/2026)"),
        (-1, "passed", "Đã quá hạn khiếu nại tranh chấp thẻ 1 ngày (hạn 01/12/2026)"),
        (config.CHARGEBACK_WARN_DAYS, "soon", None),
        (config.CHARGEBACK_WARN_DAYS + 1, "ok", None),
    ],
)
def test_chargeback_deadline_boundary_days(offset, level, text):
    info = deadline_status(AS_OF + timedelta(days=offset), AS_OF)
    assert (info["days_left"], info["level"]) == (offset, level)
    if text:
        assert deadline_text(info) == text
        iso = {**info, "deadline": info["deadline"].isoformat()}  # dạng api trả về
        assert deadline_text(iso) == text


# ---------------------------------------------------------------------------
# Trên bộ dữ liệu
# ---------------------------------------------------------------------------
@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


def _approve_all(rapi, order_id: str, merchant_id: str) -> None:
    for action in rapi.case(order_id, merchant_id)["actions"]:
        for _ in range(action["required_approvals"]):
            name = rapi.eligible_approvers(action["action_id"], merchant_id)[0]
            rapi.approve(action["action_id"], name, merchant_id)


@pytest.mark.data
def test_case_is_followed_after_all_approvals(rapi):
    assert rapi.case("ORD-00373", "MCH-011")["follow_up"] is None
    _approve_all(rapi, "ORD-00373", "MCH-011")
    case = rapi.case("ORD-00373", "MCH-011")
    assert {a["status"] for a in case["actions"]} == {"ready_manual"}
    # Không có ngày engine hẹn: sớm nhất là điều chỉnh sổ, ngày chốt + 1 ngày làm việc.
    assert case["follow_up"] == {
        "state": "dang_theo_doi",
        "label": "Đang theo dõi",
        "recheck_date": "2026-12-03",
    }
    assert [r["order_id"] for r in rapi.follow_up_cases("MCH-011")] == ["ORD-00373"]
    assert all(r["order_id"] != "ORD-00373" for r in rapi.pending_actions("MCH-011"))
    assert rapi.follow_up_cases("MCH-005") == []  # merchant khác không thấy
    with pytest.raises(api.ScopeError):
        rapi.follow_up_cases("MCH-999")


def _money_arrives(db) -> None:
    """Lần nhập sau của ORD-00207 (SETTLEMENT_LATE 237.360): quyết toán, báo có và sổ đã khớp."""
    with sqlite3.connect(db) as conn:
        merchant, provider, txn = conn.execute(
            "SELECT merchant_id, provider_code, provider_txn_id FROM payments "
            "WHERE payment_id = 'PAY-000204'"
        ).fetchone()
        conn.execute(
            "INSERT INTO settlements (settlement_id, merchant_id, provider_code, "
            "settlement_date, status, gross_credit_vnd, gross_debit_vnd, net_vnd, bank_reference) "
            "VALUES ('STL-TEST', ?, ?, '2026-12-01', 'paid', '240000', '2640', '237360', 'E2E')",
            (merchant, provider),
        )
        conn.executemany(
            "INSERT INTO settlement_lines (line_id, settlement_id, merchant_id, provider_code, "
            "provider_txn_id, line_type, amount_vnd) VALUES (?, 'STL-TEST', ?, ?, ?, ?, ?)",
            [
                ("STL-TEST-1", merchant, provider, txn, "capture", "240000"),
                ("STL-TEST-2", merchant, provider, txn, "fee", "-2640"),
            ],
        )
        conn.execute(
            "INSERT INTO bank_statement (statement_line_id, merchant_id, booking_date, "
            "value_date, amount_vnd, balance_after_vnd, end_to_end_id) "
            "VALUES ('BNK-TEST', ?, '2026-12-01', '2026-12-01', '237360', '0', 'E2E')",
            (merchant,),
        )
        conn.execute(
            "UPDATE ar_subledger SET bank_booked_vnd = '237360', open_ar_vnd = '0' "
            "WHERE order_id = 'ORD-00207'"
        )
    conn.close()


@pytest.mark.data
@pytest.mark.parametrize("rerun_pipeline", [False, True])
def test_approved_case_closes_after_a_later_load_matches(
    rapi, db_path, tmp_path, monkeypatch, rerun_pipeline
):
    """Hai lần nhập thật: duyệt ở lần 1, tiền về ở lần 2 (có và không chạy ``make pipeline``)."""
    db = tmp_path / "work.sqlite"
    shutil.copyfile(db_path, db)
    monkeypatch.setattr(api.config, "DB_PATH", db)
    assert rapi.case("ORD-00207", "MCH-003")["primary_code"] == "SETTLEMENT_LATE"
    _approve_all(rapi, "ORD-00207", "MCH-003")
    assert rapi.case("ORD-00207", "MCH-003")["follow_up"]["state"] == FOLLOWING
    before = rapi.audit_log("MCH-003", "CASE-ORD-00207")

    _money_arrives(db)
    rapi.reset()
    if rerun_pipeline:  # như ``mra.cli run --all``: đề xuất không còn thì bị xóa khỏi ``actions``
        rapi.store().sync_cases(pipeline.run(loader.load(db)).cases, prune=True)

    case = rapi.case("ORD-00207", "MCH-003")
    assert (case["primary_code"], case["exposure_vnd"], case["actions"]) == ("NONE", 0, [])
    assert case["follow_up"] == {"state": CLOSED, "label": "Đã đóng", "recheck_date": None}
    (row,) = rapi.follow_up_cases("MCH-003")  # đơn khớp sẵn, chưa từng duyệt thì không có ở đây
    assert (row["order_id"], row["follow_up"]["state"]) == ("ORD-00207", CLOSED)
    after = rapi.audit_log("MCH-003", "CASE-ORD-00207")  # chỉ thêm, không sửa hay xóa
    assert after[: len(before)] == before and before
    assert [e["event"] for e in after[len(before) :]] == ["action_withdrawn"]

    payload = {}
    monkeypatch.setattr(overview, "overview", lambda **kwargs: payload.update(kwargs))
    page = _run("3_Chi_tiet_ca.py", "MCH-003", order="ORD-00207")
    assert not page.exception
    assert payload["detail"]["case"]["follow_up"]["state"] == CLOSED
    page = _run("5_Phe_duyet.py", "MCH-003")
    assert not page.exception
    [row] = [r for r in payload["queue"] if r["order_id"] == "ORD-00207"]
    assert row["state"] == CLOSED


@pytest.mark.data
@pytest.mark.parametrize("page", ["pending_actions", "follow_up_cases", "http"])
def test_old_approval_is_dropped_when_only_a_list_page_saw_the_new_data(
    rapi, db_path, tmp_path, monkeypatch, page
):
    db = tmp_path / "work.sqlite"
    shutil.copyfile(db_path, db)
    monkeypatch.setattr(api.config, "DB_PATH", db)
    _approve_all(rapi, "ORD-00207", "MCH-003")
    _money_arrives(db)
    rapi.reset()
    if page == "http":  # client duyệt thẳng, chưa mở trang nào
        reply = TestClient(server.app).post(
            "/actions/CASE-ORD-00207-A1/approve",
            headers={"X-Merchant-Id": "MCH-003"},
            json={"approver": "Ops thanh toán 1"},
        )
        assert reply.status_code == 403
    else:
        getattr(rapi, page)("MCH-003")
    shutil.copyfile(db_path, db)  # nạp lại dữ liệu đầu
    rapi.reset()
    actions = rapi.case("ORD-00207", "MCH-003")["actions"]
    assert actions and all((a["status"], a["approvals"]) == ("proposed", []) for a in actions)


@pytest.mark.data
@pytest.mark.parametrize("approved", [{"refund"}, {"refund", "book_correction"}])
@pytest.mark.parametrize("rerun_pipeline", [False, True])
def test_refunded_case_is_not_closed_until_revenue_is_reversed(
    rapi, db_path, tmp_path, monkeypatch, approved, rerun_pipeline
):
    """ORD-00700 đơn hủy: hoàn xong ở lần 2; Nợ 511 ở lần 3 chưa đủ, phải thêm Nợ 3331."""
    order, merchant = "ORD-00700", "MCH-011"
    db = tmp_path / "work.sqlite"
    shutil.copyfile(db_path, db)
    monkeypatch.setattr(api.config, "DB_PATH", db)

    def load(sql: str) -> None:
        with sqlite3.connect(db) as conn:
            assert conn.execute(sql).rowcount == 1
        conn.close()
        rapi.reset()
        if rerun_pipeline:
            rapi.store().sync_cases(pipeline.run(loader.load(db)).cases, prune=True)

    for action in rapi.case(order, merchant)["actions"]:
        for _ in range(action["required_approvals"] if action["type"] in approved else 0):
            name = rapi.eligible_approvers(action["action_id"], merchant)[0]
            rapi.approve(action["action_id"], name, merchant)

    load(
        "INSERT INTO refunds (refund_id, payment_id, order_id, merchant_id, requested_at, "
        "completed_at, status, amount_vnd) SELECT 'RFD-TEST', payment_id, order_id, merchant_id, "
        "completed_at, completed_at, 'completed', '923000' FROM payments "
        "WHERE order_id = 'ORD-00700' AND status = 'success'"
    )

    def assert_not_closed() -> None:
        with pytest.raises(NotImplementedError, match="sổ chưa đảo doanh thu"):
            rapi.case(order, merchant)
        assert order not in {row["order_id"] for row in rapi.follow_up_cases(merchant)}

    assert_not_closed()
    debit = (
        "INSERT INTO gl_journal (journal_id, line_no, order_id, merchant_id, account_code, "
        "debit_vnd, credit_vnd) VALUES ('JNL-TEST', '{}', 'ORD-00700', 'MCH-011', '{}', '{}', '0')"
    )
    load(debit.format(1, 511, 839_091))
    assert_not_closed()  # còn thiếu 83.909 thuế GTGT
    load(debit.format(2, 3331, 83_909))
    case = rapi.case(order, merchant)
    assert (case["primary_code"], case["follow_up"]["state"]) == ("NONE", CLOSED)


@pytest.mark.data
def test_in_transit_case_is_not_followed(rapi):
    case = rapi.case("ORD-02186", "MCH-018")
    assert case["primary_code"] == "IN_TRANSIT"
    assert case["follow_up"] is None and case["chargeback_deadline"] is None


@pytest.mark.data
def test_chargeback_deadline_counts_from_the_cut_off_date(rapi):
    passed = rapi.case("ORD-01219", "MCH-001")
    assert passed["chargeback_deadline"] == {
        "deadline": passed["next_check_date"],
        "days_left": -12,
        "level": "passed",
    }
    today = rapi.case("ORD-01342", "MCH-038")["chargeback_deadline"]
    assert (today["days_left"], today["level"]) == (0, "soon")  # đúng ngày hạn: chưa quá hạn
    queue = rapi.exception_queue("MCH-001", include_in_transit=True)
    for row in queue:
        if row["order_id"] == "ORD-01219":
            assert row["chargeback_deadline"] == passed["chargeback_deadline"]
        elif "CHARGEBACK" not in (row["primary_code"], *row["secondary_codes"]):
            assert row["chargeback_deadline"] is None


def _run(page: str, merchant_id: str, **params: str) -> AppTest:
    at = AppTest.from_file(HOME, default_timeout=60)
    at.session_state["scope"] = Scope(merchant_id, "owner")
    at.query_params.update(params)
    return at.switch_page(f"pages/{page}").run()


@pytest.mark.data
def test_pages_show_follow_up_and_chargeback_alert(rapi, monkeypatch):
    payload = {}
    monkeypatch.setattr(overview, "overview", lambda **kwargs: payload.update(kwargs))
    at = _run("3_Chi_tiet_ca.py", "MCH-001", order="ORD-01219")
    assert not at.exception
    assert payload["detail"]["deadline"].startswith("Đã quá hạn khiếu nại tranh chấp thẻ 12 ngày")
    assert payload["detail"]["deadline_level"] == "passed"
    assert payload["detail"]["case"]["follow_up"] is None

    _approve_all(rapi, "ORD-01219", "MCH-001")
    at.run()
    assert not at.exception
    assert payload["detail"]["case"]["follow_up"]["state"] == FOLLOWING

    payload.clear()
    page = _run("5_Phe_duyet.py", "MCH-001")
    assert not page.exception
    assert payload["screen"] == "approval"
    [row] = [r for r in payload["queue"] if r["order_id"] == "ORD-01219"]
    assert row["state"] == FOLLOWING and row["recheck"] == "2026-11-20"
    assert row["urgent"] and row["deadline"].startswith("Đã quá hạn khiếu nại")
