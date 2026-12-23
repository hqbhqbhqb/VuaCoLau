"""DEV-10: nhóm luật C (ngân hàng, tiền mặt, sàn) + phân loại sao kê không phải doanh thu.

Số kỳ vọng lấy từ brief DEV-10 (03 §7), bảng 03 §5.2 / §5.4, quyết định D-07, oracle QA-05
(``team_case.yaml``) và các ca biên QA-04 (``edge_cases.yaml``) của Hiếu — không lấy từ kết quả
của code:

- §5.4: lãi 160, phí tài khoản 120, góp vốn 4 (cờ AML; 4 × 80.000.000 ngày 15/09 của MCH-009,
  MCH-018, MCH-027, MCH-036), ghi nợ tranh chấp 15, báo có chưa đối ứng 25.
- QA-05: ORD-01319 (MCH-005) TRANSFER_UNMATCHED khớp BNK-000234 (178.000, 19/10): P3, exposure 0,
  bank_recon; đúng 1 book_correction Nợ 112 / Có 131 178.000, 2 người duyệt; trích BNK-000234,
  PAY-001320; không trích BNK-001855 (MCH-037) và BNK-000212.
- E24: ORD-01219 CHARGEBACK +339.000 (239.000 + 100.000, BNK-000047 ngày 13/11), claim 1 người +
  book_correction 2 người; ngày kiểm lại = ngày ghi nợ + CHARGEBACK_RESPONSE_DAYS, ghi "giả định".
- D-07 / E17, E21, E22: một ca cho mỗi cặp; B exposure 0; A + số phải trả (ORD-01482 1.918.000,
  ORD-01236 4.884.000, ORD-00408 125.000); 2 book_correction, mỗi cái 2 người duyệt.
- E27: ORD-00270 PAYOUT_NETTING +15.000, chỉ 1 claim (1 người duyệt). Brief: 15 dòng phạt.
- E26: ORD-00104 CASH_DRAWER_SHORT +50.000 (MCH-040 ngày 04/09; 244.000 > ORD-00120 110.000),
  investigate 1 + book_correction 2. Brief: 15 ngày thiếu, tổng −1.022.000.

Các tập mã được đếm lại độc lập thẳng từ bảng gốc (không qua engine).
"""

from __future__ import annotations

import inspect
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from mra import api, config, linking, loader
from mra.evaluate import classifier, rules_bank_cash_mkt
from mra.evaluate.context import build_context
from mra.evaluate.rules_bank_cash_mkt import (
    DrawerDay,
    ambiguous_chargebacks,
    chargeback,
    chargeback_candidates,
    on_time,
)

AS_OF = date(2026, 12, 2)
HOLIDAYS = {date(2026, 9, 2)}  # lịch sandbox của đề: T2–T6, trừ 02/09/2026
FREE_TEXT = ("description", "note", "memo", "latest_note", "reason_text", "symptom", "notes",
             "rule_vi", "failure_reason", "bank_ref")
GROUP_C = ("TRANSFER_UNMATCHED", "CHARGEBACK", "ORDER_MAPPING_ERROR", "PAYOUT_NETTING",
           "CASH_DRAWER_SHORT")
TZ = config.TZINFO


def _blank(value) -> bool:
    return value is None or (isinstance(value, float) and pd.isna(value)) or not str(value).strip()


def _plus_business_days(d: date, n: int) -> date:
    for _ in range(n):
        d += timedelta(days=1)
        while d.weekday() >= 5 or d in HOLIDAYS:
            d += timedelta(days=1)
    return d


def _approvals(case):
    return Counter((a["type"], a["required_approvals"]) for a in case["actions"])


# ---------------------------------------------------------------------------
# Không cần dữ liệu (chạy trên CI)
# ---------------------------------------------------------------------------
def _code_without_docstrings(source: str) -> str:
    return "".join(source.split('"""')[0::2])


def test_rules_never_read_free_text_columns():
    sources = {
        "rules_bank_cash_mkt": Path(rules_bank_cash_mkt.__file__).read_text(encoding="utf-8"),
        "classify_bank_lines": inspect.getsource(linking.classify_bank_lines),
    }
    for name, source in sources.items():
        code = _code_without_docstrings(source)
        for column in FREE_TEXT:
            assert f'"{column}"' not in code and f"'{column}'" not in code, (name, column)


