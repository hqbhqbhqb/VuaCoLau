"""DEV-12: chạy đủ 2.400 đơn, đúng 1 mã chính/đơn, run_summary.json, order_results.csv, bảng cases.

Số kỳ vọng lấy từ brief DEV-12 (03 §7), bảng số tham chiếu 04 §5, các ca biên 04 §4 / QA-04 —
không lấy từ kết quả của code:

- Brief: 2.400 đơn, < 60 giây, ``UNCLASSIFIED`` = 0, 11 cột của ``order_results.csv``.
- 04 §5: đơn ≥ 2 payment success 15; đơn hủy có thu, chưa hoàn 15; 8 cặp xung đột mapping (danh
  sách đơn); 15 dòng phạt tổng −425.000; ghi nợ tranh chấp 15 (từ −139.000 đến −790.000); báo có
  chưa đối ứng 25 / payment chuyển khoản pending 25; ngày thiếu quỹ 15 tổng −1.022.000; vận đơn COD
  pending 38 = 25 quá hạn + 13 trong hạn; partial 18; held 15; refund hoàn tất 20; đơn OMS ``paid``
  không có payment 10 (+ 5 payment failed); thẻ không khớp tuyến 4 (ORD-00223, 01267, 01475, 02156);
  24 dòng adjustment tổng −13.600.000 không gắn đơn; góp vốn 4 dòng không phải doanh thu.
- 04 §4: E07/E08/E13–E16 là IN_TRANSIT, exposure 0.

Phần kiểm số học của ``summarize`` dùng dữ liệu tự dựng, số kỳ vọng tính tay.
"""

from __future__ import annotations

import json
import sqlite3
import time
from collections import Counter
from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest

from mra import cli, config, loader, pipeline
from mra.evaluate import classifier
from mra.evaluate.context import build_context
from mra.linking import classify_bank_lines
from mra.loader import TABLES
from mra.pipeline import RunResult
from mra.store import Store
from mra.types import CaseResult, ProposedAction, ScopeError, Signal

BRIEF_COLUMNS = (
    "order_id", "merchant_id", "contractual_net_vnd", "expected_payout_date", "primary_code",
    "is_exception", "loss_stage", "exposure_vnd", "owner_team", "required_approvals",
    "next_check_date",
)
TIMING_KEYS = ("generated_at", "runtime_seconds", "timings_seconds")
MAPPING_PAIRS = {  # 04 §5
    ("ORD-00219", "ORD-00220"), ("ORD-00408", "ORD-00409"), ("ORD-00976", "ORD-00977"),
    ("ORD-01236", "ORD-01237"), ("ORD-01482", "ORD-01483"), ("ORD-01499", "ORD-01500"),
    ("ORD-01945", "ORD-01946"), ("ORD-02056", "ORD-02057"),
}
UNRESOLVED_RAILS = ("ORD-00223", "ORD-01267", "ORD-01475", "ORD-02156")  # 04 §5
IN_TRANSIT_EDGES = ("ORD-02304", "ORD-02306", "ORD-02181", "ORD-02190", "ORD-02197", "ORD-02234")


# ---------------------------------------------------------------------------
# Dữ liệu tự dựng (không cần dataset)
# ---------------------------------------------------------------------------
def _action(case_id: str, n: int, type_: str, amount: int, approvals: int, books: bool):
    return ProposedAction(
        action_id=f"{case_id}-A{n}",
        case_id=case_id,
        type=type_,
        owner_team="payment_ops",
        recipient="Bộ phận thử",
        amount_vnd=amount,
        changes_books=books,
        required_approvals=approvals,
        journal_lines=[("112", amount, 0), ("131", 0, amount)] if books else [],
        draft_text="nháp",
    )


