"""DEV-08: nhóm luật A (tiền của khách & trạng thái thanh toán) + khung phân loại §5.3.

Số kỳ vọng lấy từ brief DEV-08, oracle QA-01 (demo_cases.yaml) và các ca biên QA-04
(edge_cases.yaml) của Hiếu — không lấy từ kết quả của code:

- ORD-00373 DUPLICATE_CAPTURE −922.807, payment_ops; hoàn TXN-000363 931.000 (1 người duyệt),
  bút toán Nợ 112 922.807 + Nợ 138 8.193 / Có 3387 931.000 (2), đòi phí 8.193 (1).
- ORD-00700 CANCEL_NOT_REFUNDED −797.240, merchant_finance; hoàn 923.000 (1) + đảo sổ (2).
- 15 đơn thu 2 lần, 15 đơn hủy chưa hoàn (04 §5).
- E05 ORD-00207 SETTLEMENT_LATE 237.360; E07/E08 IN_TRANSIT kiểm lại 03/12; E18 ORD-00060
  PARTIAL_PAYMENT 41.000; E19 ORD-00380 PROVIDER_HOLD 60.329; E23 ORD-00010
  FALSE_PAYMENT_SUCCESS 139.000; E01/E03/E04/E06/E10/E25 NONE.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from mra import api, loader
from mra.evaluate import classifier, rules_payment
from mra.evaluate.context import build_context
from mra.fmt import vnd
from mra.recommend.actions import PROPOSAL_NOTICE, balanced, make_action
from mra.types import CaseResult, ScopeError

AS_OF = date(2026, 12, 2)
FREE_TEXT = ("description", "note", "memo", "latest_note", "reason_text", "symptom", "notes",
             "rule_vi", "failure_reason", "bank_ref")


# ---------------------------------------------------------------------------
# Không cần dữ liệu (chạy trên CI)
# ---------------------------------------------------------------------------
def test_balanced_drops_zero_lines_and_rejects_unbalanced():
    assert balanced([("112", 1735000, 0), ("138", 0, 0), ("3387", 0, 1735000)]) == [
        ("112", 1735000, 0),
        ("3387", 0, 1735000),
    ]
    with pytest.raises(ValueError):
        balanced([("112", 922807, 0), ("3387", 0, 931000)])


def test_vat_part_rounds_down_like_the_dataset():
    # reconciliation-rules: vat = (cơ_sở * vat_rate_bps) // (10000 + vat_rate_bps)
    assert rules_payment.vat_part(88000, 500) == 4190
    assert rules_payment.vat_part(230000, 800) == 17037
    assert rules_payment.vat_part(41000, 800) == 3037
    assert rules_payment.vat_part(41000, 0) == 0


def test_make_action_counts_approvers():
    def act(amount, journal=()):
        return make_action("CASE-X", 1, "refund", "payment_ops", "Khách", amount, ["nháp"], journal)

    assert act(1_000_000).required_approvals == 1
    assert act(1_000_001).required_approvals == 2
    booked = act(8193, [("131", 8193, 0), ("112", 0, 8193)])
    assert booked.changes_books and booked.required_approvals == 2
    assert booked.draft_text.endswith(PROPOSAL_NOTICE)


def _case(case_id: str, priority: str, exposure: int, days: int | None) -> CaseResult:
    return CaseResult(
        case_id=case_id, merchant_id="M1", order_ids=(case_id,), primary_code="X",
        secondary_codes=(), is_exception=True, loss_stage="at_risk", exposure_vnd=exposure,
        owner_team="payment_ops", priority=priority, days_overdue=days, aging_bucket="-",
        next_check_date=None, evidence_ids=(), actions=[],
    )


def test_queue_order_is_priority_then_abs_exposure_then_days_then_case_id():
    cases = [
        _case("C5", "P2", 418460, 78),
        _case("C4", "P2", 418460, 90),
        _case("C3", "P2", 743510, 55),
        _case("C2", "P1", -797240, None),
        _case("C1", "P1", -922807, None),
        _case("C0", "P2", 418460, 90),
    ]
    ordered = [c.case_id for c in sorted(cases, key=classifier.queue_sort_key)]
    assert ordered == ["C1", "C2", "C3", "C0", "C4", "C5"]


def test_rules_never_read_free_text_columns():
    source = Path(rules_payment.__file__).read_text(encoding="utf-8")
    code = source.split('"""', 2)[2]  # bỏ docstring đầu file (được phép nhắc tên cột)
    for column in FREE_TEXT:
        assert f'"{column}"' not in code and f"'{column}'" not in code, column


