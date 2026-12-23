"""Chi tiết ca · vào từ hàng đợi, nhật ký hoặc danh sách phê duyệt."""

import streamlit as st
from case_ui import decide, detail_session, load_detail
from overview import render_workspace
from session import require_scope

from mra import api, config

st.set_page_config(page_title="Chi tiết ca · MRA", layout="wide", initial_sidebar_state="collapsed")
scope = require_scope(approval=True)
merchant = scope.merchant_id
order = st.query_params.get("order", "").strip().upper()
back_pages = {
    "approval": "pages/5_Phe_duyet.py",
    "queue": "pages/2_Ngoai_le.py",
    "audit": "pages/6_Audit.py",
    "overview": "pages/1_Tong_quan.py",
}
source = st.query_params.get("source", "overview")
if scope.role == "approver":
    source = "approval"
elif source not in back_pages:
    source = "overview"
selected = st.query_params.get("proposal", "")
try:
    view = load_detail(scope, order, selected)
except api.ScopeError:
    view = {"error": "Không tìm thấy đơn trong phạm vi cửa hàng và vai trò hiện tại."}

session = detail_session(scope, order, view, st.session_state)
event = render_workspace(
    scope, [], screen="detail", detail_key=session["ticket"],
    detail=view, source=source, restricted=scope.role == "approver",
    notice=st.session_state.pop("detail_notice", None),
    summary={
        "merchant_id": merchant,
        "as_of": config.AS_OF.isoformat(),
        "exception_count": None if scope.role == "approver" else len(api.exception_queue(merchant)),
    },
)
if event:
    if event["action"] == "back":
        st.session_state.pop("detail_session", None)
        st.switch_page(back_pages[source])
    if event["action"] == "lookup" and isinstance(event.get("order"), str):
        target = event["order"].strip().upper()[:80]
        st.session_state.pop("detail_session", None)
        st.switch_page(
            "pages/3_Chi_tiet_ca.py",
            query_params={"merchant": merchant, "order": target, "source": source},
        )
    if event["action"] == "decision" and view.get("case"):
        notice = decide(scope, event, st.session_state)
        if notice:
            st.session_state["detail_notice"] = notice
            if isinstance(event.get("proposal"), str):
                st.query_params["proposal"] = event["proposal"]
            st.rerun()
