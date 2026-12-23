"""Định dạng hiển thị (tiền VND kiểu Việt Nam, ngày dd/mm/yyyy). Không dùng float."""

from __future__ import annotations

from datetime import date, datetime

# Tên việc của đề xuất bằng lời thường, cho chủ shop (ActionType trong mra.types).
ACTION_TYPE_VI = {
    "claim": "Đòi tiền",
    "refund": "Hoàn tiền cho khách",
    "book_correction": "Điều chỉnh sổ",
    "wait": "Chờ",
    "investigate": "Kiểm tra",
    "collect": "Thu thêm",
}

# Trạng thái đề xuất (ActionStatus), cùng cách gọi với trang Nhật ký (privacy-model.js).
ACTION_STATUS_VI = {
    "proposed": "Chờ duyệt",
    "approved_1": "Đã duyệt lần một",
    "approved": "Đã duyệt",
    "rejected": "Đã từ chối",
    "ready_manual": "Sẵn sàng xử lý thủ công",
}

# Việc trong nhật ký của ca, cùng cách gọi với trang Nhật ký (privacy-model.js).
EVENT_VI = {
    "approve": "Đã duyệt đề xuất",
    "reject": "Đã từ chối đề xuất",
    "draft_edited": "Đã chỉnh sửa bản nháp",
    "action_reset": "Đã đặt lại đề xuất",
    "action_withdrawn": "Đã rút đề xuất",
}


# Trạng thái đơn và lần thu tiền trong dữ liệu nguồn.
SOURCE_STATUS_VI = {
    "cancelled": "đã hủy",
    "delivered": "đã giao",
    "in_transit": "đang giao",
    "returned": "đã trả hàng",
    "collected_by_carrier": "hãng vận chuyển đã thu",
    "failed": "thất bại",
    "held": "đang bị giữ",
    "partial": "thu một phần",
    "pending": "đang chờ",
    "success": "thành công",
}


def vnd(amount: int | None, signed: bool = False, unit: str = " đ") -> str:
    """``418460`` → ``"418.460 đ"``; ``signed=True`` thêm dấu ``+`` cho số dương."""
    if amount is None:
        return "—"
    sign = "-" if amount < 0 else ("+" if signed and amount > 0 else "")
    return f"{sign}{abs(int(amount)):,}".replace(",", ".") + unit


def dmy(value: date | datetime | None) -> str:
    """Ngày ``dd/mm/yyyy``; ``None`` → ``—``."""
    if value is None:
        return "—"
    return value.strftime("%d/%m/%Y")


def action_type(code: str) -> str:
    """``"claim"`` → ``"Đòi tiền"``; mã lạ giữ nguyên."""
    return ACTION_TYPE_VI.get(code, code)


def action_status(code: str) -> str:
    """``"proposed"`` → ``"Chờ duyệt"``; mã lạ giữ nguyên."""
    return ACTION_STATUS_VI.get(code, code)


def source_status(code: str) -> str:
    """``"delivered"`` → ``"đã giao"``; mã lạ giữ nguyên."""
    return SOURCE_STATUS_VI.get(code, code)


def event_label(code: str) -> str:
    """``"approve"`` → ``"Đã duyệt đề xuất"``; mã lạ giữ nguyên."""
    return EVENT_VI.get(code, code)


def when(ts: str) -> str:
    """``"2026-12-22T22:55:20+07:00"`` → ``"22:55 22/12/2026"``."""
    return datetime.fromisoformat(ts).strftime("%H:%M %d/%m/%Y")
