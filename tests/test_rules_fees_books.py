"""DEV-09: nhóm luật B (phí & sổ sách).

Số kỳ vọng lấy từ brief DEV-09 (03 §7), bảng 03 §5.2 và các ca biên QA-04 (edge_cases.yaml) của
Hiếu — không lấy từ kết quả của code:

- E11 ORD-00223 FEE_OVERCHARGE +20.000 (giả định tuyến nội địa CTR-0324), claim 1 người duyệt.
- E12 ORD-01267 FEE_OVERCHARGE +33.128; so với tuyến quốc tế chỉ vượt 23.000.
- Brief: ORD-01475 +12.000, ORD-02156 +20.000 (2 thẻ không khớp tuyến còn lại).
- E09 ORD-01193 (MoMo 14/10) FEE_NOT_ACCRUED, **không** STALE_FEE_SCHEDULE; AR còn mở 4.488.
- E28 ORD-01247 STALE_FEE_SCHEDULE: đã trừ 7.530 (150 bps), sổ ghi 5.522 (110 bps), AR còn 2.008.
- E02 ORD-00031 REFUND_NOT_SYNCED: RFD-000015 đã hoàn 333.000, JNL-00031 chưa đảo doanh thu.
- Mã sổ sách: exposure 0, đổi sổ, 2 người duyệt; FEE_OVERCHARGE / SHIPPING_OMITTED: claim.

Các tập mã còn lại được đếm lại độc lập thẳng từ bảng gốc (settlement đã báo có ↔ sổ phải thu).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from pathlib import Path

import pytest

from mra import api, loader
from mra.contracts import Contract, ContractBook, contract_for_payment
from mra.evaluate import classifier, rules_fees_books
from mra.evaluate.context import build_context

AS_OF = date(2026, 12, 2)
FREE_TEXT = ("description", "note", "memo", "latest_note", "reason_text", "symptom", "notes",
             "rule_vi", "failure_reason", "bank_ref")
BOOK_CODES = {
    # mã → (tài khoản Nợ, tài khoản Có) theo 03 §5.2
    "FEE_NOT_ACCRUED": ({"642"}, {"131"}),
    "STALE_FEE_SCHEDULE": ({"642"}, {"131"}),
    "COMMISSION_NOT_ACCRUED": ({"6422"}, {"131"}),
    "WITHHOLDING_NOT_ACCRUED": ({"811"}, {"131"}),
    "PLATFORM_SUBSIDY_MISSING": ({"3387"}, {"511"}),
    "REFUND_NOT_SYNCED": ({"511", "3331"}, {"112"}),
}
MONEY_CODES = {"FEE_OVERCHARGE", "SHIPPING_OMITTED"}


def _contract(cid, rail, start, end, bps):
    return Contract(
        contract_id=cid, merchant_id="M1", rail_code=rail, provider_code="MOMO",
        method_code="EWALLET", effective_from=start, effective_to=end, percent_bps=bps,
        fixed_fee_vnd=0, commission_bps=0, payment_fee_bps=0, withholding_bps=0,
        sla_business_days=1, cutoff_hour=17,
    )


# ---------------------------------------------------------------------------
# Không cần dữ liệu (chạy trên CI)
# ---------------------------------------------------------------------------
def test_previous_contract_is_the_version_that_ended_before():
    old = _contract("C-OLD", "MOMO", date(2026, 1, 1), date(2026, 10, 14), 110)
    new = _contract("C-NEW", "MOMO", date(2026, 10, 15), None, 150)
    other_rail = _contract("C-X", "OTHER", date(2025, 1, 1), date(2025, 12, 31), 90)
    book = ContractBook([new, other_rail, old])
    assert book.previous(new) == old
    assert book.previous(old) is None
    # reconciliation-rules: phí = (số_tiền * bps + 5000) // 10000 → 502.000: 7.530 mới, 5.522 cũ
    assert new.processing_fee(502000) == 7530 and old.processing_fee(502000) == 5522


def test_rules_never_read_free_text_columns():
    source = Path(rules_fees_books.__file__).read_text(encoding="utf-8")
    code = source.split('"""', 2)[2]  # bỏ docstring đầu file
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
def by_code(ctx):
    out = defaultdict(dict)
    for signal in rules_fees_books.signals(ctx):
        assert signal.order_id not in out[signal.code], "một đơn hai tín hiệu cùng mã"
        out[signal.code][signal.order_id] = signal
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
    """Đếm độc lập từ bảng gốc: tổng dòng settlement đã báo có (≤ AS_OF) theo đơn × loại dòng.

    Đơn của một dòng = đơn theo mã cổng của payment (``provider_order_ref``), thiếu thì
    ``payments.order_id`` (reconciliation-rules "Nối khóa").
    """
    bank = ds.table("bank_statement")
    e2e = {
        str(ref).strip()
        for ref, booked in zip(bank["end_to_end_id"], bank["booking_date"], strict=True)
        if isinstance(ref, str) and ref.strip() and booked <= AS_OF
    }
    stl = ds.table("settlements")
    credited = {
        sid for sid, ref in zip(stl["settlement_id"], stl["bank_reference"], strict=True)
        if isinstance(ref, str) and ref.strip() in e2e
    }
    orders = ds.table("sales_orders")
    by_ref = {
        str(ref).strip(): oid
        for oid, ref in zip(orders["order_id"], orders["channel_order_ref"], strict=True)
    }
    # Một giao dịch cho mỗi đơn: lần thu thành công sớm nhất (lần thừa là DUPLICATE_CAPTURE).
    first: dict[str, tuple] = {}
    for p in ds.records("payments"):
        if p["status"] not in ("success", "collected_by_carrier"):
            continue
        order_id = by_ref.get(str(p["provider_order_ref"] or "").strip(), p["order_id"])
        key = (p["completed_at"] or p["initiated_at"], p["payment_id"], p["provider_txn_id"])
        if order_id not in first or key < first[order_id]:
            first[order_id] = key
    txn_order = {key[2]: order_id for order_id, key in first.items()}
    sums: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    lines = ds.table("settlement_lines")
    for sid, txn, kind, amount in zip(
        lines["settlement_id"], lines["provider_txn_id"], lines["line_type"],
        lines["amount_vnd"], strict=True,
    ):
        if sid in credited and txn in txn_order:
            sums[txn_order[txn]][kind] += int(amount)
    ar = {r["order_id"]: r for r in ds.records("ar_subledger")}
    orders_by_id = {r["order_id"]: r for r in ds.records("sales_orders")}
    return {"sums": sums, "ar": ar, "orders": orders_by_id}


