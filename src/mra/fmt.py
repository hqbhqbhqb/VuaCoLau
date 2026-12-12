"""Định dạng hiển thị (tiền VND kiểu Việt Nam, ngày dd/mm/yyyy). Không dùng float."""

from __future__ import annotations

from datetime import date, datetime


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