def _case(orders, code, exposure, priority, stage, owner="payment_ops", **kw) -> CaseResult:
    case_id = "CASE-" + "+".join(orders)
    return CaseResult(
        case_id=case_id,
        merchant_id=kw.pop("merchant", "MCH-001"),
        order_ids=tuple(orders),
        primary_code=code,
        secondary_codes=(),
        is_exception=code not in ("NONE", "IN_TRANSIT"),
        loss_stage=stage,
        exposure_vnd=exposure,
        owner_team=owner,
        priority=priority,
        days_overdue=kw.pop("days", None),
        aging_bucket=kw.pop("bucket", "-"),
        next_check_date=kw.pop("next_check", None),
        evidence_ids=("PAY-000001",),
        actions=kw.pop("actions", []),
        needs_review=kw.pop("needs_review", False),
        missing_evidence=kw.pop("missing", ()),
        in_transit_vnd=kw.pop("in_transit", 0),
        order_exposures=kw.pop("order_exposures", {o: exposure for o in orders}),
    )


def _fc(order_id: str, merchant: str = "MCH-001", net: int | None = 100, payout=None):
    return SimpleNamespace(
        order_id=order_id,
        merchant_id=merchant,
        contractual_net_vnd=net,
        expected_payout_date=payout,
    )


@pytest.fixture()
def synthetic() -> RunResult:
    dup = _case(
        ["ORD-1"], "DUPLICATE_CAPTURE", -100_000, "P1", "excess",
        actions=[
            _action("CASE-ORD-1", 1, "refund", 100_000, 1, False),
            _action("CASE-ORD-1", 2, "book_correction", 100_000, 2, True),
        ],
    )
    mapping = _case(
        ["ORD-2", "ORD-3"], "ORDER_MAPPING_ERROR", 500_000, "P3", "allocation",
        order_exposures={"ORD-2": 0, "ORD-3": 500_000},
        actions=[
            _action("CASE-ORD-2+ORD-3", 1, "book_correction", 400_000, 2, True),
            _action("CASE-ORD-2+ORD-3", 2, "book_correction", 500_000, 2, True),
        ],
    )
    transit = _case(
        ["ORD-4"], "IN_TRANSIT", 0, "P5", "in_transit", owner=None,
        days=0, bucket="trong_han", in_transit=300_000, next_check=date(2026, 12, 3),
    )
    review = _case(
        ["ORD-5"], "FEE_OVERCHARGE", 20_000, "P2", "at_risk",
        needs_review=True, missing=("tuyến thẻ",),
    )
    none = _case(["ORD-6"], "NONE", 0, "P6", "none", owner=None, merchant="MCH-002")
    cases = (dup, review, mapping, transit, none)
    rows = [
        pipeline.order_result(case, order_id, _fc(order_id, case.merchant_id))
        for case in cases
        for order_id in case.order_ids
    ]
    rows.append(pipeline.unclassified_result("ORD-7", _fc("ORD-7", net=None)))
    return RunResult(
        as_of=date(2026, 12, 2),
        merchant_id=None,
        cases=cases,
        orders=tuple(sorted(rows, key=lambda r: r.order_id)),
        unclassified={"ORD-7": "lý do thử"},
    )


def test_csv_starts_with_the_eleven_brief_columns():
    assert pipeline.CSV_COLUMNS[: len(BRIEF_COLUMNS)] == BRIEF_COLUMNS
    assert len(set(pipeline.CSV_COLUMNS)) == len(pipeline.CSV_COLUMNS)


def test_order_rows_take_exposure_and_approvals_per_order(synthetic):
    rows = {r.order_id: r for r in synthetic.orders}
    assert (rows["ORD-2"].exposure_vnd, rows["ORD-3"].exposure_vnd) == (0, 500_000)
    assert rows["ORD-2"].primary_code == rows["ORD-3"].primary_code == "ORDER_MAPPING_ERROR"
    assert [rows[o].required_approvals for o in ("ORD-1", "ORD-2", "ORD-4", "ORD-5", "ORD-7")] == [
        2, 2, 0, 0, 0]
    assert rows["ORD-7"].primary_code == "UNCLASSIFIED" and rows["ORD-7"].exposure_vnd is None
    assert rows["ORD-7"].needs_review and rows["ORD-7"].case_id is None