def _codes_of(rapi, order_id, merchant_id):
    case = rapi.case(order_id, merchant_id)
    return case, {case["primary_code"], *case["secondary_codes"]}


@pytest.mark.oracle
@pytest.mark.data
@pytest.mark.parametrize(
    ("order_id", "merchant_id", "exposure", "contract_id"),
    [
        ("ORD-00223", "MCH-028", 20000, "CTR-0324"),  # E11
        ("ORD-01267", "MCH-033", 33128, "CTR-0385"),  # E12
        ("ORD-01475", None, 12000, None),  # brief DEV-09
        ("ORD-02156", None, 20000, None),  # brief DEV-09
    ],
)
def test_unresolved_card_rail_is_overcharge_on_domestic_assumption(
    rapi, by_code, order_id, merchant_id, exposure, contract_id
):
    signal = by_code["FEE_OVERCHARGE"][order_id]
    assert signal.exposure_vnd == exposure
    assert signal.facts["rail_unresolved"] is True
    assert "giả định" in signal.facts["assumption"]
    case = rapi.case(order_id, merchant_id or signal.merchant_id)
    assert (case["primary_code"], case["exposure_vnd"]) == ("FEE_OVERCHARGE", exposure)
    assert case["owner_team"] == "payment_ops" and case["priority"] == "P2"
    assert [(a["type"], a["required_approvals"]) for a in case["actions"]] == [("claim", 1)]
    assert "giả định" in case["actions"][0]["draft_text"].lower()
    if contract_id:
        assert {order_id, contract_id} <= set(case["evidence_ids"])
    if order_id == "ORD-01267":
        assert signal.facts["overcharge_vs_int_vnd"] == 23000


