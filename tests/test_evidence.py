from datetime import date
from types import SimpleNamespace

import pytest

from mra import api, config
from mra.ai import evidence
from mra.ai.cache import canonical_json
from mra.governance.masking import Directory, Masker, directory_for, find_leaks, fold
from mra.types import CaseResult, Forecast, ScopeError


@pytest.fixture(scope="module")
def dataset_api(db_path):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(config, "DB_PATH", db_path)
        api.reset()
        yield api
        api.reset()


@pytest.mark.data
@pytest.mark.parametrize(
    ("order_id", "merchant_id", "required_ids"),
    [
        ("ORD-00047", "MCH-018", {"PAY-000045", "SHP-000003"}),
        ("ORD-00373", "MCH-011", {"PAY-000368", "PAY-000369", "BNK-000512"}),
        ("ORD-02186", "MCH-018", {"PAY-002183", "SHP-000136"}),
        ("ORD-01319", "MCH-005", {"PAY-001320", "BNK-000234", "JNL-01319"}),
    ],
)
def test_demo_pack_scope_money_and_masking(dataset_api, order_id, merchant_id, required_ids):
    pack = evidence.build_pack(order_id, merchant_id)
    payload = canonical_json(pack)
    assert payload == canonical_json(evidence.build_pack(order_id, merchant_id))
    assert pack["merchant"]["id"] == pack["order"]["merchant_id"] == merchant_id
    assert (
        pack["rule_result"]["exposure_vnd"] == api._case_result(order_id, merchant_id).exposure_vnd
    )
    assert pack["forecast"] == dataset_api.forecast(order_id, merchant_id)
    assert len(pack["catalogue"]) == 22
    assert len(pack["records"]) <= evidence.MAX_RECORDS
    assert required_ids <= {entry["id"] for entry in pack["records"]}
    assert all(entry["fields"]["merchant_id"] == merchant_id for entry in pack["records"])
    assert not find_leaks(payload, directory_for(dataset_api.dataset()))
    assert "description" not in payload
    assert "BNK-001855" not in payload
    if order_id == "ORD-01319":
        assert "BNK-000212" not in payload
        assert "bank_candidates" in pack["included_layers"]
        assert pack["rule_result"]["required_approvals"] == 2
        assert "KH-" in pack["order"]["customer_name"]


@pytest.fixture
def synthetic(monkeypatch):
    owner = "SHOP-1"
    foreign = "SHOP-2"
    order_id = "ORD-SYNTHETIC"
    today = date(2026, 12, 2)

    def row(**values):
        return {"merchant_id": owner, **values}

    order = row(
        order_id=order_id,
        channel_code="WEB",
        customer_name="Nguyễn Văn Mẫu",
        customer_payable_vnd=1000,
    )
    order_forecast = Forecast(
        order_id=order_id,
        merchant_id=owner,
        payment_id="PAY-000",
        contract_id=None,
        rail="TRANSFER",
        rail_unresolved=False,
        customer_payable_vnd=1000,
        seller_basis_vnd=1000,
        processing_fee_vnd=0,
        commission_vnd=0,
        withholding_vnd=0,
        contractual_net_vnd=1000,
        expected_payout_date=today,
        grace_end_date=today,
        reference_net_vnd=None,
        reference_payout_date=None,
    )
    case = CaseResult(
        case_id="CASE-SYNTHETIC",
        merchant_id=owner,
        order_ids=(order_id,),
        primary_code="TRANSFER_UNMATCHED",
        secondary_codes=(),
        is_exception=True,
        loss_stage="unapplied",
        exposure_vnd=0,
        owner_team="bank_recon",
        priority="P3",
        days_overdue=None,
        aging_bucket="-",
        next_check_date=None,
        evidence_ids=(order_id, "PAY-000", "BANK-OWN", "JOURNAL-OWN"),
        actions=[],
    )
    payments = [
        row(payment_id="PAY-000", amount_vnd=1000),
        row(payment_id="PAY-FOREIGN", merchant_id=foreign),
    ]
    records = {
        "merchants": [row(business_type="shop", size_band="small", channels="WEB")],
        "merchant_provider_contracts": [],
        "ops_tickets": [
            row(ticket_id="TKT-OWN", order_id=order_id, status="open"),
            row(ticket_id="TKT-FOREIGN", order_id=order_id, merchant_id=foreign),
        ],
    }
    ds = SimpleNamespace(records=records.__getitem__, cached=lambda key, callback: callback())
    ctx = SimpleNamespace(
        ds=ds,
        as_of=today,
        links=SimpleNamespace(
            payments_for_order=lambda _: payments,
            lines_for_order=lambda _: [],
            bank_lines={
                "BANK-OWN": row(
                    statement_line_id="BANK-OWN", account_no="123456789012", amount_vnd=1000
                ),
                "BANK-FOREIGN": row(
                    statement_line_id="BANK-FOREIGN", merchant_id=foreign, amount_vnd=1000
                ),
            },
            received_for_order=lambda *args: 1000,
        ),
        forecast=lambda _: order_forecast,
        order=lambda _: order,
        shipments_by_order={
            order_id: [
                row(shipment_id="SHP-OWN", order_id=order_id),
                row(shipment_id="SHP-FOREIGN", order_id=order_id, merchant_id=foreign),
            ]
        },
        refunds_by_order={
            order_id: [
                row(refund_id="RFD-OWN", order_id=order_id),
                row(refund_id="RFD-FOREIGN", order_id=order_id, merchant_id=foreign),
            ]
        },
        ar_by_order={order_id: row(order_id=order_id, merchant_id=foreign, open_ar_vnd=1000)},
        journals_by_order={
            order_id: [
                row(journal_id="JOURNAL-OWN", line_no=1, order_id=order_id),
                row(
                    journal_id="JOURNAL-FOREIGN", line_no=1, order_id=order_id, merchant_id=foreign
                ),
            ]
        },
        root_cause=lambda _: {
            "name_vi": "Mã",
            "definition_vi": "Định nghĩa",
            "default_action_vi": "Chuyển duyệt",
            "loss_stage": "unapplied",
            "default_owner": "bank_recon",
        },
    )

    def require_order(requested_id, merchant_id):
        if requested_id != order_id or merchant_id != owner:
            raise ScopeError("Wrong scope")
        return order

    directory = Directory(
        people=frozenset({fold("Nguyễn Văn Mẫu")}), accounts=frozenset({"123456789012"})
    )
    monkeypatch.setattr(api, "require_order", require_order)
    monkeypatch.setattr(api, "dataset", lambda: ds)
    monkeypatch.setattr(evidence, "context_for", lambda _: ctx)
    monkeypatch.setattr(evidence, "case_for_order", lambda *_: case)
    monkeypatch.setattr(evidence, "masker_for", lambda _, shop: Masker(shop, directory))
    monkeypatch.setattr(
        evidence,
        "transfer_matches",
        lambda _: {order_id: SimpleNamespace(candidates=["BANK-OWN", "BANK-FOREIGN"])},
    )
    return order_id, owner, payments, case


