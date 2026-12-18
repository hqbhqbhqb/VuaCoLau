"""UI-01 · Mở phiên làm việc và điều hướng theo vai trò."""

from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from session import ROLES, TEAMS, reset, start
from ui_style import style_scrollbars

from mra import __version__, api, commit_hash
from mra.config import AS_OF, ai_mode
from mra.fmt import vnd

st.set_page_config(
    page_title="MRA · Đối soát doanh thu", layout="wide", initial_sidebar_state="collapsed"
)


def bank_summary(merchant: str) -> None:
    style_scrollbars()
    st.title("Doanh thu đã xác minh")
    st.caption(f"RM ngân hàng · {merchant} · Ngày chốt {AS_OF:%d/%m/%Y}")
    st.button("Đổi vai trò hoặc cửa hàng", on_click=reset)
    try:
        # API kiểm lại sự đồng ý và ghi audit mỗi lần xem. Không cache số liệu RM.
        summary = api.verified_revenue_share(merchant)
    except api.ConsentError:
        st.warning("Cửa hàng chưa đồng ý chia sẻ hoặc đã thu hồi sự đồng ý.")
        return
    st.metric("Doanh thu đã xác minh", vnd(summary["verified_net_vnd"]))
    st.caption(f'{summary["verified_orders"]} đơn · {summary["definition"]}')


st.markdown(
    """<style>
    [data-testid="stSidebar"], [data-testid="stHeader"],
    [data-testid="stSidebarCollapsedControl"], footer {display:none}
    </style>""",
    unsafe_allow_html=True,
)
scope = st.session_state.get("scope")
if scope and scope.role == "bank_rm":
    bank_summary(scope.merchant_id)
    st.stop()
if scope:
    reset()

try:
    merchants = api.merchant_ids()
except FileNotFoundError:
    merchants = []
if not merchants:
    st.error("Chưa có dữ liệu cửa hàng. Hãy chạy `make setup` theo README rồi tải lại trang.")
    st.stop()

st.markdown(
    """<style>
    .block-container {max-width:none!important; padding:0!important}
    [data-testid="stVerticalBlock"] {gap:0!important}
    iframe[title$="mra_welcome"] {display:block; height:100vh; height:100dvh; border:none}
    </style>""",
    unsafe_allow_html=True,
)
welcome = components.declare_component(
    "mra_welcome", path=str(Path(__file__).with_name("welcome"))
)
selection = welcome(
    merchants=merchants,
    roles=ROLES,
    teams=TEAMS,
    version=f"MRA v{__version__} · {commit_hash()} · AI_MODE={ai_mode()}",
    cutoff=f"Ngày chốt {AS_OF:%d/%m/%Y}",
    key="welcome",
    default=None,
)
if selection is not None:
    try:
        scope = start(selection)
    except ValueError as exc:
        st.markdown(
            "<style>iframe[title$='mra_welcome']{display:none}</style>",
            unsafe_allow_html=True,
        )
        st.error(str(exc))
        st.button("Chọn lại", on_click=reset)
        st.stop()
    if scope.role == "bank_rm":
        st.rerun()
    if scope.role == "approver":
        st.switch_page("pages/5_Phe_duyet.py")
    st.switch_page("pages/1_Tong_quan.py")
