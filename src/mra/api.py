"""Facade cho UI và test (03 §3.3). UI và test chỉ gọi tầng này.

- Hàm trả ``dict`` thuần (ngày dạng ``YYYY-MM-DD``) để so thẳng với YAML oracle.
- Mọi hàm nhận ``merchant_id`` và ``raise ScopeError`` khi bản ghi hỏi tới không thuộc merchant đó
  (kể cả mã không tồn tại: cùng một lỗi, không tiết lộ bản ghi thuộc shop nào).
- Hàm của task chưa làm ``raise NotImplementedError`` để harness QA đánh dấu xfail.
- Quản trị (DEV-13): ``approve``, ``eligible_approvers``, ``edit_draft`` theo 03 §5.5;
  ``record_consent``, ``revoke_consent``, ``consents``, ``verified_revenue_share`` (cần đồng ý);
  ``audit_log`` lọc theo ca, người, việc, ngày. Không có hàm thực hiện.
- Theo dõi sau duyệt (EXT-04, ``mra.followup``): ``case`` và ``follow_up_cases`` có ``follow_up``
  (đang theo dõi + ngày kiểm lại / đã đóng); ca có CHARGEBACK có ``chargeback_deadline``.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from mra import analyze, config, followup, loader
from mra.evaluate.classifier import case_for_order, merchant_cases, unclassified_orders
from mra.evaluate.context import EvalContext, context_for
from mra.evaluate.rules_bank_cash_mkt import transfer_matches
from mra.forecast import forecasts_for
from mra.governance import approvals as governance
from mra.governance import consent as consent_rules
from mra.governance.approvals import ApprovalError
from mra.governance.consent import PURPOSE_FINANCING, ConsentError
from mra.governance.masking import masker_for
from mra.linking import Links, classify_bank_lines, links_for
from mra.loader import Dataset
from mra.recommend import channels as channel_rules
from mra.store import Store, effective_draft
from mra.types import CaseResult, Forecast, ScopeError

__all__ = [
    "ApprovalError",
    "ConsentError",
    "ScopeError",
    "ai_analysis",
    "code_name",
    "approve",
    "audit_log",
    "bank_lines",
    "bank_signals",
    "case",
    "case_tickets",
    "consents",
    "edit_draft",
    "eligible_approvers",
    "exception_queue",
    "follow_up_cases",
    "forecast",
    "merchant_ids",
    "merchant_kpis",
    "channel_recommendations",
    "merchant_overview",
    "money_path",
    "record_consent",
    "reset",
    "revoke_consent",
    "verified_revenue_share",
]

DECISIONS = governance.DECISIONS
OPEN_STATUSES = governance.OPEN_STATUSES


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
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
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


def _current_cases(merchant_id: str) -> list[CaseResult]:
    """Các ca hiện tại của merchant; rút ngay đề xuất cũ mà engine không còn đưa ra."""
    cases = merchant_cases(context_for(dataset()), merchant_id)
    store().withdraw_missing(merchant_id, cases)
    return cases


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
        "draft_text": effective_draft(row),
        "draft_edited": row["draft_override"] is not None,
        "makers": _loads(row["makers"]),
        "status": row["status"],
        "approvals": [
            {k: a[k] for k in ("approver", "role", "decision", "comment", "created_at")}
            for a in approvals
        ],
    }


def _loads(text: str) -> Any:
    import json

    return json.loads(text)


def _past_statuses(merchant_id: str) -> dict[str, dict[str, str]]:
    """``case_id`` → ``action_id`` → trạng thái cuối theo audit, kể cả đề xuất engine đã rút.

    shortcut: nối theo ``case_id``; ca cặp ORDER_MAPPING_ERROR khi hết lệch tách thành hai ca mới
    nên không tự hiện đã đóng, cần thì nối thêm theo mã đơn.
    """
    out: dict[str, dict[str, str]] = defaultdict(dict)
    for event in store().audit_events(merchant_id):
        if event["action_id"]:
            status = (event["after"] or event["before"])["status"]  # đề xuất bị rút: after rỗng
            out[event["case_id"]][event["action_id"]] = status
    return out


def case(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Ca của đơn: mã chính, exposure, owner, ưu tiên, tuổi nợ, bằng chứng, đề xuất + trạng thái.

    ``exposure_vnd`` là exposure của chính đơn được hỏi; ca nhiều đơn (cặp ORDER_MAPPING_ERROR)
    có thêm tổng của ca ở ``case_exposure_vnd`` (con số hàng đợi dùng để sắp).
    """
    require_order(order_id, merchant_id)
    _current_cases(merchant_id)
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
    if result.actions:
        statuses = {action_id: row["status"] for action_id, row in rows.items()}
    else:
        statuses = _past_statuses(merchant_id).get(result.case_id, {})
    ctx = context_for(dataset())
    data["follow_up"] = _plain(followup.follow_up(result, statuses, ctx.as_of))
    data["chargeback_deadline"] = _plain(followup.chargeback_deadline(ctx, result))
    return data