def test_csv_cells_are_plain_text():
    row = pipeline.order_result(
        _case(["ORD-9"], "IN_TRANSIT", 0, "P5", "in_transit", owner=None, days=0,
              bucket="trong_han", next_check=date(2026, 12, 3)),
        "ORD-9",
        _fc("ORD-9", net=387_000, payout=date(2026, 12, 1)),
    ).csv_row()
    assert list(row) == list(pipeline.CSV_COLUMNS)
    assert row["contractual_net_vnd"] == "387000"
    assert row["expected_payout_date"] == "2026-12-01"
    assert row["next_check_date"] == "2026-12-03"
    assert (row["is_exception"], row["needs_review"], row["owner_team"]) == ("0", "0", "")
    assert (row["exposure_vnd"], row["days_overdue"], row["required_approvals"]) == ("0", "0", "0")


def test_summary_totals_by_hand(synthetic):
    s = pipeline.summarize(synthetic, runtime_seconds=1.5, revision=("abc123", False))
    assert (s["orders"], s["cases"], s["merchants"]) == (7, 5, 2)
    assert (s["commit"], s["source_dirty"], s["scope"], s["as_of"]) == (
        "abc123", False, "all", "2026-12-02")
    assert s["unclassified"] == 1 and s["unclassified_orders"] == {"ORD-7": "lý do thử"}
    assert s["needs_review"] == {"cases": 1, "orders": 1, "case_ids": ["CASE-ORD-5"]}
    assert s["exceptions"] == {"orders": 5, "cases": 3}  # ORD-1,2,3,5 + UNCLASSIFIED ORD-7
    assert (s["exposure_positive_vnd"], s["exposure_negative_vnd"]) == (520_000, -100_000)
    assert s["in_transit"] == {"orders": 1, "cases": 1, "amount_vnd": 300_000}
    codes = s["by_primary_code"]
    assert list(codes) == [*config.CODE_PRECEDENCE, "UNCLASSIFIED"]
    assert codes["ORDER_MAPPING_ERROR"] == {
        "orders": 2, "cases": 1, "exposure_positive_vnd": 500_000, "exposure_negative_vnd": 0}
    assert codes["DUPLICATE_CAPTURE"] == {
        "orders": 1, "cases": 1, "exposure_positive_vnd": 0, "exposure_negative_vnd": -100_000}
    assert codes["UNCLASSIFIED"] == {
        "orders": 1, "cases": 0, "exposure_positive_vnd": 0, "exposure_negative_vnd": 0}
    assert codes["CHARGEBACK"]["orders"] == 0
    assert sum(b["orders"] for b in codes.values()) == 7
    assert {k: (v["orders"], v["cases"]) for k, v in s["by_priority"].items()} == {
        "P1": (1, 1), "P2": (1, 1), "P3": (2, 1), "P4": (0, 0), "P5": (1, 1), "P6": (1, 1)}
    assert s["by_priority"]["P3"]["exposure_positive_vnd"] == 500_000
    assert s["by_owner_team"] == {
        "-": {"orders": 2, "cases": 2, "exposure_positive_vnd": 0, "exposure_negative_vnd": 0},
        "payment_ops": {
            "orders": 4, "cases": 3, "exposure_positive_vnd": 520_000,
            "exposure_negative_vnd": -100_000},
    }
    assert (s["by_aging_bucket"]["trong_han"]["orders"], s["by_aging_bucket"]["-"]["orders"]) == (
        1, 5)
    assert s["actions"] == {
        "total": 4, "by_type": {"book_correction": 3, "refund": 1}, "two_approvals": 3,
        "changes_books": 3}
    assert s["runtime_seconds"] == 1.5
    json.dumps(s, ensure_ascii=False)  # ghi được ra JSON


def test_git_revision_without_a_repository(tmp_path):
    assert pipeline.git_revision(tmp_path) == ("unknown", None)


def test_run_command_needs_exactly_one_scope():
    parser = cli.build_parser()
    assert parser.parse_args(["run", "--all"]).all
    assert parser.parse_args(["run", "--merchant", "MCH-001"]).merchant == "MCH-001"
    for argv in (["run"], ["run", "--all", "--merchant", "MCH-001"]):
        with pytest.raises(SystemExit):
            parser.parse_args(argv)


