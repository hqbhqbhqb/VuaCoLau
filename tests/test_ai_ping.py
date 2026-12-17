"""PO-02: `make ai-ping` thử khóa Claude mà không lộ khóa, và repo không chứa khóa.

Không gọi mạng: client giả thay cho anthropic.Anthropic. Số kỳ vọng lấy từ AI_DESIGN §9
(model, tham số không được truyền) và bảng giá Anthropic cho claude-opus-5-5: 4 và 20 USD mỗi
triệu token input và output, đọc cache 0,20 USD, ghi cache 5 phút bằng 1,25 lần giá input.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import anthropic
import pytest

from mra.ai import config as ai
from mra.ai import ping

# Khóa giả. Cố ý không có dạng khóa thật để repo không chứa chuỗi giống khóa.
FAKE_KEY = "sk-" + "test-" + "x" * 36 + "Ab12"
ROOT = Path(__file__).resolve().parents[1]


def _usage(**fields):
    values = {
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "iterations": None,
    }
    values.update(fields)
    return SimpleNamespace(**values)


def _response(stop_reason="end_turn", parsed=None, usage=None, model="claude-opus-5-5"):
    return SimpleNamespace(
        stop_reason=stop_reason,
        parsed_output=ping.Pong(ok=True, reply="pong") if parsed is None else parsed,
        usage=usage or _usage(input_tokens=180, output_tokens=25),
        model=model,
    )


class FakeClient:
    """Thay anthropic.Anthropic: ghi lại tham số gọi, trả response hoặc ném lỗi cho trước."""

    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.retrieved = []
        self.parse_calls = []
        self.models = SimpleNamespace(retrieve=self._retrieve)
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _retrieve(self, model_id):
        self.retrieved.append(model_id)
        if self.error is not None:
            raise self.error
        return SimpleNamespace(id=model_id, display_name="Claude Opus 5.5")

    def _parse(self, **kwargs):
        self.parse_calls.append(kwargs)
        return self.response


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setenv("AI_MODE", "live")
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


# ---------------------------------------------------------------------------
# Chỉ AI_MODE=live mới gọi API
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["off", "cache"])
def test_ping_needs_live_mode(monkeypatch, capsys, mode):
    monkeypatch.setenv("AI_MODE", mode)
    client = FakeClient(response=_response())
    assert ping.main([], client=client) == 2
    assert client.retrieved == [] and client.parse_calls == []
    assert "AI_MODE=live" in capsys.readouterr().out


@pytest.mark.parametrize("mode", ["off", "cache"])
def test_make_client_refuses_outside_live(monkeypatch, mode):
    monkeypatch.setenv("AI_MODE", mode)
    with pytest.raises(ai.LiveModeRequired):
        ai.make_client()


def test_make_client_live_sets_timeout_and_retries(live):
    client = ai.make_client()  # chỉ tạo đối tượng, không gửi request
    assert isinstance(client, anthropic.Anthropic)
    assert client.timeout == 120.0  # AI_DESIGN §9
    assert client.max_retries == ai.MAX_RETRIES


# ---------------------------------------------------------------------------
# Gọi thử thành công
# ---------------------------------------------------------------------------
def test_ping_success_prints_usage_and_cost_but_not_key(live, capsys):
    client = FakeClient(response=_response())
    assert ping.main([], client=client) == 0
    out = capsys.readouterr().out
    assert client.retrieved == ["claude-opus-5-5"]
    assert "[1/2]" in out and "[2/2]" in out and "Xong: khóa dùng được." in out
    # 180 token input × 4 USD + 25 token output × 20 USD, chia 1 triệu = 0,00122 USD
    assert "0.0012 USD" in out
    assert "…Ab12" in out
    assert FAKE_KEY not in out and "x" * 8 not in out


def test_ping_request_follows_ai_design(live):
    client = FakeClient(response=_response())
    ping.main([], client=client)
    (call,) = client.parse_calls
    assert call["model"] == "claude-opus-5-5"
    assert call["output_format"] is ping.Pong
    assert call["output_config"] == {"effort": "low"}
    assert call["max_tokens"] == ping.PING_MAX_TOKENS
    assert call["betas"] == ["server-side-fallback-2026-07-01"]
    assert call["fallbacks"] == "default"
    assert not {"temperature", "top_p", "top_k", "thinking", "tool_choice"} & call.keys()


def test_no_fallback_flag_drops_beta(live):
    client = FakeClient(response=_response())
    assert ping.main(["--no-fallback"], client=client) == 0
    (call,) = client.parse_calls
    assert "betas" not in call and "fallbacks" not in call


def test_models_only_sends_no_message(live):
    client = FakeClient(response=_response())
    assert ping.main(["--models-only"], client=client) == 0
    assert client.retrieved == ["claude-opus-5-5"] and client.parse_calls == []


def test_fallback_answer_is_reported(live, capsys):
    usage = _usage(
        input_tokens=10,
        output_tokens=5,
        iterations=[SimpleNamespace(type="message"), SimpleNamespace(type="fallback_message")],
    )
    client = FakeClient(response=_response(usage=usage, model="claude-opus-4-8"))
    assert ping.main([], client=client) == 0
    assert "model dự phòng trả lời thay" in capsys.readouterr().out


@pytest.mark.parametrize(
    "response",
    [
        _response(stop_reason="refusal"),
        _response(stop_reason="max_tokens"),
        _response(parsed=ping.Pong(ok=False, reply="")),
    ],
    ids=["refusal", "max_tokens", "not_ok"],
)
def test_incomplete_answer_fails(live, response):
    assert ping.main([], client=FakeClient(response=response)) == 1


# ---------------------------------------------------------------------------
# Lỗi được giải thích bằng lời, không lộ khóa
# ---------------------------------------------------------------------------
_REQUEST = SimpleNamespace(method="GET", url="https://api.anthropic.com/v1/models/claude-opus-5-5")


def _status_error(cls, status, message="lỗi thử", error_type="invalid_request_error"):
    response = SimpleNamespace(status_code=status, headers={}, request=_REQUEST)
    body = {"type": "error", "error": {"type": error_type, "message": message}}
    return cls(message, response=response, body=body)


@pytest.mark.parametrize(
    "error, phrase",
    [
        (
            TypeError('"Could not resolve authentication method. Expected one of api_key"'),
            "Chưa có khóa",
        ),
        (_status_error(anthropic.AuthenticationError, 401), "Khóa sai"),
        (_status_error(anthropic.PaymentRequiredError, 402), "chưa có credit"),
        (_status_error(anthropic.PermissionDeniedError, 403), "không có quyền"),
        (_status_error(anthropic.NotFoundError, 404), "không thấy model"),
        (_status_error(anthropic.EnforcedSpendLimitReachedError, 429), "giới hạn chi tiêu"),
        (_status_error(anthropic.RateLimitError, 429), "Đợi 1 phút"),
        (
            _status_error(
                anthropic.BadRequestError, 400, "Your credit balance is too low to access the API."
            ),
            "Hết credit",
        ),
        (
            _status_error(
                anthropic.BadRequestError, 400, "fallbacks: Extra inputs are not permitted"
            ),
            "--no-fallback",
        ),
        (
            _status_error(anthropic.BadRequestError, 400, "lỗi khác"),
            "API từ chối request (400): lỗi khác",
        ),
        (_status_error(anthropic.OverloadedError, 529, error_type="overloaded_error"), "quá tải"),
        (anthropic.APITimeoutError(_REQUEST), "Quá 120 giây"),
        (anthropic.APIConnectionError(request=_REQUEST), "api.anthropic.com"),
    ],
    ids=lambda value: type(value).__name__ if isinstance(value, BaseException) else None,
)
def test_errors_are_explained_without_key(live, capsys, error, phrase):
    assert ping.main([], client=FakeClient(error=error)) == 1
    out = capsys.readouterr().out
    assert phrase in out
    assert FAKE_KEY not in out


# ---------------------------------------------------------------------------
# Khóa: chỉ lộ 4 ký tự cuối; bắt lỗi dán khóa hay gặp
# ---------------------------------------------------------------------------
def test_mask_key_shows_only_last_four():
    assert ai.mask_key(FAKE_KEY) == "…Ab12"
    assert ai.mask_key("ngắn") == "…"


def test_credential_source(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    described = ai.credential_source()
    assert "…Ab12" in described and FAKE_KEY not in described
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")  # dòng trống trong .env không che `ant auth login`
    assert "ant auth login" in ai.credential_source()


@pytest.mark.parametrize(
    "raw, phrase",
    [
        (FAKE_KEY, None),
        ("", None),
        (FAKE_KEY + " ", "dấu cách"),
        ('"' + FAKE_KEY + '"', "dấu ngoặc"),
        ("“" + FAKE_KEY + "”", "dấu ngoặc"),
        ("ten-khoa-cua-duc-anh", "bắt đầu bằng sk-"),
    ],
)
def test_key_problems(raw, phrase):
    problems = ai.key_problems(raw)
    if phrase is None:
        assert problems == []
    else:
        assert any(phrase in problem for problem in problems)


@pytest.mark.parametrize(
    "field, expected_usd",
    [
        ("input_tokens", 4.00),
        ("output_tokens", 20.00),
        ("cache_creation_input_tokens", 5.00),
        ("cache_read_input_tokens", 0.20),
    ],
)
def test_estimate_usd_uses_published_prices(field, expected_usd):
    assert ai.estimate_usd(_usage(**{field: 1_000_000})) == pytest.approx(expected_usd)


# ---------------------------------------------------------------------------
# Repo không chứa khóa Anthropic (tiêu chí nghiệm thu PO-02). CI có bước kiểm tương tự.
# ---------------------------------------------------------------------------
# Viết [a] để chính dòng này không khớp mẫu.
KEY_PATTERN = re.compile(r"sk-[a]nt-[A-Za-z0-9_-]{20,}")


def test_no_api_key_in_tracked_files():
    try:
        listing = subprocess.run(
            ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("không có git")
    files = [ROOT / name for name in listing.decode().split("\0") if name]
    hits = [
        path.relative_to(ROOT).as_posix()
        for path in files
        if path.is_file() and KEY_PATTERN.search(path.read_text(errors="ignore"))
    ]
    # Chỉ in tên file, không in khóa
    assert hits == [], f"Có chuỗi giống khóa Anthropic trong {hits}: thu hồi khóa trên Console ngay"