# ---------------------------------------------------------------------------
# Dữ liệu thật
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def ds(db_path):
    return loader.load(db_path)


@pytest.fixture(scope="module")
def ctx(ds):
    return build_context(ds)


@pytest.fixture(scope="module")
def signals(ctx):
    return rules_payment.signals(ctx)


@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


def _action_keys(case):
    return Counter(
        (a["type"], a["amount_vnd"], a["required_approvals"], a["changes_books"])
        for a in case["actions"]
    )


@pytest.mark.oracle
@pytest.mark.data
def test_ord_00373_duplicate_capture(rapi):
    c = rapi.case("ORD-00373", "MCH-011")
    assert c["primary_code"] == "DUPLICATE_CAPTURE"
    assert c["exposure_vnd"] == -922807
    assert (c["priority"], c["loss_stage"], c["owner_team"]) == ("P1", "excess", "payment_ops")
    assert c["is_exception"] is True
    assert _action_keys(c) == Counter(
        {
            ("refund", 931000, 1, False): 1,
            ("book_correction", 931000, 2, True): 1,
            ("claim", 8193, 1, False): 1,
        }
    )
    actions = {a["type"]: a for a in c["actions"]}
    assert sorted(map(tuple, actions["book_correction"]["journal_lines"])) == [
        ("112", 922807, 0),
        ("138", 8193, 0),
        ("3387", 0, 931000),
    ]
    # Hoàn lần thu SAU theo completed_at (TXN-000363), giữ TXN-000362.
    refund = actions["refund"]["draft_text"]
    assert "Lần thu thừa cần hoàn/hủy: TXN-000363" in refund
    assert "Giữ lần sớm nhất: TXN-000362" in refund
    assert "TXN-000363" in actions["claim"]["draft_text"]
    assert actions["claim"]["recipient"] == "VNPAY"
    assert {"TXN-000362", "TXN-000363", "STL-00203", "BNK-000512"} <= set(c["evidence_ids"])


@pytest.mark.oracle
@pytest.mark.data
def test_ord_00373_surplus_follows_completed_at_not_row_order(ds):
    def surplus(dataset):
        (sig,) = [
            s
            for s in rules_payment.duplicate_capture(build_context(dataset))
            if s.order_id == "ORD-00373"
        ]
        return [x["provider_txn_id"] for x in sig.facts["surplus"]], sig.exposure_vnd

    reversed_rows = ds.replace(payments=ds.payments.iloc[::-1].reset_index(drop=True))
    assert surplus(reversed_rows) == surplus(ds) == (["TXN-000363"], -922807)

    # Đảo thời điểm hoàn tất: lần thu thừa đổi theo, dù thứ tự dòng giữ nguyên.
    payments = ds.payments.copy()
    first = payments["payment_id"] == "PAY-000368"
    payments.loc[first, "completed_at"] = payments.loc[first, "completed_at"] + timedelta(hours=1)
    assert surplus(ds.replace(payments=payments)) == (["TXN-000362"], -922807)


@pytest.mark.oracle
@pytest.mark.data
def test_ord_00700_cancel_not_refunded(rapi):
    c = rapi.case("ORD-00700", "MCH-011")
    assert c["primary_code"] == "CANCEL_NOT_REFUNDED"
    assert c["exposure_vnd"] == -797240
    assert (c["priority"], c["owner_team"]) == ("P1", "merchant_finance")
    assert _action_keys(c) == Counter(
        {("refund", 923000, 1, False): 1, ("book_correction", 923000, 2, True): 1}
    )
    (book,) = [a for a in c["actions"] if a["type"] == "book_correction"]
    assert sorted(map(tuple, book["journal_lines"])) == [
        ("3331", 83909, 0),
        ("3387", 0, 923000),
        ("511", 839091, 0),
    ]
    expected = {"ORD-00700", "PAY-000698", "CTR-0129", "BNK-000520"}
    expected |= {f"STL-00588-00{i}" for i in range(1, 5)}
    assert expected <= set(c["evidence_ids"])


