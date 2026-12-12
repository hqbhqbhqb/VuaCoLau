"""Chọn 1 mã chính cho mỗi ca, exposure, nhóm ưu tiên, tuổi nợ, ngày kiểm lại (03 §5.3).

1. Gom tín hiệu của đơn; tín hiệu cùng ``case_key`` gộp thành một ca.
2. Mã chính: nhóm ưu tiên nhỏ nhất (P1 trước) → |exposure| lớn hơn → thứ tự ``CODE_PRECEDENCE``.
   Các mã còn lại vào ``secondary_codes``.
3. Nhóm ưu tiên, ``is_exception``, owner lấy từ ``reference/root_causes.csv``.
4. Tuổi nợ: ``days_overdue = (AS_OF − grace_end_date).days`` cho mã có hạn; nhóm ``trong_han``,
   ``1-7``, ``8-30``, ``>30``; mã không có hạn ghi ``-``.

Luật đã có: ``rules_cod`` (DEV-07). Đơn chưa có luật nào phủ → ``NotImplementedError`` (DEV-08…12
bổ sung luật và nhánh NONE / IN_TRANSIT / UNCLASSIFIED).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from datetime import date

from mra import calendar, config
from mra.evaluate import rules_cod
from mra.evaluate.context import EvalContext
from mra.recommend.actions import propose
from mra.types import AgingBucket, CaseResult, Signal

RULES: tuple[Callable[[EvalContext], list[Signal]], ...] = (rules_cod.signals,)

# Mã gắn với hạn tiền về: tuổi nợ tính từ ngày hết ân hạn (IN_TRANSIT luôn 0).
DEADLINE_CODES = frozenset({"COD_NOT_REMITTED", "SETTLEMENT_LATE", "PROVIDER_HOLD", "IN_TRANSIT"})
PRIORITY_RANK = {f"P{i}": i for i in range(1, 7)}


def priority_of(ctx: EvalContext, code: str) -> str:
    return config.PRIORITY_BY_LOSS_STAGE[ctx.root_cause(code)["loss_stage"]]


def primary_sort_key(ctx: EvalContext, signal: Signal) -> tuple[int, int, int]:
    return (
        PRIORITY_RANK[priority_of(ctx, signal.code)],
        -abs(signal.exposure_vnd),
        config.CODE_PRECEDENCE.index(signal.code),
    )


def aging_bucket(days_overdue: int | None) -> AgingBucket:
    if days_overdue is None:
        return "-"
    if days_overdue <= 0:
        return "trong_han"
    if days_overdue <= 7:
        return "1-7"
    if days_overdue <= 30:
        return "8-30"
    return ">30"


def _days_overdue(ctx: EvalContext, signal: Signal) -> int | None:
    if signal.code not in DEADLINE_CODES:
        return None
    if signal.code == "IN_TRANSIT":
        return 0
    return calendar.days_overdue(signal.facts.get("grace_end_date"), ctx.as_of)


def _next_check(signal: Signal) -> date | None:
    if signal.code == "IN_TRANSIT" and signal.facts.get("grace_end_date"):
        return calendar.next_business_day(signal.facts["grace_end_date"])
    return signal.facts.get("next_check_date")


def case_id_for(key: str) -> str:
    return f"CASE-{key}"


def build_case(ctx: EvalContext, signals: Sequence[Signal]) -> CaseResult:
    """Một ca từ các tín hiệu của nó (cùng đơn hoặc cùng ``case_key``)."""
    ranked = sorted(signals, key=lambda s: primary_sort_key(ctx, s))
    primary = ranked[0]
    root = ctx.root_cause(primary.code)
    loss_stage = root["loss_stage"]
    owner = root["default_owner"]
    case_id = case_id_for(primary.case_key or primary.order_id)
    order_ids = tuple(sorted({s.order_id for s in signals}))
    secondary = tuple(dict.fromkeys(s.code for s in ranked[1:] if s.code != primary.code))
    evidence = tuple(dict.fromkeys(i for s in ranked for i in s.evidence_ids))
    days = _days_overdue(ctx, primary)
    return CaseResult(
        case_id=case_id,
        merchant_id=primary.merchant_id,
        order_ids=order_ids,
        primary_code=primary.code,
        secondary_codes=secondary,
        is_exception=bool(root["is_exception"]),
        loss_stage=loss_stage,
        exposure_vnd=primary.exposure_vnd,
        owner_team=owner,
        priority=config.PRIORITY_BY_LOSS_STAGE[loss_stage],
        days_overdue=days,
        aging_bucket=aging_bucket(days),
        next_check_date=_next_check(primary),
        evidence_ids=evidence,
        actions=propose(ctx, case_id, owner, primary, ranked),
    )


def all_signals(ctx: EvalContext) -> list[Signal]:
    out: list[Signal] = []
    for rule in RULES:
        out.extend(rule(ctx))
    return out


def group_signals(signals: Iterable[Signal]) -> dict[str, list[Signal]]:
    """Khóa ca → tín hiệu (``case_key`` nếu có, không thì ``order_id``)."""
    groups: dict[str, list[Signal]] = defaultdict(list)
    for signal in signals:
        groups[signal.case_key or signal.order_id].append(signal)
    return dict(groups)


def classify_all(ctx: EvalContext) -> dict[str, CaseResult]:
    """Ca theo ``case_id`` cho mọi đơn có tín hiệu từ các luật đã có."""
    cases = {}
    for _key, signals in sorted(group_signals(all_signals(ctx)).items()):
        case = build_case(ctx, signals)
        cases[case.case_id] = case
    return cases


def cases_for(ctx: EvalContext) -> dict[str, CaseResult]:
    return ctx.ds.cached("evaluate.cases", lambda: classify_all(ctx))


def case_for_order(ctx: EvalContext, order_id: str) -> CaseResult:
    """Ca chứa ``order_id``. Đơn chưa được luật nào phủ → ``NotImplementedError``."""
    for case in cases_for(ctx).values():
        if order_id in case.order_ids:
            return case
    raise NotImplementedError(
        f"{order_id}: chưa có luật phủ đơn này "
        "(lát cắt DEV-07 mới có luật COD; DEV-08…DEV-12 bổ sung)"
    )
