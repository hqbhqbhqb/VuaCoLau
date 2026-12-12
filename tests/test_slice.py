"""DEV-07: lát cắt E2E ORD-00047 (COD) → đề xuất → duyệt → audit.

Số kỳ vọng lấy từ brief DEV-07 và oracle QA-01 (tests/oracle/demo_cases.yaml của Hiếu):
ORD-00047 COD_NOT_REMITTED +418.460, quá hạn 78 ngày, claim J&T 1 người duyệt;
ORD-02186 IN_TRANSIT, exposure 0, không đề xuất, kiểm lại 04/12/2026.
"""

from __future__ import annotations

from datetime import date

import pytest

from mra import api, cli, loader
from mra.evaluate import rules_cod
from mra.evaluate.classifier import aging_bucket
from mra.evaluate.context import build_context
from mra.fmt import vnd
from mra.recommend.actions import required_approvals
from mra.store import Store
from mra.types import CaseResult, ProposedAction, ScopeError


# ---------------------------------------------------------------------------
# Không cần dữ liệu (chạy trên CI)
# ---------------------------------------------------------------------------
def test_required_approvals_threshold_is_strictly_greater():
    assert required_approvals(418460, False) == 1
    assert required_approvals(1_000_000, False) == 1
    assert required_approvals(1_000_001, False) == 2
    assert required_approvals(8193, True) == 2


def test_vnd_format():
    assert vnd(418460) == "418.460 đ"
    assert vnd(-922807, signed=True) == "-922.807 đ"
    assert vnd(150000, signed=True) == "+150.000 đ"
    assert vnd(0, signed=True) == "0 đ"
    assert vnd(None) == "—"


def test_aging_buckets():
    assert [aging_bucket(d) for d in (None, 0, 1, 7, 8, 30, 31, 78)] == [
        "-", "trong_han", "1-7", "1-7", "8-30", "8-30", ">30", ">30",
    ]


def _case(amount: int) -> CaseResult:
    action = ProposedAction(
        action_id="CASE-X-A1", case_id="CASE-X", type="claim", owner_team="carrier_ops",
        recipient="Hãng A", amount_vnd=amount, changes_books=False, required_approvals=1,
        draft_text="nháp",
    )
    return CaseResult(
        case_id="CASE-X", merchant_id="M1", order_ids=("O1",), primary_code="COD_NOT_REMITTED",
        secondary_codes=(), is_exception=True, loss_stage="at_risk", exposure_vnd=amount,
        owner_team="carrier_ops", priority="P2", days_overdue=3, aging_bucket="1-7",
        next_check_date=None, evidence_ids=("O1", "S1"), actions=[action],
    )


def test_store_keeps_status_until_action_content_changes(tmp_path):
    kb = Store(tmp_path / "results.sqlite")
    row = kb.sync_case(_case(1000))["CASE-X-A1"]
    kb.record_decision(
        action=row, approver="A", role="approver", decision="approve", comment="",
        new_status="ready_manual", source_ids=("O1", "S1"),
    )
    assert kb.sync_case(_case(1000))["CASE-X-A1"]["status"] == "ready_manual"  # tính lại, giữ
    assert kb.sync_case(_case(2000))["CASE-X-A1"]["status"] == "proposed"  # số đổi → duyệt lại
    events = kb.audit_events("M1", "CASE-X")
    assert [e["event"] for e in events] == ["approve", "action_reset"]
    assert kb.approvals("CASE-X-A1") == []  # phiếu cũ không áp cho số mới