def case_tickets(order_id: str, merchant_id: str) -> list[dict[str, Any]]:
    """Ticket vận hành (``ops_tickets``) của mọi đơn trong ca, đã che PII, sắp theo ngày mở.

    Ca nhiều đơn (cặp ORDER_MAPPING_ERROR) gồm ticket của từng đơn. Chỉ đọc, không tạo ticket.
    Tên người trong ``symptom``/``latest_note`` thành token; ô văn bản còn số điện thoại hay số
    tài khoản sau khi che thì ẩn hẳn.
    """
    orders = set(_case_result(order_id, merchant_id).order_ids)
    masker = masker_for(dataset(), merchant_id)
    rows = []
    for row in dataset().records("ops_tickets"):
        if row["merchant_id"] != merchant_id or row["order_id"] not in orders:
            continue
        out = {key: _plain(value) for key, value in masker.record(row).items()}
        for key in ("symptom", "latest_note"):
            if masker.leaks(out.get(key)):
                out[key] = "(đã ẩn vì có thông tin cá nhân)"
        rows.append(out)
    return sorted(rows, key=lambda r: (r["opened_at"] or "", r["ticket_id"]))


def code_name(code: str) -> str:
    """Tên tiếng Việt của mã lỗi; mã lạ giữ nguyên."""
    return context_for(dataset()).root_causes.get(code, {}).get("name_vi", code)