def _with_refund(ctx, order_id, amount, status, payment_id):
    refund = {"refund_id": "RFD-TEST", "order_id": order_id, "payment_id": payment_id,
              "status": status, "amount_vnd": amount}
    return replace(ctx, refunds_by_order={**ctx.refunds_by_order, order_id: (refund,)})


def _case_of(ctx, order_id):
    cases, _ = classifier.classify_all(ctx)
    return cases[f"CASE-{order_id}"]


@pytest.mark.data
@pytest.mark.parametrize(
    ("status", "amount", "exposure"),
    [
        ("completed", 931_000, 8_193),
        ("completed", 500_000, -422_807),
        ("processing", 931_000, -922_807),
    ],
)
def test_duplicate_with_existing_refund_is_not_refunded_again(ctx, status, amount, exposure):
    case = _case_of(_with_refund(ctx, "ORD-00373", amount, status, "PAY-000369"), "ORD-00373")
    assert (case.primary_code, case.exposure_vnd) == ("DUPLICATE_CAPTURE", exposure)
    assert case.needs_review and "RFD-TEST" in case.missing_evidence[0]
    assert "RFD-TEST" in case.evidence_ids
    assert [(a.type, a.amount_vnd) for a in case.actions] == [
        ("book_correction", 931_000), ("claim", 8_193),
    ]


@pytest.mark.data
@pytest.mark.parametrize("has_row", [True, False])
def test_refund_line_on_the_settlement_is_not_a_gateway_fee(ds, has_row):
    lines = ds.table("settlement_lines")
    line = lines[lines["provider_txn_id"] == "TXN-000363"].iloc[[0]].copy()
    line["line_id"], line["line_type"], line["amount_vnd"] = "SLN-TEST", "refund", -931_000
    changed = build_context(
        ds.replace(settlement_lines=pd.concat([lines, line], ignore_index=True))
    )
    if has_row:
        changed = _with_refund(changed, "ORD-00373", 931_000, "completed", "PAY-000369")
    case = _case_of(changed, "ORD-00373")
    assert (case.exposure_vnd, case.needs_review) == (8_193, True)
    assert ("RFD-TEST" if has_row else "SLN-TEST") in case.missing_evidence[0]
    assert [(a.type, a.amount_vnd) for a in case.actions] == [
        ("book_correction", 931_000), ("claim", 8_193),
    ]


@pytest.mark.data
@pytest.mark.parametrize(
    ("status", "amount", "exposure"),
    [("processing", 923_000, -797_240), ("completed", 100_000, -697_240)],
)
def test_cancelled_order_with_unfinished_refund_goes_to_a_person(ctx, status, amount, exposure):
    payment_id = ctx.links.successful_payments("ORD-00700")[0]["payment_id"]
    case = _case_of(_with_refund(ctx, "ORD-00700", amount, status, payment_id), "ORD-00700")
    assert (case.primary_code, case.exposure_vnd) == ("CANCEL_NOT_REFUNDED", exposure)
    assert case.needs_review and "RFD-TEST" in case.missing_evidence[0]
    assert [a.type for a in case.actions] == ["book_correction"]


@pytest.mark.data
def test_cancelled_order_fully_refunded_has_no_signal(ctx):
    done = _with_refund(ctx, "ORD-00700", 923_000, "completed", None)
    assert "ORD-00700" not in {s.order_id for s in rules_payment.cancel_not_refunded(done)}


