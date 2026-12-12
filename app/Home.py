"""Trang chủ của app (DEV-01: khung "Hello" + footer commit hash).

UI-01 bổ sung chọn vai trò + merchant và khóa phạm vi merchant cho mọi trang.
App không truy vấn SQLite trực tiếp: mọi dữ liệu lấy qua ``mra.api`` kèm ``merchant_id``.
"""

from __future__ import annotations

import streamlit as st

from mra import __version__, commit_hash
from mra.config import AS_OF, ai_mode

st.set_page_config(page_title="Merchant Revenue Assurance Agent", layout="wide")

st.title("Merchant Revenue Assurance Agent")
st.write(
    "Mỗi đơn hàng lẽ ra phải nhận bao nhiêu tiền, vào ngày nào, và tiền đang ở đâu. "
    "Biết khi nào cần đòi tiền, khi nào phải trả tiền cho khách, và khi nào chỉ cần chờ."
)
st.info(
    "Hệ thống chỉ **đề xuất**. Mọi hành động cần người duyệt có tên; "
    "hệ thống không tự chuyển tiền hay sửa sổ."
)

st.divider()
st.caption(
    f"Commit `{commit_hash()}` · AI_MODE=`{ai_mode()}` · "
    f"Ngày chốt {AS_OF:%d/%m/%Y} · mra v{__version__}"
)