def test_on_time_compares_delivery_with_promise():
    promise = datetime(2026, 9, 11, 11, 3, 19, tzinfo=TZ)
    assert on_time({"delivered_at": promise - timedelta(minutes=20), "promise_deliver_by": promise})
    assert on_time({"delivered_at": promise, "promise_deliver_by": promise})  # đúng hẹn
    assert not on_time({"delivered_at": promise + timedelta(seconds=1),
                        "promise_deliver_by": promise})
    assert on_time({"delivered_at": None, "promise_deliver_by": promise}) is None


def test_drawer_day_reconciles_only_when_expected_equals_cash_payments():
    pays = ({"payment_id": "P1", "amount_vnd": 244000}, {"payment_id": "P2", "amount_vnd": 110000})
    day = DrawerDay("M1", date(2026, 9, 4), 354000, 304000, -50000, pays, None)
    assert day.reconciles and day.paid_vnd == 354000
    assert day.evidence_id == "cash_drawer_daily:M1/2026-09-04"
    assert not DrawerDay("M1", date(2026, 9, 4), 360000, 304000, -56000, pays, None).reconciles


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
def cases(ctx):
    return classifier.cases_for(ctx)


@pytest.fixture(scope="module")
def by_code(cases):
    out: dict[str, dict[str, object]] = defaultdict(dict)
    for case in cases.values():
        for order_id in case.order_ids:
            out[case.primary_code][order_id] = case
    return out


@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


@pytest.fixture(scope="module")
def raw(ds):
    """Chỉ mục độc lập từ bảng gốc (không dùng linking/forecast của engine)."""
    orders = {r["order_id"]: r for r in ds.records("sales_orders")}
    by_ref = {
        (r["merchant_id"], str(r["channel_order_ref"]).strip()): r["order_id"]
        for r in orders.values()
        if not _blank(r["channel_order_ref"])
    }

    def order_of(payment):
        ref = payment["provider_order_ref"]
        gateway = None if _blank(ref) else by_ref.get((payment["merchant_id"], str(ref).strip()))
        return gateway or payment["order_id"]

    return {"orders": orders, "by_ref": by_ref, "order_of": order_of}


# §5.4 — phân loại sao kê --------------------------------------------------------------
@pytest.mark.data
def test_bank_line_classification_counts(ds):
    classes = linking.classify_bank_lines(ds)
    kinds = Counter(c.kind for c in classes.values())
    expected = {"interest": 160, "account_fee": 120, "owner_capital": 4,
                "chargeback_debit": 15, "unapplied_credit": 25}
    assert {k: kinds[k] for k in expected} == expected
    assert kinds[linking.UNKNOWN] == 0
    settled = sum(not _blank(s["bank_reference"]) for s in ds.records("settlements"))
    assert kinds[linking.PAYOUT] == len(ds.records("bank_statement")) - sum(expected.values())
    assert kinds[linking.PAYOUT] <= settled
    for c in classes.values():
        assert c.revenue == (c.kind == linking.PAYOUT)  # lãi, phí, góp vốn… không phải doanh thu
        assert c.aml_flag == (c.kind == linking.OWNER_CAPITAL)


@pytest.mark.data
def test_owner_capital_lines_are_flagged_for_aml(ds):
    classes = linking.classify_bank_lines(ds)
    lines = {r["statement_line_id"]: r for r in ds.records("bank_statement")}
    owner = [lines[i] for i, c in classes.items() if c.kind == linking.OWNER_CAPITAL]
    assert sorted(r["merchant_id"] for r in owner) == ["MCH-009", "MCH-018", "MCH-027", "MCH-036"]
    assert {(r["amount_vnd"], r["booking_date"]) for r in owner} == {
        (80_000_000, date(2026, 9, 15))}


@pytest.mark.data
def test_bank_classification_ignores_description_and_bank_ref(ds):
    bank = ds.table("bank_statement").copy()
    bank["description"] = "CHUYEN TIEN LAI SUAT PHI GOP VON"  # chữ gây nhiễu, cùng cho mọi dòng
    bank["bank_ref"] = "INT-000"
    scrambled = ds.replace(bank_statement=bank)
    assert linking.classify_bank_lines(scrambled) == linking.classify_bank_lines(ds)