def test_bulk_store_keeps_decisions_and_prunes_withdrawn_actions(tmp_path, synthetic):
    store = Store(tmp_path / "results.sqlite")
    dup, review, mapping, *_ = synthetic.cases
    assert store.sync_cases([dup, mapping]) == {
        "cases": 2, "actions": 4, "removed_cases": 0, "removed_actions": 0}
    action = store.action("CASE-ORD-1-A1")
    store.record_decision(
        action=action, approver="Người A", role="payment_ops", decision="approve",
        comment="", new_status="approved_1", source_ids=dup.evidence_ids,
    )
    store.sync_cases([dup, mapping])  # chạy lại: nội dung không đổi → giữ trạng thái
    assert store.action("CASE-ORD-1-A1")["status"] == "approved_1"
    assert store.sync_cases([mapping, review], prune=True) == {
        "cases": 2, "actions": 2, "removed_cases": 1, "removed_actions": 2}
    assert store.case_row("CASE-ORD-1") is None and store.action("CASE-ORD-1-A1") is None
    with store.connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    assert count == 2
    events = [e["event"] for e in store.audit_events("MCH-001", "CASE-ORD-1")]
    assert events == ["approve", "action_withdrawn"]  # đề xuất chưa ai duyệt thì xóa không cần ghi
    assert store.approvals("CASE-ORD-1-A1", current_only=False)  # phiếu cũ vẫn còn để tra
    rows = store.sync_case(dup)  # đường ghi từng ca (app) vẫn chạy như cũ
    assert sorted(rows) == ["CASE-ORD-1-A1", "CASE-ORD-1-A2"]


# ---------------------------------------------------------------------------
# Dữ liệu thật
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def ds(db_path):
    return loader.load(db_path)


@pytest.fixture(scope="module")
def result(ds):
    return pipeline.run(ds)


@pytest.fixture(scope="module")
def rows(result):
    return {r.order_id: r for r in result.orders}


@pytest.fixture(scope="module")
def by_code(result):
    out: dict[str, set[str]] = {}
    for r in result.orders:
        out.setdefault(r.primary_code, set()).add(r.order_id)
    return out


@pytest.mark.data
def test_every_order_has_exactly_one_primary_code(ds, result, rows):
    order_ids = list(ds.table("sales_orders")["order_id"])
    assert len(order_ids) == 2400
    assert len(result.orders) == len(rows) == 2400
    assert sorted(rows) == sorted(order_ids)
    assert not result.unclassified
    assert {r.primary_code for r in result.orders} <= set(config.CODE_PRECEDENCE)
    in_cases = Counter(o for c in result.cases for o in c.order_ids)
    assert set(in_cases) == set(order_ids) and set(in_cases.values()) == {1}
    for r in result.orders:
        assert r.case_id is not None and r.exposure_vnd is not None


@pytest.mark.data
def test_full_run_is_fast(db_path):
    started = time.perf_counter()
    fresh = pipeline.run(loader.load(db_path))
    assert time.perf_counter() - started < 60  # brief: < 60 giây
    assert len(fresh.orders) == 2400 and not fresh.unclassified


@pytest.mark.data
@pytest.mark.parametrize(
    ("code", "orders", "total_vnd"),
    [
        ("DUPLICATE_CAPTURE", 15, None),  # đơn có ≥ 2 payment success
        ("CANCEL_NOT_REFUNDED", 15, None),  # toàn bộ 15 đơn hủy
        ("CHARGEBACK", 15, None),  # 15 ghi nợ tranh chấp
        ("PAYOUT_NETTING", 15, 425_000),  # 15 dòng phạt, tổng −425.000
        ("TRANSFER_UNMATCHED", 25, 0),  # 25 báo có chưa đối ứng / 25 chuyển khoản pending
        ("CASH_DRAWER_SHORT", 15, 1_022_000),  # 15 ngày thiếu quỹ, tổng −1.022.000
        ("PARTIAL_PAYMENT", 18, None),  # 18 payment partial
        ("PROVIDER_HOLD", 15, None),  # 15 payment held
        ("COD_NOT_REMITTED", 25, None),  # 38 vận đơn pending = 25 quá hạn + 13 trong hạn
        ("ORDER_MAPPING_ERROR", 16, None),  # 8 cặp
        ("FALSE_PAYMENT_SUCCESS", 15, None),  # 10 đơn OMS paid không payment + 5 payment failed
        ("REFUND_NOT_SYNCED", 20, None),  # 20 refund hoàn tất, sổ chưa đảo
    ],
)
def test_counts_match_reference_table_04_s5(result, code, orders, total_vnd):
    summary = pipeline.summarize(result, runtime_seconds=0, revision=("x", None))
    bucket = summary["by_primary_code"][code]
    assert bucket["orders"] == orders
    if total_vnd is not None:
        assert bucket["exposure_positive_vnd"] - bucket["exposure_negative_vnd"] == total_vnd


