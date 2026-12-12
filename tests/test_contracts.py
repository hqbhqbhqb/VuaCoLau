"""DEV-04: tra hợp đồng theo ngày hiệu lực + chọn tuyến thẻ.

Số kỳ vọng lấy từ brief DEV-04 và bảng ví dụ 03 §4 (đã được QA-02 kiểm độc lập).
"""

from datetime import date

import pytest

from mra import loader
from mra.contracts import (
    Contract,
    ContractBook,
    contract_for_payment,
    fee,
    find_contracts,
    select_card_rail,
)


def make_contract(contract_id, rail, bps, fixed=0, start=date(2026, 1, 1), end=None, **kw):
    values = dict(
        contract_id=contract_id,
        merchant_id="M1",
        rail_code=rail,
        provider_code="ONEPAY",
        method_code="CARD",
        effective_from=start,
        effective_to=end,
        percent_bps=bps,
        fixed_fee_vnd=fixed,
        commission_bps=0,
        payment_fee_bps=0,
        withholding_bps=0,
        sla_business_days=2,
        cutoff_hour=17,
    )
    values.update(kw)
    return Contract(**values)


DOM = make_contract("C-DOM", "CARD_DOM", 176)
INT = make_contract("C-INT", "CARD_INT", 275)


# ---------------------------------------------------------------------------
# fee
# ---------------------------------------------------------------------------
def test_fee_example_from_brief():
    assert fee(931000, 88) == 8193


def test_fee_rounds_half_up_with_integers():
    assert fee(50, 100) == 1  # 0,5 → 1
    assert fee(49, 100) == 0  # 0,49 → 0
    assert fee(127000, 275) == 3493  # 3.492,5 → 3.493
    assert fee(0, 150) == 0


def test_fee_refuses_float_money():
    with pytest.raises(TypeError):
        fee(931000.0, 88)


# ---------------------------------------------------------------------------
# Ngày hiệu lực + chọn tuyến (dữ liệu tổng hợp)
# ---------------------------------------------------------------------------
def test_effective_dates_are_inclusive_and_empty_end_is_open():
    old = make_contract("C-OLD", "MOMO", 110, end=date(2026, 10, 14), method_code="EWALLET")
    new = make_contract("C-NEW", "MOMO", 150, start=date(2026, 10, 15), method_code="EWALLET")
    book = ContractBook([new, old])
    assert book.find("M1", "ONEPAY", "EWALLET", date(2026, 10, 14)) == [old]
    assert book.find("M1", "ONEPAY", "EWALLET", date(2026, 10, 15)) == [new]
    assert book.find("M1", "ONEPAY", "EWALLET", date(2027, 6, 1)) == [new]
    assert book.find("M1", "ONEPAY", "EWALLET", date(2025, 12, 31)) == []


def test_card_rail_matching_fee_is_chosen():
    assert select_card_rail([DOM, INT], 127000, 3493) == (INT, False)
    assert select_card_rail([INT, DOM], 127000, 2235) == (DOM, False)


def test_card_rail_without_match_is_unresolved_and_uses_domestic():
    assert select_card_rail([INT, DOM], 286000, 25034) == (DOM, True)
    assert select_card_rail([], 286000, 25034) == (None, True)


def test_processing_fee_adds_payment_fee_bps():
    c = make_contract("C-X", "SHOPEE", 100, fixed=1000, payment_fee_bps=50, commission_bps=300)
    assert c.gateway_fee(200000) == 2000 + 1000
    assert c.processing_fee(200000) == 2000 + 1000 + 1000
    assert c.commission(180000) == 5400


# ---------------------------------------------------------------------------
# Dữ liệu thật
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def ds(db_path):
    return loader.load(db_path)


def payment_of(ds, order_id):
    return next(p for p in ds.records("payments") if p["order_id"] == order_id)


@pytest.mark.data
def test_momo_on_14_10_still_uses_110_bps(ds):
    pay = payment_of(ds, "ORD-01193")
    found = find_contracts(ds, pay["merchant_id"], "MOMO", "EWALLET", date(2026, 10, 14))
    assert [c.percent_bps for c in found] == [110]
    assert found[0].gateway_fee(pay["amount_vnd"]) == 4488 == pay["fee_vnd"]
    match = contract_for_payment(ds, pay)
    assert match.contract == found[0] and not match.rail_unresolved


@pytest.mark.data
def test_momo_from_15_10_uses_150_bps(ds):
    pay = payment_of(ds, "ORD-01193")
    found = find_contracts(ds, pay["merchant_id"], "MOMO", "EWALLET", date(2026, 10, 15))
    assert [c.percent_bps for c in found] == [150]


@pytest.mark.data
def test_order_00049_is_international_card(ds):
    match = contract_for_payment(ds, payment_of(ds, "ORD-00049"))
    assert match.contract.rail_code == "CARD_INT"
    assert not match.rail_unresolved
    assert {c.rail_code for c in match.candidates} == {"CARD_DOM", "CARD_INT"}


@pytest.mark.data
def test_order_00223_card_rail_unresolved(ds):
    pay = payment_of(ds, "ORD-00223")
    match = contract_for_payment(ds, pay)
    assert match.rail_unresolved
    assert match.contract.rail_code == "CARD_DOM"  # số tham chiếu dùng tuyến nội địa
    assert sorted(c.gateway_fee(pay["amount_vnd"]) for c in match.candidates) == [5034, 7865]
    assert pay["fee_vnd"] == 25034


@pytest.mark.data
def test_every_payment_has_exactly_one_applicable_contract(ds):
    for pay in ds.records("payments"):
        match = contract_for_payment(ds, pay)
        assert match.found, pay["payment_id"]
        assert not match.ambiguous, pay["payment_id"]


@pytest.mark.data
def test_result_does_not_depend_on_row_order(ds):
    shuffled = ds.replace(
        merchant_provider_contracts=ds.contracts.sample(frac=1, random_state=1),
        payments=ds.payments.sample(frac=1, random_state=1),
    )

    def choices(dataset):
        return {
            p["payment_id"]: (m.contract.contract_id, m.rail_unresolved)
            for p in dataset.records("payments")
            for m in [contract_for_payment(dataset, p)]
        }

    assert choices(shuffled) == choices(ds)
