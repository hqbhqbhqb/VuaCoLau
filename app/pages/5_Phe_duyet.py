"""Phê duyệt (DEV-14): đề xuất của merchant đang chờ duyệt.

- Merchant lấy từ ``st.session_state["merchant_id"]`` (UI-01 sẽ khóa phạm vi); chưa có thì chọn tạm.
- Mỗi đề xuất một khung: ca, việc, người nhận, số tiền, số người đã duyệt trên số người cần.
- Nút "Xem và duyệt" mở trang Chi tiết ca của đơn. Duyệt chỉ làm ở đó, qua ``api.approve``.
- Mọi dữ liệu lấy qua ``mra.api`` kèm ``merchant_id``; trang không đọc SQLite trực tiếp.
"""

from __future__ import annotations

import streamlit as st

from mra import api
from mra.fmt import action_type, vnd

st.set_page_config(page_title="Phê duyệt", layout="wide")
st.title("Phê duyệt")

merchant_id = st.session_state.get("merchant_id")
if not merchant_id:
    merchants = api.merchant_ids()
    default = merchants.index("MCH-018") if "MCH-018" in merchants else 0
    merchant_id = st.selectbox("Merchant (tạm, UI-01 sẽ khóa phạm vi)", merchants, index=default)
else:
    st.caption(f"Merchant: **{merchant_id}**")

rows = api.pending_actions(merchant_id)
if not rows:
    st.success("Không có đề xuất nào đang chờ duyệt.")
    st.stop()

waiting_second = sum(r["approvals_done"] > 0 for r in rows)
st.caption(
    f"{len(rows)} đề xuất đang chờ, {waiting_second} đề xuất đã có người duyệt 1 và cần người "
    "thứ 2. Xếp theo hàng đợi: ưu tiên cao và số tiền lớn trước."
)

for row in rows:
    with st.container(border=True):
        left, middle, right = st.columns([2, 6, 2])
        left.markdown(f"**{row['priority']}** · {row['order_id']}")
        left.caption(row["primary_name"])
        middle.markdown(
            f"**{action_type(row['type'])}** → {row['recipient']} · {vnd(row['amount_vnd'])}"
        )
        books = "đổi sổ" if row["changes_books"] else "không đổi sổ"
        middle.caption(
            f"Đã duyệt {row['approvals_done']}/{row['required_approvals']} · {books} · "
            f"đội {row['owner_team']}"
        )
        right.page_link(
            "pages/3_Chi_tiet_ca.py",
            label="Xem và duyệt",
            query_params={"order": row["order_id"], "merchant": merchant_id},
        )

st.divider()
st.caption(
    "Hệ thống chỉ đề xuất. Đủ người duyệt thì người phụ trách làm thủ công ngoài hệ thống."
)