# ---------------------------------------------------------------------------
# Dữ liệu thật
# ---------------------------------------------------------------------------
@pytest.fixture()
def slice_api(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


@pytest.fixture(scope="module")
def buyer_names(db_path):
    ds = loader.load(db_path)
    names = {r["customer_name"] for r in ds.records("sales_orders") if r["customer_name"]}
    names |= {r["payer_name"] for r in ds.records("payments") if r["payer_name"]}
    return names


@pytest.mark.oracle
@pytest.mark.data
def test_ord_00047_cod_not_remitted(slice_api):
    c = slice_api.case("ORD-00047", "MCH-018")
    assert c["primary_code"] == "COD_NOT_REMITTED"
    assert (c["is_exception"], c["loss_stage"], c["priority"]) == (True, "at_risk", "P2")
    assert c["exposure_vnd"] == 418460
    assert c["owner_team"] == "carrier_ops"
    assert c["days_overdue"] == 78 and c["aging_bucket"] == ">30"
    assert {"SHP-000003", "PAY-000045"} <= set(c["evidence_ids"])
    (action,) = c["actions"]
    assert action["type"] == "claim"
    assert action["recipient"] == "J&T Express"
    assert action["amount_vnd"] == 418460
    assert action["required_approvals"] == 1
    assert action["changes_books"] is False
    assert action["status"] == "proposed"
    for text in ("JNT00000002", "03/09/2026", "436.000", "17.540", "418.460", "14/09/2026",
                 "đây là đề xuất, chưa gửi"):
        assert text in action["draft_text"], text


@pytest.mark.oracle
@pytest.mark.data
def test_ord_02186_in_transit_without_action(slice_api):
    c = slice_api.case("ORD-02186", "MCH-018")
    assert c["primary_code"] == "IN_TRANSIT"
    assert (c["is_exception"], c["loss_stage"], c["priority"]) == (False, "in_transit", "P5")
    assert c["exposure_vnd"] == 0
    assert c["owner_team"] is None
    assert c["actions"] == []
    assert c["days_overdue"] == 0
    assert c["next_check_date"] == date(2026, 12, 4).isoformat()
    assert {"SHP-000136", "PAY-002183"} <= set(c["evidence_ids"])


@pytest.mark.oracle
@pytest.mark.data
def test_approve_by_name_is_ready_manual_with_one_audit_event(slice_api):
    c = slice_api.case("ORD-00047", "MCH-018")
    action_id = c["actions"][0]["action_id"]
    result = slice_api.approve(action_id, "Ops vận chuyển 1", "MCH-018", decision="approve")
    assert result["status"] == "ready_manual"
    events = slice_api.audit_log("MCH-018", c["case_id"])
    assert len(events) == 1
    event = events[0]
    assert (event["actor"], event["event"], event["action_id"]) == (
        "Ops vận chuyển 1", "approve", action_id,
    )
    assert {"SHP-000003", "PAY-000045"} <= set(event["source_ids"])
    assert event["before"] == {"status": "proposed"}
    assert event["after"] == {"status": "ready_manual"}
    # Mở lại ca: trạng thái được giữ; đề xuất đã chốt thì không duyệt thêm.
    assert slice_api.case("ORD-00047", "MCH-018")["actions"][0]["status"] == "ready_manual"
    with pytest.raises(ValueError):
        slice_api.approve(action_id, "Kế toán trưởng", "MCH-018")
    assert len(slice_api.audit_log("MCH-018", c["case_id"])) == 1


@pytest.mark.oracle
@pytest.mark.data
def test_approval_needs_a_name_and_a_valid_decision(slice_api):
    action_id = slice_api.case("ORD-00047", "MCH-018")["actions"][0]["action_id"]
    with pytest.raises(ValueError):
        slice_api.approve(action_id, "   ", "MCH-018")
    with pytest.raises(ValueError):
        slice_api.approve(action_id, "Ops vận chuyển 1", "MCH-018", decision="execute")
    assert slice_api.audit_log("MCH-018") == []


@pytest.mark.oracle
@pytest.mark.data
def test_scope_is_enforced(slice_api):
    with pytest.raises(ScopeError):
        slice_api.case("ORD-00047", "MCH-011")
    action_id = slice_api.case("ORD-00047", "MCH-018")["actions"][0]["action_id"]
    with pytest.raises(ScopeError):
        slice_api.approve(action_id, "Ops vận chuyển 1", "MCH-011")
    with pytest.raises(ScopeError):
        slice_api.audit_log("MCH-011", "CASE-ORD-00047")
    with pytest.raises(ScopeError):
        slice_api.money_path("ORD-00047", "MCH-011")


@pytest.mark.oracle
@pytest.mark.data
def test_money_path_for_ord_00047(slice_api):
    path = slice_api.money_path("ORD-00047", "MCH-018")
    (shipment,) = path["shipments"]
    assert (shipment["carrier"], shipment["cod_amount_vnd"], shipment["carrier_fee_vnd"]) == (
        "J&T Express", 436000, 17540,
    )
    assert shipment["remitted_at"] is None
    assert path["settlement_lines"] == [] and path["bank_lines"] == []
    assert path["expected_net_vnd"] == 418460 and path["received_vnd"] == 0


@pytest.mark.oracle
@pytest.mark.data
def test_no_buyer_names_in_drafts_or_cli(slice_api, buyer_names, capsys, db_path):
    action = slice_api.case("ORD-00047", "MCH-018")["actions"][0]
    assert not any(name in action["draft_text"] for name in buyer_names)
    assert cli.main(["--db", str(db_path), "case", "ORD-00047", "--merchant", "MCH-018"]) == 0
    assert cli.main(["--db", str(db_path), "case", "ORD-02186", "--merchant", "MCH-018"]) == 0
    printed = capsys.readouterr().out
    assert "+418.460 đ" in printed and "78 ngày" in printed and "04/12/2026" in printed
    assert not any(name in printed for name in buyer_names)


@pytest.mark.oracle
@pytest.mark.data
def test_cod_counts_match_qa_reference(db_path):
    signals = rules_cod.signals(build_context(loader.load(db_path)))
    overdue = [s for s in signals if s.code == "COD_NOT_REMITTED"]
    assert len(overdue) == 25  # 04 §5: 25 vận đơn COD pending đã quá hạn
    assert all(s.exposure_vnd > 0 for s in overdue)


@pytest.mark.oracle
@pytest.mark.data
def test_cod_signals_do_not_depend_on_row_order(db_path):
    ds = loader.load(db_path)
    shuffled = ds.replace(
        **{
            name: ds.table(name).sample(frac=1, random_state=1)
            for name in ("sales_orders", "payments", "cod_shipments", "settlement_lines",
                         "gl_journal")
        }
    )
    assert rules_cod.signals(build_context(shuffled)) == rules_cod.signals(build_context(ds))