# TRANSFER_UNMATCHED --------------------------------------------------------------------
@pytest.mark.oracle
@pytest.mark.data
def test_team_case_transfer_ord_01319(rapi):
    fc = rapi.forecast("ORD-01319", "MCH-005")
    assert (fc["contractual_net_vnd"], fc["expected_payout_date"], fc["grace_end_date"]) == (
        None, None, None)
    c = rapi.case("ORD-01319", "MCH-005")
    assert (c["primary_code"], c["is_exception"], c["loss_stage"], c["priority"]) == (
        "TRANSFER_UNMATCHED", True, "unapplied", "P3")
    assert (c["exposure_vnd"], c["owner_team"]) == (0, "bank_recon")
    [action] = c["actions"]
    assert (action["type"], action["amount_vnd"], action["required_approvals"]) == (
        "book_correction", 178000, 2)
    assert action["changes_books"] is True
    assert action["journal_lines"] == [["112", 178000, 0], ["131", 0, 178000]]
    assert {"BNK-000234", "PAY-001320"} <= set(c["evidence_ids"])
    assert not {"BNK-001855", "BNK-000212"} & set(c["evidence_ids"])
    assert "lần hai" in action["draft_text"]  # không thu khách lần hai


@pytest.mark.oracle
@pytest.mark.data
def test_transfer_candidates_isolation_same_merchant_only(ctx, rapi):
    matches = rules_bank_cash_mkt.transfer_matches(ctx)
    for order_id, match in matches.items():
        merchant = ctx.order(order_id)["merchant_id"]
        for line_id in match.candidates:
            assert ctx.links.bank_lines[line_id]["merchant_id"] == merchant, (order_id, line_id)
    assert matches["ORD-01319"].candidates == ("BNK-000234",)
    assert "BNK-001855" not in matches["ORD-01319"].candidates  # MCH-037, người chuyển trùng tên
    with pytest.raises(api.ScopeError):
        rapi.case("ORD-01319", "MCH-037")


@pytest.mark.data
def test_transfer_unmatched_matches_independent_recount(ds, by_code, ctx):
    merchants = {m["merchant_id"]: m for m in ds.records("merchants")}
    owners = {(a["merchant_id"], a["account_name"]) for a in ds.records("bank_accounts")}
    credits = [
        b for b in ds.records("bank_statement")
        if _blank(b["end_to_end_id"]) and b["amount_vnd"] > 0
        and b["counterparty"] != merchants[b["merchant_id"]]["bank_name"]
        and (b["merchant_id"], b["counterparty"]) not in owners
    ]
    expected = {}
    for o in ds.records("sales_orders"):
        if o["oms_payment_status"] != "pending_transfer":
            continue
        start = o["order_time"].astimezone(TZ).date()
        end = _plus_business_days(start, 3)
        found = [
            b["statement_line_id"] for b in credits
            if b["merchant_id"] == o["merchant_id"]
            and b["amount_vnd"] == o["customer_payable_vnd"]
            and start <= b["booking_date"] <= end
        ]
        assert len(found) == 1, o["order_id"]
        expected[o["order_id"]] = found[0]
    assert len(expected) == 25 and len(set(expected.values())) == 25
    assert set(by_code["TRANSFER_UNMATCHED"]) == set(expected)
    for order_id, line_id in expected.items():
        case = by_code["TRANSFER_UNMATCHED"][order_id]
        assert line_id in case.evidence_ids and case.exposure_vnd == 0
        [action] = case.actions
        payable = ctx.order(order_id)["customer_payable_vnd"]
        assert action.journal_lines == [("112", payable, 0), ("131", 0, payable)]


@pytest.mark.data
def test_transfer_with_two_candidate_lines_needs_a_human(ds):
    bank = ds.table("bank_statement")
    twin = bank[bank["statement_line_id"] == "BNK-000234"].copy()
    twin["statement_line_id"] = "BNK-999999"  # báo có thứ hai cùng shop, cùng số, cùng ngày
    other = build_context(ds.replace(bank_statement=pd.concat([bank, twin], ignore_index=True)))
    case = classifier.case_for_order(other, "ORD-01319")
    assert case.primary_code == "TRANSFER_UNMATCHED" and case.needs_review
    assert {"BNK-000234", "BNK-999999"} <= set(case.evidence_ids)
    assert [a.type for a in case.actions] == ["investigate"]
    assert not any(a.journal_lines for a in case.actions)  # chưa chọn dòng → chưa đề xuất bút toán


