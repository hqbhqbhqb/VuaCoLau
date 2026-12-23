"""EXT-06: tóm tắt cho chủ shop bằng AI, kiểm số với engine trước khi hiện.

Đầu vào chỉ là số liệu tổng hợp đã tính của một cửa hàng (không có dòng dữ liệu thô, không có
tên khách). Không có kết quả hợp lệ thì UI dùng mẫu soạn sẵn và ghi rõ đó là mẫu.
"""

from __future__ import annotations

import json
import re
import unicodedata
from importlib.resources import files
from pathlib import Path
from typing import Any

import anthropic
from anthropic.types.beta import BetaMessage
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from mra import api, config
from mra.ai import cache
from mra.ai import config as ai
from mra.ai.guardrails import (
    _APPROVERS,
    _EXECUTED,
    _LOSS,
    _SHORT_MONEY,
    _codes,
    _money_in,
    _numbers,
)
from mra.evaluate.classifier import merchant_cases
from mra.evaluate.context import context_for
from mra.governance.masking import Directory, directory_for, find_leaks
from mra.store import Store, now_iso

PROMPT_FILE = "owner_summary_v3.md"
PROMPT_VERSION = "owner-v3"
CACHE_SUBDIR = "owner_summary"
EFFORT = "low"
MAX_TOKENS = 2000
# Số đơn so với các trường ``*_count``, tách khỏi số tiền: có 2 đơn không có nghĩa là có 2 đ.
_ORDER_COUNT = re.compile(
    r"(?<![\w.,/-])(\d{1,3}(?:\.\d{3})+|\d+)\s+đơn\b(?!\s+vị\b)", re.IGNORECASE
)
# Số người duyệt thuộc từng đề xuất; tóm tắt cấp cửa hàng không nêu được đúng nên cấm hẳn.
_PEOPLE = re.compile(r"\b(?:\d+|một|hai|ba|bốn)\s*(?:người|chữ\s+ký)\b", re.IGNORECASE)
_OVERVIEW = (
    "as_of",
    "order_count",
    "customer_money_count",
    "customer_money_vnd",
    "at_risk_count",
    "at_risk_vnd",
    "in_transit_count",
    "in_transit_vnd",
    "books_to_fix_count",
    "matched_count",
    "unclassified_count",
)
_ACTION = (
    "order_id",
    "primary_name",
    "priority",
    "exposure_vnd",
    "in_transit_vnd",
    "days_overdue",
    "next_check_date",
    "needs_review",
)


class OwnerSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title_vi: str = Field(max_length=120)
    summary_vi: str = Field(max_length=700)
    first_step_vi: str = Field(max_length=300)


def _options() -> dict[str, Any]:
    return ai.request_options(effort=EFFORT, max_tokens=MAX_TOKENS)


def load_prompt() -> cache.Prompt:
    text = files("mra.ai").joinpath("prompts", PROMPT_FILE).read_text(encoding="utf-8")
    return cache.Prompt(
        text,
        [],
        cache.CacheIdentity(
            model=ai.MODEL,
            prompt_version=PROMPT_VERSION,
            prompt_sha256=cache._hash(text),
            schema_version="v1",
            schema_sha256=cache._hash(cache.canonical_json(OwnerSummary.model_json_schema())),
            request_sha256=cache._hash(cache.canonical_json(_options())),
        ),
    )


def _value(metric: dict[str, Any] | None) -> Any:
    if not metric or metric.get("status") == "missing_data":
        return None
    return metric.get("value")


def facts(merchant_id: str) -> dict[str, Any]:
    """Số liệu tổng hợp của đúng một merchant; số đã có trên trang Tổng quan, cộng số tiền
    của các đề xuất hoàn (``customer_money_vnd`` là phần shop đang giữ sau phí, nhỏ hơn số hoàn)."""
    overview = api.merchant_overview(merchant_id)
    refunds = {
        case.order_ids[0]: sum(a.amount_vnd for a in case.actions if a.type == "refund")
        for case in merchant_cases(context_for(api.dataset()), merchant_id)
    }
    kpis = api.merchant_kpis(merchant_id)
    return {
        "merchant_id": merchant_id,
        **{key: overview[key] for key in _OVERVIEW},
        "refund_proposed_vnd": sum(refunds.values()),
        "settled_sales_vnd": _value(kpis["overall"].get("settled_sales_vnd")),
        "bank_sales_credits_vnd": _value(kpis["bank"].get("sales_credits_vnd")),
        "top_actions": [
            {**{key: row[key] for key in _ACTION}, "refund_proposed_vnd": refunds[row["order_id"]]}
            for row in overview["top_actions"]
        ],
    }


