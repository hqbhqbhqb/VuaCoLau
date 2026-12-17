"""DOC-06: sinh docs/PROMPT_ENGINEERING.md từ code (05 §8, 03 DOC-06).

Mọi con số và văn bản lấy thẳng từ code: prompt, SHA256 từng file prompt, model và tham số
(`mra.ai.config`), schema đầu ra (`mra.ai.schemas`), guardrail (`mra.ai.guardrails`), cách che PII
(`mra.ai.evidence`, `mra.governance.masking`), commit hash. Không đọc dữ liệu cuộc thi, không gọi
mạng. Chạy: `make export-prompts`.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import subprocess
from importlib.resources import files
from pathlib import Path

from mra.ai import cache, client, evidence, guardrails, investigator
from mra.ai import config as ai
from mra.ai.schemas import InvestigationResult
from mra.governance import masking

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "PROMPT_ENGINEERING.md"
PROMPT_DIR = Path(str(files("mra.ai").joinpath("prompts")))

# Mô tả từng guardrail; mã G phải có trong guardrails.py (kiểm ở `_guardrail_rows`).
GUARDRAILS = (
    ("G1", "Mã chính và mã phụ nằm trong `catalogue` và `rule_result.candidate_codes`",
     "Bỏ mã phụ lạ; mã chính lạ thay bằng mã của rule; `human_review`"),
    ("G2", "Mọi ID trích dẫn có trong gói (đúng merchant); `evidence_requests` trong danh mục",
     "Bỏ ID lạ, bỏ cả bước suy luận có ID lạ; `human_review`"),
    ("G3", "`exposure_vnd` bằng số engine; số tiền trong `draft_text_vi` thuộc tập số của "
     "`rule_result`, `forecast`, `facts`", "Ghi đè exposure; thay đề xuất bằng mẫu soạn sẵn"),
    ("G4", "Không có ngôn từ đã thực thi (regex `_EXECUTED`)", "Thay đề xuất bằng mẫu soạn sẵn"),
    ("G5", "Không có PII: tên gốc theo danh bạ cục bộ (`find_leaks`), số tài khoản (`_ACCOUNT`)",
     "Thay đề xuất bằng mẫu soạn sẵn"),
    ("G6", "Số người duyệt của AI ≥ số engine tính", "Ghi đè bằng số của engine"),
    ("G7", "AI khác rule ở mã chính, `is_exception` hoặc `loss_stage`",
     "Vẫn hiện cạnh kết luận rule, `human_review`; người duyệt quyết"),
    ("G8", "Kết quả đúng hình dạng schema (từ chối, JSON hỏng, timeout, `max_tokens` → None)",
     "Dùng mẫu của rule, client ghi lỗi vào `ai_runs.error`"),
    ("G9", "IN_TRANSIT/NONE: hành động `wait`, ngày kiểm lại của engine, không có chữ "
     "\"mất\"/\"thất thoát\" (regex `_LOSS`)", "Thay đề xuất bằng `wait`; `human_review`"),
)

# Mã lỗi của luồng AI; mỗi mã phải có trong client.py hoặc investigator.py.
FALLBACK_ERRORS = (
    ("unsafe_evidence", "Gói sai phạm vi merchant hoặc còn PII; không gửi model"),
    ("cache_miss", "`AI_MODE=cache` nhưng chưa có file cache khớp khóa"),
    ("missing_local_pii_directory", "Gọi live mà thiếu danh bạ PII cục bộ để kiểm G5"),
    ("refusal", "Model từ chối (stop_reason)"),
    ("max_tokens", "Model dừng vì hết `MAX_TOKENS`"),
    ("timeout", "Quá `TIMEOUT_S`"),
    ("invalid_output", "JSON không đúng schema"),
    ("api_error", "Lỗi API hoặc mạng còn lại sau khi SDK thử lại"),
    ("guardrail", "Kết quả live vi phạm guardrail an toàn (khác G7)"),
    ("cache_guardrail", "Kết quả trong cache vi phạm guardrail"),
    ("cache_write_error", "Đã có kết quả live nhưng không ghi được file cache"),
    ("not_run", "`AI_MODE=live` trên UI nhưng ca chưa chạy batch"),
    ("invalid_saved_result", "Kết quả đã lưu không còn đúng schema"),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prompt_files() -> list[Path]:
    return sorted(p for p in PROMPT_DIR.iterdir() if p.suffix in (".md", ".json"))


def _git(*args: str) -> str:
    try:
        out = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""
    return out


def _fence(text: str, lang: str = "") -> str:
    return f"````{lang}\n{text.rstrip()}\n````"


def _guardrail_rows() -> list[str]:
    source = inspect.getsource(guardrails)
    rows = []
    for code, rule, handling in GUARDRAILS:
        if f'"{code}"' not in source:
            raise SystemExit(f"{code} không còn trong guardrails.py: cập nhật GUARDRAILS")
        rows.append(f"| {code} | {rule} | {handling} |")
    return rows


def _error_rows() -> list[str]:
    source = inspect.getsource(client) + inspect.getsource(investigator)
    rows = []
    for code, meaning in FALLBACK_ERRORS:
        if f'"{code}"' not in source:
            raise SystemExit(f"Mã lỗi {code} không còn trong code AI: cập nhật FALLBACK_ERRORS")
        rows.append(f"| `{code}` | {meaning} |")
    return rows


def render() -> str:
    identity = cache.load_prompt().identity
    commit = _git("rev-parse", "HEAD") or "không rõ (không chạy trong git)"
    tag = _git("describe", "--tags", "--exact-match") or "chưa có tag"
    dirty = bool(_git("status", "--porcelain", "--", "src/mra/ai", "src/mra/governance"))
    options = ai.request_options()
    lines = [
        "# Prompt Engineering Document",
        "",
        "> Tài liệu sinh tự động bằng `make export-prompts` (`tools/export_prompt_doc.py`). "
        "Không sửa tay: sửa code rồi chạy lại lệnh.",
        "",
        f"- Commit lúc sinh: `{commit}`" + (" (có thay đổi chưa commit ở src/mra/ai)" if dirty
                                             else ""),
        f"- Tag: `{tag}`",
        f"- Prompt version `{cache.PROMPT_VERSION}`, schema version `{cache.SCHEMA_VERSION}`",
        "",
        "## 1. Vị trí của AI",
        "",
        "Engine tất định tính tiền, ngày, mã ứng viên, exposure và số người duyệt. Claude chỉ đọc "
        "gói bằng chứng đã che PII của một ca, giải thích, xếp hạng ứng viên và soạn nháp đề xuất. "
        "Mọi đề xuất chờ người duyệt có tên; hệ thống không thực thi. Thiết kế: "
        "`docs/AI_DESIGN.md`.",
        "",
        "Luồng: `evidence.build_pack` → `client.investigate` (theo `AI_MODE`) → "
        "`guardrails.check` → lưu `ai_results` và `ai_cache/` → `api.ai_analysis` cho UI.",
        "",
        "## 2. Model và tham số (`src/mra/ai/config.py`)",
        "",
        "| Tham số | Giá trị |",
        "|---|---|",
        f"| Model | `{ai.MODEL}` |",
        f"| `max_tokens` | {ai.MAX_TOKENS} (tính cả phần suy luận) |",
        f"| `effort` | `{ai.EFFORT}` |",
        f"| Timeout | {ai.TIMEOUT_S:g} giây |",
        f"| Số lần SDK thử lại | {ai.MAX_RETRIES} |",
        f"| Model dự phòng phía máy chủ | {'bật' if ai.SERVER_FALLBACK else 'tắt'} "
        f"(beta `{ai.FALLBACK_BETA}`) |",
        "| Giá ước tính (USD / 1 triệu token) | "
        + ", ".join(f"{k} {v:g}" for k, v in ai.PRICE_USD_PER_MTOK.items())
        + " |",
        "",
        "Không truyền `temperature`, `top_p`, `top_k`, `thinking` hay `tool_choice` ép buộc: "
        "model trả lỗi 400 với các tham số này và luôn suy luận thích ứng.",
        "",
        "Tham số gửi đi (`request_options()`):",
        "",
        _fence(json.dumps(options, ensure_ascii=False, indent=2), "json"),
        "",
        "Gọi bằng `client.beta.messages.parse(..., output_format=InvestigationResult)`.",
        "",
        "## 3. File prompt",
        "",
        "| File | SHA256 |",
        "|---|---|",
    ]
    paths = prompt_files()
    lines += [f"| `src/mra/ai/prompts/{p.name}` | `{sha256(p)}` |" for p in paths]
    lines += [
        "",
        "Kiểm lại: `shasum -a 256 src/mra/ai/prompts/*`.",
        "",
        "Dấu vân tay cache (`CacheIdentity`; khóa cache = SHA256 của dấu vân tay + gói "
        "bằng chứng):",
        "",
        f"- `prompt_sha256`: `{identity.prompt_sha256}`",
        f"- `schema_sha256`: `{identity.schema_sha256}`",
        f"- `request_sha256`: `{identity.request_sha256}`",
        "",
        "Tin nhắn gửi model: system prompt, rồi từng ví dụ few-shot thành cặp user/assistant "
        "(JSON chuẩn hóa), cuối cùng là gói bằng chứng của ca.",
        "",
    ]
    for p in paths:
        lines += [f"### `{p.name}`", "", _fence(p.read_text(encoding="utf-8"),
                                                   "json" if p.suffix == ".json" else "markdown"),
                  ""]
    lines += [
        "## 4. Đầu vào: gói bằng chứng (`src/mra/ai/evidence.py`)",
        "",
        inspect.getdoc(evidence) or "",
        "",
        f"- Tối đa {evidence.MAX_RECORDS} bản ghi mỗi gói; bản ghi của đơn và liên kết trực tiếp "
        "đứng trước, rồi tới các tầng bổ sung.",
        "- Mọi bản ghi phải cùng `merchant_id` với phiên, nếu không `build_pack` báo `ScopeError`.",
        "- Gói còn PII sau khi che thì `build_pack` báo lỗi, không gửi model.",
        "- Khóa của gói: `as_of`, `merchant`, `order`, `forecast`, `records`, `rule_result`, "
        "`catalogue`, `included_layers`, `facts`.",
        "",
        "Trường được đưa vào gói theo loại bản ghi (mọi trường khác bị bỏ):",
        "",
        "| Loại | Trường |",
        "|---|---|",
    ]
    lines += [f"| `{k}` | {', '.join(v)} |" for k, v in evidence._FIELDS.items()]
    lines += [
        "",
        "## 5. Che dữ liệu cá nhân (`src/mra/governance/masking.py`)",
        "",
        inspect.getdoc(masking) or "",
        "",
        f"- Cột tên → token `{masking.TOKEN_PREFIX}` + {masking.TOKEN_LENGTH} ký tự: "
        + ", ".join(sorted(masking.NAME_COLUMNS)),
        "- Cột số tài khoản → `****` + 4 số cuối: " + ", ".join(sorted(masking.ACCOUNT_COLUMNS)),
        "- Cột văn bản tự do được quét tên: " + ", ".join(sorted(masking.FREE_TEXT_COLUMNS)),
        f"- Nhãn counterparty chung: xuất hiện ở ≥ {masking.GENERIC_LABEL_MIN_MERCHANTS} merchant.",
        "- Danh bạ tên gốc (`directory_for`) chỉ nằm trên máy để dò rò rỉ (G5), không gửi model.",
        "",
        "## 6. Đầu ra: schema `InvestigationResult` (`src/mra/ai/schemas.py`)",
        "",
        _fence(json.dumps(InvestigationResult.model_json_schema(), ensure_ascii=False, indent=2),
               "json"),
        "",
        "## 7. Guardrail G1–G9 (`src/mra/ai/guardrails.py`, hàm `check`)",
        "",
        "Guardrail nhận kết quả AI và kết quả rule riêng; số của engine luôn thắng.",
        "",
        "| Mã | Kiểm | Khi vi phạm |",
        "|---|---|---|",
        *_guardrail_rows(),
        "",
        "Có vi phạm bất kỳ → `status = human_review`. Chỉ G7 đơn lẻ còn được hiện như kết quả AI "
        "(cạnh kết luận rule); vi phạm khác → UI hiện bằng chứng và kết luận rule, nhãn "
        "\"chưa có phân tích AI\".",
        "",
        "Mẫu soạn sẵn:",
        "",
        f"- Cần người xem: \"{guardrails._REVIEW_TEXT}\"",
        f"- Chờ tiền về: \"{guardrails._WAIT_TEXT}\"",
        "",
        "Regex dùng trong guardrail:",
        "",
        _fence(
            "\n".join(
                f"{name} = {getattr(guardrails, name).pattern}"
                for name in ("_EXECUTED", "_LOSS", "_ACCOUNT", "_MONEY")
            )
        ),
        "",
        "## 8. Chế độ chạy và ca biên",
        "",
        "| `AI_MODE` | Hành vi |",
        "|---|---|",
        "| `live` | Gọi Claude (cần khóa), kết quả qua guardrail được ghi `ai_cache/` và "
        "`ai_results`; chi phí ghi `ai_runs` |",
        "| `cache` | Mặc định cho demo và giám khảo. Chỉ đọc `ai_cache/`, không gọi mạng |",
        "| `off` | Không AI (test, CI) |",
        "",
        f"Ca demo có kết quả AI bắt buộc: {', '.join(investigator.DEMO_ORDERS)}. "
        f"Mã khó (`--cases hard`): {', '.join(sorted(investigator.HARD_CODES))}.",
        "",
        "Khi AI không cho kết quả dùng được, UI vẫn hiện bằng chứng và kết luận của engine. "
        "Mã lỗi:",
        "",
        "| Mã | Nghĩa |",
        "|---|---|",
        *_error_rows(),
        "",
        "Ca biên của nội dung: IN_TRANSIT/NONE chỉ được `wait` (G9). Thiếu căn cứ hoặc nhiều "
        "ứng viên (chuyển khoản không nội dung, thẻ không rõ tuyến): prompt yêu cầu giữ mã của "
        "rule và đặt `human_review`. AI khác rule → hiện cả hai, rule là mặc định (G7).",
        "",
        "## 9. Kết quả eval",
        "",
    ]
    eval_doc = ROOT / "docs" / "ai_eval.md"
    lines.append(
        "Xem `docs/ai_eval.md`." if eval_doc.exists() else "Chưa có `docs/ai_eval.md` (AI-07)."
    )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    args.out.write_text(render(), encoding="utf-8")
    print(f"Đã ghi {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
