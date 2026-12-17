"""AI-02: che dữ liệu cá nhân (masking.py).

Phần đầu dùng dữ liệu tự tạo (chạy được trên CI). Phần ``@pytest.mark.data`` chạy trên gói dữ
liệu thật và chỉ so sánh/đếm: không in tên người hay số tài khoản kể cả khi test hỏng.
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from mra import loader
from mra.governance import masking as mk
from mra.governance.masking import Directory, Masker
from mra.types import ScopeError

# Tên tự đặt cho test, không lấy từ gói dữ liệu.
BUYER = "Đỗ Văn Mẫu"
BUYER_BANK_FORM = "DO VAN MAU"  # cách ngân hàng hay ghi: hoa, không dấu
OTHER = "Lê Thị Thử Nghiệm"
LABEL = "NHAN CHUNG"


def _directory() -> Directory:
    base = Directory.minimal()
    return Directory(
        orgs=base.orgs | {mk.fold("CONG TY TNHH MAU THU"), "VIETCOMBANK"},
        labels=frozenset({LABEL}),
        people=frozenset({mk.fold(BUYER), mk.fold(OTHER)}),
        accounts=frozenset({"123456789012"}),
        public_numbers=frozenset({"0312345678"}),
    )


# ---------------------------------------------------------------------------
# Token
# ---------------------------------------------------------------------------
def test_fold_ignores_case_diacritics_and_spaces():
    assert mk.fold(BUYER) == mk.fold(f"  {BUYER_BANK_FORM.lower()} ") == BUYER_BANK_FORM
    assert mk.fold("Đường Ưng Ơn") == "DUONG UNG ON"
    assert mk.fold(None) == "" and mk.fold("   ") == ""


def test_token_is_stable_and_well_formed():
    token = mk.mask_name(BUYER, "MCH-T01")
    assert mk.TOKEN_PATTERN.fullmatch(token)
    assert token == mk.mask_name(BUYER, "MCH-T01")
    assert token == mk.mask_name(BUYER_BANK_FORM, "MCH-T01")  # cùng tên → cùng token
    assert token != mk.mask_name(OTHER, "MCH-T01")
    assert mk.mask_name(None, "MCH-T01") is None and mk.mask_name("", "MCH-T01") == ""


def test_same_name_in_other_merchant_gets_other_token():
    assert mk.mask_name(BUYER, "MCH-T01") != mk.mask_name(BUYER, "MCH-T02")


# ---------------------------------------------------------------------------
# Một dòng
# ---------------------------------------------------------------------------
def test_sales_order_buyer_masked_phone_kept_input_untouched():
    order = {
        "order_id": "ORD-T1",
        "merchant_id": "MCH-T01",
        "customer_name": BUYER,
        "customer_phone_masked": "097***866",
        "gmv_vnd": 178_000,
        "note": "KHACH LAY HOA DON",
    }
    original = dict(order)
    masked = mk.mask_record(order, directory=_directory())
    assert order == original
    assert masked["customer_name"] == mk.mask_name(BUYER, "MCH-T01")
    assert masked["customer_phone_masked"] == "097***866"
    assert {k: v for k, v in masked.items() if k != "customer_name"} == {
        k: v for k, v in order.items() if k != "customer_name"
    }


def test_payer_and_customer_share_token():
    m = Masker("MCH-T01", _directory())
    order = m.record({"merchant_id": "MCH-T01", "customer_name": BUYER})
    payment = m.record({"merchant_id": "MCH-T01", "payer_name": BUYER_BANK_FORM})
    assert order["customer_name"] == payment["payer_name"]


def test_bank_line_person_counterparty_and_description_masked():
    line = {
        "statement_line_id": "BNK-T1",
        "merchant_id": "MCH-T01",
        "account_no": "123456789012",
        "amount_vnd": 178_000,
        "counterparty": BUYER_BANK_FORM,
        "description": f"{BUYER_BANK_FORM} CK",
    }
    masked = mk.mask_record(line, directory=_directory())
    token = mk.mask_name(BUYER, "MCH-T01")
    assert masked["counterparty"] == token
    assert masked["description"] == f"{token} CK"
    assert masked["account_no"] == "****9012"
    assert masked["amount_vnd"] == 178_000
    assert mk.find_leaks(masked, _directory()) == {}


def test_org_and_generic_label_kept_unknown_counterparty_masked():
    m = Masker("MCH-T01", _directory())
    assert m.counterparty("VIETQR") == "VIETQR"
    assert m.counterparty("Cong ty TNHH Mau Thu") == "Cong ty TNHH Mau Thu"
    assert m.counterparty(LABEL) == LABEL
    unknown = m.counterparty("TRAN VAN LA")  # không có trong danh bạ → mặc định che
    assert mk.TOKEN_PATTERN.fullmatch(unknown)
    # Tên lạ ở counterparty cũng được che trong description của cùng dòng.
    row = m.record({"counterparty": "TRAN VAN LA", "description": "TRAN VAN LA CK"})
    assert row["description"] == f"{unknown} CK"


def test_known_name_in_free_text_masked_even_without_name_column():
    m = Masker("MCH-T01", _directory())
    text = f"Đề nghị kiểm tra đơn của {BUYER}, chuyển khoản ghi {BUYER_BANK_FORM}."
    token = m.token(BUYER)
    assert m.text(text) == f"Đề nghị kiểm tra đơn của {token}, chuyển khoản ghi {token}."
    assert m.text("KHACH LAY HOA DON") == "KHACH LAY HOA DON"
    # Tên một chữ không dò trong văn bản tự do (tránh che nhầm từ thường), nhưng vẫn che ở cột tên.
    row = m.record({"customer_name": "An", "note": "AN TOAN"})
    assert mk.TOKEN_PATTERN.fullmatch(row["customer_name"]) and row["note"] == "AN TOAN"


def test_account_phone_email():
    assert mk.mask_account("123456789012") == "****9012"
    assert mk.mask_account("12-3456-7890") == "****7890"
    assert mk.mask_account("1234") == "****"
    assert mk.mask_account(None) is None
    assert mk.mask_phone("0971234866") == "097***866"
    assert mk.mask_phone("097***866") == "097***866"
    assert mk.mask_email("chu.shop@example.com") == "c***@example.com"


def test_merchant_required_and_scope_enforced():
    with pytest.raises(ValueError):
        mk.mask_record({"customer_name": BUYER})
    with pytest.raises(ValueError):
        Masker("")
    with pytest.raises(ScopeError):
        Masker("MCH-T01").record({"merchant_id": "MCH-T02", "customer_name": BUYER})
    with pytest.raises(ScopeError):
        mk.mask_record({"merchant_id": "MCH-T02"}, merchant_id="MCH-T01")


# ---------------------------------------------------------------------------
# Cả bảng
# ---------------------------------------------------------------------------
def _frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "statement_line_id": ["BNK-T1", "BNK-T2", "BNK-T3"],
            "merchant_id": ["MCH-T01", "MCH-T02", "MCH-T01"],
            "amount_vnd": pd.Series([178_000, -5_000, 250_000], dtype="int64"),
            "counterparty": [BUYER_BANK_FORM, "VIETCOMBANK", None],
            "description": [f"{BUYER_BANK_FORM} CK", "PHI DICH VU TAI KHOAN", LABEL],
            "account_no": ["123456789012", "998877665544", "123456789012"],
        }
    )


def test_mask_df_matches_mask_record_and_keeps_other_columns():
    frame = _frame()
    before = frame.copy()
    directory = _directory()
    masked = mk.mask_df(frame, directory=directory)
    pd.testing.assert_frame_equal(frame, before)  # không sửa bảng gốc
    assert masked["amount_vnd"].dtype == frame["amount_vnd"].dtype
    assert masked["amount_vnd"].tolist() == frame["amount_vnd"].tolist()
    for row, out in zip(frame.to_dict("records"), masked.to_dict("records"), strict=True):
        assert out == mk.mask_record(row, directory=directory)
    # Cùng tên ở hai merchant → hai token khác nhau; bản ghi không có counterparty vẫn ổn.
    assert masked.loc[0, "counterparty"] == mk.mask_name(BUYER, "MCH-T01")
    assert masked.loc[1, "counterparty"] == "VIETCOMBANK"
    assert pd.isna(masked.loc[2, "counterparty"])
    assert mk.find_leaks(masked.to_dict("records"), directory) == {}


def test_mask_df_scope_and_merchant_column():
    with pytest.raises(ScopeError):
        mk.mask_df(_frame(), merchant_id="MCH-T01")
    one = _frame().query("merchant_id == 'MCH-T01'").drop(columns="merchant_id")
    with pytest.raises(ValueError):
        mk.mask_df(one)
    masked = mk.mask_df(one, merchant_id="MCH-T01", directory=_directory())
    assert masked["counterparty"].iloc[0] == mk.mask_name(BUYER, "MCH-T01")


# ---------------------------------------------------------------------------
# Dò rò rỉ (dùng cho test và guardrail G5)
# ---------------------------------------------------------------------------
def test_find_leaks_counts_kinds_without_values():
    directory = _directory()
    pack = {
        "order": {"customer_name": BUYER},
        "records": [
            {"fields": {"description": f"{BUYER_BANK_FORM} CK", "account_no": "123456789012"}},
            {"fields": {"note": "goi lai 0971234866", "mst": "0312345678"}},
        ],
    }
    assert mk.find_leaks(pack, directory) == {"account_no": 1, "name": 2, "phone": 1}
    assert mk.find_leaks("chỉ có KH-7QXM và ****9012", directory) == {}
    assert mk.find_leaks({"x": "ghi chú của nguyễn văn lạ"}, names=["Nguyễn Văn Lạ"]) == {"name": 1}


# ---------------------------------------------------------------------------
# Trên gói dữ liệu thật
# ---------------------------------------------------------------------------
TABLES_WITH_PII = (
    "sales_orders",
    "payments",
    "bank_statement",
    "bank_accounts",
    "merchants",
    "settlements",
    "settlement_lines",
    "refunds",
    "cod_shipments",
    "ops_tickets",
    "gl_journal",
    "cash_drawer_daily",
    "ar_subledger",
)


@pytest.fixture(scope="module")
def ds(db_path):
    return loader.load(db_path)


def _rows(ds, table, merchant_id, **where):
    return [
        r
        for r in ds.records(table)
        if r.get("merchant_id", merchant_id) == merchant_id
        and all(r.get(k) == v for k, v in where.items())
    ]


def _raw_pack(ds, order_id, merchant_id):
    """Gói thô kiểu docs/AI_DESIGN.md §4: bản ghi của đơn + mọi dòng sao kê của merchant.

    Rộng hơn gói thật (AI-05 chỉ lấy ứng viên) để kiểm việc che chặt hơn.
    """
    records = []
    for table, key in (
        ("sales_orders", "order_id"),
        ("order_lines", "order_id"),
        ("payments", "order_id"),
        ("refunds", "order_id"),
        ("cod_shipments", "order_id"),
        ("ar_subledger", "order_id"),
        ("gl_journal", "order_id"),
        ("ops_tickets", "order_id"),
    ):
        records += [(table, r) for r in _rows(ds, table, merchant_id, **{key: order_id})]
    records += [(table, r) for table in ("bank_statement",) for r in _rows(ds, table, merchant_id)]
    return records


def _masked_pack(ds, order_id, merchant_id):
    m = mk.masker_for(ds, merchant_id)
    return [{"type": t, "fields": m.record(r)} for t, r in _raw_pack(ds, order_id, merchant_id)]


@pytest.mark.data
def test_ord_01319_evidence_pack_has_no_buyer_name(ds):
    """Nghiệm thu AI-02: gói bằng chứng ORD-01319 sau khi che không chứa tên gốc người mua."""
    (order,) = _rows(ds, "sales_orders", "MCH-005", order_id="ORD-01319")
    buyer = order["customer_name"]
    raw_text = json.dumps([r for _, r in _raw_pack(ds, "ORD-01319", "MCH-005")],
                          ensure_ascii=False, default=str)
    raw_has_buyer = mk.find_leaks(raw_text, names=[buyer]).get("name", 0) > 0
    assert raw_has_buyer  # gói thô có tên, nên test có ý nghĩa

    pack = _masked_pack(ds, "ORD-01319", "MCH-005")
    text = json.dumps(pack, ensure_ascii=False, default=str)
    leaked_exact = buyer in text
    leaked_folded = mk.fold(buyer) in mk.fold(text)
    assert not leaked_exact and not leaked_folded
    assert mk.find_leaks(pack, mk.directory_for(ds)) == {}
    assert {r["fields"]["merchant_id"] for r in pack if "merchant_id" in r["fields"]} == {
        "MCH-005"
    }
    (masked_order,) = [r["fields"] for r in pack if r["type"] == "sales_orders"]
    assert masked_order["customer_name"] == mk.mask_name(buyer, "MCH-005")
    # BNK-000234 (ADR-004): chuyển khoản không ghi tên người chuyển → nhãn giữ nguyên, không bị
    # đổi thành token như thể có tên người.
    (raw_line,) = _rows(ds, "bank_statement", "MCH-005", statement_line_id="BNK-000234")
    (line,) = [r["fields"] for r in pack if r["fields"].get("statement_line_id") == "BNK-000234"]
    assert line["counterparty"] == raw_line["counterparty"]
    assert line["amount_vnd"] == raw_line["amount_vnd"]


@pytest.mark.data
def test_same_buyer_name_in_other_merchant_gets_other_token(ds):
    """Bẫy ADR-004: BNK-001855 (MCH-037) trùng tên người chuyển với khách của ORD-01319."""
    (order,) = _rows(ds, "sales_orders", "MCH-005", order_id="ORD-01319")
    (trap,) = _rows(ds, "bank_statement", "MCH-037", statement_line_id="BNK-001855")
    same_person_name = mk.fold(trap["counterparty"]) == mk.fold(order["customer_name"])
    assert same_person_name
    buyer_token = mk.masker_for(ds, "MCH-005").token(order["customer_name"])
    trap_masked = mk.masker_for(ds, "MCH-037").record(trap)
    assert mk.TOKEN_PATTERN.fullmatch(trap_masked["counterparty"])
    assert trap_masked["counterparty"] != buyer_token


@pytest.mark.data
def test_all_merchants_masked_rows_have_no_leaks(ds):
    directory = mk.directory_for(ds)
    leaks: dict[str, int] = {}
    for merchant_id in sorted(ds.merchants["merchant_id"]):
        m = mk.masker_for(ds, merchant_id)
        for table in TABLES_WITH_PII:
            masked = [m.record(r) for r in _rows(ds, table, merchant_id)]
            for kind, n in mk.find_leaks(masked, directory).items():
                leaks[f"{table}:{kind}"] = leaks.get(f"{table}:{kind}", 0) + n
    assert leaks == {}


@pytest.mark.data
def test_mask_df_whole_tables_has_no_leaks_and_keeps_money_columns(ds):
    directory = mk.directory_for(ds)
    for table in ("sales_orders", "payments", "bank_statement", "settlements"):
        frame = ds.table(table)
        masked = mk.mask_df(frame, directory=directory)
        assert mk.find_leaks(masked.to_dict("records"), directory) == {}, table
        for col in (c for c in frame.columns if c.endswith("_vnd")):
            assert masked[col].dtype == frame[col].dtype
            assert masked[col].equals(frame[col]), (table, col)


@pytest.mark.data
def test_tokens_unique_within_each_merchant(ds):
    collisions = 0
    for merchant_id in sorted(ds.merchants["merchant_id"]):
        names = {mk.fold(r["customer_name"]) for r in _rows(ds, "sales_orders", merchant_id)}
        names |= {mk.fold(r["payer_name"]) for r in _rows(ds, "payments", merchant_id)}
        names.discard("")
        collisions += len(names) - len({mk.mask_name(n, merchant_id) for n in names})
    assert collisions == 0


@pytest.mark.data
def test_every_counterparty_is_org_label_or_known_person(ds):
    """Không dòng sao kê nào rơi vào nhánh 'giá trị lạ' (mặc định che)."""
    directory = mk.directory_for(ds)
    unknown = sum(
        1
        for line in ds.records("bank_statement")
        if (key := mk.fold(line["counterparty"]))
        and key not in directory.people | directory.orgs | directory.labels
    )
    assert unknown == 0
    assert directory.labels.isdisjoint(directory.people)


@pytest.mark.data
def test_masking_does_not_depend_on_row_order(ds):
    shuffled = ds.replace(
        sales_orders=ds.sales_orders.sample(frac=1, random_state=7).reset_index(drop=True),
        payments=ds.payments.sample(frac=1, random_state=8).reset_index(drop=True),
        bank_statement=ds.bank_statement.sample(frac=1, random_state=9).reset_index(drop=True),
    )
    assert mk.directory_for(shuffled) == mk.directory_for(ds)

    def by_id(dataset):
        out = {}
        for line in dataset.records("bank_statement"):
            masked = mk.masker_for(dataset, line["merchant_id"]).record(line)
            out[line["statement_line_id"]] = masked
        return out

    assert by_id(shuffled) == by_id(ds)