@pytest.mark.data
def test_code_sets_match_independent_recount(ds, by_code):
    payments = ds.table("payments")
    orders = ds.table("sales_orders")
    success = payments[payments["status"].isin(sorted(config.SUCCESS_STATUSES))]
    twice = success.groupby("order_id").size()
    assert by_code["DUPLICATE_CAPTURE"] == set(twice[twice >= 2].index)
    assert by_code["CANCEL_NOT_REFUNDED"] == set(
        orders[orders["fulfillment_status"] == "cancelled"]["order_id"])
    assert by_code["PARTIAL_PAYMENT"] == set(payments[payments["status"] == "partial"]["order_id"])
    assert by_code["PROVIDER_HOLD"] == set(payments[payments["status"] == "held"]["order_id"])
    pending = payments[payments["status"] == "pending"]
    assert Counter(pending["method_code"]) == Counter({"TRANSFER": 25, "COD": 1})
    assert by_code["TRANSFER_UNMATCHED"] == set(
        pending[pending["method_code"] == "TRANSFER"]["order_id"])
    by_order = payments.groupby("order_id")["status"].apply(list).to_dict()
    paid = orders[orders["oms_payment_status"] == "paid"]["order_id"]
    no_payment = {o for o in paid if o not in by_order}
    only_failed = {o for o in paid if o in by_order and set(by_order[o]) == {"failed"}}
    assert (len(no_payment), len(only_failed)) == (10, 5)
    assert by_code["FALSE_PAYMENT_SUCCESS"] == no_payment | only_failed
    refunds = ds.table("refunds")
    assert by_code["REFUND_NOT_SYNCED"] <= set(
        refunds[refunds["status"] == "completed"]["order_id"])


@pytest.mark.data
def test_mapping_pairs_are_the_eight_reference_pairs(result):
    pairs = {c.order_ids for c in result.cases if c.primary_code == "ORDER_MAPPING_ERROR"}
    assert pairs == MAPPING_PAIRS


@pytest.mark.data
def test_chargeback_amounts_span_the_reference_range(result):
    amounts = sorted(r.exposure_vnd for r in result.orders if r.primary_code == "CHARGEBACK")
    assert (amounts[0], amounts[-1]) == (139_000, 790_000)


@pytest.mark.data
def test_cod_pending_split_into_overdue_and_in_transit(ds, rows):
    shipments = ds.table("cod_shipments")
    pending = shipments[shipments["remittance_status"] == "pending"]["order_id"]
    assert Counter(rows[o].primary_code for o in pending) == Counter(
        {"COD_NOT_REMITTED": 25, "IN_TRANSIT": 13})


@pytest.mark.data
def test_in_transit_cases(result, rows):
    for order_id in IN_TRANSIT_EDGES:  # E07, E08, E13–E16
        assert (rows[order_id].primary_code, rows[order_id].exposure_vnd) == ("IN_TRANSIT", 0)
        assert rows[order_id].next_check_date is not None
    cases = [c for c in result.cases if c.primary_code == "IN_TRANSIT"]
    assert all(c.exposure_vnd == 0 and c.in_transit_vnd > 0 for c in cases)
    for case in cases:  # số đang về = net hợp đồng khi forecast có net
        net = rows[case.order_ids[0]].contractual_net_vnd
        assert net is None or case.in_transit_vnd == net


