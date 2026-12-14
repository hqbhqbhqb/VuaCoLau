"""Chạy AI-04. Chỉ chế độ live mới tạo client và gọi Claude."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import anthropic
from anthropic.types.beta import BetaMessage
from pydantic import ValidationError

from mra import config
from mra.ai import cache
from mra.ai import config as ai
from mra.ai.guardrails import check
from mra.ai.schemas import InvestigationResult
from mra.governance.masking import Directory, find_leaks
from mra.store import Store, now_iso

Source = Literal["off", "cache", "live", "fallback"]


@dataclass(frozen=True)
class InvestigationCall:
    source: Source
    result: dict[str, Any] | None = None
    error: str | None = None
    violations: tuple[str, ...] = ()


def _fallback(
    evidence: dict[str, Any], error: str, directory: Directory | None
) -> InvestigationCall:
    report = check(None, evidence, evidence["rule_result"], pii_directory=directory)
    return InvestigationCall("fallback", report.final, error, report.violations)


def _scope_matches(evidence: dict[str, Any]) -> bool:
    merchant_id = evidence["merchant"]["id"]
    if not merchant_id:
        return False
    records = evidence["records"]
    return (
        evidence["order"]["merchant_id"] == merchant_id
        and evidence["forecast"]["merchant_id"] == merchant_id
        and all(
            row["fields"]["merchant_id"] == merchant_id
            and row.get("merchant_id", merchant_id) == merchant_id
            for row in records
        )
    )


def _record(
    store: Store, evidence: dict[str, Any], key: str, response: Any, error: str | None
) -> None:
    usage = getattr(response, "usage", None)
    counts = tuple(
        getattr(usage, field, None) or 0
        for field in (
            "input_tokens",
            "output_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
        )
    )
    with store.connect() as conn:
        conn.execute(
            """
            INSERT INTO ai_runs (
                created_at, merchant_id, order_id, model, cache_key, input_tokens, output_tokens,
                cache_write_tokens, cache_read_tokens, estimated_cost_usd, error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now_iso(),
                evidence["merchant"]["id"],
                evidence["order"]["id"],
                getattr(response, "model", None) or ai.MODEL,
                key,
                *counts,
                ai.estimate_usd(usage),
                error,
            ),
        )


def investigate(
    evidence: dict[str, Any],
    *,
    pii_directory: Directory | None = None,
    directory: Path | None = None,
    client: Any = None,
    store: Store | None = None,
) -> InvestigationCall:
    """Đọc gói từ AI-05; truyền danh bạ cục bộ (không gửi model) khi gọi live.

    Kết quả fallback là mẫu của rule để UI phân biệt với đầu ra AI. Cache chỉ ghi kết quả
    đã qua guardrail; lỗi lưu file được báo riêng và có thể chạy lại.
    """
    mode = config.ai_mode()
    if mode == "off":
        return InvestigationCall("off")
    if not _scope_matches(evidence) or find_leaks(evidence, pii_directory):
        return _fallback(evidence, "unsafe_evidence", pii_directory)

    prompt = cache.load_prompt()
    key = prompt.identity.key(evidence)
    destination = directory if directory is not None else config.AI_CACHE_DIR
    if mode == "cache":
        cached = cache.get(destination, key, prompt.identity)
        if cached is not None:
            report = check(
                cached.model_dump(mode="json"),
                evidence,
                evidence["rule_result"],
                pii_directory=pii_directory,
            )
            if report.passed:
                return InvestigationCall("cache", report.final)
            return InvestigationCall("fallback", report.final, "cache_guardrail", report.violations)
        return _fallback(evidence, "cache_miss", pii_directory)

    if pii_directory is None:
        return _fallback(evidence, "missing_local_pii_directory", None)

    run_store = store if store is not None else Store()
    response = None
    try:
        sdk = client if client is not None else ai.make_client()
        raw = sdk.beta.messages.with_raw_response.parse(
            **ai.request_options(),
            system=prompt.system,
            messages=prompt.messages(evidence),
            output_format=InvestigationResult,
        )
        # Đọc stop_reason trước khi SDK thử phân tích JSON bị từ chối hoặc cắt cụt.
        response = BetaMessage.model_validate(raw.json())
        if response.stop_reason in ("refusal", "max_tokens"):
            outcome = _fallback(evidence, response.stop_reason, pii_directory)
        else:
            parsed = InvestigationResult.model_validate(raw.parse().parsed_output, strict=True)
            report = check(
                parsed.model_dump(mode="json"),
                evidence,
                evidence["rule_result"],
                pii_directory=pii_directory,
            )
            if report.passed:
                outcome = InvestigationCall("live", report.final)
            else:
                outcome = InvestigationCall(
                    "fallback", report.final, "guardrail", report.violations
                )
    except anthropic.APITimeoutError:
        outcome = _fallback(evidence, "timeout", pii_directory)
    except (ValidationError, json.JSONDecodeError):
        outcome = _fallback(evidence, "invalid_output", pii_directory)
    except (anthropic.AnthropicError, TypeError):
        outcome = _fallback(evidence, "api_error", pii_directory)

    _record(run_store, evidence, key, response, outcome.error)
    if outcome.source == "live":
        try:
            cache.save(
                destination,
                key,
                prompt.identity,
                InvestigationResult.model_validate(outcome.result),
            )
        except OSError:
            return InvestigationCall("live", outcome.result, "cache_write_error")
    return outcome
