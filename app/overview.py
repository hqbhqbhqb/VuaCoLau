"""Khai báo component trong module có tên ổn định cho Streamlit."""

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from session import ROLES, Scope, reset

overview = components.declare_component(
    "mra_overview", path=str(Path(__file__).with_name("welcome"))
)


def render_workspace(scope: Scope, queue: list[dict], *, screen: str, **props) -> dict | None:
    """Khung chung cho các trang của chủ shop và kế toán."""
    merchant = scope.merchant_id
    st.markdown(
        """<style>
        [data-testid="stSidebar"], [data-testid="stHeader"],
        [data-testid="stSidebarCollapsedControl"], footer {display:none}
        .block-container {max-width:none!important; padding:0!important}
        [data-testid="stVerticalBlock"] {gap:0!important}
        iframe[title$="mra_overview"] {display:block; height:100vh; height:100dvh; border:none}
        </style>""",
        unsafe_allow_html=True,
    )
    event = overview(
        screen=screen,
        queue=queue,
        role=ROLES[scope.role],
        key=f"{screen}-{merchant}-{scope.role}",
        default=None,
        **props,
    )
    if not isinstance(event, dict):
        return
    action = event.get("action")
    if action == "home":
        reset()
        st.switch_page("Home.py")
    if action == "approval":
        st.switch_page("pages/5_Phe_duyet.py")
    if action == "audit" and screen != "audit":
        st.switch_page("pages/6_Audit.py")
    if action == "case":
        order = event.get("order")
        if not any(order in row["order_ids"] for row in queue):
            st.error("Ca này không có trong danh sách của cửa hàng.")
            return
        params = {"order": order, "merchant": merchant}
        if screen == "audit":
            params["source"] = "audit"
        if screen == "queue":
            params["source"] = "queue"
            filters = event.get("filters")
            if isinstance(filters, dict):
                st.session_state["queue_filters"] = filters
        st.switch_page("pages/3_Chi_tiet_ca.py", query_params=params)
    if scope.role not in ("owner", "accountant"):
        return
    if action == "consent" and screen != "consent":
        st.switch_page("pages/7_Dong_y.py")
    if action == "channels" and screen != "channels":
        st.switch_page("pages/4_Kenh.py")
    if action == "queue":
        group = event.get("group")
        filters = (
            {"group": group, "transit": group == "P5"}
            if group in ("P1", "P2", "P3", "P4", "P5")
            else {}
        )
        st.session_state["queue_filters"] = filters
        st.switch_page("pages/2_Ngoai_le.py")
    if action in ("overview", "report"):
        st.session_state["open_report"] = action == "report"
        st.switch_page("pages/1_Tong_quan.py")
    if screen == "consent" and action == "permission":
        return event
