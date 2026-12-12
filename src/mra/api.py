"""Facade cho UI và test (03 §3.3). UI và test chỉ gọi tầng này.

- Hàm trả ``dict`` thuần (ngày dạng ``YYYY-MM-DD``) để so thẳng với YAML oracle.
- Mọi hàm nhận ``merchant_id`` và ``raise ScopeError`` khi bản ghi hỏi tới không thuộc merchant đó
  (kể cả mã không tồn tại: cùng một lỗi, không tiết lộ bản ghi thuộc shop nào).
- Hàm của task chưa làm ``raise NotImplementedError`` để harness QA đánh dấu xfail.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from mra import config, loader
from mra.evaluate.classifier import case_for_order, merchant_cases, unclassified_orders
from mra.evaluate.context import context_for
from mra.forecast import forecasts_for
from mra.linking import Links, classify_bank_lines, links_for
from mra.loader import Dataset
from mra.store import Store
from mra.types import CaseResult, Forecast, ScopeError

__all__ = [
    "ScopeError",
    "approve",
    "audit_log",
    "bank_lines",
    "case",
    "exception_queue",
    "forecast",
    "merchant_ids",
    "merchant_overview",
    "money_path",
    "reset",
]

DECISIONS = ("approve", "reject")
OPEN_STATUSES = ("proposed", "approved_1")


@lru_cache(maxsize=1)
def _dataset() -> Dataset:
    return loader.load(config.DB_PATH)


def dataset() -> Dataset:
    """Dataset dùng chung của phiên (đọc SQLite chỉ đọc một lần)."""
    return _dataset()


def reset() -> None:
    """Bỏ cache (dùng khi đổi ``MRA_DATA_DIR`` trong test)."""
    _dataset.cache_clear()
    _store.cache_clear()


@lru_cache(maxsize=4)
def _store(path: Path) -> Store:
    return Store(path)


def store() -> Store:
    """Kho kết quả ``results.sqlite`` (đường dẫn ``config.RESULTS_DB_PATH``)."""
    return _store(Path(config.RESULTS_DB_PATH))


def _links() -> Links:
    return links_for(dataset())


def merchant_ids() -> list[str]:
    """Mã các merchant (chỉ mã, không tên) để chọn phiên."""
    return sorted(r["merchant_id"] for r in dataset().records("merchants"))


def require_merchant(merchant_id: str) -> str:
    """``merchant_id`` nếu là merchant có thật; ngược lại ``ScopeError``."""
    if merchant_id not in merchant_ids():
        raise ScopeError(f"Không có merchant {merchant_id} trong phiên")
    return merchant_id


def require_order(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Dòng ``sales_orders`` của đơn nếu thuộc ``merchant_id``; ngược lại ``ScopeError``."""
    order = _links().orders.get(order_id)
    if order is None or order["merchant_id"] != merchant_id:
        raise ScopeError(f"Đơn {order_id} không thuộc merchant {merchant_id}")
    return order


def _plain(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, tuple):
        return [_plain(v) for v in value]
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def forecast_to_dict(fc: Forecast) -> dict[str, Any]:
    return {key: _plain(value) for key, value in asdict(fc).items()}


