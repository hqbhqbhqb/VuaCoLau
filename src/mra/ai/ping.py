"""Thử khóa Claude bằng một request rất nhỏ: `make ai-ping` (PO-02).

1. Đọc thông tin model (miễn phí): khóa đúng và tài khoản được dùng claude-opus-5-5.
2. Gửi một câu hỏi rất ngắn theo đúng cách app sẽ gọi (structured output, effort, fallback),
   rồi in số token và chi phí ước tính (dưới 0,01 USD).

Không bao giờ in khóa: chỉ in 4 ký tự cuối để biết đang dùng khóa nào.
"""

from __future__ import annotations

import argparse
import sys
from typing import Any

import anthropic
from pydantic import BaseModel

from mra import config
from mra.ai import config as ai

PING_EFFORT = "low"
# Trần token đầu ra. Câu trả lời chỉ vài chục token; trần này giữ chi phí tối đa dưới 0,01 USD.
PING_MAX_TOKENS = 400
PROMPT = 'Đây là bài kiểm tra kết nối. Trả về ok = true và reply = "pong".'
SETUP_HINT = "Xem README, mục Khóa Claude API: `ant auth login`, hoặc ANTHROPIC_API_KEY trong .env."


class Pong(BaseModel):
    ok: bool
    reply: str


def explain(exc: BaseException) -> str:
    """Giải thích lỗi bằng lời dễ hiểu kèm việc cần làm. Không chứa khóa."""
    if isinstance(exc, TypeError) and "authentication" in str(exc).lower():
        return f"Chưa có khóa hoặc chưa đăng nhập. {SETUP_HINT}"
    if isinstance(exc, anthropic.CredentialsError):
        return (
            "Không đọc được tài khoản của `ant auth login`. Chạy lại `ant auth login`, "
            "hoặc dùng ANTHROPIC_API_KEY trong .env."
        )
    if isinstance(exc, anthropic.AuthenticationError):
        return (
            "Khóa sai hoặc đã bị thu hồi. Dán lại đúng khóa vào .env, "
            "hoặc tạo khóa mới trên Console."
        )
    if isinstance(exc, anthropic.PaymentRequiredError):
        return (
            "Tài khoản chưa có credit. Vào Console, mục Billing, để nạp hoặc kiểm tra thanh toán."
        )
    if isinstance(exc, anthropic.PermissionDeniedError):
        return (
            "Khóa không có quyền làm việc này (workspace hoặc tổ chức bị giới hạn). "
            "Kiểm tra trên Console."
        )
    if isinstance(exc, anthropic.NotFoundError):
        return f"Tài khoản không thấy model {ai.MODEL}. Kiểm tra danh sách model trên Console."
    if isinstance(exc, anthropic.EnforcedSpendLimitReachedError):
        return "Đã chạm giới hạn chi tiêu của tài khoản. Xem Console, mục Limits."
    if isinstance(exc, anthropic.RateLimitError):
        return "Gọi quá nhanh hoặc vượt giới hạn của tài khoản. Đợi 1 phút rồi chạy lại."
    if isinstance(exc, anthropic.BadRequestError):
        detail = exc.api_message or exc.message
        if exc.type == "billing_error" or "credit" in detail.lower():
            return f"Hết credit. Vào Console, mục Billing, để nạp thêm. (API báo: {detail})"
        if "fallback" in detail.lower():
            return (
                "Tài khoản chưa dùng được fallback (beta). Chạy lại với `--no-fallback`; nếu được, "
                f"đặt SERVER_FALLBACK = False trong src/mra/ai/config.py. (API báo: {detail})"
            )
        return f"API từ chối request (400): {detail}"
    if isinstance(exc, anthropic.InternalServerError):
        return (
            "Máy chủ Anthropic đang lỗi hoặc quá tải, không phải lỗi của khóa. "
            "Thử lại sau vài phút."
        )
    if isinstance(exc, anthropic.APITimeoutError):
        return f"Quá {ai.TIMEOUT_S:.0f} giây không có trả lời. Kiểm tra mạng rồi chạy lại."
    if isinstance(exc, anthropic.APIConnectionError):
        return (
            "Không kết nối được tới api.anthropic.com. Kiểm tra mạng, VPN, proxy hoặc tường lửa "
            "(mạng công ty hay trường học có thể chặn)."
        )
    if isinstance(exc, anthropic.APIStatusError):
        return f"API báo lỗi {exc.status_code}: {exc.api_message or exc.message}"
    return f"{type(exc).__name__}: {exc}"


def report(response: Any) -> int:
    """In kết quả bước 2. Trả về mã thoát: 0 là khóa dùng được."""
    if response.stop_reason == "refusal":
        print("LỖI: model từ chối trả lời (stop_reason = refusal). Chạy lại một lần nữa.")
        return 1
    if response.stop_reason == "max_tokens":
        print(
            f"LỖI: hết trần {PING_MAX_TOKENS} token trước khi trả lời xong. Chạy lại một lần nữa."
        )
        return 1
    parsed = response.parsed_output
    if parsed is None or not parsed.ok:
        print("LỖI: model có trả lời nhưng sai định dạng yêu cầu.")
        return 1
    note = " (model dự phòng trả lời thay)" if ai.fallback_ran(response) else ""
    print(f'[2/2] Gọi thử thành công: {response.model}{note} trả lời "{parsed.reply}".')
    usage = response.usage
    cache = (usage.cache_creation_input_tokens or 0) + (usage.cache_read_input_tokens or 0)
    print(
        f"Token: input {usage.input_tokens}, output {usage.output_tokens} (gồm suy luận), "
        f"cache {cache}."
    )
    print(f"Chi phí ước tính: {ai.estimate_usd(usage):.4f} USD. Số dư thật xem trên Console.")
    print("Xong: khóa dùng được.")
    return 0


def main(argv: list[str] | None = None, *, client: Any = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m mra.ai.ping", description="Thử khóa Claude bằng một request rất nhỏ."
    )
    parser.add_argument(
        "--no-fallback",
        action="store_true",
        help="tắt fallback phía máy chủ (beta) cho lần thử này",
    )
    parser.add_argument(
        "--models-only", action="store_true", help="chỉ làm bước 1 (đọc thông tin model, miễn phí)"
    )
    args = parser.parse_args(argv)

    mode = config.ai_mode()
    if mode != "live":
        print(f"AI_MODE={mode}: lệnh này gọi API thật nên cần AI_MODE=live. Chạy `make ai-ping`.")
        return 2

    print(f"Model: {ai.MODEL}")
    print(f"Đăng nhập bằng: {ai.credential_source()}")
    for problem in ai.key_problems():
        print(f"  Cảnh báo: {problem}")

    try:
        client = client if client is not None else ai.make_client()
        info = client.models.retrieve(ai.MODEL)
        name = getattr(info, "display_name", None) or info.id
        print(f"[1/2] Khóa dùng được: tài khoản có quyền gọi {name}.")
        if args.models_only:
            return 0
        response = client.beta.messages.parse(
            **ai.request_options(
                effort=PING_EFFORT,
                max_tokens=PING_MAX_TOKENS,
                fallback=False if args.no_fallback else None,
            ),
            messages=[{"role": "user", "content": PROMPT}],
            output_format=Pong,
        )
    except (anthropic.AnthropicError, TypeError) as exc:
        print(f"LỖI: {explain(exc)}")
        return 1
    return report(response)


if __name__ == "__main__":
    sys.exit(main())
