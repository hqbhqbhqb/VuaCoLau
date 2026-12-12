"""Cấu hình pytest dùng chung.

- Test không bao giờ gọi mạng: ép ``AI_MODE=off`` trước khi import ``mra``.
- Marker ``data`` / ``oracle``: test cần ``data/work/revenue_assurance.sqlite``
  sẽ tự skip khi máy chưa chạy ``make setup`` (CI không có dataset).
- Fixture ``db_path``: đường dẫn SQLite gốc (chỉ đọc), skip nếu thiếu.
"""

from __future__ import annotations

import os

os.environ["AI_MODE"] = "off"

import pytest  # noqa: E402

from mra import config as mra_config  # noqa: E402

DATA_MARKERS = ("data", "oracle")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", "data: cần data/work/revenue_assurance.sqlite; tự skip khi thiếu dữ liệu"
    )
    config.addinivalue_line(
        "markers", "oracle: so engine với kỳ vọng của QA trong tests/oracle; skip khi thiếu dữ liệu"
    )


def _missing_data_reason() -> str | None:
    if mra_config.DB_PATH.is_file():
        return None
    return f"Thiếu dữ liệu {mra_config.DB_PATH} — chạy: make setup ZIP=\"<file ZIP chính thức>\""


def pytest_runtest_setup(item: pytest.Item) -> None:
    if any(item.get_closest_marker(name) for name in DATA_MARKERS):
        reason = _missing_data_reason()
        if reason:
            pytest.skip(reason)


@pytest.fixture(scope="session")
def db_path():
    reason = _missing_data_reason()
    if reason:
        pytest.skip(reason)
    return mra_config.DB_PATH