@pytest.mark.data
@pytest.mark.parametrize(("second", "duplicated"), [(465_500, False), (465_501, True)])
def test_split_payment_up_to_the_amount_due_is_not_a_duplicate(ds, second, duplicated):
    payments = ds.payments.copy()
    for txn, amount in (("TXN-000362", 465_500), ("TXN-000363", second)):
        payments.loc[payments["provider_txn_id"] == txn, "amount_vnd"] = amount
    found = rules_payment.duplicate_capture(build_context(ds.replace(payments=payments)))
    assert ("ORD-00373" in {s.order_id for s in found}) is duplicated


def _paid_twice(ds, first, second, **order_fields):
    """ORD-00373 phải trả 100.000, hai lần thu ``first`` rồi ``second``."""
    payments, orders = ds.payments.copy(), ds.table("sales_orders").copy()
    for txn, amount in (("TXN-000362", first), ("TXN-000363", second)):
        payments.loc[payments["provider_txn_id"] == txn, "amount_vnd"] = amount
    for column, value in {"customer_payable_vnd": 100_000, **order_fields}.items():
        orders.loc[orders["order_id"] == "ORD-00373", column] = value
    return build_context(ds.replace(payments=payments, sales_orders=orders))


@pytest.mark.data
def test_two_payments_that_add_up_to_the_amount_due_are_not_a_duplicate(ds):
    found = rules_payment.duplicate_capture(_paid_twice(ds, 60_000, 40_000))
    assert "ORD-00373" not in {s.order_id for s in found}


@pytest.mark.data
@pytest.mark.parametrize(
    ("refunded", "exposure"), [(0, -10_000), (4_000, -6_000), (50_000, 0)]
)
def test_overpaid_in_parts_goes_to_a_person_without_a_refund(ds, refunded, exposure):
    changed = _paid_twice(ds, 60_000, 50_000)
    if refunded:
        changed = _with_refund(changed, "ORD-00373", refunded, "completed", "PAY-000369")
    case = _case_of(changed, "ORD-00373")
    assert (case.primary_code, case.exposure_vnd) == ("DUPLICATE_CAPTURE", exposure)
    assert case.needs_review and "10.000 đ" in case.missing_evidence[0]
    assert ("RFD-TEST" in case.missing_evidence[-1]) is bool(refunded)
    (action,) = case.actions
    assert (action.type, action.amount_vnd, action.changes_books) == ("investigate", 10_000, False)
    # Nháp nêu đủ hai lần thu, không coi cả 50.000 của lần sau là tiền phải hoàn.
    assert "TXN-000362 60.000 đ, TXN-000363 50.000 đ" in action.draft_text
    assert "thu thừa cần hoàn" not in action.draft_text
    # Người chỉ đọc nháp cũng phải thấy khoản đã hoàn, để không hoàn hai lần.
    paid_back = f"Đơn đã có RFD-TEST {refunded:,} đ".replace(",", ".")
    assert (paid_back in action.draft_text) is bool(refunded)


@pytest.mark.data
@pytest.mark.parametrize(
    ("first", "second"), [(60_000, 50_000), (60_000, 40_000), (100_000, 50_000)]
)
@pytest.mark.parametrize("refunded", [0, 4_000])
def test_cancelled_order_paid_in_parts_asks_a_person_about_all_the_money(
    ds, first, second, refunded
):
    changed = _paid_twice(ds, first, second, fulfillment_status="cancelled")
    if refunded:
        changed = _with_refund(changed, "ORD-00373", refunded, "completed", "PAY-000369")
    case = _case_of(changed, "ORD-00373")
    paid = first + second
    assert case.primary_code == "CANCEL_NOT_REFUNDED"
    # Mọi khoản khách đã trả đều phải được xem, không chỉ phần vượt hay số phải trả.
    check, books = case.actions
    assert (check.type, check.amount_vnd, check.changes_books) == ("investigate", paid, False)
    for part in ("TXN-000362 ", "TXN-000363 ", "Đơn đã hủy", vnd(paid)):
        assert part in check.draft_text
    assert ("RFD-TEST 4.000 đ" in check.draft_text) is bool(refunded)
    assert books.type == "book_correction"
    assert ("chưa có trong bút toán này" in books.draft_text) is (paid > 100_000)


