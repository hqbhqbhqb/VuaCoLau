"""Nhật ký audit (UI-06): mọi quyết định, sửa nháp, đồng ý và chia sẻ của cửa hàng đang chọn.

Chỉ chủ shop và kế toán xem. Lọc theo đơn, người, việc. Dữ liệu lấy qua ``api.audit_log``.
"""

from __future__ import annotations

import streamlit as st
from session import require_scope

from mra import api

st.set_page_config(page_title="Nhật ký audit", layout="wide")
scope = require_scope()
if scope.role not in ("owner", "accountant"):
    st.warning("Nhật ký chỉ dành cho chủ shop và kế toán.")
    st.stop()
merchant_id = scope.merchant_id
st.title("Nhật ký audit")
st.caption("Ai làm gì, lúc nào, trạng thái trước → sau, dựa trên bản ghi nào. Chỉ đọc.")

events = api.audit_log(merchant_id)
if not events:
    st.info("Chưa có sự kiện nào. Duyệt, từ chối hoặc ghi đồng ý sẽ hiện ở đây.")
    st.stop()

queue = api.exception_queue(merchant_id, include_in_transit=True)
orders = {row["case_id"]: row["order_id"] for row in queue}


def order_of(case_id: str | None) -> str:
    return orders.get(case_id, case_id or "—")


col1, col2, col3 = st.columns(3)
case_pick = col1.selectbox(
    "Ca", sorted({e["case_id"] for e in events if e["case_id"]}), index=None,
    format_func=order_of, placeholder="Tất cả",
)
actor_pick = col2.selectbox(
    "Người", sorted({e["actor"] for e in events}), index=None, placeholder="Tất cả"
)
event_pick = col3.selectbox(
    "Việc", sorted({e["event"] for e in events}), index=None, placeholder="Tất cả"
)
if case_pick or actor_pick or event_pick:
    events = api.audit_log(merchant_id, case_pick, actor=actor_pick, event=event_pick)

st.dataframe(
    [
        {
            "Thời điểm": e["ts"],
            "Ca": order_of(e["case_id"]),
            "Người": e["actor"],
            "Vai trò": e["role"],
            "Việc": e["event"],
            "Trước → sau": f"{(e['before'] or {}).get('status', '—')} → "
            f"{(e['after'] or {}).get('status', '—')}",
            "Ghi chú": e.get("comment") or "",
            "Bản ghi nguồn": ", ".join(e["source_ids"] or []),
        }
        for e in events
    ],
    hide_index=True,
    width="stretch",
)
st.caption(f"{len(events)} sự kiện.")
