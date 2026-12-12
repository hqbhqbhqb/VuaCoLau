"""Chạy toàn bộ đơn (DEV-12): forecast → luật → đúng 1 mã chính/đơn → ca + đề xuất → báo cáo.

``python -m mra.cli run --all --report reports/run_summary.json`` (``make pipeline``).

- ``run(ds)``: các ca (thứ tự hàng đợi), đơn ``UNCLASSIFIED`` kèm lý do, một ``OrderResult``/đơn.
- ``summarize(result, …)``: nội dung ``run_summary.json``. Chỉ có số tổng hợp và mã đơn/ca;
  không có tên người, số tài khoản hay chữ tự do lấy từ dữ liệu.
- ``write_order_csv``: ``reports/order_results.csv`` (bị ignore vì có dữ liệu từng đơn).
- Bảng ``cases``/``actions`` của ``results.sqlite``: ``Store.sync_cases`` (CLI gọi).

Quy ước:

- Exposure của đơn lấy từ ``CaseResult.order_exposures`` (ca nhiều đơn như ORDER_MAPPING_ERROR:
  B 0, A + phải trả), nên tổng theo đơn bằng tổng theo ca.
- ``required_approvals`` của đơn = số người duyệt lớn nhất trong các đề xuất của ca;
  0 = ca không có đề xuất (NONE, IN_TRANSIT).
- Các nhóm ``by_priority`` (nhóm ưu tiên P1–P6), ``by_loss_stage``, ``by_owner_team``,
  ``by_aging_bucket`` chỉ tính đơn đã phân loại; đơn ``UNCLASSIFIED`` ghi riêng (mục tiêu 0).
- Kết quả không phụ thuộc thứ tự dòng của dữ liệu (test xáo dòng trong tests/test_pipeline.py).
"""

from __future__ import annotations

import csv
import json
import subprocess
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from mra import config
from mra.evaluate import classifier
from mra.evaluate.context import context_for
from mra.loader import Dataset
from mra.types import CaseResult, ScopeError

# 11 cột của brief DEV-12 (03 §7), theo đúng thứ tự.
ORDER_COLUMNS: tuple[str, ...] = (
    "order_id",
    "merchant_id",
    "contractual_net_vnd",
    "expected_payout_date",
    "primary_code",
    "is_exception",
    "loss_stage",
    "exposure_vnd",
    "owner_team",
    "required_approvals",
    "next_check_date",
)
# Cột thêm ở cuối để QA soát hàng đợi, tuổi nợ và cờ cần xem lại.
EXTRA_COLUMNS: tuple[str, ...] = (
    "case_id",
    "priority",
    "days_overdue",
    "aging_bucket",
    "needs_review",
)
CSV_COLUMNS = ORDER_COLUMNS + EXTRA_COLUMNS

UNCLASSIFIED = classifier.UNCLASSIFIED
DEFAULT_REASON = "chưa luật nào giải thích được, cần người xem"
NO_OWNER = "-"
AGING_BUCKETS = ("trong_han", "1-7", "8-30", ">30", "-")
PRIORITIES = tuple(f"P{i}" for i in range(1, 7))
SUMMARY_VERSION = 1


@dataclass(frozen=True)
class OrderResult:
    """Kết quả của một đơn (một dòng ``order_results.csv``)."""

    order_id: str
    merchant_id: str
    contractual_net_vnd: int | None
    expected_payout_date: date | None
    primary_code: str
    is_exception: bool
    loss_stage: str | None
    exposure_vnd: int | None  # None chỉ khi UNCLASSIFIED (chưa có kết luận)
    owner_team: str | None
    required_approvals: int
    next_check_date: date | None
    case_id: str | None
    priority: str | None
    days_overdue: int | None
    aging_bucket: str | None
    needs_review: bool

    @property
    def classified(self) -> bool:
        return self.primary_code != UNCLASSIFIED

    def csv_row(self) -> dict[str, str]:
        def cell(value: Any) -> str:
            if value is None:
                return ""
            if isinstance(value, bool):
                return str(int(value))
            if isinstance(value, date):
                return value.isoformat()
            return str(value)

        return {column: cell(getattr(self, column)) for column in CSV_COLUMNS}


@dataclass(frozen=True)
class RunResult:
    as_of: date
    merchant_id: str | None  # None = toàn bộ merchant
    cases: tuple[CaseResult, ...]  # theo thứ tự hàng đợi (03 §5.3.4)
    orders: tuple[OrderResult, ...]  # theo order_id
    unclassified: Mapping[str, str]  # order_id → lý do cần người xem

    @property
    def scope(self) -> str:
        return self.merchant_id or "all"