@pytest.mark.data
@pytest.mark.parametrize("unsettled", [("TXN-000362", "TXN-000363"), ("TXN-000362",)])
@pytest.mark.parametrize("refunded", [0, 931_000])
def test_cancelled_order_paid_twice_never_keeps_the_first_payment(ds, unsettled, refunded):
    """Đơn hủy thu 931.000 x 2, lần đầu chưa quyết toán: mã chính là DUPLICATE_CAPTURE."""
    lines = ds.table("settlement_lines")
    late = ds.replace(settlement_lines=lines[~lines["provider_txn_id"].isin(unsettled)])
    changed = _paid_twice(
        late, 931_000, 931_000, customer_payable_vnd=931_000, fulfillment_status="cancelled"
    )
    if refunded:
        changed = _with_refund(changed, "ORD-00373", refunded, "completed", "PAY-000369")
    case = _case_of(changed, "ORD-00373")
    assert case.primary_code == "DUPLICATE_CAPTURE"
    (check,) = case.actions
    assert (check.type, check.amount_vnd, check.changes_books) == ("investigate", 1_862_000, False)
    for part in ("TXN-000362 931.000 đ", "TXN-000363 931.000 đ", "Đơn đã hủy", "1.862.000 đ"):
        assert part in check.draft_text
    assert "Giữ lần" not in check.draft_text
    assert ("RFD-TEST 931.000 đ" in check.draft_text) is bool(refunded)


@pytest.mark.data
def test_completed_refund_without_revenue_reversal_is_never_a_match(ctx):
    """ORD-00700 đã hoàn đủ, sổ còn nguyên doanh thu: để người xem, không kết luận đã khớp."""
    done = _with_refund(ctx, "ORD-00700", 923_000, "completed", None)
    cases, unclassified = classifier.classify_all(done)
    assert "ORD-00700" in unclassified and "CASE-ORD-00700" not in cases
    reason = classifier.needs_human_reason(done, "ORD-00700")
    assert "RFD-TEST nhưng sổ chưa đảo doanh thu" in reason
    # Đơn tiền mặt đi đường kết luận riêng nhưng cũng không được lọt.
    cash = next(
        c.order_ids[0] for c in classifier.classify_all(ctx)[0].values()
        if c.primary_code == "NONE"
        and ctx.links.successful_payments(c.order_ids[0])[0]["method_code"] == "CASH"
    )
    assert cash in classifier.classify_all(_with_refund(ctx, cash, 1_000, "completed", None))[1]


@pytest.mark.data
@pytest.mark.parametrize("second", [100_000, 50_000])
def test_later_payment_is_all_surplus_when_the_first_covers_the_order(ds, second):
    case = _case_of(_paid_twice(ds, 100_000, second), "ORD-00373")
    assert case.primary_code == "DUPLICATE_CAPTURE" and not case.needs_review
    assert [a.amount_vnd for a in case.actions if a.type == "refund"] == [second]


@pytest.mark.data
def test_bank_credit_different_from_settlement_net_goes_to_a_person(ds, ctx):
    (line, *_) = ctx.links.credited_lines_for_order("ORD-00049")
    bank_id = ctx.links.settlement_bank[line["settlement_id"]]
    bank = ds.table("bank_statement").copy()
    bank.loc[bank["statement_line_id"] == bank_id, "amount_vnd"] = 1_000
    short = build_context(ds.replace(bank_statement=bank))
    cases, unclassified = classifier.classify_all(short)
    assert "ORD-00049" in unclassified and "CASE-ORD-00049" not in cases
    reason = classifier.needs_human_reason(short, "ORD-00049")
    assert bank_id in reason and "1.000 đ" in reason and "123.507 đ" in reason


@pytest.mark.oracle
@pytest.mark.data
def test_fifteen_duplicates_and_fifteen_cancelled_not_refunded(signals):
    counts = Counter(s.code for s in signals)
    assert counts["DUPLICATE_CAPTURE"] == 15  # 04 §5: 15 đơn có ≥ 2 payment success
    assert counts["CANCEL_NOT_REFUNDED"] == 15  # 04 §5: toàn bộ 15 đơn cancelled
    assert all(s.exposure_vnd < 0 for s in signals if s.code in ("DUPLICATE_CAPTURE",
                                                                  "CANCEL_NOT_REFUNDED"))


