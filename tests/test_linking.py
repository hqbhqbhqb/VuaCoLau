"""DEV-05: nối khóa đơn ↔ payment ↔ settlement ↔ sao kê.

Số kỳ vọng lấy từ brief DEV-05, bảng D-07 (03 §5.2) và docs/qa/diem_de_sai.md (QA-02).
"""

import pytest

from mra import loader
from mra.evaluate.context import build_context
from mra.evaluate.rules_bank_cash_mkt import drawer_days
from mra.linking import build_links, clean_key, links_for

pytestmark = pytest.mark.data


@pytest.fixture(scope="module")
def ds(db_path):
    return loader.load(db_path)


@pytest.fixture(scope="module")
def links(ds):
    return build_links(ds)


def test_clean_key_drops_blank_values():
    assert clean_key("  SHP-1 ") == "SHP-1"
    assert clean_key("") is None
    assert clean_key("   ") is None
    assert clean_key(None) is None


def test_exactly_8_mapping_conflicts(links):
    assert len(links.mapping_conflicts) == 8
    pairs = {(c.oms_order_id, c.gateway_order_id) for c in links.mapping_conflicts}
    assert ("ORD-00408", "ORD-00409") in pairs  # D-07 cặp 1
    assert ("ORD-01236", "ORD-01237") in pairs  # D-07 cặp 2
    for conflict in links.mapping_conflicts:
        payment = links.payments[conflict.payment_id]
        assert payment["order_id"] == conflict.oms_order_id
        assert links.payment_order[conflict.payment_id] == conflict.gateway_order_id
        assert links.orders[conflict.gateway_order_id]["merchant_id"] == conflict.merchant_id


def test_gateway_reference_wins(links):
    conflict = next(c for c in links.mapping_conflicts if c.oms_order_id == "ORD-00408")
    assert conflict.payment_id in links.payments_by_order["ORD-00409"]
    assert conflict.payment_id not in links.payments_by_order.get("ORD-00408", ())
    assert links.conflicts_for_order("ORD-00408") == [conflict]
    assert links.conflicts_for_order("ORD-00409") == [conflict]


def test_12_channel_refs_with_whitespace_are_normalised(links):
    assert len(links.trimmed_ref_orders) == 12
    for order_id in links.trimmed_ref_orders:
        order = links.orders[order_id]
        raw = order["channel_order_ref"]
        assert raw != raw.strip()
        assert links.order_by_ref[(order["merchant_id"], raw.strip())] == order_id


def test_24_period_cost_lines_total_minus_13_6m(links):
    assert len(links.period_cost_lines) == 24
    lines = [links.settlement_lines[i] for i in links.period_cost_lines]
    assert sum(line["amount_vnd"] for line in lines) == -13_600_000
    assert {line["line_type"] for line in lines} == {"adjustment"}


def test_period_costs_never_attach_to_an_order(links):
    period = set(links.period_cost_lines)
    attached = {line["line_id"] for o in links.orders for line in links.lines_for_order(o)}
    assert not attached & period
    # mọi dòng còn lại đều gắn được vào đúng một đơn
    assert attached | period == set(links.settlement_lines)


def test_payments_without_txn_do_not_pick_up_lines(links):
    no_txn = [p for p in links.payments.values() if not clean_key(p["provider_txn_id"])]
    assert no_txn  # có payment chuyển khoản pending chưa có TXN
    for payment in no_txn:
        assert "" not in links.txn_lines and None not in links.txn_lines
        for line in links.lines_for_order(links.payment_order[payment["payment_id"]]):
            assert line["line_id"] not in links.period_cost_lines


def test_every_settlement_has_exactly_one_bank_line(links):
    assert set(links.settlement_bank) == set(links.settlements)
    assert len(set(links.settlement_bank.values())) == len(links.settlements)
    for settlement_id, bank_id in links.settlement_bank.items():
        settlement = links.settlements[settlement_id]
        bank = links.bank_lines[bank_id]
        assert bank["end_to_end_id"] == settlement["bank_reference"]
        assert bank["merchant_id"] == settlement["merchant_id"]


