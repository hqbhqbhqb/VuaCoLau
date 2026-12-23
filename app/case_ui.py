"""Dữ liệu và quyết định của trang Chi tiết ca. Chỉ dùng API theo phiên hiện tại."""

from __future__ import annotations

import sqlite3
from secrets import token_urlsafe

from case_tips import case_tip
from session import TEAMS, Scope

from mra import api, config
from mra.ai.guardrails import matching_approvals
from mra.fmt import action_status, action_type, event_label, when
from mra.followup import deadline_text
from mra.governance.approvals import team_label

REQUESTS = {
    "bank_candidates": "Sao kê ứng viên", "cod_waybill": "Vận đơn COD",
    "refunds_chargebacks": "Hoàn tiền và tranh chấp", "ledger": "Sổ kế toán",
    "tickets": "Yêu cầu hỗ trợ",
}
STALE = "Đề xuất vừa thay đổi. Hãy xem lại nội dung và người duyệt trước khi quyết định."


def _proposal(scope: Scope, action: dict) -> dict:
    names = []
    if action["status"] in api.OPEN_STATUSES:
        names = api.eligible_approvers(
            action["action_id"], scope.merchant_id, teams=scope.approval_teams
        )
    return {
        **{k: action[k] for k in (
            "action_id", "amount_vnd", "recipient", "required_approvals", "changes_books",
            "type", "journal_lines", "draft_text", "makers", "status",
        )},
        "label": action_type(action["type"]),
        "status_label": action_status(action["status"]),
        "team": TEAMS.get(action["owner_team"], action["owner_team"]),
        "names": names,
        "done": sum(a["decision"] == "approve" for a in action["approvals"]),
        "history": [
            f"{event_label(a['decision'])}: {a['approver']} ({team_label(a['role'])}), "
            f"lúc {when(a['created_at'])}"
            for a in action["approvals"]
        ],
    }


def _history(scope: Scope, case: dict) -> list[dict]:
    rows = []
    for event in api.audit_log(scope.merchant_id, case["case_id"]):
        if scope.role == "approver" and event["role"] != scope.team:
            continue
        before = action_status((event["before"] or {}).get("status") or "—")
        after = action_status((event["after"] or {}).get("status") or "—")
        rows.append({
            "when": when(event["ts"]), "actor": event["actor"], "role": team_label(event["role"]),
            "label": event_label(event["event"]), "change": f"{before} → {after}",
            "sources": event["source_ids"], "proposal": event.get("action_id"),
        })
    return rows


def _analysis(order: str, merchant: str, actions: list[dict]) -> dict | None:
    analysis = api.ai_analysis(order, merchant)
    result = analysis["result"]
    if not result:
        return None
    summary, draft = result["owner_summary_vi"], result["proposed_action"]["draft_text_vi"]
    steps, questions = result["reasoning_steps"], result["questions_for_human"]
    # Chỉ hiện câu nêu số người duyệt khi số đó đúng với đề xuất của hệ thống.
    said = [summary, draft, *(s["text_vi"] for s in steps), *questions]
    shown = {text: matching_approvals(text, actions) for text in said}
    return {
        "name": api.code_name(result["primary_root_cause"]), "summary": shown[summary],
        "steps": [{**s, "text_vi": shown[s["text_vi"]] or "(câu đã ẩn)"} for s in steps],
        "questions": [shown[q] for q in questions if shown[q]],
        "draft": shown[draft], "hidden": any(shown[text] != text for text in said),
        "approvers": " · ".join(
            f"{action_type(a['type'])} {a['required_approvals']} người" for a in actions
        ),
        "review": result["status"] == "human_review", "mismatch": "G7" in analysis["violations"],
        "requested": [REQUESTS.get(k, k) for k in analysis["requested"]],
        "round": analysis["round"], "added": analysis["added"],
    }