@pytest.mark.oracle
@pytest.mark.data
def test_partial_payment_e18_and_scope(rapi, ds, signals):
    c = rapi.case("ORD-00060", "MCH-017")
    assert (c["primary_code"], c["exposure_vnd"], c["owner_team"]) == (
        "PARTIAL_PAYMENT", 41000, "merchant_finance"
    )
    assert _action_keys(c) == Counter(
        {("collect", 41000, 1, False): 1, ("book_correction", 41000, 2, True): 1}
    )
    (book,) = [a for a in c["actions"] if a["type"] == "book_correction"]
    lines = [tuple(x) for x in book["journal_lines"]]
    assert sum(d for _, d, _ in lines) == sum(cr for _, _, cr in lines) == 41000
    assert ("131", 0, 41000) in lines
    assert {"ORD-00060", "PAY-000057", "CTR-0189", "STL-00023-001"} <= set(c["evidence_ids"])

    # Đếm độc lập từ bảng gốc: đơn delivered có payment partial và không có thu thành công.
    orders = {r["order_id"]: r for r in ds.records("sales_orders")}
    by_order: dict[str, set[str]] = {}
    for p in ds.records("payments"):
        by_order.setdefault(p["order_id"], set()).add(p["status"])
    expected = {
        o
        for o, statuses in by_order.items()
        if "partial" in statuses
        and orders[o]["fulfillment_status"] == "delivered"
        and not statuses & {"success", "collected_by_carrier"}
    }
    flagged = {s.order_id for s in signals if s.code == "PARTIAL_PAYMENT"}
    assert flagged == expected
    assert len(flagged) <= 18  # 04 §5: 18 payment partial


@pytest.mark.oracle
@pytest.mark.data
def test_provider_hold_e19_and_all_held_payments_covered(rapi, ds, signals):
    c = rapi.case("ORD-00380", "MCH-007")
    assert (c["primary_code"], c["exposure_vnd"], c["owner_team"]) == (
        "PROVIDER_HOLD", 60329, "payment_ops"
    )
    assert _action_keys(c) == Counter({("investigate", 60329, 1, False): 1})
    assert {"ORD-00380", "PAY-000376", "CTR-0070"} <= set(c["evidence_ids"])
    f = rapi.forecast("ORD-00380", "MCH-007")
    assert f["contractual_net_vnd"] is None and f["expected_payout_date"] is None  # vẫn trống

    held = {p["payment_id"] for p in ds.records("payments") if p["status"] == "held"}
    assert len(held) == 15  # 04 §5
    covered = {
        s.facts["payment_id"]
        for s in signals
        if s.code in ("PROVIDER_HOLD", "IN_TRANSIT") and "held_amount_vnd" in s.facts
    }
    assert covered == held


@pytest.mark.oracle
@pytest.mark.data
def test_false_payment_success_e23_and_mapping_side_a_skipped(rapi, ctx, ds, signals):
    c = rapi.case("ORD-00010", "MCH-028")
    assert (c["primary_code"], c["exposure_vnd"], c["owner_team"]) == (
        "FALSE_PAYMENT_SUCCESS", 139000, "payment_ops"
    )
    assert _action_keys(c) == Counter(
        {("investigate", 139000, 1, False): 1, ("book_correction", 139000, 2, True): 1}
    )
    (book,) = [a for a in c["actions"] if a["type"] == "book_correction"]
    assert sorted(map(tuple, book["journal_lines"])) == [("112", 0, 139000), ("131", 139000, 0)]

    flagged = {s.order_id for s in signals if s.code == "FALSE_PAYMENT_SUCCESS"}
    side_a = {c.oms_order_id for c in ctx.links.mapping_conflicts}
    assert len(side_a) == 8 and not flagged & side_a  # phía A thuộc ORDER_MAPPING_ERROR
    with_payment_row = {p["order_id"] for p in ds.records("payments")}
    paid_without_payment = {
        r["order_id"]
        for r in ds.records("sales_orders")
        if r["oms_payment_status"] == "paid" and r["order_id"] not in with_payment_row
    }
    assert len(paid_without_payment) == 10  # 04 §5: 10 đơn OMS paid không có payment nào
    assert paid_without_payment <= flagged


