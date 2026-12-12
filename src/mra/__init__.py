"""mra — Merchant Revenue Assurance engine (Hack4Biz S1 Vòng 2, Topic 2).

Mọi số tiền và ngày do code tất định tính; AI chỉ giải thích và soạn đề xuất;
con người duyệt; hệ thống không thực thi tiền hay sổ.
"""

from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path

__version__ = "0.1.0"

_REPO_ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def commit_hash(short: bool = True) -> str:
    """Commit đang chạy (footer app, run_summary.json). Không có git thì trả "unknown"."""
    args = ["git", "rev-parse", "--short", "HEAD"] if short else ["git", "rev-parse", "HEAD"]
    try:
        out = subprocess.run(
            args, cwd=_REPO_ROOT, capture_output=True, text=True, timeout=5, check=True
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out.stdout.strip() or "unknown"
