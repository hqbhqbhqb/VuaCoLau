"""Tham số gọi Claude (AI_DESIGN §9). Mọi tham số gọi model đặt ở đây, không rải trong code.

Khóa API không bao giờ nằm trong code hay git. SDK `anthropic` tự tìm thông tin đăng nhập theo thứ
tự: biến `ANTHROPIC_API_KEY` (đặt trong `.env`, file đã nằm trong `.gitignore`), rồi tài khoản đã
đăng nhập bằng `ant auth login`. Chỉ `AI_MODE=live` mới được tạo client.
"""

from __future__ import annotations

import os
from typing import Any

import anthropic

from mra import config

MODEL = "claude-opus-5-5"
# Trần token đầu ra, tính cả phần suy luận của model. Chỉ trả tiền cho token thật sự sinh ra.
# Nếu hơn 5% ca dừng vì max_tokens thì tăng lên 16000 và ghi vào Prompt doc (AI_DESIGN §9).
MAX_TOKENS = 8000
# Opus 5.5 luôn suy luận thích ứng, không tắt được; effort là núm chỉnh duy nhất.
# "medium" là mặc định của Opus 5.5, ghi rõ ở đây để không phụ thuộc mặc định phía máy chủ.
# Chốt lại sau khi chạy eval (AI-07).
EFFORT = "medium"
TIMEOUT_S = 120.0  # AI_DESIGN §9
MAX_RETRIES = 2  # SDK tự thử lại khi gặp 429, 5xx hoặc lỗi mạng

# Khi bộ lọc an toàn của Opus 5.5 từ chối một request (stop_reason "refusal"), máy chủ tự chạy lại
# request đó trên model dự phòng do Anthropic chọn, trong cùng một lượt gọi. Tính năng đang ở dạng
# beta: nếu tài khoản báo lỗi 400 vì tham số này thì đặt False.
SERVER_FALLBACK = True
FALLBACK_BETA = "server-side-fallback-2026-07-01"

# USD cho 1 triệu token của claude-opus-5-5, theo bảng giá Anthropic. Chỉ để ước tính; số thật
# xem ở Console, mục Usage.
PRICE_USD_PER_MTOK = {
    "input": 4.00,
    "output": 20.00,  # gồm cả token suy luận
    "cache_write": 5.00,  # ghi cache 5 phút = 1,25 × giá input
    "cache_read": 0.20,
}


class LiveModeRequired(RuntimeError):
    """Chỉ `AI_MODE=live` mới được gọi API."""


def make_client(**kwargs: Any) -> anthropic.Anthropic:
    """Tạo client Claude. Báo lỗi nếu không ở `AI_MODE=live`, để `cache` và `off` không gọi mạng."""
    mode = config.ai_mode()
    if mode != "live":
        raise LiveModeRequired(f"AI_MODE={mode}: không gọi API (chỉ AI_MODE=live mới gọi)")
    return anthropic.Anthropic(timeout=TIMEOUT_S, max_retries=MAX_RETRIES, **kwargs)


def request_options(
    *, effort: str = EFFORT, max_tokens: int = MAX_TOKENS, fallback: bool | None = None
) -> dict[str, Any]:
    """Tham số chung cho `client.beta.messages.parse(...)`.

    Không truyền temperature, top_p, top_k hay tool_choice ép buộc: Opus 5.5 trả lỗi 400.
    Không truyền thinking: model luôn suy luận thích ứng (AI_DESIGN §9).
    """
    options: dict[str, Any] = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "output_config": {"effort": effort},
    }
    if SERVER_FALLBACK if fallback is None else fallback:
        options["betas"] = [FALLBACK_BETA]
        options["fallbacks"] = "default"
    return options


def fallback_ran(response: Any) -> bool:
    """True nếu model dự phòng đã trả lời thay cho MODEL."""
    iterations = getattr(response.usage, "iterations", None) or []
    return any(getattr(item, "type", None) == "fallback_message" for item in iterations)


def estimate_usd(usage: Any) -> float:
    """Chi phí ước tính (USD) của một response theo giá của MODEL.

    `input_tokens` chỉ là phần không đi qua cache: tổng input = input + ghi cache + đọc cache.
    Nếu model dự phòng đã trả lời, phần đó tính theo giá của model dự phòng, nên đây chỉ là
    ước tính.
    """

    def tokens(field: str) -> int:
        return getattr(usage, field, None) or 0

    price = PRICE_USD_PER_MTOK
    total = (
        tokens("input_tokens") * price["input"]
        + tokens("output_tokens") * price["output"]
        + tokens("cache_creation_input_tokens") * price["cache_write"]
        + tokens("cache_read_input_tokens") * price["cache_read"]
    )
    return total / 1_000_000


# ---------------------------------------------------------------------------
# Thông tin đăng nhập: chỉ mô tả, không bao giờ in hay ghi log khóa
# ---------------------------------------------------------------------------
_QUOTES = "\"'`“”‘’"


def mask_key(key: str) -> str:
    """Chỉ để lộ 4 ký tự cuối, đủ để biết đang dùng khóa nào."""
    key = key.strip()
    return f"…{key[-4:]}" if len(key) >= 20 else "…"


def credential_source() -> str:
    """Nguồn đăng nhập SDK sẽ dùng, mô tả bằng lời."""
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        return f"khóa API trong ANTHROPIC_API_KEY ({mask_key(key)})"
    if os.environ.get("ANTHROPIC_AUTH_TOKEN", "").strip():
        return "ANTHROPIC_AUTH_TOKEN"
    return "tài khoản đăng nhập bằng `ant auth login` (không có ANTHROPIC_API_KEY)"


def key_problems(raw: str | None = None) -> list[str]:
    """Lỗi hay gặp khi dán khóa vào `.env`. Danh sách rỗng là không thấy vấn đề."""
    raw = os.environ.get("ANTHROPIC_API_KEY", "") if raw is None else raw
    if not raw.strip():
        return []
    problems = []
    if any(char.isspace() for char in raw):
        problems.append("khóa có dấu cách hoặc xuống dòng: xóa hết khoảng trắng")
    if any(char in _QUOTES for char in raw):
        problems.append("khóa có dấu ngoặc: chỉ dán đúng chuỗi khóa, không kèm ngoặc")
    if not raw.strip().strip(_QUOTES).startswith("sk-"):
        problems.append("khóa API bắt đầu bằng sk-: có thể đã dán nhầm tên hoặc ID của khóa")
    return problems
