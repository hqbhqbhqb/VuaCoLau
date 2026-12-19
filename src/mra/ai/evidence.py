"""Gói bằng chứng chỉ đọc cho một ca và một merchant (AI_DESIGN §4)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from datetime import date
from typing import Any

from mra import api, config
from mra.ai.schemas import EvidenceLayer
from mra.evaluate.classifier import case_for_order
from mra.evaluate.context import EvalContext, context_for
from mra.evaluate.rules_bank_cash_mkt import transfer_matches
from mra.governance.masking import Masker, masker_for
from mra.linking import Record
from mra.types import CaseResult, ScopeError

MAX_RECORDS = 40
# Chỗ thêm cho nhóm bằng chứng AI xin ở lượt 2, để không phải bỏ bản ghi của lượt 1.
EXTRA_RECORDS = 10

# Chỉ đưa trường cần đối soát vào gói. Bỏ văn bản tự do, địa chỉ, số dư tài khoản và
# các mã tham chiếu không có quan hệ đã xác minh với ca.
_FIELDS = {
    "order": (
        "channel_code",
        "order_time",
        "fulfillment_status",
        "delivered_at",
        "cancelled_at",
        "oms_payment_status",
        "oms_settlement_status",
        "customer_name",
        "customer_phone_masked",
        "oms_paid_amount_vnd",
        "gmv_vnd",
        "discount_merchant_vnd",
        "discount_platform_vnd",
        "shipping_customer_vnd",
        "shipping_merchant_vnd",
        "seller_basis_vnd",
        "customer_payable_vnd",
        "vat_amount_vnd",
    ),
    "payment": (
        "provider_code",
        "method_code",
        "provider_txn_id",
        "initiated_at",
        "completed_at",
        "status",
        "amount_vnd",
        "fee_vnd",
        "net_vnd",
        "payer_name",
    ),
    "settlement_line": ("settlement_id", "line_type", "amount_vnd"),
    "settlement": (
        "provider_code",
        "settlement_date",
        "status",
        "gross_credit_vnd",
        "gross_debit_vnd",
        "net_vnd",
        "paid_out_at",
    ),
    "bank_statement": ("bank_name", "account_no", "booking_date", "value_date", "amount_vnd"),
    "cod_waybill": (
        "order_id",
        "carrier",
        "delivered_at",
        "cod_amount_vnd",
        "carrier_fee_vnd",
        "expected_remit_date",
        "remittance_status",
        "remitted_at",
    ),
    "refund": ("order_id", "requested_at", "completed_at", "status", "amount_vnd", "reason_code"),
    "ar_subledger": (
        "order_id",
        "invoice_ar_vnd",
        "vat_amount_vnd",
        "revenue_511_vnd",
        "fee_booked_vnd",
        "commission_booked_vnd",
        "withholding_booked_vnd",
        "shipping_expense_booked_vnd",
        "bank_booked_vnd",
        "cash_booked_vnd",
        "open_ar_vnd",
        "liability_3387_vnd",
        "updated_at",
    ),
    "journal_line": ("line_no", "order_id", "posted_at", "account_code", "debit_vnd", "credit_vnd"),
    "ticket": (
        "order_id",
        "opened_at",
        "updated_at",
        "status",
        "priority",
        "assigned_team",
        "amount_claimed_vnd",
    ),
    "contract": (
        "rail_code",
        "provider_code",
        "method_code",
        "effective_from",
        "effective_to",
        "percent_bps",
        "fixed_fee_vnd",
        "commission_bps",
        "payment_fee_bps",
        "withholding_bps",
        "sla_business_days",
        "cutoff_hour",
    ),
    "cash_drawer": ("business_date", "expected_cash_vnd", "counted_cash_vnd", "variance_vnd"),
}

_RawEvidence = tuple[str, str, Record]
_Entry = dict[str, Any]


def _owned(rows: Iterable[Record], merchant_id: str) -> Iterator[Record]:
    return (row for row in rows if row.get("merchant_id") == merchant_id)


def _serial(value: Any) -> Any:
    return value.isoformat() if isinstance(value, date) else value


def _fields(kind: str, row: Record, masker: Masker) -> dict[str, Any]:
    if row.get("merchant_id") != masker.merchant_id:
        raise ScopeError("Bản ghi bằng chứng không thuộc merchant của phiên")
    selected = {key: row[key] for key in _FIELDS[kind] if key in row}
    selected["merchant_id"] = masker.merchant_id
    return {key: _serial(value) for key, value in masker.record(selected).items()}


def _entry(kind: str, record_id: str, row: Record, masker: Masker) -> _Entry:
    return {"id": record_id, "type": kind, "fields": _fields(kind, row, masker)}


def _core(
    ctx: EvalContext, order_id: str, merchant_id: str, contracts: Mapping[str, Record]
) -> Iterator[_RawEvidence]:
    links = ctx.links
    for payment in _owned(links.payments_for_order(order_id), merchant_id):
        yield "payment", payment["payment_id"], payment
    lines = links.lines_for_order(order_id)
    settlement_ids = {line["settlement_id"] for line in lines}
    for settlement_id in sorted(settlement_ids):
        settlement = links.settlements[settlement_id]
        if settlement["merchant_id"] != merchant_id:
            continue
        for line in _owned(
            (line for line in lines if line["settlement_id"] == settlement_id), merchant_id
        ):
            yield "settlement_line", line["line_id"], line
        yield "settlement", settlement_id, settlement
        bank = links.bank_line_for_settlement(settlement_id)
        if bank and bank["merchant_id"] == merchant_id:
            yield "bank_statement", bank["statement_line_id"], bank
    contract_id = ctx.forecast(order_id).contract_id
    contract = contracts.get(contract_id) if contract_id else None
    if contract and contract["merchant_id"] == merchant_id:
        yield "contract", contract_id, contract


def _bank_candidates(ctx: EvalContext, order_id: str, merchant_id: str) -> Iterator[_RawEvidence]:
    match = transfer_matches(ctx).get(order_id)
    if match:
        for bank in _owned((ctx.links.bank_lines[key] for key in match.candidates), merchant_id):
            yield "bank_statement", bank["statement_line_id"], bank


def _cod_waybill(ctx: EvalContext, order_id: str, merchant_id: str) -> Iterator[_RawEvidence]:
    for row in _owned(ctx.shipments_by_order.get(order_id, ()), merchant_id):
        yield "cod_waybill", row["shipment_id"], row


def _refunds_chargebacks(
    ctx: EvalContext, order_id: str, merchant_id: str, case: CaseResult
) -> Iterator[_RawEvidence]:
    for row in _owned(ctx.refunds_by_order.get(order_id, ()), merchant_id):
        yield "refund", row["refund_id"], row
    if "CHARGEBACK" in (case.primary_code, *case.secondary_codes):
        banks = (
            ctx.links.bank_lines[key] for key in case.evidence_ids if key in ctx.links.bank_lines
        )
        for bank in _owned(banks, merchant_id):
            yield "bank_statement", bank["statement_line_id"], bank


def _ledger(ctx: EvalContext, order_id: str, merchant_id: str, masker: Masker) -> Iterator[_Entry]:
    ar = ctx.ar_by_order.get(order_id)
    if ar and ar["merchant_id"] == merchant_id:
        yield _entry("ar_subledger", f"ar_subledger:{order_id}", ar, masker)
    journals: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in _owned(ctx.journals_by_order.get(order_id, ()), merchant_id):
        journals[row["journal_id"]].append(_fields("journal_line", row, masker))
    for journal_id, lines in sorted(journals.items()):
        yield {
            "id": journal_id,
            "type": "gl_journal",
            "fields": {"merchant_id": merchant_id, "order_id": order_id, "lines": lines},
        }


def _tickets(ctx: EvalContext, order_id: str, merchant_id: str) -> Iterator[_RawEvidence]:
    rows = sorted(ctx.ds.records("ops_tickets"), key=lambda row: row["ticket_id"])
    for row in _owned(rows, merchant_id):
        if row["order_id"] == order_id:
            yield "ticket", row["ticket_id"], row


def _supplement(
    ctx: EvalContext,
    order_id: str,
    case: CaseResult,
    masker: Masker,
    requested: frozenset[EvidenceLayer] = frozenset(),
) -> Iterator[tuple[EvidenceLayer, _Entry]]:
    merchant_id = masker.merchant_id
    layers: list[tuple[EvidenceLayer, Iterable[_RawEvidence]]] = [
        ("cod_waybill", _cod_waybill(ctx, order_id, merchant_id)),
        ("refunds_chargebacks", _refunds_chargebacks(ctx, order_id, merchant_id, case)),
        ("tickets", _tickets(ctx, order_id, merchant_id)),
    ]
    for layer, rows in layers:
        for kind, record_id, row in rows:
            yield layer, _entry(kind, record_id, row, masker)
    for entry in _ledger(ctx, order_id, merchant_id, masker):
        yield "ledger", entry
    if "bank_candidates" in requested or "TRANSFER_UNMATCHED" in (
        case.primary_code,
        *case.secondary_codes,
    ):
        for kind, record_id, row in _bank_candidates(ctx, order_id, merchant_id):
            yield "bank_candidates", _entry(kind, record_id, row, masker)


def _order_id(case: CaseResult | Mapping[str, Any] | str, merchant_id: str) -> str:
    if isinstance(case, str):
        return case
    if isinstance(case, CaseResult):
        owner, order_id = case.merchant_id, case.order_ids[0]
    else:
        owner = case["merchant_id"]
        order_id = case.get("order_id") or case["order_ids"][0]
    if owner != merchant_id:
        raise ScopeError("Ca không thuộc merchant của phiên")
    return order_id


def _rule_result(case: CaseResult, order_id: str, records: list[_Entry]) -> dict[str, Any]:
    ids = {row["id"] for row in records}
    actions = [
        {
            "type": action.type,
            "owner_team": action.owner_team,
            "amount_vnd": action.amount_vnd,
            "changes_books": action.changes_books,
            "required_approvals": action.required_approvals,
            "journal_lines": [list(line) for line in action.journal_lines],
        }
        for action in case.actions
    ]
    return {
        "case_id": case.case_id,
        "primary_code": case.primary_code,
        "candidate_codes": [case.primary_code, *case.secondary_codes],
        "is_exception": case.is_exception,
        "loss_stage": case.loss_stage,
        "customer_money_first": case.loss_stage == "excess",
        "exposure_vnd": case.order_exposures.get(order_id, case.exposure_vnd),
        "case_exposure_vnd": case.exposure_vnd,
        "in_transit_vnd": case.in_transit_vnd,
        "days_overdue": case.days_overdue,
        "owner_team": case.owner_team,
        "required_approvals": max(
            (action.required_approvals for action in case.actions), default=1
        ),
        "changes_books": any(action.changes_books for action in case.actions),
        "next_check_date": _serial(case.next_check_date),
        "needs_review": case.needs_review,
        "evidence_ids": [key for key in case.evidence_ids if key in ids],
        "actions": actions,
    }


def build_pack(
    case: CaseResult | Mapping[str, Any] | str,
    merchant_id: str,
    extra_layers: Iterable[EvidenceLayer] = (),
) -> dict[str, Any]:
    """Dùng ID từ facade để nạp lại ca chính thức từ engine, không tin số trong payload gọi vào.

    ``extra_layers`` (EXT-01) là nhóm bằng chứng AI đã xin ở lượt 1: các bản ghi này được ưu
    tiên và có thêm ``EXTRA_RECORDS`` chỗ. Gói lượt 1 giữ nguyên để khóa cache cũ còn đúng.
    """
    requested = frozenset(extra_layers)
    order_id = _order_id(case, merchant_id)
    order = api.require_order(order_id, merchant_id)
    ctx = context_for(api.dataset())
    current = case_for_order(ctx, order_id)
    if current.merchant_id != merchant_id:
        raise ScopeError("Ca không thuộc merchant của phiên")
    order_ids = (order_id, *(key for key in current.order_ids if key != order_id))
    for key in order_ids[1:]:
        api.require_order(key, merchant_id)
    masker = masker_for(ctx.ds, merchant_id)
    merchant = next(row for row in ctx.ds.records("merchants") if row["merchant_id"] == merchant_id)
    contracts = ctx.ds.cached(
        "ai.evidence.contracts",
        lambda: {row["contract_id"]: row for row in ctx.ds.records("merchant_provider_contracts")},
    )

    # Để record của đơn và các liên kết trực tiếp đứng trước phần bổ sung.
    direct = [_entry("order", key, ctx.order(key), masker) for key in order_ids]
    for key in order_ids:
        direct.extend(
            _entry(kind, record_id, row, masker)
            for kind, record_id, row in _core(ctx, key, merchant_id, contracts)
        )
    needed = set(current.evidence_ids)
    if (
        current.primary_code == "CASH_DRAWER_SHORT"
        or "CASH_DRAWER_SHORT" in current.secondary_codes
    ):
        for row in _owned(ctx.ds.records("cash_drawer_daily"), merchant_id):
            record_id = f"cash_drawer_daily:{merchant_id}/{row['business_date'].isoformat()}"
            if record_id in needed:
                direct.append(_entry("cash_drawer", record_id, row, masker))
    extras = [
        (layer, entry)
        for key in order_ids
        for layer, entry in _supplement(ctx, key, current, masker, requested)
    ]
    extras.sort(
        key=lambda pair: (
            pair[0] not in requested,
            pair[0] == "bank_candidates",
            pair[1]["id"] not in needed,
        )
    )

    selected: dict[str, _Entry] = {}
    for entry in direct:
        selected.setdefault(entry["id"], entry)
    selected = dict(list(selected.items())[:MAX_RECORDS])
    included_layers = set()
    limit = MAX_RECORDS + (EXTRA_RECORDS if requested else 0)
    for layer, entry in extras:
        if len(selected) >= limit:
            break
        if entry["id"] not in selected:
            selected[entry["id"]] = entry
            included_layers.add(layer)
    records = list(selected.values())
    if any(record["fields"]["merchant_id"] != merchant_id for record in records):
        raise ScopeError("Gói bằng chứng chứa bản ghi ngoài merchant")
    pack = {
        "as_of": ctx.as_of.isoformat(),
        "merchant": {
            "id": merchant_id,
            **{key: merchant[key] for key in ("business_type", "size_band", "channels")},
        },
        "order": {"id": order_id, **_fields("order", order, masker)},
        "forecast": api.forecast_to_dict(ctx.forecast(order_id)),
        "records": records,
        "rule_result": _rule_result(current, order_id, records),
        "catalogue": [
            {
                "code": code,
                **{
                    key: ctx.root_cause(code)[key]
                    for key in (
                        "name_vi",
                        "definition_vi",
                        "default_action_vi",
                        "loss_stage",
                        "default_owner",
                    )
                },
            }
            for code in config.CODE_PRECEDENCE
        ],
        "included_layers": sorted(included_layers),
        "facts": {"received_vnd": ctx.links.received_for_order(order_id, ctx.as_of)},
    }
    if requested:
        pack["round"] = 2
        pack["requested_layers"] = sorted(requested)
    if masker.leaks(pack):
        raise ValueError("Gói bằng chứng còn thông tin cá nhân sau khi che")
    return pack