def test_duplicate_capture_order_received_twice(links):
    # QA-02 điểm 1: hai lần thu TXN-000362/TXN-000363 cùng về STL-00203, báo có BNK-000512.
    lines = links.lines_for_order("ORD-00373")
    assert {line["settlement_id"] for line in lines} == {"STL-00203"}
    assert {line["provider_txn_id"] for line in lines} == {"TXN-000362", "TXN-000363"}
    assert links.settlement_bank["STL-00203"] == "BNK-000512"
    assert links.received_for_order("ORD-00373") == 1_845_614
    assert [p["provider_txn_id"] for p in links.successful_payments("ORD-00373")] == [
        "TXN-000362",
        "TXN-000363",
    ]


def test_cod_order_not_remitted_has_no_money(links):
    assert links.lines_for_order("ORD-00047") == []
    assert links.received_for_order("ORD-00047") == 0


def test_links_are_cached_per_dataset(ds):
    assert links_for(ds) is links_for(ds)


def test_payment_pointing_at_another_shop_is_isolated(ds, links, caplog):
    """Mã đơn OMS của shop khác: không nối, không lập ca xung đột giữa hai shop."""
    conflicted = {c.payment_id for c in links.mapping_conflicts}
    matched = {
        p for p, o in links.payment_order.items()
        if links.payments[p]["order_id"] == o and p not in conflicted
        and links.order_by_ref.get((links.payments[p]["merchant_id"],
                                    clean_key(links.payments[p]["provider_order_ref"]))) == o
    }
    keyed = min(p for p in matched if links.payments[p]["method_code"] == "CARD")
    shop = links.payments[keyed]["merchant_id"]
    foreign = min(o for o, row in links.orders.items() if row["merchant_id"] != shop)
    cash = min(p for p, row in links.payments.items()
               if row["method_code"] == "CASH" and row["merchant_id"] == shop)
    rows = ds.table("payments").copy()
    rows.loc[rows["payment_id"].isin([keyed, cash]), "order_id"] = foreign
    rows.loc[rows["payment_id"] == cash, "provider_order_ref"] = None
    broken = ds.replace(payments=rows)
    other = build_links(broken)
    assert other.payment_order[keyed] == links.payment_order[keyed]  # mã cổng vẫn đúng shop
    assert cash not in other.payment_order
    assert other.payments_by_order.get(foreign) == links.payments_by_order.get(foreign)
    assert other.mapping_conflicts == links.mapping_conflicts
    assert keyed in caplog.text and cash in caplog.text
    # Két tiền mặt vẫn đủ tổng của ngày, dù chưa biết khoản đó thuộc đơn nào.
    before, after = drawer_days(build_context(ds)), drawer_days(build_context(broken))
    assert {k: d.paid_vnd for k, d in after.items()} == {k: d.paid_vnd for k, d in before.items()}


def test_shuffled_rows_give_identical_links(ds, links):
    shuffled = ds.replace(
        **{
            name: ds.table(name).sample(frac=1, random_state=1)
            for name in ("sales_orders", "payments", "settlements", "settlement_lines",
                         "bank_statement")
        }
    )
    other = build_links(shuffled)
    assert other.payment_order == links.payment_order
    assert other.payments_by_order == links.payments_by_order
    assert other.mapping_conflicts == links.mapping_conflicts
    assert other.trimmed_ref_orders == links.trimmed_ref_orders
    assert other.txn_lines == links.txn_lines
    assert other.order_lines_by_ref == links.order_lines_by_ref
    assert other.period_cost_lines == links.period_cost_lines
    assert other.settlement_bank == links.settlement_bank
    sample = sorted(links.orders)[::97]
    assert [other.received_for_order(o) for o in sample] == [
        links.received_for_order(o) for o in sample
    ]