# CHARGEBACK ------------------------------------------------------------------------------
@pytest.mark.oracle
@pytest.mark.data
def test_chargeback_ord_01219(rapi):
    c = rapi.case("ORD-01219", "MCH-001")
    assert (c["primary_code"], c["exposure_vnd"], c["owner_team"], c["priority"]) == (
        "CHARGEBACK", 339000, "payment_ops", "P2")
    assert _approvals(c) == Counter({("claim", 1): 1, ("book_correction", 2): 1})
    assert {"ORD-01219", "PAY-001219", "CTR-0007", "STL-00932-001", "STL-00932-002",
            "BNK-000047"} <= set(c["evidence_ids"])
    deadline = date(2026, 11, 13) + timedelta(days=config.CHARGEBACK_RESPONSE_DAYS)
    assert c["next_check_date"] == deadline.isoformat()
    claim = next(a for a in c["actions"] if a["type"] == "claim")
    assert "giả định" in claim["draft_text"] and "339.000" in claim["draft_text"]
    book = next(a for a in c["actions"] if a["type"] == "book_correction")
    assert book["journal_lines"] == [["138", 339000, 0], ["112", 0, 339000]]


@pytest.mark.data
def test_chargeback_matches_independent_recount(ds, raw, by_code):
    card_providers = defaultdict(set)
    for c in ds.records("merchant_provider_contracts"):
        if c["method_code"] == "CARD":
            card_providers[c["merchant_id"]].add(c["provider_code"])
    debits = [
        b for b in ds.records("bank_statement")
        if _blank(b["end_to_end_id"]) and b["amount_vnd"] < 0
        and b["counterparty"] in card_providers[b["merchant_id"]]
    ]
    assert len(debits) == 15
    expected = {}
    for b in debits:
        found = [
            p for p in ds.records("payments")
            if p["merchant_id"] == b["merchant_id"] and p["method_code"] == "CARD"
            and p["status"] == "success" and p["amount_vnd"] + 100_000 == -b["amount_vnd"]
        ]
        assert len(found) == 1, b["statement_line_id"]
        expected[raw["order_of"](found[0])] = -b["amount_vnd"]
    assert {o: c.exposure_vnd for o, c in by_code["CHARGEBACK"].items()} == expected


@pytest.mark.data
def test_debit_before_payout_is_not_a_chargeback(ds):
    bank = ds.table("bank_statement").copy()
    bank.loc[bank["statement_line_id"] == "BNK-000047", "booking_date"] = date(2026, 10, 18)
    other = build_context(ds.replace(bank_statement=bank))
    assert classifier.case_for_order(other, "ORD-01219").primary_code != "CHARGEBACK"


@pytest.mark.data
def test_second_debit_does_not_hide_the_first_deadline(ds):
    bank = ds.table("bank_statement")
    again = bank[bank["statement_line_id"] == "BNK-000047"].assign(
        statement_line_id="BNK-999999", bank_ref="TEST-999999",
        booking_date=date(2026, 11, 28))
    other = build_context(ds.replace(bank_statement=pd.concat([bank, again], ignore_index=True)))
    facts = next(s for s in chargeback(other) if s.order_id == "ORD-01219").facts
    assert len(facts["debits"]) == 2
    first = date(2026, 11, 13) + timedelta(days=config.CHARGEBACK_RESPONSE_DAYS)
    assert (facts["next_check_date"], facts["deadline_passed"]) == (first, True)


