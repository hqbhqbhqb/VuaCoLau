"""Khai báo component trong module có tên ổn định cho Streamlit."""

from pathlib import Path

import streamlit.components.v1 as components

overview = components.declare_component(
    "mra_overview", path=str(Path(__file__).with_name("welcome"))
)