@pytest.mark.data
def test_period_costs_and_owner_capital_are_not_allocated_to_orders(ds, result):
    evidence = {e for c in result.cases for e in c.evidence_ids}
    lines = ds.table("settlement_lines")
    adjustments = lines[lines["line_type"] == "adjustment"]
    assert (len(adjustments), int(adjustments["amount_vnd"].sum())) == (24, -13_600_000)
    assert not evidence & set(adjustments["line_id"])
    owner = [i for i, c in classify_bank_lines(ds).items() if c.kind == "owner_capital"]
    assert len(owner) == 4 and not evidence & set(owner)


@pytest.mark.data
def test_unresolved_card_rails_need_review_but_keep_their_code(result, rows):
    summary = pipeline.summarize(result, runtime_seconds=0, revision=("x", None))
    assert set(summary["needs_review"]["case_ids"]) >= {f"CASE-{o}" for o in UNRESOLVED_RAILS}
    cases = {c.case_id: c for c in result.cases}
    for order_id in UNRESOLVED_RAILS:
        row = rows[order_id]
        assert row.needs_review and row.primary_code not in ("NONE", "UNCLASSIFIED")
        assert row.exposure_vnd > 0
        assert cases[row.case_id].missing_evidence
    for case in result.cases:  # cờ cần xem lại luôn kèm thứ còn thiếu, không bao giờ là NONE
        if case.needs_review:
            assert case.missing_evidence and case.primary_code != "NONE"


@pytest.mark.data
def test_ambiguous_transfer_is_flagged_not_forced_to_none(ds):
    bank = ds.table("bank_statement")
    twin = bank[bank["statement_line_id"] == "BNK-000234"].copy()
    twin["statement_line_id"] = "BNK-999999"  # báo có thứ hai cùng shop, cùng số, cùng ngày
    other = pipeline.run(ds.replace(bank_statement=pd.concat([bank, twin], ignore_index=True)))
    row = next(r for r in other.orders if r.order_id == "ORD-01319")
    assert (row.primary_code, row.needs_review) == ("TRANSFER_UNMATCHED", True)
    summary = pipeline.summarize(other, runtime_seconds=0, revision=("x", None))
    assert "CASE-ORD-01319" in summary["needs_review"]["case_ids"]
    assert summary["unclassified"] == 0


@pytest.mark.data
def test_a_secondary_signal_missing_evidence_flags_the_whole_case(ds, monkeypatch):
    monkeypatch.setattr(classifier, "propose", lambda *args: [])  # chỉ xét cờ, không xét đề xuất
    ctx = build_context(ds)
    primary = Signal("DUPLICATE_CAPTURE", "ORD-00223", "MCH-028", -1_000, ("PAY-X",), {})
    secondary = Signal(
        "FEE_OVERCHARGE", "ORD-00223", "MCH-028", 20_000, ("PAY-Y",),
        {"needs_review": True, "missing_evidence": ("tuyến thẻ",)},
    )
    case = classifier.build_case(ctx, [secondary, primary])
    assert case.primary_code == "DUPLICATE_CAPTURE"  # P1 vẫn là mã chính
    assert case.needs_review and case.missing_evidence == ("tuyến thẻ",)
    plain = classifier.build_case(ctx, [primary])
    assert not plain.needs_review and plain.missing_evidence == ()


@pytest.mark.data
def test_exposure_totals_add_up(result, rows):
    for case in result.cases:
        assert sum(rows[o].exposure_vnd for o in case.order_ids) == case.exposure_vnd
    summary = pipeline.summarize(result, runtime_seconds=0, revision=("x", None))
    exposures = [r.exposure_vnd for r in result.orders]
    assert summary["exposure_positive_vnd"] == sum(e for e in exposures if e > 0)
    assert summary["exposure_negative_vnd"] == sum(e for e in exposures if e < 0)
    for group in ("by_primary_code", "by_priority", "by_loss_stage", "by_owner_team",
                  "by_aging_bucket"):
        buckets = summary[group].values()
        assert sum(b["orders"] for b in buckets) == 2400, group
        assert sum(b["cases"] for b in buckets) == summary["cases"], group
        assert sum(b["exposure_positive_vnd"] for b in buckets) == summary[
            "exposure_positive_vnd"], group
    assert summary["in_transit"]["orders"] == summary["by_primary_code"]["IN_TRANSIT"]["orders"]
    assert summary["exceptions"]["orders"] == 2400 - sum(
        summary["by_primary_code"][code]["orders"] for code in ("NONE", "IN_TRANSIT"))


