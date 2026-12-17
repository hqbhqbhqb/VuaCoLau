"""UI-05 · Hiệu quả kênh bán hàng và tư vấn phương án thanh toán."""

import streamlit as st
from channel_advice import recommendations
from overview import render_workspace
from session import require_scope

from mra import api

st.set_page_config(
    page_title="Kênh thanh toán · MRA", layout="wide", initial_sidebar_state="collapsed"
)
scope = require_scope(overview=True)
merchant = scope.merchant_id
kpis = api.merchant_kpis(merchant)
exception_count = kpis["overall"]["unresolved_cases"]["value"]
render_workspace(
    scope,
    [],  # Thanh điều hướng chỉ cần số ca, trang này không mở từng đơn.
    screen="channels",
    summary={"merchant_id": merchant, "as_of": kpis["as_of"], "exception_count": exception_count},
    channels=kpis["by_channel"],
    advice=recommendations(merchant, kpis["by_channel"]),
)
