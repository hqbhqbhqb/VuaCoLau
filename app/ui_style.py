"""Đồng bộ thanh cuộn và kiểu chữ số của các trang Streamlit thuần với giao diện trong iframe."""

from pathlib import Path

import streamlit as st


def style_scrollbars() -> None:
    css = (Path(__file__).with_name("welcome") / "scrollbars.css").read_text(encoding="utf-8")
    # Màu và phông lấy từ .streamlit/config.toml; ở đây chỉ chỉnh tiêu đề và cột số.
    css += (
        "h1,h2,h3{letter-spacing:-.02em}"
        '[data-testid="stMetricValue"],table{font-variant-numeric:tabular-nums}'
    )
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