@pytest.mark.oracle
@pytest.mark.data
def test_settlement_late_e05(rapi):
    c = rapi.case("ORD-00207", "MCH-003")
    assert (c["primary_code"], c["exposure_vnd"], c["owner_team"]) == (
        "SETTLEMENT_LATE", 237360, "payment_ops"
    )
    assert _action_keys(c) == Counter({("investigate", 237360, 1, False): 1})
    assert c["days_overdue"] == (AS_OF - date(2026, 9, 11)).days
    assert c["aging_bucket"] == ">30"
    assert {"ORD-00207", "PAY-000204", "CTR-0023"} <= set(c["evidence_ids"])


@pytest.mark.oracle
@pytest.mark.data
@pytest.mark.parametrize(
    ("order_id", "merchant_id", "net"),
    [("ORD-02304", "MCH-024", 387000), ("ORD-02306", "MCH-029", 3712000)],
)
def test_non_cod_in_transit_e07_e08(rapi, order_id, merchant_id, net):
    c = rapi.case(order_id, merchant_id)
    assert c["primary_code"] == "IN_TRANSIT"
    assert (c["exposure_vnd"], c["owner_team"], c["is_exception"]) == (0, None, False)
    assert c["next_check_date"] == "2026-12-03"
    assert c["actions"] == []
    assert c["in_transit_vnd"] == net


@pytest.mark.data
def test_late_and_in_transit_split_on_grace_end(ctx, signals):
    for s in signals:
        if s.code not in ("SETTLEMENT_LATE", "IN_TRANSIT") or "paid_vnd" not in s.facts:
            continue
        payment = ctx.links.payments[s.facts["payment_id"]]
        assert not rules_payment._credited(ctx, rules_payment.txn_lines(ctx, payment))
        overdue = AS_OF > s.facts["grace_end_date"]
        assert overdue == (s.code == "SETTLEMENT_LATE"), s.order_id
        assert payment["method_code"] not in ("COD", "CASH")


@pytest.mark.oracle
@pytest.mark.data
@pytest.mark.parametrize(
    ("order_id", "merchant_id"),
    [
        ("ORD-00029", "MCH-001"),  # E01
        ("ORD-00032", "MCH-011"),  # E03
        ("ORD-00033", "MCH-026"),  # E04
        ("ORD-00782", "MCH-038"),  # E06
        ("ORD-00049", "MCH-007"),  # E10
        ("ORD-00072", "MCH-023"),  # E25
    ],
)
def test_matched_orders_are_none(rapi, order_id, merchant_id):
    c = rapi.case(order_id, merchant_id)
    assert c["primary_code"] == "NONE"
    assert (c["exposure_vnd"], c["owner_team"], c["is_exception"]) == (0, None, False)
    assert c["actions"] == []


@pytest.mark.oracle
@pytest.mark.data
def test_none_evidence_e01(rapi):
    c = rapi.case("ORD-00029", "MCH-001")
    expected = {"ORD-00029", "PAY-000028", "CTR-0010", "BNK-000005"}
    expected |= {f"STL-00170-00{i}" for i in range(1, 5)}
    assert expected <= set(c["evidence_ids"])


@pytest.mark.data
@pytest.mark.parametrize(
    ("order_id", "merchant_id", "family"),
    [
        ("ORD-01219", "MCH-001", "CHARGEBACK"),
        ("ORD-00408", "MCH-007", "ORDER_MAPPING_ERROR"),
        ("ORD-00104", "MCH-040", "CASH_DRAWER_SHORT"),
    ],
)
def test_orders_of_group_c_families_are_never_none(rapi, order_id, merchant_id, family):
    # Sổ của các đơn này khớp; trước DEV-10 chúng bị chặn khỏi NONE, nay có mã riêng.
    assert rapi.case(order_id, merchant_id)["primary_code"] == family