@pytest.mark.oracle
@pytest.mark.data
def test_evidence_of_e11_and_e12(rapi):
    e11 = rapi.case("ORD-00223", "MCH-028")["evidence_ids"]
    assert {"ORD-00223", "PAY-000219", "CTR-0324", "STL-00166-001", "STL-00166-002"} <= set(e11)
    e12 = rapi.case("ORD-01267", "MCH-033")["evidence_ids"]
    assert {"ORD-01267", "PAY-001266", "CTR-0385", "STL-01018-001", "STL-01018-002"} <= set(e12)


@pytest.mark.oracle
@pytest.mark.data
def test_ord_01193_last_day_of_old_momo_fee_is_not_stale(rapi):
    case, codes = _codes_of(rapi, "ORD-01193", "MCH-015")  # E09
    assert "STALE_FEE_SCHEDULE" not in codes
    assert (case["primary_code"], case["exposure_vnd"]) == ("FEE_NOT_ACCRUED", 0)
    assert case["owner_team"] == "merchant_finance" and case["is_exception"] is True
    assert {"ORD-01193", "PAY-001193", "CTR-0169", "STL-00896-001", "STL-00896-002",
            "BNK-000737"} <= set(case["evidence_ids"])
    (action,) = case["actions"]
    assert (action["type"], action["required_approvals"], action["changes_books"]) == (
        "book_correction", 2, True)
    assert [tuple(x) for x in action["journal_lines"]] == [("642", 4488, 0), ("131", 0, 4488)]


@pytest.mark.oracle
@pytest.mark.data
def test_ord_01247_stale_fee_schedule(rapi):
    case, _ = _codes_of(rapi, "ORD-01247", "MCH-032")  # E28
    assert (case["primary_code"], case["exposure_vnd"]) == ("STALE_FEE_SCHEDULE", 0)
    assert {"ORD-01247", "PAY-001246", "CTR-0370", "STL-00944-001", "STL-00944-002",
            "BNK-001596"} <= set(case["evidence_ids"])
    (action,) = case["actions"]
    assert (action["type"], action["required_approvals"]) == ("book_correction", 2)
    assert [tuple(x) for x in action["journal_lines"]] == [("642", 2008, 0), ("131", 0, 2008)]
    draft = action["draft_text"]
    assert "7.530" in draft and "5.522" in draft and "15/10/2026" in draft
    assert "Không khiếu nại" in draft  # phí đã thu đúng hợp đồng mới


@pytest.mark.oracle
@pytest.mark.data
def test_ord_00031_refund_not_synced(rapi):
    case, _ = _codes_of(rapi, "ORD-00031", "MCH-028")  # E02
    assert (case["primary_code"], case["exposure_vnd"]) == ("REFUND_NOT_SYNCED", 0)
    assert case["owner_team"] == "merchant_finance"
    assert {"ORD-00031", "PAY-000030", "CTR-0320", "STL-00033-001", "STL-00033-002",
            "STL-00182-001", "RFD-000015", "JNL-00031", "BNK-001362",
            "BNK-001366"} <= set(case["evidence_ids"])
    (action,) = case["actions"]
    assert (action["type"], action["required_approvals"]) == ("book_correction", 2)
    lines = [tuple(x) for x in action["journal_lines"]]
    assert {acct for acct, d, _ in lines if d} == {"511", "3331"}
    assert lines[-1] == ("112", 0, 333000)


