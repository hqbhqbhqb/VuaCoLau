"""UI-03 · Tổng quan theo phiên của chủ shop hoặc kế toán."""

import streamlit as st
from overview import overview
from session import ROLES, require_scope, reset

from mra import api

st.set_page_config(page_title="Tổng quan · MRA", layout="wide", initial_sidebar_state="collapsed")
scope = require_scope(overview=True)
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
queue = api.exception_queue(merchant, include_in_transit=True)
event = overview(
    summary=api.merchant_overview(merchant),
    queue=queue,
    kpis=api.merchant_kpis(merchant),
    role=ROLES[scope.role],
    key=f"overview-{merchant}-{scope.role}",
    default=None,
)
if isinstance(event, dict):
    action = event.get("action")
    if action == "home":
        reset()
        st.switch_page("Home.py")
    if action == "approval":
        st.switch_page("pages/5_Phe_duyet.py")
    if action == "case":
        order = event.get("order")
        if any(order in row["order_ids"] for row in queue):
            st.switch_page(
                "pages/3_Chi_tiet_ca.py", query_params={"order": order, "merchant": merchant}
            )
        else:
            st.error("Ca này không có trong danh sách của cửa hàng.")
