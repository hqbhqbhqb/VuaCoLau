"""UI-06 · Nhật ký chỉ đọc theo cửa hàng và vai trò."""

import streamlit as st
from overview import render_workspace
from permissions_ui import audit_data
from session import require_scope

from mra import api, config

st.set_page_config(
    page_title="Nhật ký hoạt động · MRA", layout="wide", initial_sidebar_state="collapsed"
)
scope = require_scope(overview=True)
merchant = scope.merchant_id
queue = api.exception_queue(merchant, include_in_transit=True)
events, links = audit_data(scope, queue)
render_workspace(
    scope,
    links,
    screen="audit",
    events=events,
    summary={
        "merchant_id": merchant,
        "as_of": config.AS_OF.isoformat(),
        "exception_count": sum(row["is_exception"] for row in queue),
    },
)