@pytest.mark.data
def test_book_codes_are_zero_exposure_two_approver_journals(ctx, by_code):
    cases = classifier.cases_for(ctx)
    for code, (debits, credits) in BOOK_CODES.items():
        assert by_code[code], code
        for order_id, signal in by_code[code].items():
            assert signal.exposure_vnd == 0, (code, order_id)
            case = cases[f"CASE-{order_id}"]
            if case.primary_code != code:
                continue
            assert case.owner_team == "merchant_finance" and case.priority == "P4"
            (action,) = case.actions
            assert action.type == "book_correction" and action.required_approvals == 2
            debited = {a for a, d, _ in action.journal_lines if d}
            assert debited and debited <= debits, order_id  # 3331 = 0 khi shop không chịu VAT
            assert {a for a, _, c in action.journal_lines if c} == credits, order_id


@pytest.mark.data
def test_money_codes_are_positive_claims(ctx, by_code):
    cases = classifier.cases_for(ctx)
    for code in MONEY_CODES:
        assert by_code[code], code
        for order_id, signal in by_code[code].items():
            assert signal.exposure_vnd > 0
            case = cases[f"CASE-{order_id}"]
            assert case.primary_code == code and case.owner_team == "payment_ops"
            (action,) = case.actions
            assert action.type == "claim" and not action.changes_books
            assert action.amount_vnd == signal.exposure_vnd
            assert action.required_approvals == (2 if signal.exposure_vnd > 1_000_000 else 1)


@pytest.mark.data
def test_accruals_close_the_open_receivable(by_code, raw):
    for code in ("FEE_NOT_ACCRUED", "STALE_FEE_SCHEDULE", "COMMISSION_NOT_ACCRUED",
                 "WITHHOLDING_NOT_ACCRUED"):
        for order_id, signal in by_code[code].items():
            assert signal.facts["accrue_vnd"] == raw["ar"][order_id]["open_ar_vnd"], order_id


# ---------------------------------------------------------------------------
# Đếm lại độc lập từ bảng gốc
# ---------------------------------------------------------------------------
@pytest.mark.oracle
@pytest.mark.data
def test_not_accrued_sets_match_an_independent_recount(by_code, raw):
    sums, ar = raw["sums"], raw["ar"]

    def unbooked(line_type, booked_col):
        return {o for o, s in sums.items() if s[line_type] < 0 and ar[o][booked_col] == 0}

    assert set(by_code["FEE_NOT_ACCRUED"]) == unbooked("payment_fee", "fee_booked_vnd")
    assert set(by_code["COMMISSION_NOT_ACCRUED"]) == unbooked(
        "commission", "commission_booked_vnd")
    assert set(by_code["WITHHOLDING_NOT_ACCRUED"]) == unbooked(
        "withholding", "withholding_booked_vnd")
    subsidy = {
        o for o, s in sums.items()
        if s["platform_subsidy"] > 0 and ar[o]["liability_3387_vnd"] == s["platform_subsidy"]
    }
    assert set(by_code["PLATFORM_SUBSIDY_MISSING"]) == subsidy


@pytest.mark.oracle
@pytest.mark.data
def test_stale_fee_matches_the_momo_schedule_change(ds, by_code, raw):
    # reconciliation-rules: MoMo 110 bps đến hết 14/10/2026, 150 bps từ 15/10/2026.
    expected = set()
    for p in ds.records("payments"):
        if p["provider_code"] != "MOMO" or p["status"] != "success":
            continue
        done = p["completed_at"] or p["initiated_at"]
        if done.date() < date(2026, 10, 15) or p["order_id"] not in raw["sums"]:
            continue
        new = (p["amount_vnd"] * 150 + 5000) // 10000
        old = (p["amount_vnd"] * 110 + 5000) // 10000
        charged = -raw["sums"][p["order_id"]]["payment_fee"]
        if charged == new and raw["ar"][p["order_id"]]["fee_booked_vnd"] == old != new:
            expected.add(p["order_id"])
    assert set(by_code["STALE_FEE_SCHEDULE"]) == expected
    assert "ORD-01247" in expected and "ORD-01193" not in expected