@pytest.mark.data
def test_row_order_does_not_change_results(ds, result):
    shuffled = ds.replace(
        **{name: ds.table(name).sample(frac=1, random_state=7).reset_index(drop=True)
           for name in TABLES}
    )
    other = pipeline.run(shuffled)
    assert other.orders == result.orders
    assert other.cases == result.cases
    a, b = (
        pipeline.summarize(r, runtime_seconds=0, revision=("x", None)) for r in (result, other)
    )
    assert {k: v for k, v in a.items() if k not in TIMING_KEYS} == {
        k: v for k, v in b.items() if k not in TIMING_KEYS}


@pytest.mark.data
def test_merchant_scope(ds, result):
    own = set(ds.table("sales_orders").query("merchant_id == 'MCH-018'")["order_id"])
    scoped = pipeline.run(ds, merchant_id="MCH-018")
    assert {r.order_id for r in scoped.orders} == own
    assert all(c.merchant_id == "MCH-018" for c in scoped.cases)
    assert scoped.cases == tuple(c for c in result.cases if c.merchant_id == "MCH-018")
    with pytest.raises(ScopeError):
        pipeline.run(ds, merchant_id="MCH-999")


@pytest.mark.data
def test_cli_run_writes_report_csv_and_cases_table(ds, db_path, tmp_path, capsys):
    report, csv_path, results_db = (
        tmp_path / "run_summary.json", tmp_path / "order_results.csv", tmp_path / "r.sqlite")
    argv = ["--db", str(db_path), "run", "--all", "--report", str(report), "--csv",
            str(csv_path), "--results-db", str(results_db)]
    assert cli.main(argv) == 0
    out = capsys.readouterr().out
    summary = json.loads(report.read_text(encoding="utf-8"))
    assert (summary["orders"], summary["unclassified"], summary["scope"]) == (2400, 0, "all")
    assert summary["commit"] and summary["runtime_seconds"] < 60
    table = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    assert tuple(table.columns[: len(BRIEF_COLUMNS)]) == BRIEF_COLUMNS
    assert len(table) == 2400 and table["order_id"].is_unique
    with sqlite3.connect(results_db) as conn:
        stored = dict(conn.execute("SELECT primary_code, COUNT(*) FROM cases GROUP BY 1"))
        actions = conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0]
    assert sum(stored.values()) == summary["cases"]
    assert stored == {k: v["cases"] for k, v in summary["by_primary_code"].items() if v["cases"]}
    assert actions == summary["actions"]["total"]
    assert cli.main(argv) == 0  # chạy lại trên cùng kho: không nhân đôi dòng
    with sqlite3.connect(results_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == summary["cases"]
    # Không lộ tên người, số điện thoại hay số tài khoản (chỉ đếm, không in giá trị).
    sensitive = set()
    for table_name, columns in {
        "sales_orders": ("customer_name", "customer_phone_masked"),
        "payments": ("payer_name",),
        "bank_accounts": ("account_name", "account_no"),
        "merchants": ("bank_account_name", "bank_account_no", "legal_name"),
        "bank_statement": ("account_no",),
    }.items():
        for column in columns:
            values = ds.table(table_name)[column].dropna().astype(str).str.strip()
            sensitive |= {v for v in values if len(v) >= 6}
    text = out + report.read_text(encoding="utf-8") + csv_path.read_text(encoding="utf-8")
    leaks = sum(1 for value in sensitive if value in text)
    assert leaks == 0


@pytest.mark.data
def test_cli_run_for_unknown_merchant_fails(db_path, tmp_path):
    argv = ["--db", str(db_path), "run", "--merchant", "MCH-999", "--no-store", "--report",
            str(tmp_path / "s.json"), "--csv", str(tmp_path / "o.csv")]
    assert cli.main(argv) == 1
    assert not (tmp_path / "s.json").exists()