def load_detail(scope: Scope, order: str, selected: str = "") -> dict:
    if not order:
        return {"error": "Nhập mã đơn để xem chứng từ và đề xuất xử lý."}
    merchant = scope.merchant_id
    try:
        case = api.case(order, merchant)
    except NotImplementedError:
        case = None
    if scope.role == "approver" and (
        not case or not scope.team or case["owner_team"] != scope.team
    ):
        raise api.ScopeError("Ca này không thuộc đội đang chọn.")
    path = api.money_path(order, merchant)
    if case is None:
        return {"path": path, "pending": True}
    actions = [_proposal(scope, a) for a in case["actions"]]
    actions.sort(key=lambda a: a["action_id"] != selected)
    tickets = [
        {**t, "team": TEAMS.get(t["assigned_team"], t["assigned_team"])}
        for t in api.case_tickets(order, merchant)
    ]
    deadline = case["chargeback_deadline"]
    return {
        "path": path,
        "case": {k: case[k] for k in (
            "case_id", "order_id", "primary_code", "primary_name", "secondary_codes",
            "priority", "days_overdue", "exposure_vnd", "in_transit_vnd", "is_exception",
            "follow_up", "next_check_date", "evidence_ids", "needs_review", "missing_evidence",
        )},
        "team": TEAMS.get(case["owner_team"], case["owner_team"]),
        "tip": case_tip(case), "actions": actions,
        "selected": selected if any(a["action_id"] == selected for a in actions) else "",
        "deadline": deadline_text(deadline) if deadline else "",
        "deadline_level": deadline["level"] if deadline else "",
        "deadline_days": config.CHARGEBACK_RESPONSE_DAYS,
        "analysis": _analysis(order, merchant, case["actions"]), "tickets": tickets,
        "duplicate_warning": (
            any(a["status"] in api.OPEN_STATUSES for a in actions)
            and any(t["status"] != "closed" for t in tickets)
        ),
        "history": _history(scope, case),
    }


def detail_session(scope: Scope, order: str, view: dict, state) -> dict:
    # Giữ đúng phiên bản đã hiển thị, không thay bằng kết quả đọc lại lúc gửi phiếu.
    current = state.get("detail_session")
    if not current or current["scope"] != scope or current["order"] != order:
        current = {
            "ticket": token_urlsafe(16), "scope": scope, "order": order,
            "actions": view.get("actions", []),
        }
        state["detail_session"] = current
    return current


def decide(scope: Scope, event: dict, state) -> dict | None:
    """Một lần gửi chỉ ghi một phiếu. API kiểm tra lại luật và ghi nhật ký."""
    session = state.get("detail_session")
    if not session or session["scope"] != scope or event.get("ticket") != session["ticket"]:
        return None
    state.pop("detail_session")
    action_id = event.get("proposal")
    previous = next((a for a in session["actions"] if a["action_id"] == action_id), None)
    op, name, note = event.get("decision"), event.get("name"), event.get("comment", "")
    try:
        if not previous or op not in ("approve", "reject") or not isinstance(note, str):
            raise ValueError("Quyết định không hợp lệ.")
        if op == "reject" and not note.strip():
            raise ValueError("Bạn cần ghi lý do từ chối.")
        case = api.case(session["order"], scope.merchant_id)
        action = next((a for a in case["actions"] if a["action_id"] == action_id), None)
        if not action or _proposal(scope, action) != previous:
            raise ValueError(STALE)
        if name not in previous["names"]:
            raise ValueError("Người được chọn không có quyền duyệt bước này.")
        api.approve(action_id, name, scope.merchant_id, decision=op, comment=note.strip())
    except (ValueError, RuntimeError, api.ScopeError) as exc:
        return {"error": True, "text": str(exc)}
    except sqlite3.Error:
        return {"error": True, "text": "Chưa lưu được quyết định. Hãy xem lại đề xuất rồi thử lại."}
    return {"error": False, "text": event_label(op) + " · " + previous["label"]}