def test_all_layers_filter_cross_merchant_and_ignore_caller_amounts(synthetic):
    order_id, owner, _, _ = synthetic
    supplied = {"order_id": order_id, "merchant_id": owner, "exposure_vnd": 999_999}
    pack = evidence.build_pack(supplied, owner)
    result = canonical_json(pack)
    assert pack["included_layers"] == [
        "bank_candidates",
        "cod_waybill",
        "ledger",
        "refunds_chargebacks",
        "tickets",
    ]
    assert pack["rule_result"]["exposure_vnd"] == 0
    assert pack["facts"]["received_vnd"] == 1000
    assert "FOREIGN" not in result
    assert "Nguyễn Văn Mẫu" not in result
    assert "123456789012" not in result
    assert "****9012" in result
    assert "KH-" in result
    with pytest.raises(ScopeError):
        evidence.build_pack(supplied, "SHOP-2")


def test_cap_preserves_order_before_linked_records_and_candidates(synthetic):
    order_id, owner, payments, case = synthetic
    payments.extend(
        {"payment_id": f"PAY-{i:03d}", "merchant_id": owner, "amount_vnd": 1000}
        for i in range(1, 60)
    )
    pack = evidence.build_pack(case, owner)
    records = pack["records"]
    assert len(records) == evidence.MAX_RECORDS
    assert records[0]["id"] == order_id
    assert records[1]["id"] == "PAY-000"
    assert all(entry["type"] == "payment" for entry in records[1:])
    assert "BANK-OWN" not in pack["rule_result"]["evidence_ids"]


@pytest.mark.data
@pytest.mark.parametrize(
    ("order_id", "merchant_id", "layer"),
    [("ORD-01319", "MCH-005", "bank_candidates"), ("ORD-00408", "MCH-007", "tickets")],
)
def test_second_round_pack_stays_in_merchant(dataset_api, order_id, merchant_id, layer):
    """EXT-01 (plan 04 §7 bổ sung v2): gói lượt 2 chỉ thêm bản ghi của merchant đang xem."""
    first = evidence.build_pack(order_id, merchant_id)
    second = evidence.build_pack(order_id, merchant_id, extra_layers=[layer])
    assert "round" not in first
    assert canonical_json(first) == canonical_json(evidence.build_pack(order_id, merchant_id, ()))
    assert (second["round"], second["requested_layers"]) == (2, [layer])
    assert all(row["fields"]["merchant_id"] == merchant_id for row in second["records"])
    assert len(second["records"]) <= evidence.MAX_RECORDS + evidence.EXTRA_RECORDS
    ids = {row["id"] for row in second["records"]}
    if layer == "bank_candidates":
        assert "BNK-000234" in ids and "BNK-001855" not in ids