def forecast(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Forecast của một đơn (Phụ lục A).

    Gồm ``contractual_net_vnd``, ``expected_payout_date``, ``grace_end_date``, ``rail``,
    ``rail_unresolved``, ``reference_net_vnd`` (+ phí, payment, hợp đồng dùng để tính).
    """
    require_order(order_id, merchant_id)
    return forecast_to_dict(forecasts_for(dataset())[order_id])


# ---------------------------------------------------------------------------
# Ca + đề xuất + duyệt (DEV-07: bản tối thiểu)
# ---------------------------------------------------------------------------
def _case_result(order_id: str, merchant_id: str) -> CaseResult:
    require_order(order_id, merchant_id)
    return case_for_order(context_for(dataset()), order_id)


def _action_view(row: dict[str, Any], approvals: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "action_id": row["action_id"],
        "type": row["type"],
        "owner_team": row["owner_team"],
        "recipient": row["recipient"],
        "amount_vnd": row["amount_vnd"],
        "changes_books": bool(row["changes_books"]),
        "required_approvals": row["required_approvals"],
        "journal_lines": [list(line) for line in _loads(row["journal_lines"])],
        "draft_text": row["draft_text"],
        "status": row["status"],
        "approvals": [
            {k: a[k] for k in ("approver", "role", "decision", "comment", "created_at")}
            for a in approvals
        ],
    }


def _loads(text: str) -> Any:
    import json

    return json.loads(text)


def case(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Ca của đơn: mã chính, exposure, owner, ưu tiên, tuổi nợ, bằng chứng, đề xuất + trạng thái.

    ``exposure_vnd`` là exposure của chính đơn được hỏi; ca nhiều đơn (cặp ORDER_MAPPING_ERROR)
    có thêm tổng của ca ở ``case_exposure_vnd`` (con số hàng đợi dùng để sắp).
    """
    result = _case_result(order_id, merchant_id)
    kb = store()
    rows = kb.sync_case(result)
    root = context_for(dataset()).root_cause(result.primary_code)
    data = {
        key: _plain(value)
        for key, value in asdict(result).items()
        if key not in ("actions", "order_exposures")
    }
    data["order_id"] = order_id
    data["case_exposure_vnd"] = result.exposure_vnd
    data["exposure_vnd"] = result.order_exposures.get(order_id, result.exposure_vnd)
    data["primary_name"] = root["name_vi"]
    data["actions"] = [
        _action_view(rows[a.action_id], kb.approvals(a.action_id)) for a in result.actions
    ]
    return data


# ---------------------------------------------------------------------------
# Hàng đợi ngoại lệ + 4 ô tiền (03 §5.3.4; UI-03, UI-04)
# ---------------------------------------------------------------------------
QUEUE_FILTERS = {
    "code": "primary_code",
    "owner_team": "owner_team",
    "priority": "priority",
    "aging_bucket": "aging_bucket",
}


def _queue_row(result: CaseResult, names: dict[str, str]) -> dict[str, Any]:
    return {
        "case_id": result.case_id,
        "merchant_id": result.merchant_id,
        "order_id": result.order_ids[0],
        "order_ids": list(result.order_ids),
        "primary_code": result.primary_code,
        "primary_name": names.get(result.primary_code, result.primary_code),
        "secondary_codes": list(result.secondary_codes),
        "priority": result.priority,
        "loss_stage": result.loss_stage,
        "is_exception": result.is_exception,
        "exposure_vnd": result.exposure_vnd,
        "in_transit_vnd": result.in_transit_vnd,
        "owner_team": result.owner_team,
        "days_overdue": result.days_overdue,
        "aging_bucket": result.aging_bucket,
        "next_check_date": _plain(result.next_check_date),
        "action_count": len(result.actions),
        "max_required_approvals": max((a.required_approvals for a in result.actions), default=0),
        "needs_review": result.needs_review,
    }


def _wanted(value: Any) -> set[str]:
    return {value} if isinstance(value, str) else set(value)


def exception_queue(
    merchant_id: str, include_in_transit: bool = False, **filters: Any
) -> list[dict[str, Any]]:
    """Ca ngoại lệ của merchant theo thứ tự §5.3.4 (P1 trước, |exposure| lớn trước…).

    Mặc định ẩn IN_TRANSIT; NONE không bao giờ vào hàng đợi. Lọc theo ``code``, ``owner_team``,
    ``priority``, ``aging_bucket`` (một giá trị hoặc danh sách).
    """
    require_merchant(merchant_id)
    unknown = set(filters) - set(QUEUE_FILTERS)
    if unknown:
        raise ValueError(f"Bộ lọc không hỗ trợ: {sorted(unknown)}; dùng {sorted(QUEUE_FILTERS)}")
    ctx = context_for(dataset())
    names = {code: row["name_vi"] for code, row in ctx.root_causes.items()}
    rows = []
    for result in merchant_cases(ctx, merchant_id):
        in_transit = result.primary_code == "IN_TRANSIT"
        if not (result.is_exception or (include_in_transit and in_transit)):
            continue
        row = _queue_row(result, names)
        if all(row[QUEUE_FILTERS[k]] in _wanted(v) for k, v in filters.items()):
            rows.append(row)
    return rows


def merchant_overview(merchant_id: str) -> dict[str, Any]:
    """4 ô tiền của merchant + 3 việc cần làm (từ hàng đợi). KPI theo kênh thuộc UI-02.

    - Đang về: IN_TRANSIT (số ca, tổng tiền đang về).
    - Có rủi ro: tổng exposure dương của ca P2.
    - Tiền của khách: tổng |exposure| âm của ca P1 (shop đang giữ thừa).
    - Sổ cần sửa: số ca P4 (exposure 0).
    """
    require_merchant(merchant_id)
    ctx = context_for(dataset())
    cases = merchant_cases(ctx, merchant_id)
    in_transit = [c for c in cases if c.primary_code == "IN_TRANSIT"]
    at_risk = [c for c in cases if c.priority == "P2" and c.exposure_vnd > 0]
    customer = [c for c in cases if c.priority == "P1"]
    books = [c for c in cases if c.priority == "P4"]
    orders = ctx.merchant_orders(merchant_id)
    unclassified = set(unclassified_orders(ctx)) & set(orders)
    return {
        "merchant_id": merchant_id,
        "as_of": _plain(ctx.as_of),
        "order_count": len(orders),
        "in_transit_count": len(in_transit),
        "in_transit_vnd": sum(c.in_transit_vnd for c in in_transit),
        "at_risk_count": len(at_risk),
        "at_risk_vnd": sum(c.exposure_vnd for c in at_risk),
        "customer_money_count": len(customer),
        "customer_money_vnd": sum(-c.exposure_vnd for c in customer if c.exposure_vnd < 0),
        "books_to_fix_count": len(books),
        "matched_count": sum(c.primary_code == "NONE" for c in cases),
        "unclassified_count": len(unclassified),
        "top_actions": exception_queue(merchant_id)[:3],
    }


def bank_lines(merchant_id: str, kinds: str | list[str] | None = None) -> list[dict[str, Any]]:
    """Dòng sao kê của merchant đã phân loại (03 §5.4), sắp theo (ngày ghi sổ, mã dòng).

    ``kind``: payout, interest, account_fee, owner_capital, chargeback_debit, unapplied_credit,
    unknown. ``revenue`` chỉ đúng với payout; ``aml_flag`` đánh dấu tiền vào lớn từ chính chủ.
    Không trả đối tác, nội dung, số tài khoản (có thể chứa tên người).
    """
    require_merchant(merchant_id)
    links = _links()
    wanted = None if kinds is None else _wanted(kinds)
    rows = []
    for line_id, kind in classify_bank_lines(dataset()).items():
        line = links.bank_lines[line_id]
        if line["merchant_id"] != merchant_id or (wanted is not None and kind.kind not in wanted):
            continue
        rows.append(
            {
                "statement_line_id": line_id,
                "booking_date": _plain(line["booking_date"]),
                "amount_vnd": line["amount_vnd"],
                "kind": kind.kind,
                "revenue": kind.revenue,
                "aml_flag": kind.aml_flag,
                "settlement_id": links.bank_settlement.get(line_id),
            }
        )
    return sorted(rows, key=lambda r: (r["booking_date"] or "", r["statement_line_id"]))


def _require_action(action_id: str, merchant_id: str) -> dict[str, Any]:
    row = store().action(action_id)
    if row is None or row["merchant_id"] != merchant_id:
        raise ScopeError(f"Đề xuất {action_id} không thuộc merchant {merchant_id}")
    return row


def approve(
    action_id: str,
    approver: str,
    merchant_id: str,
    decision: str = "approve",
    comment: str = "",
) -> dict[str, Any]:
    """Ghi quyết định duyệt/từ chối cho một đề xuất (không thực hiện gì ngoài hệ thống).

    Đủ số người duyệt → ``ready_manual`` ("sẵn sàng thực hiện thủ công ngoài hệ thống").
    Một người không duyệt hai lần cùng một đề xuất. Mỗi quyết định ghi đúng một audit_event.
    """
    row = _require_action(action_id, merchant_id)
    name = (approver or "").strip()
    if not name:
        raise ValueError("Cần ghi tên người duyệt")
    if decision not in DECISIONS:
        raise ValueError(f"decision phải là một trong {DECISIONS}")
    if row["status"] not in OPEN_STATUSES:
        raise ValueError(f"Đề xuất đã ở trạng thái {row['status']}, không duyệt thêm")
    kb = store()
    previous = kb.approvals(action_id)
    if any(a["approver"].casefold() == name.casefold() for a in previous):
        raise ValueError(f"{name} đã duyệt đề xuất này; người duyệt tiếp theo phải là người khác")
    if decision == "reject":
        new_status = "rejected"
    else:
        approved = 1 + sum(a["decision"] == "approve" for a in previous)
        new_status = "ready_manual" if approved >= row["required_approvals"] else "approved_1"
    case_row = kb.case_row(row["case_id"])
    source_ids = _loads(case_row["evidence_ids"]) if case_row else []
    event = kb.record_decision(
        action=row,
        approver=name,
        role="approver",
        decision=decision,
        comment=comment,
        new_status=new_status,
        source_ids=source_ids,
    )
    updated = kb.action(action_id)
    return {
        "action": _action_view(updated, kb.approvals(action_id)),
        "status": new_status,
        "audit_event_id": event["event_id"],
    }


def audit_log(merchant_id: str, case_id: str | None = None) -> list[dict[str, Any]]:
    """Nhật ký audit của merchant (lọc theo ca nếu có)."""
    if case_id is not None:
        row = store().case_row(case_id)
        if row is None or row["merchant_id"] != merchant_id:
            raise ScopeError(f"Ca {case_id} không thuộc merchant {merchant_id}")
    return store().audit_events(merchant_id, case_id)


# ---------------------------------------------------------------------------
# Đường đi của tiền (dải trên trang chi tiết ca)
# ---------------------------------------------------------------------------
def money_path(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Đơn → Thu tiền/COD → Settlement → Sao kê → Sổ của một đơn (không có PII)."""
    order = require_order(order_id, merchant_id)
    ctx = context_for(dataset())
    links = ctx.links
    fc = ctx.forecast(order_id)
    payments = [
        {
            "payment_id": p["payment_id"],
            "provider": config.provider_name(p["provider_code"]),
            "method_code": p["method_code"],
            "status": p["status"],
            "amount_vnd": p["amount_vnd"],
            "fee_vnd": p["fee_vnd"],
            "time": _plain(p["completed_at"] or p["initiated_at"]),
            "provider_txn_id": p["provider_txn_id"],
        }
        for p in links.payments_for_order(order_id)
    ]
    shipments = [
        {
            "shipment_id": s["shipment_id"],
            "carrier": config.provider_name(s["carrier"]),
            "tracking_no": s["tracking_no"],
            "delivered_at": _plain(s["delivered_at"]),
            "cod_amount_vnd": s["cod_amount_vnd"],
            "carrier_fee_vnd": s["carrier_fee_vnd"],
            "expected_remit_date": _plain(s["expected_remit_date"]),
            "remittance_status": s["remittance_status"],
            "remitted_at": _plain(s["remitted_at"]),
        }
        for s in ctx.shipments_by_order.get(order_id, ())
    ]
    lines = links.lines_for_order(order_id)
    settlement_ids = sorted({line["settlement_id"] for line in lines})
    settlement = [
        {
            "line_id": line["line_id"],
            "settlement_id": line["settlement_id"],
            "line_type": line["line_type"],
            "amount_vnd": line["amount_vnd"],
            "settlement_date": _plain(links.settlements[line["settlement_id"]]["settlement_date"]),
        }
        for line in lines
    ]
    bank = []
    for settlement_id in settlement_ids:
        line = links.bank_line_for_settlement(settlement_id)
        if line is not None:
            bank.append(
                {
                    "statement_line_id": line["statement_line_id"],
                    "settlement_id": settlement_id,
                    "booking_date": _plain(line["booking_date"]),
                    "amount_vnd": line["amount_vnd"],
                }
            )
    ar = ctx.ar_by_order.get(order_id)
    books = None
    if ar is not None:
        books = {k: v for k, v in ar.items() if k.endswith("_vnd")}
        books["journal_ids"] = list(ctx.journal_ids(order_id))
    return {
        "order": {
            "order_id": order_id,
            "channel_code": order["channel_code"],
            "order_time": _plain(order["order_time"]),
            "fulfillment_status": order["fulfillment_status"],
            "delivered_at": _plain(order["delivered_at"]),
            "customer_payable_vnd": order["customer_payable_vnd"],
        },
        "payments": payments,
        "shipments": shipments,
        "settlement_lines": settlement,
        "bank_lines": bank,
        "books": books,
        "expected_net_vnd": fc.contractual_net_vnd,
        "expected_payout_date": _plain(fc.expected_payout_date),
        "grace_end_date": _plain(fc.grace_end_date),
        "received_vnd": links.received_for_order(order_id),
    }
