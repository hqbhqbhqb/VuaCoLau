"""UI-06 · Quyền chia sẻ doanh thu đã xác minh cho mục đích đánh giá hạn mức."""

import streamlit as st
from overview import render_workspace
from permissions_ui import consent_view, handle_permission
from session import require_scope

from mra import api, config

st.set_page_config(
    page_title="Quyền chia sẻ · MRA", layout="wide", initial_sidebar_state="collapsed"
)
scope = require_scope(overview=True)
merchant = scope.merchant_id
event = render_workspace(
    scope,
    [],
    screen="consent",
    summary={
        "merchant_id": merchant,
        "as_of": config.AS_OF.isoformat(),
        "exception_count": len(api.exception_queue(merchant)),
    },
    permission=consent_view(scope, st.session_state),
)
if event and handle_permission(scope, event, st.session_state):
    st.rerun()