@pytest.mark.data
@pytest.mark.parametrize("dated", [True, False])
def test_card_payment_without_an_order_still_makes_a_chargeback_ambiguous(ds, dated):
    """Payment thẻ hỏng mã đơn vẫn là ứng viên: không được kết luận chắc cho đơn còn lại."""
    line, (paid,) = next(
        item for item in chargeback_candidates(build_context(ds)).items() if len(item[1]) == 1
    )
    rows = ds.table("payments").copy()
    other = min(
        p["payment_id"] for p in ds.records("payments")
        if p["merchant_id"] == paid["merchant_id"] and p["method_code"] == "CARD"
        and p["status"] == "success" and p["payment_id"] != paid["payment_id"]
        and p["completed_at"] < paid["completed_at"]
    )
    broken = rows["payment_id"] == other
    rows.loc[broken, "order_id"] = "ORD-MISSING"
    rows.loc[broken, "provider_order_ref"] = None
    rows.loc[broken, "amount_vnd"] = paid["amount_vnd"]
    if not dated:
        rows.loc[broken, ["completed_at", "initiated_at"]] = None
    ctx = build_context(ds.replace(payments=rows))
    order = ctx.links.order_of_payment(paid["payment_id"])
    assert {p["payment_id"] for p in chargeback_candidates(ctx)[line]} == {
        paid["payment_id"], other}
    assert ambiguous_chargebacks(ctx)[order] == (line,)
    assert order not in {s.order_id for s in chargeback(ctx)}


# ORDER_MAPPING_ERROR (D-07) -------------------------------------------------------------
MAPPING_PAIRS = [
    # (A theo OMS, B theo mã cổng, merchant, exposure A, bằng chứng B — QA-04)
    ("ORD-01482", "ORD-01483", "MCH-031", 1918000,
     {"ORD-01483", "PAY-001484", "CTR-0357", "STL-01122-001", "STL-01122-002"}),  # E17
    ("ORD-01236", "ORD-01237", "MCH-029", 4884000,
     {"ORD-01237", "PAY-001236", "CTR-0328", "STL-00943-001"}),  # E21
    ("ORD-00408", "ORD-00409", "MCH-007", 125000,
     {"ORD-00409", "PAY-000404", "CTR-0073", "STL-00249-001", "STL-00249-002"}),  # E22
]


@pytest.mark.oracle
@pytest.mark.data
@pytest.mark.parametrize(("a", "b", "merchant", "exposure_a", "evidence_b"), MAPPING_PAIRS)
def test_mapping_pair_is_one_case(rapi, a, b, merchant, exposure_a, evidence_b):
    case_a, case_b = rapi.case(a, merchant), rapi.case(b, merchant)
    assert case_a["case_id"] == case_b["case_id"]
    assert sorted(case_a["order_ids"]) == sorted([a, b])
    for c in (case_a, case_b):
        assert (c["primary_code"], c["owner_team"], c["priority"], c["is_exception"]) == (
            "ORDER_MAPPING_ERROR", "payment_ops", "P3", True)
        assert _approvals(c) == Counter({("book_correction", 2): 2})
        assert c["case_exposure_vnd"] == exposure_a
    assert case_b["exposure_vnd"] == 0  # tiền đã về đúng đơn B
    assert case_a["exposure_vnd"] == exposure_a  # công nợ A bị đóng nhầm
    assert evidence_b | {a} <= set(case_a["evidence_ids"])
    queue = rapi.exception_queue(merchant, code="ORDER_MAPPING_ERROR")
    assert [sorted(r["order_ids"]) for r in queue].count(sorted([a, b])) == 1  # 1 dòng hàng đợi


@pytest.mark.data
def test_mapping_cases_match_independent_recount(ds, raw, by_code, cases):
    pairs = set()
    for p in ds.records("payments"):
        gateway = raw["order_of"](p)
        if p["order_id"] and gateway != p["order_id"]:
            pairs.add((p["order_id"], gateway))
    assert len(pairs) == 8
    mapping_cases = [c for c in cases.values() if c.primary_code == "ORDER_MAPPING_ERROR"]
    assert sorted(tuple(sorted(c.order_ids)) for c in mapping_cases) == sorted(
        tuple(sorted(p)) for p in pairs)
    for a, b in pairs:
        case = by_code["ORDER_MAPPING_ERROR"][a]
        assert case.order_exposures == {a: raw["orders"][a]["customer_payable_vnd"], b: 0}


