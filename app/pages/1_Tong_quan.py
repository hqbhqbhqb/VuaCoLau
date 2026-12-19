"""UI-03 · Tổng quan theo phiên của chủ shop hoặc kế toán."""

import streamlit as st
from overview import render_workspace
from session import require_scope

from mra import api

st.set_page_config(page_title="Tổng quan · MRA", layout="wide", initial_sidebar_state="collapsed")
scope = require_scope(overview=True)
merchant = scope.merchant_id

render_workspace(
    scope,
    api.exception_queue(merchant, include_in_transit=True),
    screen="overview",
    summary=api.merchant_overview(merchant),
    kpis=api.merchant_kpis(merchant),
    bankSignals=api.bank_signals(merchant),
    ownerSummary=api.owner_summary(merchant),
    openReport=st.session_state.pop("open_report", False),
)