def check(
    result: dict[str, Any], data: dict[str, Any], directory: Directory | None
) -> tuple[str, ...]:
    """S1 số tiền hoặc số đơn không có trong đầu vào, tiền viết tắt · S2 lời như đã thực thi ·
    S3 lộ thông tin cá nhân · S4 nói mất tiền · S5 mã bản ghi ngoài đầu vào · S6 nêu số người
    duyệt."""
    # Nối bằng dấu chấm để chữ cuối trường trước không đổi nghĩa câu đầu trường sau.
    text = unicodedata.normalize(
        "NFC", ". ".join(str(result[key]) for key in ("title_vi", "summary_vi", "first_step_vi"))
    )
    amounts = {abs(number) for number in _numbers(data)}
    counts = {value for key, value in data.items() if key.endswith("_count")}
    counts.add(len(data["top_actions"]))
    failed = {
        "S1": any(abs(amount) not in amounts for amount in _money_in(text))
        or any(int(n.replace(".", "")) not in counts for n in _ORDER_COUNT.findall(text))
        or bool(_SHORT_MONEY.search(text)),
        "S2": bool(_EXECUTED.search(text)),
        "S3": bool(find_leaks(result, directory)),
        "S4": bool(_LOSS.search(text)),
        "S5": bool(_codes(text) - _codes(json.dumps(data))),
        "S6": bool(_PEOPLE.search(text) or _APPROVERS.search(text)),
    }
    return tuple(code for code, bad in failed.items() if bad)


def _directory() -> Path:
    return config.AI_CACHE_DIR / CACHE_SUBDIR


def summary(merchant_id: str) -> dict[str, Any] | None:
    """Đọc cho UI: chỉ từ cache đã qua kiểm tra, không gọi mạng; None thì dùng mẫu soạn sẵn."""
    api.require_merchant(merchant_id)
    if config.ai_mode() == "off":
        return None
    data = facts(merchant_id)
    prompt = load_prompt()
    found = cache.get(_directory(), prompt.identity.key(data), prompt.identity, OwnerSummary)
    if found is None:
        return None
    result = found.model_dump(mode="json")
    if check(result, data, directory_for(api.dataset())):
        return None
    return result


def generate(
    merchant_id: str, *, client: Any, store: Store
) -> tuple[dict[str, Any] | None, tuple[str, ...], float, str | None]:
    """Gọi Claude một lần cho một cửa hàng; chỉ lưu cache khi qua đủ S1–S6."""
    api.require_merchant(merchant_id)
    data = facts(merchant_id)
    directory = directory_for(api.dataset())
    if find_leaks(data, directory):
        return None, ("S3",), 0.0, "unsafe_input"
    prompt = load_prompt()
    key = prompt.identity.key(data)
    response, result, violations, error = None, None, (), None
    try:
        raw = client.beta.messages.with_raw_response.parse(
            **_options(),
            system=prompt.system,
            messages=[{"role": "user", "content": cache.canonical_json(data)}],
            output_format=OwnerSummary,
        )
        response = BetaMessage.model_validate(raw.json())
        if response.stop_reason in ("refusal", "max_tokens"):
            error = response.stop_reason
        else:
            parsed = OwnerSummary.model_validate(raw.parse().parsed_output, strict=True)
            result = parsed.model_dump(mode="json")
            violations = check(result, data, directory)
            if violations:
                error = "guardrail"
            else:
                cache.save(_directory(), key, prompt.identity, parsed)
    except anthropic.APITimeoutError:
        error = "timeout"
    except (ValidationError, json.JSONDecodeError):
        error = "invalid_output"
    except (anthropic.AnthropicError, TypeError):
        error = "api_error"
    cost = ai.estimate_usd(getattr(response, "usage", None))
    _log(store, merchant_id, key, response, cost, error)
    return (None if error else result), violations, cost, error


def _log(store: Store, merchant_id: str, key: str, response: Any, cost: float, error: Any) -> None:
    usage = getattr(response, "usage", None)
    counts = [
        getattr(usage, field, None) or 0
        for field in (
            "input_tokens",
            "output_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
        )
    ]
    with store.connect() as conn:
        conn.execute(
            """
            INSERT INTO ai_runs (
                created_at, merchant_id, order_id, model, cache_key, input_tokens, output_tokens,
                cache_write_tokens, cache_read_tokens, estimated_cost_usd, error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (now_iso(), merchant_id, "owner_summary", ai.MODEL, key, *counts, cost, error),
        )