@pytest.mark.data
def test_mapping_journals_balance_and_leave_bank_unchanged(ds, cases):
    ar = {r["order_id"]: r for r in ds.records("ar_subledger")}
    for case in cases.values():
        if case.primary_code != "ORDER_MAPPING_ERROR":
            continue
        assert len(case.actions) == 2
        bank_net = 0
        for action in case.actions:
            assert action.changes_books and action.required_approvals == 2
            debit = sum(d for _, d, _ in action.journal_lines)
            assert debit == sum(c for _, _, c in action.journal_lines) == action.amount_vnd
            bank_net += sum(d - c for acct, d, c in action.journal_lines if acct == "112")
        assert bank_net == 0, case.case_id  # sao kê chỉ có một khoản về cho cặp đơn
        a = min(case.order_ids, key=lambda o: case.order_exposures[o] == 0)
        reopen = case.actions[1]
        assert reopen.journal_lines[0] == ("131", ar[a]["invoice_ar_vnd"], 0)


# PAYOUT_NETTING ---------------------------------------------------------------------------
@pytest.mark.oracle
@pytest.mark.data
def test_payout_netting_ord_00270(rapi):
    c = rapi.case("ORD-00270", "MCH-003")
    assert (c["primary_code"], c["exposure_vnd"], c["owner_team"], c["priority"]) == (
        "PAYOUT_NETTING", 15000, "marketplace_ops", "P2")
    assert _approvals(c) == Counter({("claim", 1): 1})
    assert {"ORD-00270", "PAY-000265", "CTR-0033", "STL-00172-001", "STL-00172-002",
            "STL-00172-003"} <= set(c["evidence_ids"])
    assert "11:03:19" in c["actions"][0]["draft_text"]  # mốc hẹn giao làm căn cứ


@pytest.mark.data
def test_payout_netting_matches_independent_recount(ds, raw, by_code):
    expected = defaultdict(int)
    for line in ds.records("settlement_lines"):
        if line["line_type"] != "penalty":
            continue
        order_id = raw["by_ref"][(line["merchant_id"], str(line["channel_order_ref"]).strip())]
        order = raw["orders"][order_id]
        assert order["delivered_at"] <= order["promise_deliver_by"], order_id
        expected[order_id] += -line["amount_vnd"]
    assert len(expected) == 15
    assert {o: c.exposure_vnd for o, c in by_code["PAYOUT_NETTING"].items()} == dict(expected)


@pytest.mark.data
def test_late_delivery_penalty_is_left_for_a_human(ds):
    orders = ds.table("sales_orders").copy()
    mask = orders["order_id"] == "ORD-00270"
    orders.loc[mask, "delivered_at"] = orders.loc[mask, "promise_deliver_by"] + pd.Timedelta(
        minutes=5)
    other = build_context(ds.replace(sales_orders=orders))
    assert "ORD-00270" in classifier.unclassified_orders(other)
    with pytest.raises(NotImplementedError, match="giao trễ"):
        classifier.case_for_order(other, "ORD-00270")


# CASH_DRAWER_SHORT + tiền mặt khớp quỹ ----------------------------------------------------
@pytest.mark.oracle
@pytest.mark.data
def test_cash_drawer_short_ord_00104(rapi):
    c = rapi.case("ORD-00104", "MCH-040")
    assert (c["primary_code"], c["exposure_vnd"], c["owner_team"], c["priority"]) == (
        "CASH_DRAWER_SHORT", 50000, "store_ops", "P2")
    assert _approvals(c) == Counter({("investigate", 1): 1, ("book_correction", 2): 1})
    assert {"ORD-00104", "PAY-000101", "CTR-0457",
            "cash_drawer_daily:MCH-040/2026-09-04"} <= set(c["evidence_ids"])
    book = next(a for a in c["actions"] if a["type"] == "book_correction")
    assert book["journal_lines"] == [["138", 50000, 0], ["111", 0, 50000]]
    other = rapi.case("ORD-00120", "MCH-040")  # cùng ngày, nhỏ hơn → không nhận phần thiếu
    assert other["primary_code"] == "NONE"
    assert "cash_drawer_daily:MCH-040/2026-09-04" in other["evidence_ids"]


@pytest.mark.data
def test_cash_short_days_match_independent_recount(ds, raw, by_code):
    short = [r for r in ds.records("cash_drawer_daily") if r["variance_vnd"] < 0]
    assert len(short) == 15 and sum(r["variance_vnd"] for r in short) == -1_022_000
    cash = defaultdict(list)
    for p in ds.records("payments"):
        if p["method_code"] == "CASH" and p["status"] == "success":
            day = (p["completed_at"] or p["initiated_at"]).astimezone(TZ).date()
            cash[(p["merchant_id"], day)].append(raw["order_of"](p))
    expected = {}
    for r in short:
        orders = cash[(r["merchant_id"], r["business_date"])]
        pick = max(orders, key=lambda o: (raw["orders"][o]["customer_payable_vnd"], o))
        expected[pick] = -r["variance_vnd"]
    assert {o: c.exposure_vnd for o, c in by_code["CASH_DRAWER_SHORT"].items()} == expected


