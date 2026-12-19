"""Phê duyệt (DEV-14): đề xuất của merchant đang chờ duyệt.

- Merchant lấy từ phiên làm việc đã chọn ở Home.
- Mỗi đề xuất một khung: ca, việc, người nhận, số tiền, số người đã duyệt trên số người cần.
- Nút "Xem và duyệt" mở trang Chi tiết ca của đơn. Duyệt chỉ làm ở đó, qua ``api.approve``.
- Mục "Đang theo dõi" (EXT-04): ca đã đủ người duyệt, ngày kiểm lại, hạn khiếu nại tranh chấp thẻ.
- Mọi dữ liệu lấy qua ``mra.api`` kèm ``merchant_id``; trang không đọc SQLite trực tiếp.
"""

from __future__ import annotations

from datetime import date

import streamlit as st
from session import require_scope
from ui_style import style_scrollbars

from mra import api
from mra.fmt import action_type, dmy, vnd
from mra.followup import deadline_text
from mra.governance.approvals import team_label

st.set_page_config(page_title="Phê duyệt", layout="wide")
scope = require_scope()
style_scrollbars()
merchant_id = scope.merchant_id
st.title("Phê duyệt")


def _d(text: str) -> str:
    return dmy(date.fromisoformat(text))


if scope.role in ("owner", "accountant"):
    st.page_link("pages/6_Audit.py", label="Xem nhật ký hoạt động")

rows = [row for row in api.pending_actions(merchant_id) if scope.sees_pending(row)]
if not rows:
    st.success("Không có đề xuất nào đang chờ duyệt.")
else:
    waiting_second = sum(r["approvals_done"] > 0 for r in rows)
    st.caption(
        f"{len(rows)} đề xuất đang chờ, {waiting_second} đề xuất đã có người duyệt 1 và cần "
        "người thứ 2. Xếp theo hàng đợi: ưu tiên cao và số tiền lớn trước."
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
            f"đội {team_label(row['owner_team'])}"
        )
        right.page_link(
            "pages/3_Chi_tiet_ca.py",
            label="Xem và duyệt",
            query_params={"order": row["order_id"], "merchant": merchant_id},
        )

# EXT-04: ca đã duyệt xong vẫn theo dõi ở đây cho đến khi tiền về đủ.
followed = [
    row
    for row in api.follow_up_cases(merchant_id)
    if scope.role != "approver" or row["owner_team"] == scope.team
]
if followed:
    st.markdown("#### Theo dõi đến khi đóng")
    st.caption(
        "Ca đã đủ người duyệt. Ca còn mở cho đến khi tiền về đủ; đến ngày kiểm lại thì mở ca "
        "xem tiền đã về chưa."
    )
for row in followed:
    follow = row["follow_up"]
    with st.container(border=True):
        left, middle, right = st.columns([2, 6, 2])
        left.markdown(f"**{row['priority']}** · {row['order_id']}")
        left.caption(row["primary_name"])
        if follow["state"] == "da_dong":
            middle.markdown("**Đã đóng** · hệ thống không còn thấy lệch, không còn tiền phải chờ")
        else:
            middle.markdown(f"**Đang theo dõi** · kiểm lại ngày {_d(follow['recheck_date'])}")
            middle.caption(f"Chênh lệch còn chờ: {vnd(row['exposure_vnd'], signed=True)}")
        if cb := row["chargeback_deadline"]:
            middle.caption(deadline_text(cb))
        right.page_link(
            "pages/3_Chi_tiet_ca.py",
            label="Xem ca",
            query_params={"order": row["order_id"], "merchant": merchant_id},
        )

st.divider()
st.caption(
    "Hệ thống chỉ đề xuất. Đủ người duyệt thì người phụ trách làm thủ công ngoài hệ thống."
)