@pytest.mark.data
def test_each_order_is_in_exactly_one_case_or_unclassified(ctx):
    cases = classifier.cases_for(ctx)
    owners = Counter(o for c in cases.values() for o in c.order_ids)
    assert max(owners.values()) == 1
    unclassified = set(classifier.unclassified_orders(ctx))
    assert not unclassified & set(owners)
    assert set(owners) | unclassified == set(ctx.links.orders)


@pytest.mark.oracle
@pytest.mark.data
def test_classification_does_not_depend_on_row_order(ds, ctx):
    shuffled = ds.replace(
        **{
            name: ds.table(name).sample(frac=1, random_state=7).reset_index(drop=True)
            for name in ("sales_orders", "payments", "settlements", "settlement_lines",
                         "bank_statement", "cod_shipments", "refunds", "ar_subledger",
                         "gl_journal")
        }
    )
    other = build_context(shuffled)
    assert classifier.cases_for(other) == classifier.cases_for(ctx)
    assert classifier.unclassified_orders(other) == classifier.unclassified_orders(ctx)


@pytest.mark.data
def test_every_proposal_balances_uses_chart_and_has_no_buyer_names(ctx, ds):
    accounts = {r["account_code"] for r in ds.records("chart_of_accounts")}
    names = {r["customer_name"] for r in ds.records("sales_orders") if r["customer_name"]}
    names |= {r["payer_name"] for r in ds.records("payments") if r["payer_name"]}
    for case in classifier.cases_for(ctx).values():
        for action in case.actions:
            lines = action.journal_lines
            assert sum(d for _, d, _ in lines) == sum(c for _, _, c in lines), action.action_id
            assert {acct for acct, _, _ in lines} <= accounts, action.action_id
            assert action.changes_books == bool(lines)
            assert action.draft_text.endswith(PROPOSAL_NOTICE)
            assert not any(name in action.draft_text for name in names), action.action_id


@pytest.mark.oracle
@pytest.mark.data
def test_exception_queue_and_overview_follow_section_5_3(rapi):
    q11 = rapi.exception_queue(merchant_id="MCH-011")
    assert [r["order_id"] for r in q11[:2]] == ["ORD-00373", "ORD-00700"]  # UI-04: 2 ca P1
    assert {r["priority"] for r in q11[:2]} == {"P1"}
    assert all(r["merchant_id"] == "MCH-011" for r in q11)

    q18 = rapi.exception_queue(merchant_id="MCH-018")
    assert ("ORD-00047", "P2") in {(r["order_id"], r["priority"]) for r in q18}
    assert "ORD-02186" not in {r["order_id"] for r in q18}  # IN_TRANSIT ẩn mặc định
    shown = rapi.exception_queue(merchant_id="MCH-018", include_in_transit=True)
    assert "ORD-02186" in {r["order_id"] for r in shown}
    assert all(r["primary_code"] != "NONE" for r in shown)

    only = rapi.exception_queue(merchant_id="MCH-011", code="DUPLICATE_CAPTURE")
    assert [r["order_id"] for r in only] == ["ORD-00373"]
    with pytest.raises(ValueError):
        rapi.exception_queue(merchant_id="MCH-011", colour="red")
    with pytest.raises(ScopeError):
        rapi.exception_queue(merchant_id="MCH-999")

    for shop, rows in (("MCH-011", q11), ("MCH-018", q18)):
        overview = rapi.merchant_overview(merchant_id=shop)
        at_risk = sum(
            r["exposure_vnd"] for r in rows if r["priority"] == "P2" and r["exposure_vnd"] > 0
        )
        assert overview["at_risk_vnd"] == at_risk
        assert overview["merchant_id"] == shop
        assert overview["top_actions"] == rows[:3]
    assert rapi.merchant_overview(merchant_id="MCH-011")["customer_money_vnd"] == 922807 + 797240
