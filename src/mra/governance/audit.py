"""Nhật ký audit nối nguồn (03 §5.5; ĐỀ tr.4 §6.4): mỗi bước ghi đúng một ``audit_event``.

Một sự kiện gồm: thời điểm (``ts``), merchant, người (``actor``), vai trò (``role``), việc
(``event``), ca (``case_id``), đề xuất (``action_id``), bản ghi nguồn (``source_ids``: bằng chứng
của ca như PAY-/STL-/BNK-…, hoặc ``consent:<id>``), trạng thái trước/sau và ghi chú.

Các việc được ghi (``EVENTS``); ``problems`` liệt kê trường còn thiếu của một sự kiện để test và
trang Audit kiểm.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

# Việc → mô tả ngắn (hiển thị trên trang Audit).
EVENTS: dict[str, str] = {
    "approve": "duyệt đề xuất",
    "reject": "từ chối đề xuất",
    "draft_edited": "sửa nháp (người sửa thành maker, không được duyệt)",
    "action_reset": "đề xuất đổi sau khi tính lại; phiếu duyệt cũ hết hiệu lực",
    "action_withdrawn": "đề xuất không còn sau khi tính lại",
    "consent_granted": "merchant đồng ý chia sẻ doanh thu đã xác minh",
    "consent_revoked": "merchant thu hồi đồng ý",
    "verified_revenue_shared": "chuẩn bị gói doanh thu đã xác minh (mô phỏng, không gửi đi)",
}
# Việc gắn với một đề xuất: bắt buộc có ca, đề xuất, bản ghi nguồn và trạng thái trước/sau.
ACTION_EVENTS = frozenset({"approve", "reject", "draft_edited", "action_reset"})
CONSENT_EVENTS = frozenset({"consent_granted", "consent_revoked", "verified_revenue_shared"})


def problems(event: Mapping[str, Any]) -> list[str]:
    """Các thiếu sót của một audit_event (danh sách rỗng = đủ trường)."""
    out = []
    for key in ("ts", "merchant_id", "actor", "role", "event"):
        if not event.get(key):
            out.append(f"thiếu {key}")
    name = event.get("event")
    if name not in EVENTS:
        out.append(f"việc lạ: {name!r}")
    if name in ACTION_EVENTS:
        for key in ("case_id", "action_id"):
            if not event.get(key):
                out.append(f"thiếu {key}")
        if not event.get("source_ids"):
            out.append("thiếu bản ghi nguồn (source_ids)")
        for key in ("before", "after"):
            value = event.get(key)
            if not isinstance(value, Mapping) or "status" not in value:
                out.append(f"thiếu trạng thái {key}")
    if name in CONSENT_EVENTS and not any(
        str(i).startswith("consent:") for i in event.get("source_ids") or ()
    ):
        out.append("thiếu mã đồng ý (consent:<id>)")
    return out