@pytest.mark.data
def test_ord_01090_draft_flags_the_refund_above_what_the_customer_paid(rapi):
    [action] = rapi.case("ORD-01090", "MCH-013")["actions"]
    assert "Khách chỉ trả 232.000 đ: phần chênh 100.000 đ" in action["draft_text"]
    [other] = rapi.case("ORD-00031", "MCH-028")["actions"]
    assert "Khách chỉ trả" not in other["draft_text"]


@pytest.mark.oracle
@pytest.mark.data
def test_refund_not_synced_covers_refunds_without_revenue_reversal(ds, by_code, raw):
    reversed_orders = {
        r["order_id"] for r in ds.records("gl_journal")
        if r["account_code"] == "511" and r["debit_vnd"] > 0
    }
    refunded = {r["order_id"] for r in ds.records("refunds") if r["status"] == "completed"}
    expected = {
        o for o in refunded
        if raw["sums"][o]["refund"] < 0 and o not in reversed_orders
    }
    assert set(by_code["REFUND_NOT_SYNCED"]) == expected
    assert len(refunded) == 20  # 04 §5: 20 refund hoàn tất = 20 đơn returned


@pytest.mark.oracle
@pytest.mark.data
def test_shipping_omitted_and_overcharge_match_an_independent_recount(ds, by_code, raw):
    payments = {}
    for p in ds.records("payments"):
        if p["status"] == "success":
            payments.setdefault(p["order_id"], p)
    shipping, overcharge = set(), set()
    for order_id, s in raw["sums"].items():
        order = raw["orders"][order_id]
        payment = payments.get(order_id)
        positive = s["sale"] + s["platform_subsidy"]
        if (
            order["shipping_customer_vnd"] > 0
            and payment is not None
            and payment["amount_vnd"] == order["customer_payable_vnd"]
            and positive == order["seller_basis_vnd"] + order["discount_platform_vnd"]
        ):
            shipping.add(order_id)
        if payment is not None:
            contract = contract_for_payment(ds, payment).contract
            if contract and -s["payment_fee"] > contract.processing_fee(payment["amount_vnd"]):
                overcharge.add(order_id)
    assert set(by_code["SHIPPING_OMITTED"]) == shipping
    assert set(by_code["FEE_OVERCHARGE"]) == overcharge
    assert {"ORD-00223", "ORD-01267", "ORD-01475", "ORD-02156"} <= overcharge


# ---------------------------------------------------------------------------
# Ranh giới với các nhóm khác
# ---------------------------------------------------------------------------
@pytest.mark.data
def test_money_in_transit_is_never_a_book_error(ctx, by_code):
    cases = classifier.cases_for(ctx)
    for case in cases.values():
        if case.primary_code == "IN_TRANSIT":
            assert not set(case.secondary_codes) & set(BOOK_CODES), case.case_id
    for code in BOOK_CODES:
        for order_id in by_code[code]:
            assert ctx.links.credited_lines_for_order(order_id, AS_OF), (code, order_id)


@pytest.mark.data
def test_book_codes_never_hide_a_group_c_order(ctx):
    # Đơn của nhóm C (DEV-10) có mã riêng; luật phí & sổ không được nuốt chúng.
    group_c = {"CASH_DRAWER_SHORT", "ORDER_MAPPING_ERROR", "CHARGEBACK", "TRANSFER_UNMATCHED",
               "PAYOUT_NETTING"}
    for case in classifier.cases_for(ctx).values():
        if case.primary_code in BOOK_CODES or case.primary_code in MONEY_CODES:
            assert not group_c & set(case.secondary_codes), case.case_id


@pytest.mark.oracle
@pytest.mark.data
def test_fee_and_book_cases_are_scoped_to_their_merchant(rapi):
    with pytest.raises(api.ScopeError):
        rapi.case("ORD-01247", "MCH-011")  # đơn của MCH-032
    queue = rapi.exception_queue(merchant_id="MCH-032", code="STALE_FEE_SCHEDULE")
    assert "ORD-01247" in {r["order_id"] for r in queue}
    assert all(r["merchant_id"] == "MCH-032" for r in queue)
    assert rapi.merchant_overview(merchant_id="MCH-032")["books_to_fix_count"] >= len(queue)