def ai_analysis(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Kết quả AI đọc trên UI, luôn trong phạm vi merchant và không gọi mạng."""
    from mra.ai.investigator import MODEL_SOURCES, analysis_for_order

    outcome = analysis_for_order(order_id, merchant_id)
    return {
        "source": outcome.source,
        "result": outcome.result if outcome.source in MODEL_SOURCES else None,
        "violations": outcome.violations,
        "round": outcome.round,
        "requested": list(outcome.requested),
        "added": list(outcome.added),
    }


def owner_summary(merchant_id: str) -> dict[str, Any] | None:
    """EXT-06: tóm tắt AI cho chủ shop đã qua kiểm tra; None thì UI dùng mẫu soạn sẵn."""
    from mra.ai.owner_summary import summary

    return summary(merchant_id)


# ---------------------------------------------------------------------------
# Hàng đợi ngoại lệ + 4 ô tiền (03 §5.3.4; UI-03, UI-04)
# ---------------------------------------------------------------------------
QUEUE_FILTERS = {
    "code": "primary_code",
    "owner_team": "owner_team",
    "priority": "priority",
    "aging_bucket": "aging_bucket",
}


def _queue_row(ctx: EvalContext, result: CaseResult, names: dict[str, str]) -> dict[str, Any]:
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
        "chargeback_deadline": _plain(followup.chargeback_deadline(ctx, result)),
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
        row = _queue_row(ctx, result, names)
        if all(row[QUEUE_FILTERS[k]] in _wanted(v) for k, v in filters.items()):
            rows.append(row)
    return rows


def merchant_kpis(merchant_id: str) -> dict[str, Any]:
    """KPI tại ngày chốt của cửa hàng đã kiểm tra."""
    require_merchant(merchant_id)
    ds = dataset()
    return analyze.merchant_kpis(ds, merchant_cases(context_for(ds), merchant_id), merchant_id)


def bank_signals(merchant_id: str) -> dict[str, Any]:
    """EXT-05: tín hiệu ngân hàng quan tâm + trạng thái đồng ý chia sẻ. Không gửi đi đâu."""
    require_merchant(merchant_id)
    ds = dataset()
    out = analyze.bank_signals(ds, merchant_cases(context_for(ds), merchant_id), merchant_id)
    out["consent_active"] = store().active_consent(merchant_id, PURPOSE_FINANCING) is not None
    return out


def channel_recommendations(merchant_id: str) -> list[dict[str, Any]]:
    """REC-01: gợi ý giữ/đổi/thêm/bỏ kênh của cửa hàng + thẻ VPBank (``recommend.channels``)."""
    require_merchant(merchant_id)
    ds = dataset()
    ctx = context_for(ds)
    cases = merchant_cases(ctx, merchant_id)
    by_channel = analyze.merchant_kpis(ds, cases, merchant_id)["by_channel"]
    facts: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"orders": 0, "methods": Counter(), "codes": Counter()}
    )
    for oid in ctx.merchant_orders(merchant_id):
        channel = facts[ctx.order(oid)["channel_code"]]
        channel["orders"] += 1
        for method in {p["method_code"] for p in ctx.links.payments_for_order(oid)}:
            channel["methods"][method] += 1
    for case in cases:
        facts[ctx.order(case.order_ids[0])["channel_code"]]["codes"][case.primary_code] += 1
    for code, channel in facts.items():
        channel["kpi"] = by_channel.get(code, {})
    return [{**rec, "merchant_id": merchant_id} for rec in channel_rules.recommend(dict(facts))]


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


def _source_ids(case_id: str) -> list[str]:
    case_row = store().case_row(case_id)
    return _loads(case_row["evidence_ids"]) if case_row else []


def approve(
    action_id: str,
    approver: str,
    merchant_id: str,
    decision: str = "approve",
    comment: str = "",
) -> dict[str, Any]:
    """Ghi quyết định duyệt/từ chối cho một đề xuất (không thực hiện gì ngoài hệ thống).

    Luật 03 §5.5 (``governance.approvals``): người duyệt 1 thuộc ``owner_team``; người duyệt 2 là
    chủ shop, kế toán trưởng hoặc kế toán dịch vụ, khác người 1 và khác người sửa nháp. Từ chối bắt
    buộc có ``comment`` (lý do). Sai luật →
    ``ApprovalError`` (một ``ValueError``) kèm lý do. Đủ người duyệt → ``ready_manual``
    ("sẵn sàng thực hiện thủ công ngoài hệ thống"). Mỗi quyết định ghi đúng một audit_event.
    ``comment`` được che tên người mua, số điện thoại, email trước khi lưu.
    """
    row = _require_action(action_id, merchant_id)
    comment = (comment or "").strip()
    if decision == "reject" and not comment:
        raise ApprovalError("Từ chối phải ghi lý do để người làm đề xuất biết cần sửa gì")
    kb = store()
    result = governance.check_decision(
        row, approver, merchant_id, decision, kb.approvals(action_id), _loads(row["makers"])
    )
    if comment:
        comment = masker_for(dataset(), merchant_id).comment(comment)
    event = kb.record_decision(
        action=row,
        approver=result.user.name,
        role=result.user.team,
        decision=decision,
        comment=comment,
        new_status=result.new_status,
        source_ids=_source_ids(row["case_id"]),
    )
    updated = kb.action(action_id)
    return {
        "action": _action_view(updated, kb.approvals(action_id)),
        "status": result.new_status,
        "step": result.step,
        "audit_event_id": event["event_id"],
    }


def eligible_approvers(
    action_id: str, merchant_id: str, *, teams: tuple[str, ...] | None = None
) -> list[str]:
    """Tên người được duyệt ở bước tiếp theo của đề xuất (rỗng nếu đề xuất đã chốt)."""
    row = _require_action(action_id, merchant_id)
    names = governance.eligible_approvers(
        row, merchant_id, store().approvals(action_id), _loads(row["makers"])
    )
    if teams is None:
        return names
    allowed = {u.name for u in governance.users_for(merchant_id) if u.team in teams}
    return [name for name in names if name in allowed]


def pending_actions(merchant_id: str) -> list[dict[str, Any]]:
    """Đề xuất của merchant đang chờ duyệt (``proposed``, ``approved_1``), theo thứ tự hàng đợi.

    Mỗi dòng gồm ca (mã chính, ưu tiên, đơn) và đề xuất (loại, người nhận, số tiền, số người đã
    duyệt trên số người cần, trạng thái). Đề xuất đã đủ người duyệt hoặc đã bị từ chối không có ở
    đây. Duyệt vẫn đi qua ``approve`` ở trang Chi tiết ca.
    """
    require_merchant(merchant_id)
    ctx = context_for(dataset())
    names = {code: row["name_vi"] for code, row in ctx.root_causes.items()}
    kb = store()
    rows = []
    for result in _current_cases(merchant_id):
        if not result.actions:
            continue
        synced = kb.sync_case(result)
        for action in result.actions:
            view = _action_view(synced[action.action_id], kb.approvals(action.action_id))
            if view["status"] not in OPEN_STATUSES:
                continue
            rows.append(
                {
                    "action_id": view["action_id"],
                    "case_id": result.case_id,
                    "order_id": result.order_ids[0],
                    "primary_code": result.primary_code,
                    "primary_name": names.get(result.primary_code, result.primary_code),
                    "priority": result.priority,
                    "type": view["type"],
                    "owner_team": view["owner_team"],
                    "recipient": view["recipient"],
                    "amount_vnd": view["amount_vnd"],
                    "changes_books": view["changes_books"],
                    "required_approvals": view["required_approvals"],
                    "approvals_done": sum(a["decision"] == "approve" for a in view["approvals"]),
                    "status": view["status"],
                }
            )
    return rows


def follow_up_cases(merchant_id: str) -> list[dict[str, Any]]:
    """Ca mà mọi đề xuất không bị từ chối đã đủ người duyệt (EXT-04), theo thứ tự hàng đợi.

    Gồm cả ca từng được duyệt mà lần nhập sau đã khớp (engine không còn đề xuất): ``da_dong``.
    ``follow_up.state``: ``dang_theo_doi`` (còn chờ tiền, có ``recheck_date``) hoặc ``da_dong``
    (engine không còn thấy tiền phải chờ). Chỉ suy ra để hiển thị, không ghi gì ngoài đồng bộ ca.
    """
    require_merchant(merchant_id)
    ctx = context_for(dataset())
    names = {code: row["name_vi"] for code, row in ctx.root_causes.items()}
    kb = store()
    cases = _current_cases(merchant_id)
    past = _past_statuses(merchant_id)
    rows = []
    for result in cases:
        if result.actions:
            statuses = {k: row["status"] for k, row in kb.sync_case(result).items()}
        else:
            statuses = past.get(result.case_id, {})
        state = followup.follow_up(result, statuses, ctx.as_of)
        if state is not None:
            rows.append({**_queue_row(ctx, result, names), "follow_up": _plain(state)})
    return rows


def edit_draft(action_id: str, editor: str, merchant_id: str, draft_text: str) -> dict[str, Any]:
    """Lưu nháp đã sửa; người sửa thành maker (không được duyệt đề xuất này).

    Phiếu duyệt trước đó hết hiệu lực, đề xuất quay về ``proposed``; ghi một audit_event
    ``draft_edited``. Người sửa phải có trong ``config/users.yaml`` của merchant.
    """
    row = _require_action(action_id, merchant_id)
    if row["status"] not in OPEN_STATUSES:
        raise ApprovalError(f"Đề xuất đã ở trạng thái {row['status']}, không sửa nháp được")
    text = (draft_text or "").strip()
    if not text:
        raise ApprovalError("Nháp không được để trống")
    user = governance.require_user(editor, merchant_id)
    kb = store()
    event = kb.edit_draft(
        action=row,
        editor=user.name,
        role=user.team,
        draft_text=text,
        source_ids=_source_ids(row["case_id"]),
    )
    updated = kb.action(action_id)
    return {
        "action": _action_view(updated, kb.approvals(action_id)),
        "status": event["status"],
        "audit_event_id": event["event_id"],
    }


def audit_log(
    merchant_id: str,
    case_id: str | None = None,
    actor: str | None = None,
    event: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict[str, Any]]:
    """Nhật ký audit của merchant; lọc theo ca, người, việc, ngày (``YYYY-MM-DD``)."""
    require_merchant(merchant_id)
    if case_id is not None:
        row = store().case_row(case_id)
        if row is None or row["merchant_id"] != merchant_id:
            raise ScopeError(f"Ca {case_id} không thuộc merchant {merchant_id}")
    return store().audit_events(
        merchant_id, case_id, actor=actor, event=event, date_from=date_from, date_to=date_to
    )


# ---------------------------------------------------------------------------
# Đồng ý của merchant + doanh thu đã xác minh (ĐỀ tr.4 §6.4, tr.11)
# ---------------------------------------------------------------------------
def record_consent(merchant_id: str, by: str, purpose: str = PURPOSE_FINANCING) -> dict[str, Any]:
    """Ghi đồng ý của merchant (chủ shop) cho một mục đích; kèm 1 audit_event."""
    require_merchant(merchant_id)
    return _plain(consent_rules.record(store(), merchant_id, by, purpose))


def revoke_consent(merchant_id: str, consent_id: int, by: str) -> dict[str, Any]:
    """Thu hồi đồng ý; kèm 1 audit_event. Đồng ý của merchant khác → ``ScopeError``."""
    require_merchant(merchant_id)
    try:
        return _plain(consent_rules.revoke(store(), merchant_id, consent_id, by))
    except LookupError as exc:
        raise ScopeError(str(exc)) from None


def consents(merchant_id: str) -> list[dict[str, Any]]:
    """Lịch sử đồng ý của merchant (cả bản đã thu hồi)."""
    require_merchant(merchant_id)
    return [{**row, "active": row["revoked_at"] is None} for row in store().consents(merchant_id)]


def verified_revenue_share(
    merchant_id: str,
    requested_by: str = "RM ngân hàng (mô phỏng)",
    purpose: str = PURPOSE_FINANCING,
    role: str = "bank_rm",
    *,
    owner_consent_id: int | None = None,
) -> dict[str, Any]:
    """Bản tóm tắt doanh thu đã xác minh, CHỈ khi merchant đã đồng ý cho đúng mục đích.

    Chưa đồng ý hoặc đã thu hồi → ``ConsentError``. Không gửi đi đâu; mỗi lần lấy ghi 1 audit_event.
    """
    require_merchant(merchant_id)
    who = (requested_by or "").strip()
    if not who:
        raise ValueError("Cần ghi người yêu cầu")
    kb = store()
    grant = consent_rules.require(kb, merchant_id, purpose)
    if owner_consent_id is not None:
        user = governance.require_user(who, merchant_id)
        if user.team not in consent_rules.GRANTOR_TEAMS or grant["consent_id"] != owner_consent_id:
            raise ConsentError("Chỉ chủ shop có thể chuẩn bị gói với quyền hiện tại")
        role, who = user.team, user.name
    summary = consent_rules.verified_revenue(context_for(dataset()), merchant_id)
    try:
        event_id = kb.log_event(
            merchant_id=merchant_id,
            actor=who,
            role=role,
            event="verified_revenue_shared",
            source_ids=[f"consent:{grant['consent_id']}"],
            after={"verified_net_vnd": summary["verified_net_vnd"], "purpose": purpose},
            comment="Chỉ tạo bản tóm tắt cục bộ, không gửi đi đâu.",
            active_consent_id=grant["consent_id"],
        )
    except PermissionError as exc:
        raise ConsentError("Đồng ý không còn hiệu lực") from exc
    return {
        **summary,
        "purpose": purpose,
        "consent_id": grant["consent_id"],
        "audit_event_id": event_id,
    }


# ---------------------------------------------------------------------------
# Đường đi của tiền (dải trên trang chi tiết ca)
# ---------------------------------------------------------------------------
def money_path(order_id: str, merchant_id: str) -> dict[str, Any]:
    """Đơn → Thu tiền/COD → Settlement → Sao kê → Sổ của một đơn (không có PII).

    Đơn chờ chuyển khoản chưa gắn được báo có có thêm ``bank_candidates``: các dòng báo có cùng
    merchant, đúng số khách phải trả, trong cửa sổ ``transfer_window`` (TRANSFER_UNMATCHED).
    ``shared`` = dòng đó cũng là ứng viên của đơn khác, nên cần người chọn.
    """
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
    match = transfer_matches(ctx).get(order_id)
    candidates = []
    window = None
    if match is not None:
        window = {"start": _plain(match.window_start), "end": _plain(match.window_end)}
        for line_id in match.candidates:
            line = links.bank_lines[line_id]
            candidates.append(
                {
                    "statement_line_id": line_id,
                    "booking_date": _plain(line["booking_date"]),
                    "amount_vnd": line["amount_vnd"],
                    "shared": line_id in match.shared,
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
        "bank_candidates": candidates,
        "transfer_window": window,
        "books": books,
        "expected_net_vnd": fc.contractual_net_vnd,
        "expected_payout_date": _plain(fc.expected_payout_date),
        "grace_end_date": _plain(fc.grace_end_date),
        "received_vnd": links.received_for_order(order_id),
    }
