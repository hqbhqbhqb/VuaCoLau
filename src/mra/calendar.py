"""Lịch ngày làm việc theo Phụ lục A của đề (DEV-03). Không phụ thuộc pandas.

- Ngày làm việc: Thứ Hai–Thứ Sáu, trừ ngày nghỉ trong ``config.HOLIDAYS`` (02/09/2026).
- Ngày gốc: ngày của thời điểm (giờ Việt Nam); nếu không phải ngày làm việc hoặc giờ ≥ giờ chốt
  thì sang ngày làm việc kế tiếp.
- Ngày payout = ngày gốc + SLA ngày làm việc; hết ân hạn = ngày payout + 1 ngày làm việc.
- Quá hạn ⇔ ngày chốt (AS_OF) > ngày hết ân hạn.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import date, datetime, timedelta

from mra import config


def is_business_day(d: date, holidays: Collection[date] | None = None) -> bool:
    """Thứ Hai–Thứ Sáu và không phải ngày nghỉ."""
    holidays = config.HOLIDAYS if holidays is None else holidays
    return d.weekday() < 5 and d not in holidays


def next_business_day(d: date) -> date:
    """Ngày làm việc kế tiếp *sau* ``d`` (không tính chính ``d``)."""
    d = d + timedelta(days=1)
    while not is_business_day(d):
        d += timedelta(days=1)
    return d


def add_business_days(d: date, n: int) -> date:
    """Áp ``next_business_day`` ``n`` lần; ``n = 0`` giữ nguyên ``d`` (SLA 0 ngày)."""
    if n < 0:
        raise ValueError(f"Số ngày làm việc phải ≥ 0, nhận {n}")
    for _ in range(n):
        d = next_business_day(d)
    return d


def local_time(ts: datetime) -> datetime:
    """Đổi về giờ Việt Nam; datetime không có múi giờ được coi là giờ Việt Nam."""
    if ts.tzinfo is None:
        return ts.replace(tzinfo=config.TZINFO)
    return ts.astimezone(config.TZINFO)


def base_date(ts: datetime, cutoff_hour: int) -> date:
    """Ngày gốc để cộng SLA.

    Ngày không phải ngày làm việc, hoặc giờ ≥ giờ chốt (17:00:00 với giờ chốt 17), thì sang
    ngày làm việc kế tiếp. Giờ chốt 24 (tiền mặt) không bao giờ đẩy ngày vì giờ tối đa là 23.
    """
    local = local_time(ts)
    d = local.date()
    if not is_business_day(d) or local.hour >= cutoff_hour:
        d = next_business_day(d)
    return d


def grace_end(d: date, grace: int = config.GRACE_BUSINESS_DAYS) -> date:
    """Ngày hết ân hạn: ``d`` + ``grace`` ngày làm việc."""
    return add_business_days(d, grace)


def is_overdue(grace_end_date: date | None, as_of: date = config.AS_OF) -> bool:
    """Quá hạn ⇔ ngày chốt > ngày hết ân hạn (đúng ngày hết ân hạn thì chưa quá hạn)."""
    return grace_end_date is not None and as_of > grace_end_date


def days_overdue(grace_end_date: date | None, as_of: date = config.AS_OF) -> int:
    """Số ngày lịch đã quá hạn tính từ ngày hết ân hạn; chưa quá hạn → 0."""
    if not is_overdue(grace_end_date, as_of):
        return 0
    return (as_of - grace_end_date).days
