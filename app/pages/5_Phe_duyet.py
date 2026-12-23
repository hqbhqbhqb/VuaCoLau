"""Hàng đợi phê duyệt và theo dõi sau duyệt. Quyết định chỉ ghi ở Chi tiết ca."""

import streamlit as st
from overview import render_workspace
from session import TEAMS, require_scope

from mra import api, config
from mra.fmt import action_type, vnd
from mra.followup import deadline_text

st.set_page_config(
    page_title="Phê duyệt · MRA", layout="wide", initial_sidebar_state="collapsed"
)
scope = require_scope(approval=True)
merchant = scope.merchant_id
queue = api.exception_queue(merchant, include_in_transit=True)
deadlines = {r["case_id"]: r["chargeback_deadline"] for r in queue}
orders = {r["case_id"]: r["order_ids"] for r in queue}  # một ca có thể gồm hai đơn


def case_header(row: dict) -> dict:
    """Chỉ gửi thông tin của ca sau khi lọc theo phiên, không gửi cả hàng đợi."""
    deadline = row.get("chargeback_deadline") or deadlines.get(row["case_id"])
    return {
        "case_id": row["case_id"],
        "order_ids": orders.get(row["case_id"], [row["order_id"]]),
        "order_id": row["order_id"],
        "primary_code": row["primary_code"],
        "primary_name": row["primary_name"],
        "priority": row["priority"],
        "deadline": deadline_text(deadline) if deadline else "",
        "urgent": bool(deadline and deadline["level"] in ("passed", "soon")),
        "actions": [],
    }


# Giữ thứ tự của engine. Số tiền và quyền duyệt thuộc từng đề xuất, không cộng theo ca.
pending = {}
for row in api.pending_actions(merchant):
    if not scope.sees_pending(row):
        continue
    key = row["case_id"]
    if key not in pending:
        pending[key] = {**case_header(row), "state": "pending"}
    eligible = api.eligible_approvers(row["action_id"], merchant, teams=scope.approval_teams)
    pending[key]["actions"].append({
        "action_id": row["action_id"],
        "label": action_type(row["type"]),
        "type": row["type"],
        "recipient": row["recipient"].replace(
            f"Khách hàng của đơn {row['order_id']}", "Khách hàng"
        ),
        "team": TEAMS.get(row["owner_team"], row["owner_team"]),
        "amount": vnd(row["amount_vnd"]),
        "books": row["changes_books"],
        "done": row["approvals_done"],
        "required": row["required_approvals"],
        "eligible": bool(eligible),
    })

cases = list(pending.values())
for row in api.follow_up_cases(merchant):
    if scope.role == "approver" and row["owner_team"] != scope.team:
        continue
    follow = row["follow_up"]
    cases.append({
        **case_header(row),
        "state": follow["state"],
        "team": TEAMS.get(row["owner_team"], row["owner_team"]),
        "recheck": follow["recheck_date"],
        "exposure": vnd(row["exposure_vnd"], signed=True),
    })

render_workspace(
    scope,
    cases,
    screen="approval",
    team=TEAMS.get(scope.team) if scope.team else None,
    filters=st.session_state.get("approval_filters", {}),
    summary={
        "merchant_id": merchant,
        "as_of": config.AS_OF.isoformat(),
        "exception_count": (
            None if scope.role == "approver" else sum(r["is_exception"] for r in queue)
        ),
    },
)
