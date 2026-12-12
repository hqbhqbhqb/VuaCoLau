"""DEV-03: lịch ngày làm việc. Số kỳ vọng lấy từ brief DEV-03 và Phụ lục A của đề."""

from datetime import UTC, date, datetime, timedelta

import pytest

from mra import config
from mra.calendar import (
    add_business_days,
    base_date,
    days_overdue,
    grace_end,
    is_business_day,
    is_overdue,
    next_business_day,
)

VN = config.TZINFO


def vn(y, m, d, hh=0, mm=0, ss=0):
    return datetime(y, m, d, hh, mm, ss, tzinfo=VN)


def test_holiday_0209_is_not_business_day():
    assert not is_business_day(date(2026, 9, 2))  # Thứ Tư, nghỉ lễ
    assert is_business_day(date(2026, 9, 3))
    assert next_business_day(date(2026, 9, 1)) == date(2026, 9, 3)


def test_weekend_is_not_business_day():
    assert not is_business_day(date(2026, 11, 21))  # Thứ Bảy
    assert not is_business_day(date(2026, 11, 22))  # Chủ Nhật
    assert next_business_day(date(2026, 11, 20)) == date(2026, 11, 23)


def test_saturday_after_cutoff_moves_to_monday():
    assert base_date(vn(2026, 11, 21, 18, 58), 17) == date(2026, 11, 23)


def test_saturday_before_cutoff_still_moves_to_monday():
    assert base_date(vn(2026, 11, 21, 9, 0), 17) == date(2026, 11, 23)


def test_exactly_cutoff_moves_to_next_business_day():
    assert base_date(vn(2026, 9, 30, 17, 0, 0), 17) == date(2026, 10, 1)


def test_one_second_before_cutoff_keeps_the_day():
    assert base_date(vn(2026, 9, 30, 16, 59, 59), 17) == date(2026, 9, 30)


def test_friday_after_cutoff_moves_over_weekend():
    assert base_date(vn(2026, 9, 4, 17, 30), 17) == date(2026, 9, 7)


def test_order_on_holiday_starts_next_business_day():
    assert base_date(vn(2026, 9, 2, 10, 0), 24) == date(2026, 9, 3)


def test_cutoff_24_never_pushes_a_business_day():
    assert base_date(vn(2026, 9, 30, 23, 59, 59), 24) == date(2026, 9, 30)


def test_base_date_uses_vietnam_time():
    utc_evening = datetime(2026, 9, 29, 17, 30, tzinfo=UTC)  # = 30/09 00:30 giờ VN
    assert base_date(utc_evening, 17) == date(2026, 9, 30)
    assert base_date(datetime(2026, 9, 30, 16, 0), 17) == date(2026, 9, 30)  # không múi giờ = VN


def test_add_business_days_skips_holiday_and_weekends():
    assert add_business_days(date(2026, 9, 3), 7) == date(2026, 9, 14)


def test_add_business_days_to_as_of():
    assert add_business_days(date(2026, 11, 23), 7) == date(2026, 12, 2)


def test_add_zero_business_days_keeps_day():
    assert add_business_days(date(2026, 12, 1), 0) == date(2026, 12, 1)
    with pytest.raises(ValueError):
        add_business_days(date(2026, 12, 1), -1)


def test_grace_end_next_business_day():
    assert grace_end(date(2026, 9, 14)) == date(2026, 9, 15)


def test_grace_end_over_weekend():
    assert grace_end(date(2026, 12, 4)) == date(2026, 12, 7)


def test_overdue_only_after_grace_end():
    assert not is_overdue(date(2026, 12, 2))  # đúng ngày hết ân hạn: chưa quá hạn
    assert is_overdue(date(2026, 12, 1))
    assert not is_overdue(None)
    assert days_overdue(date(2026, 9, 15)) == 78
    assert days_overdue(date(2026, 12, 3)) == 0
    assert days_overdue(date(2026, 12, 2) - timedelta(days=1)) == 1
