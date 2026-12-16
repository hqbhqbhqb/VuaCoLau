"""UI-04 · Hàng đợi của chủ shop và kế toán, theo thứ tự ưu tiên của engine."""

import streamlit as st
from overview import render_workspace
from session import TEAMS, require_scope

from mra import api

st.set_page_config(
    page_title="Việc cần xử lý · MRA", layout="wide", initial_sidebar_state="collapsed"
)
scope = require_scope(overview=True)
merchant = scope.merchant_id
render_workspace(
    scope,
    api.exception_queue(merchant, include_in_transit=True),
    screen="queue",
    summary=api.merchant_overview(merchant),
    teams=TEAMS,
    filters=st.session_state.get("queue_filters", {}),
)
