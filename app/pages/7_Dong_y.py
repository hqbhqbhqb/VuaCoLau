"""Đồng ý chia sẻ doanh thu đã xác minh (UI-06, ĐỀ tr.4 §6.4, tr.11).

- Chủ shop ghi đồng ý: tên, mục đích, thời điểm (``api.record_consent``); thu hồi được.
- Kế toán chỉ xem. Nút chia sẻ bị khóa khi chưa có đồng ý còn hiệu lực.
- "Chia sẻ" chỉ tạo bản tóm tắt cục bộ (``api.verified_revenue_share``), không gửi đi đâu; mỗi
  lần đều ghi audit. Cấp vốn từ số này là lộ trình, không thuộc MVP.
"""

from __future__ import annotations

import streamlit as st
from session import require_scope

from mra import api
from mra.fmt import vnd
from mra.governance.consent import PURPOSE_FINANCING, PURPOSES

st.set_page_config(page_title="Chia sẻ với ngân hàng", layout="wide")
scope = require_scope()
if scope.role not in ("owner", "accountant"):
    st.warning("Trang này chỉ dành cho chủ shop và kế toán.")
    st.stop()
merchant_id = scope.merchant_id
owner = f"Chủ shop {merchant_id}"  # tên mô phỏng trong config/users.yaml
st.title("Chia sẻ doanh thu đã xác minh với ngân hàng")
st.caption(
    "Doanh thu đã xác minh = tiền các đơn đã về đúng hợp đồng và khớp sổ. Ngân hàng chỉ thấy "
    "con số tổng, không thấy từng đơn hay thông tin khách. Bản demo không gửi dữ liệu đi đâu."
)

history = api.consents(merchant_id)
active = next((c for c in history if c["active"] and c["purpose"] == PURPOSE_FINANCING), None)

left, right = st.columns([3, 2])
with left:
    st.markdown("#### 1. Đồng ý của chủ shop")
    if active:
        st.success(f"Đang đồng ý · ghi bởi {active['granted_by']} lúc {active['granted_at']}")
        if scope.role == "owner" and st.button("Thu hồi đồng ý"):
            api.revoke_consent(merchant_id, active["consent_id"], owner)
            st.rerun()
    elif scope.role == "owner":
        with st.form("consent"):
            st.markdown(f"**Mục đích:** {PURPOSES[PURPOSE_FINANCING]}")
            st.text_input("Người đồng ý", owner, disabled=True)
            agree = st.checkbox(
                "Tôi đồng ý cho ngân hàng xem doanh thu đã xác minh của cửa hàng cho mục đích "
                "trên. Tôi có thể thu hồi bất cứ lúc nào."
            )
            if st.form_submit_button("Ghi đồng ý"):
                if not agree:
                    st.error("Hãy đánh dấu ô đồng ý trước.")
                else:
                    api.record_consent(merchant_id, owner)
                    st.rerun()
    else:
        st.info("Chưa có đồng ý. Chỉ chủ shop được ghi đồng ý.")

with right:
    st.markdown("#### 2. Chia sẻ cho ngân hàng")
    share = st.button("Tạo bản chia sẻ doanh thu", disabled=active is None, type="primary")
    if active is None:
        st.caption("Khóa vì chưa có đồng ý còn hiệu lực.")
    if share:
        try:
            summary = api.verified_revenue_share(merchant_id, requested_by=owner, role="chu_shop")
        except api.ConsentError as exc:
            st.error(str(exc))
        else:
            st.metric("Doanh thu đã xác minh", vnd(summary["verified_net_vnd"]))
            st.caption(f'{summary["verified_orders"]} đơn · {summary["definition"]}')

st.markdown("#### Lịch sử đồng ý")
if history:
    st.dataframe(
        [
            {
                "Mục đích": PURPOSES.get(c["purpose"], c["purpose"]),
                "Người đồng ý": c["granted_by"],
                "Lúc đồng ý": c["granted_at"],
                "Thu hồi lúc": c["revoked_at"] or "—",
                "Còn hiệu lực": "Có" if c["active"] else "Không",
            }
            for c in history
        ],
        hide_index=True,
        width="stretch",
    )
else:
    st.caption("Chưa có lần đồng ý nào.")