# ---------------------------------------------------------------------------
# Chạy
# ---------------------------------------------------------------------------
def required_approvals(case: CaseResult) -> int:
    """Số người duyệt lớn nhất trong các đề xuất của ca (0 = không có đề xuất)."""
    return max((action.required_approvals for action in case.actions), default=0)


def order_result(case: CaseResult, order_id: str, fc: Any) -> OrderResult:
    """Dòng kết quả của một đơn đã có ca (``fc``: Forecast của đơn)."""
    return OrderResult(
        order_id=order_id,
        merchant_id=fc.merchant_id,
        contractual_net_vnd=fc.contractual_net_vnd,
        expected_payout_date=fc.expected_payout_date,
        primary_code=case.primary_code,
        is_exception=case.is_exception,
        loss_stage=case.loss_stage,
        # build_case luôn điền order_exposures; ca 1 đơn thì bằng exposure của ca
        exposure_vnd=case.order_exposures.get(order_id, case.exposure_vnd),
        owner_team=case.owner_team,
        required_approvals=required_approvals(case),
        next_check_date=case.next_check_date,
        case_id=case.case_id,
        priority=case.priority,
        days_overdue=case.days_overdue,
        aging_bucket=case.aging_bucket,
        needs_review=case.needs_review,
    )


def unclassified_result(order_id: str, fc: Any) -> OrderResult:
    """Dòng kết quả của một đơn ``UNCLASSIFIED`` (chưa có kết luận, cần người xem)."""
    return OrderResult(
        order_id=order_id,
        merchant_id=fc.merchant_id,
        contractual_net_vnd=fc.contractual_net_vnd,
        expected_payout_date=fc.expected_payout_date,
        primary_code=UNCLASSIFIED,
        is_exception=True,  # cần người xem
        loss_stage=None,
        exposure_vnd=None,
        owner_team=None,
        required_approvals=0,
        next_check_date=None,
        case_id=None,
        priority=None,
        days_overdue=None,
        aging_bucket=None,
        needs_review=True,
    )


def run(ds: Dataset, merchant_id: str | None = None) -> RunResult:
    """Phân loại mọi đơn; ``merchant_id`` chỉ lọc kết quả của một merchant (kiểm phạm vi)."""
    if merchant_id is not None:
        known = {m["merchant_id"] for m in ds.records("merchants")}
        if merchant_id not in known:
            raise ScopeError(f"Không có merchant {merchant_id}")
    ctx = context_for(ds)
    cases = classifier.cases_for(ctx)
    case_by_order = {o: case for case in cases.values() for o in case.order_ids}
    unclassified = set(classifier.unclassified_orders(ctx))
    reasons: dict[str, str] = {}
    rows: list[OrderResult] = []
    for order_id in sorted(ctx.links.orders):
        fc = ctx.forecast(order_id)
        if merchant_id is not None and fc.merchant_id != merchant_id:
            continue
        case = case_by_order.get(order_id)
        if case is not None:
            rows.append(order_result(case, order_id, fc))
            continue
        if order_id not in unclassified:  # mọi đơn: đúng một ca hoặc UNCLASSIFIED
            raise RuntimeError(f"{order_id} không thuộc ca nào và không nằm trong UNCLASSIFIED")
        reasons[order_id] = classifier.needs_human_reason(ctx, order_id) or DEFAULT_REASON
        rows.append(unclassified_result(order_id, fc))
    selected = sorted(
        (c for c in cases.values() if merchant_id is None or c.merchant_id == merchant_id),
        key=classifier.queue_sort_key,
    )
    return RunResult(
        as_of=ctx.as_of,
        merchant_id=merchant_id,
        cases=tuple(selected),
        orders=tuple(rows),
        unclassified=reasons,
    )


# ---------------------------------------------------------------------------
# Tổng hợp (run_summary.json)
# ---------------------------------------------------------------------------
def _bucket() -> dict[str, int]:
    return {"orders": 0, "cases": 0, "exposure_positive_vnd": 0, "exposure_negative_vnd": 0}


def _add_exposure(bucket: dict[str, int], exposure: int | None) -> None:
    if exposure is None:
        return
    if exposure > 0:
        bucket["exposure_positive_vnd"] += exposure
    elif exposure < 0:
        bucket["exposure_negative_vnd"] += exposure


def _group(
    rows: Sequence[OrderResult],
    cases: Sequence[CaseResult],
    order_key: Callable[[OrderResult], Any],
    case_key: Callable[[CaseResult], Any],
    keys: Iterable[str] = (),
) -> dict[str, dict[str, int]]:
    """Đếm đơn, ca và exposure (theo đơn) cho từng giá trị của một khóa."""
    out = {key: _bucket() for key in keys}
    for row in rows:
        bucket = out.setdefault(order_key(row), _bucket())
        bucket["orders"] += 1
        _add_exposure(bucket, row.exposure_vnd)
    for case in cases:
        out.setdefault(case_key(case), _bucket())["cases"] += 1
    return out


