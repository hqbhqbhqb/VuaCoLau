"""Đồng bộ thanh cuộn của các trang Streamlit thuần với giao diện trong iframe."""

from pathlib import Path

import streamlit as st


def style_scrollbars() -> None:
    css = (Path(__file__).with_name("welcome") / "scrollbars.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
