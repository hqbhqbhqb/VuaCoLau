"""AI-06: đọc bằng chứng, điều tra, rồi lưu kết quả đã qua guardrail."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from mra import api, config
from mra.ai import cache
from mra.ai.client import InvestigationCall, investigate, review_result
from mra.ai.evidence import build_pack
from mra.ai.schemas import InvestigationResult
from mra.evaluate.classifier import cases_for
from mra.evaluate.context import context_for
from mra.governance.masking import directory_for
from mra.store import Store, now_iso

CaseSet = Literal["demo", "hard", "eval", "holdout", "all"]
DEMO_ORDERS = ("ORD-00047", "ORD-00373", "ORD-02186", "ORD-01319")
HARD_CODES = frozenset(
    {
        "TRANSFER_UNMATCHED",
        "ORDER_MAPPING_ERROR",
        "DUPLICATE_CAPTURE",
        "FALSE_PAYMENT_SUCCESS",
        "CHARGEBACK",
    }
)
MODEL_SOURCES = ("live", "cache")
# Bộ eval AI-07 (plan 04 §7): 4 ca demo + 2 ca đầu của mỗi mã khó dưới đây + ca biên QA-04
# E07, E13, E14 (IN_TRANSIT) và E12 (tuyến thẻ mơ hồ).
EVAL_CODES = ("TRANSFER_UNMATCHED", "ORDER_MAPPING_ERROR", "FALSE_PAYMENT_SUCCESS")
EVAL_PER_CODE = 2
EVAL_EDGE_ORDERS = ("ORD-02304", "ORD-02181", "ORD-02190", "ORD-01267")


def select_cases(group: CaseSet) -> list[tuple[str, str]]:
    """(Mã đơn đại diện, merchant) của từng ca thuộc nhóm đã chọn."""
    ctx = context_for(api.dataset())
    if group == "demo":
        return [(order_id, ctx.order(order_id)["merchant_id"]) for order_id in DEMO_ORDERS]
    if group == "eval":
        fixed = [*DEMO_ORDERS, *EVAL_EDGE_ORDERS]
        picked = [(order_id, ctx.order(order_id)["merchant_id"]) for order_id in fixed]
        for code in EVAL_CODES:
            same = sorted(
                (_representative(c), c.merchant_id)
                for c in cases_for(ctx).values()
                if c.primary_code == code
            )
            picked += [pair for pair in same if pair[0] not in fixed][:EVAL_PER_CODE]
        return picked
    if group == "holdout":
        # Bộ kiểm độc lập: mỗi mã gốc một ca (mã đơn lớn nhất), không trùng bộ eval, prompt giữ
        # nguyên. Ca ở đây chưa từng dùng để chỉnh prompt nên đo được AI trên ca lạ.
        used = {order_id for order_id, _ in select_cases("eval")}
        by_code: dict[str, list[tuple[str, str]]] = {}
        for case in cases_for(ctx).values():
            pair = (_representative(case), case.merchant_id)
            if case.primary_code != "NONE" and pair[0] not in used:
                by_code.setdefault(case.primary_code, []).append(pair)
        return [max(pairs) for _, pairs in sorted(by_code.items())]
    selected = []
    for case in cases_for(ctx).values():
        if not case.is_exception or (group == "hard" and case.primary_code not in HARD_CODES):
            continue
        selected.append((_representative(case), case.merchant_id))
    return sorted(selected)


def _representative(case: Any) -> str:
    """Đơn đứng đầu theo exposure của ca để lệnh batch chọn ổn định cho ca nhiều đơn."""
    return next(
        (key for key in case.order_ids if case.order_exposures.get(key) == case.exposure_vnd),
        case.order_ids[0],
    )


def _store_analysis(
    store: Store, pack: dict[str, Any], key: str, outcome: InvestigationCall
) -> None:
    with store.connect() as connection:
        connection.execute(
            """
            INSERT INTO ai_results (
                merchant_id, order_id, case_id, cache_key, mode, source, result_json,
                error, violations_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(merchant_id, order_id, cache_key, mode) DO UPDATE SET
                case_id = excluded.case_id, source = excluded.source,
                result_json = excluded.result_json, error = excluded.error,
                violations_json = excluded.violations_json, updated_at = excluded.updated_at
            """,
            (
                pack["merchant"]["id"],
                pack["order"]["id"],
                pack["rule_result"]["case_id"],
                key,
                config.ai_mode(),
                outcome.source,
                cache.canonical_json(outcome.result) if outcome.source in MODEL_SOURCES else None,
                outcome.error,
                cache.canonical_json(outcome.violations),
                now_iso(),
            ),
        )


def _round_two(
    first: InvestigationCall, pack: dict[str, Any], order_id: str, merchant_id: str
) -> tuple[dict[str, Any] | None, tuple[str, ...], tuple[str, ...]]:
    """EXT-01: gói lượt 2 khi AI xin thêm nhóm bằng chứng và app tìm được bản ghi mới.

    Chỉ một lượt: đề nghị ở lượt 2 không kích hoạt lượt 3. Bản ghi mới vẫn trong merchant vì
    ``build_pack`` kiểm phạm vi như lượt 1.
    """
    if first.source not in MODEL_SOURCES or not first.result:
        return None, (), ()
    requested = tuple(first.result.get("evidence_requests") or ())
    if not requested:
        return None, (), ()
    second = build_pack(order_id, merchant_id, extra_layers=requested)
    seen = {record["id"] for record in pack["records"]}
    added = tuple(record["id"] for record in second["records"] if record["id"] not in seen)
    return (second if added else None), requested, added


def _with_round(
    first: InvestigationCall,
    second: InvestigationCall | None,
    requested: tuple[str, ...],
    added: tuple[str, ...],
) -> InvestigationCall:
    if second is not None and second.source in MODEL_SOURCES:
        return replace(second, round=2, requested=requested, added=added)
    return replace(first, requested=requested, added=added)


def run_case(
    order_id: str,
    merchant_id: str,
    *,
    store: Store,
    directory: Path | None = None,
    client: Any = None,
) -> InvestigationCall:
    """Luồng batch; mỗi kết quả đúng phạm vi được lưu theo khóa gói hiện hành."""
    if config.ai_mode() == "off":
        return InvestigationCall("off")
    pack = build_pack(order_id, merchant_id)
    pii = directory_for(api.dataset())
    prompt = cache.load_prompt()
    outcome = investigate(
        pack, pii_directory=pii, directory=directory, client=client, store=store, prompt=prompt
    )
    _store_analysis(store, pack, prompt.identity.key(pack), outcome)
    second_pack, requested, added = _round_two(outcome, pack, order_id, merchant_id)
    second = None
    if second_pack is not None:
        second = investigate(
            second_pack,
            pii_directory=pii,
            directory=directory,
            client=client,
            store=store,
            prompt=prompt,
        )
        _store_analysis(store, second_pack, prompt.identity.key(second_pack), second)
    total = outcome.estimated_cost_usd + (second.estimated_cost_usd if second else 0.0)
    return replace(_with_round(outcome, second, requested, added), estimated_cost_usd=total)


def analysis_for_order(order_id: str, merchant_id: str) -> InvestigationCall:
    """Đọc cho UI; không gọi Claude kể cả khi app đang ở chế độ live."""
    api.require_order(order_id, merchant_id)
    mode = config.ai_mode()
    if mode == "off":
        return InvestigationCall("off")
    try:
        pack = build_pack(order_id, merchant_id)
    except ValueError:
        # AI-05 có thể chủ động chặn gói. UI tiếp tục hiện bằng chứng cục bộ từ engine.
        return InvestigationCall("fallback", error="unsafe_evidence")
    pii = directory_for(api.dataset())
    prompt = cache.load_prompt()
    first = _saved(pack, prompt, pii, mode)
    second_pack, requested, added = _round_two(first, pack, order_id, merchant_id)
    second = _saved(second_pack, prompt, pii, mode) if second_pack is not None else None
    return _with_round(first, second, requested, added)


def _saved(pack: dict[str, Any], prompt: cache.Prompt, pii: Any, mode: str) -> InvestigationCall:
    """Kết quả đã lưu cho đúng gói này (cache file hoặc bảng ai_results), không gọi mạng."""
    if mode == "cache":
        # Không cần results.sqlite đã được tạo sẵn trên máy demo.
        outcome = investigate(pack, pii_directory=pii, prompt=prompt)
        return (
            outcome
            if outcome.source == "cache"
            else InvestigationCall("fallback", error=outcome.error, violations=outcome.violations)
        )

    with api.store().connect() as connection:
        row = connection.execute(
            """
            SELECT source, result_json, error, violations_json FROM ai_results
            WHERE merchant_id = ? AND order_id = ? AND cache_key = ? AND mode = 'live'
            """,
            (pack["merchant"]["id"], pack["order"]["id"], prompt.identity.key(pack)),
        ).fetchone()
    if row is None:
        return InvestigationCall("fallback", error="not_run")
    if row["source"] != "live":
        return InvestigationCall(
            "fallback", error=row["error"], violations=tuple(json.loads(row["violations_json"]))
        )
    try:
        result = InvestigationResult.model_validate_json(row["result_json"], strict=True)
    except (TypeError, ValidationError):
        return InvestigationCall("fallback", error="invalid_saved_result")
    outcome = review_result("live", result, pack, pii)
    return (
        outcome
        if outcome.source == "live"
        else InvestigationCall("fallback", error=outcome.error, violations=outcome.violations)
    )