def git_revision(root: Path | None = None) -> tuple[str, bool | None]:
    """(commit hash, ``src/`` hoặc ``config/`` có sửa chưa commit không).

    Không có git → ``("unknown", None)``.
    """
    cwd = root or config.ROOT

    def git(*args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10, check=True
        )
        return done.stdout.strip()

    try:
        head = git("rev-parse", "HEAD")
        dirty = git("status", "--porcelain", "--", "src", "config") != ""
    except (OSError, subprocess.SubprocessError):
        return "unknown", None
    return head or "unknown", dirty


def summarize(
    result: RunResult,
    *,
    runtime_seconds: float,
    timings: Mapping[str, float] | None = None,
    revision: tuple[str, bool | None] | None = None,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    """Nội dung ``run_summary.json`` (thứ tự khóa cố định để dễ so giữa hai lần chạy)."""
    rows = result.orders
    classified = [r for r in rows if r.classified]
    cases = result.cases
    commit, dirty = revision if revision is not None else git_revision()
    positive = sum(r.exposure_vnd for r in classified if r.exposure_vnd and r.exposure_vnd > 0)
    negative = sum(r.exposure_vnd for r in classified if r.exposure_vnd and r.exposure_vnd < 0)
    in_transit_cases = [c for c in cases if c.primary_code == "IN_TRANSIT"]
    review_cases = sorted(c.case_id for c in cases if c.needs_review)
    actions = [a for c in cases for a in c.actions]
    codes = (*config.CODE_PRECEDENCE, UNCLASSIFIED)
    stages = tuple(config.PRIORITY_BY_LOSS_STAGE)
    return {
        "summary_version": SUMMARY_VERSION,
        "as_of": result.as_of.isoformat(),
        "generated_at": (generated_at or datetime.now(config.TZINFO)).isoformat(
            timespec="seconds"
        ),
        "commit": commit,
        "source_dirty": dirty,
        "scope": result.scope,
        "runtime_seconds": round(runtime_seconds, 3),
        "timings_seconds": {k: round(v, 3) for k, v in (timings or {}).items()},
        "orders": len(rows),
        "merchants": len({r.merchant_id for r in rows}),
        "cases": len(cases),
        "unclassified": len(result.unclassified),
        "unclassified_orders": dict(sorted(result.unclassified.items())),
        "needs_review": {
            "cases": len(review_cases),
            "orders": sum(len(c.order_ids) for c in cases if c.needs_review),
            "case_ids": review_cases,
        },
        "exceptions": {
            "orders": sum(r.is_exception for r in rows),
            "cases": sum(c.is_exception for c in cases),
        },
        "exposure_positive_vnd": positive,
        "exposure_negative_vnd": negative,
        "in_transit": {
            "orders": sum(r.primary_code == "IN_TRANSIT" for r in rows),
            "cases": len(in_transit_cases),
            "amount_vnd": sum(c.in_transit_vnd for c in in_transit_cases),
        },
        "by_primary_code": _group(
            rows, cases, lambda r: r.primary_code, lambda c: c.primary_code, codes
        ),
        "by_priority": _group(
            classified, cases, lambda r: r.priority, lambda c: c.priority, PRIORITIES
        ),
        "by_loss_stage": _group(
            classified, cases, lambda r: r.loss_stage, lambda c: c.loss_stage, stages
        ),
        "by_owner_team": dict(
            sorted(
                _group(
                    classified,
                    cases,
                    lambda r: r.owner_team or NO_OWNER,
                    lambda c: c.owner_team or NO_OWNER,
                ).items()
            )
        ),
        "by_aging_bucket": _group(
            classified, cases, lambda r: r.aging_bucket, lambda c: c.aging_bucket, AGING_BUCKETS
        ),
        "actions": {
            "total": len(actions),
            "by_type": dict(sorted(Counter(a.type for a in actions).items())),
            "two_approvals": sum(a.required_approvals == 2 for a in actions),
            "changes_books": sum(a.changes_books for a in actions),
        },
    }


# ---------------------------------------------------------------------------
# Ghi file
# ---------------------------------------------------------------------------
def write_order_csv(rows: Iterable[OrderResult], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in sorted(rows, key=lambda r: r.order_id):
            writer.writerow(row.csv_row())
    return path


def write_summary(summary: Mapping[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path