@pytest.mark.data
def test_other_cash_orders_are_matched_against_the_drawer(ctx, by_code):
    cash_orders = [
        o for o in ctx.links.orders
        if ctx.forecast(o).payment_id
        and ctx.links.payments[ctx.forecast(o).payment_id]["method_code"] == "CASH"
    ]
    assert len(cash_orders) == 213
    shorts = set(by_code["CASH_DRAWER_SHORT"])
    for order_id in set(cash_orders) - shorts:
        case = by_code["NONE"][order_id]
        assert any(e.startswith("cash_drawer_daily:") for e in case.evidence_ids), order_id


@pytest.mark.data
def test_drawer_shortage_needs_a_person_when_a_payment_has_no_order(ds):
    rows = ds.table("payments").copy()
    broken = rows["payment_id"] == "PAY-000922"
    rows.loc[broken, "order_id"] = "ORD-MISSING"
    rows.loc[broken, "provider_order_ref"] = None
    case = classifier.case_for_order(build_context(ds.replace(payments=rows)), "ORD-00914")
    assert (case.primary_code, case.exposure_vnd, case.needs_review) == (
        "CASH_DRAWER_SHORT", 80000, True)
    assert "PAY-000922" in case.missing_evidence[0]


@pytest.mark.data
def test_drawer_not_matching_pos_is_left_for_a_human(ds):
    drawer = ds.table("cash_drawer_daily").copy()
    mask = (drawer["merchant_id"] == "MCH-040") & (drawer["business_date"] == date(2026, 9, 4))
    drawer.loc[mask, "expected_cash_vnd"] += 1000  # quỹ ghi khác tổng giao dịch tiền mặt
    other = build_context(ds.replace(cash_drawer_daily=drawer))
    assert {"ORD-00104", "ORD-00120"} <= set(classifier.unclassified_orders(other))
    with pytest.raises(NotImplementedError, match="tiền mặt"):
        classifier.case_for_order(other, "ORD-00120")


# Toàn bộ ------------------------------------------------------------------------------------
@pytest.mark.data
def test_no_order_is_left_unclassified(ctx):
    assert classifier.unclassified_orders(ctx) == ()


@pytest.mark.data
def test_group_c_does_not_depend_on_row_order(ds, ctx):
    shuffled = ds.replace(
        **{
            name: ds.table(name).sample(frac=1, random_state=11).reset_index(drop=True)
            for name in ("sales_orders", "payments", "settlement_lines", "bank_statement",
                         "bank_accounts", "cash_drawer_daily", "ar_subledger")
        }
    )
    other = build_context(shuffled)
    assert rules_bank_cash_mkt.signals(other) == rules_bank_cash_mkt.signals(ctx)


@pytest.mark.oracle
@pytest.mark.data
def test_group_c_isolation_scope(rapi):
    with pytest.raises(api.ScopeError):
        rapi.case("ORD-01219", "MCH-002")  # đơn của MCH-001
    queue = rapi.exception_queue("MCH-005", code="TRANSFER_UNMATCHED")
    assert "ORD-01319" in {r["order_id"] for r in queue}
    assert all(r["merchant_id"] == "MCH-005" for r in queue)
    lines = rapi.bank_lines("MCH-009", kinds="owner_capital")
    assert [(r["amount_vnd"], r["aml_flag"], r["revenue"]) for r in lines] == [
        (80_000_000, True, False)]
    every = rapi.bank_lines("MCH-009")
    assert {r["statement_line_id"] for r in every} <= {
        r["statement_line_id"] for r in rapi.dataset().records("bank_statement")
        if r["merchant_id"] == "MCH-009"
    }
    for row in every:  # không trả đối tác, nội dung, số tài khoản (có thể là tên người)
        assert not {"counterparty", "description", "account_no", "bank_ref"} & set(row)
    with pytest.raises(api.ScopeError):
        rapi.bank_lines("MCH-999")
