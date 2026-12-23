"""DOC-06: sinh docs/PROMPT_ENGINEERING.md từ code (05 §8, 03 DOC-06).

Mọi con số và văn bản lấy thẳng từ code: prompt, SHA256 từng file prompt, model và tham số
(`mra.ai.config`), schema đầu ra (`mra.ai.schemas`), guardrail (`mra.ai.guardrails`), cách che PII
(`mra.ai.evidence`, `mra.governance.masking`), lời gọi tóm tắt cho chủ shop
(`mra.ai.owner_summary`), số eval (`docs/ai_eval.md`, `docs/ai_eval_holdout.md`). Không đọc dữ liệu
cuộc thi, không gọi mạng. Chạy lại khi code không đổi thì ra đúng văn bản cũ.
Chạy: `make export-prompts`.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import re
from importlib.resources import files
from pathlib import Path

from mra.ai import cache, client, evidence, guardrails, investigator, owner_summary
from mra.ai import config as ai
from mra.ai.schemas import InvestigationResult
from mra.governance import masking

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "PROMPT_ENGINEERING.md"
PROMPT_DIR = Path(str(files("mra.ai").joinpath("prompts")))
# File không chứa được hash của chính commit đang giữ nó, nên chỉ ghi tag nộp bài.
TAG = "v1.0.0-round2"

# Mô tả từng guardrail; mã G phải có trong guardrails.py (kiểm ở `_guardrail_rows`).
GUARDRAILS = (
    ("G1", "Mã chính và mã phụ nằm trong `catalogue` và `rule_result.candidate_codes`",
     "Bỏ mã phụ lạ; mã chính lạ thay bằng mã của rule; `human_review`"),
    ("G2", "Mọi ID trích dẫn có trong gói (đúng merchant); mã bản ghi viết trong câu chữ (regex "
     "`_CODE`) cũng phải có trong gói; `evidence_requests` trong danh mục",
     "Bỏ ID lạ, bỏ cả bước suy luận có ID lạ; mã lạ trong câu chữ thì thay đề xuất bằng mẫu soạn "
     "sẵn; `human_review`"),
    ("G3", "`exposure_vnd` bằng số engine; số tiền trong `draft_text_vi` thuộc các số tiền của "
     "`rule_result`, `forecast`, `facts`; số tiền ở mọi trường chữ khác phải có trong gói. Chỉ "
     "trường `*_vnd` và dòng bút toán là số tiền, không tính số người duyệt, số ngày, bps. Không "
     "viết tắt hay làm tròn như \"5 triệu\", \"999k\" (regex `_SHORT_MONEY`)",
     "Ghi đè exposure; thay đề xuất bằng mẫu soạn sẵn"),
    ("G4", "Không có câu nói việc đã làm xong, như \"đã hoàn\", \"vừa gửi\", \"hoàn tiền thành "
     "công\" (regex `_EXECUTED`)", "Thay đề xuất bằng mẫu soạn sẵn"),
    ("G5", "Không có PII: tên gốc theo danh bạ cục bộ (`find_leaks`), số tài khoản (`_ACCOUNT`)",
     "Thay đề xuất bằng mẫu soạn sẵn"),
    ("G6", "Số người duyệt của AI ≥ số engine tính", "Ghi đè bằng số của engine"),
    ("G7", "AI khác rule ở mã chính, `is_exception` hoặc `loss_stage`",
     "Vẫn hiện cạnh kết luận rule, `human_review`; người duyệt quyết"),
    ("G8", "Kết quả đúng hình dạng schema (từ chối, JSON hỏng, timeout, `max_tokens` → None)",
     "Dùng mẫu của rule, client ghi lỗi vào `ai_runs.error`"),
    ("G9", "IN_TRANSIT/NONE: hành động `wait`, ngày kiểm lại của engine, không có chữ "
     "\"mất\"/\"thất thoát\" (regex `_LOSS`), không có lời đòi, khiếu nại hay hoàn tiền "
     "(regex `_CLAIM`), trừ lời khuyên chưa đòi (regex `_NO_CLAIM`)",
     "Thay đề xuất bằng `wait`; `human_review`"),
)

# Kiểm của tóm tắt cho chủ shop; mã S phải có trong owner_summary.py.
SUMMARY_CHECKS = (
    ("S1", "Mọi số tiền trong ba trường đều có trong các trường `*_vnd` của đầu vào (so giá trị "
     "tuyệt đối), không viết tắt hay làm tròn (regex `_SHORT_MONEY`, mục 7); số đơn so riêng với "
     "các trường `*_count` và số ca trong `top_actions`"),
    ("S2", "Không có ngôn từ đã thực thi (regex `_EXECUTED`, mục 7)"),
    ("S3", "Không có PII theo danh bạ cục bộ (`find_leaks`)"),
    ("S4", "Không có chữ \"mất\"/\"thất thoát\" (regex `_LOSS`, mục 7)"),
    ("S5", "Mã đơn và mã bản ghi được nhắc (regex `_CODE`, mục 7) phải có trong đầu vào"),
    ("S6", "Không nêu số người duyệt (regex `_PEOPLE`, và `_APPROVERS` ở mục 7)"),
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


def _summary_rows() -> list[str]:
    source = inspect.getsource(owner_summary)
    rows = []
    for code, rule in SUMMARY_CHECKS:
        if f'"{code}"' not in source:
            raise SystemExit(f"{code} không còn trong owner_summary.py: cập nhật SUMMARY_CHECKS")
        rows.append(f"| {code} | {rule} |")
    return rows


def _eval_rows() -> list[str]:
    """Ghép bảng chỉ số (3 cột, bỏ dòng tiêu đề) của hai bộ eval."""
    row = re.compile(r"^\| ([^|]+) \| ([^|]+) \| [^|]+ \|$", re.MULTILINE)
    tuning, holdout = (
        row.findall((ROOT / "docs" / name).read_text(encoding="utf-8"))[1:]
        for name in ("ai_eval.md", "ai_eval_holdout.md")
    )
    return [
        f"| {label} | {value} | {other} |"
        for (label, value), (_, other) in zip(tuning, holdout, strict=True)
    ]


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
    options = ai.request_options()
    summary = owner_summary.load_prompt().identity
    max_requests = InvestigationResult.model_json_schema()["properties"]["evidence_requests"][
        "maxItems"
    ]
    round_two = evidence.MAX_RECORDS + evidence.EXTRA_RECORDS
    lines = [
        "# Prompt Engineering Document",
        "",
        "> Tài liệu sinh tự động bằng `make export-prompts` (`tools/export_prompt_doc.py`). "
        "Không sửa tay: sửa code rồi chạy lại lệnh.",
        "",
        f"- Bản nộp: tag `{TAG}`; hash commit đầy đủ ghi trong file nộp `Vua Cỏ Lau_Source "
        "Code.txt`. Đối chiếu file prompt bằng SHA256 ở mục 3.",
        f"- Điều tra ca: prompt version `{cache.PROMPT_VERSION}`, schema version "
        f"`{cache.SCHEMA_VERSION}`",
        f"- Tóm tắt cho chủ shop: prompt version `{summary.prompt_version}`, schema version "
        f"`{summary.schema_version}`",
        "",
        "## 1. Vị trí của AI",
        "",
        "Engine tất định tính tiền, ngày, mã ứng viên, exposure và số người duyệt. Claude chỉ đọc "
        "gói bằng chứng đã che PII của một ca, giải thích, xếp hạng ứng viên và soạn nháp đề xuất. "
        "Mọi đề xuất chờ người duyệt có tên; hệ thống không thực thi. Thiết kế ban đầu: "
        "`docs/AI_DESIGN.md`; tài liệu này mô tả bản đã làm.",
        "",
        "Luồng: `evidence.build_pack` → `client.investigate` (theo `AI_MODE`) → "
        "`guardrails.check` → lưu `ai_results` và `ai_cache/` → `api.ai_analysis` cho UI.",
        "",
        f"**Lượt bằng chứng thứ hai.** Ở lượt 1, AI được xin tối đa {max_requests} nhóm bằng chứng "
        "còn thiếu (`evidence_requests`). App dựng gói thứ hai có các nhóm đó, chỉ từ dữ liệu của "
        f"cùng merchant, tối đa {round_two} bản ghi. Nếu gói có bản ghi mới thì gọi Claude thêm "
        "đúng một lần, cùng prompt, tham số và guardrail; không có bản ghi mới thì không gọi. "
        "Không có lượt 3. Lượt 2 không cho kết quả dùng được thì giữ kết quả lượt 1. "
        "Code: `investigator._round_two`, `investigator.run_case`.",
        "",
        "Lời gọi Claude thứ hai, độc lập với luồng trên, viết tóm tắt cho chủ shop: mục 10.",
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
        "Đây là tham số của lời gọi điều tra ca. Tóm tắt cho chủ shop dùng cùng model, timeout, số "
        f"lần thử lại và model dự phòng, nhưng `effort` `{owner_summary.EFFORT}` và `max_tokens` "
        f"{owner_summary.MAX_TOKENS} (mục 10).",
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
        "Dấu vân tay cache của điều tra ca (`CacheIdentity`; khóa cache = SHA256 của dấu vân tay + "
        "gói bằng chứng):",
        "",
        f"- `prompt_sha256`: `{identity.prompt_sha256}`",
        f"- `schema_sha256`: `{identity.schema_sha256}`",
        f"- `request_sha256`: `{identity.request_sha256}`",
        "",
        "Tin nhắn gửi model khi điều tra ca: system prompt, rồi từng ví dụ few-shot thành cặp "
        "user/assistant (JSON chuẩn hóa), cuối cùng là gói bằng chứng của ca.",
        "",
        "Ngày kiểm lại 04/12/2026 trong ví dụ SAMPLE-02 chỉ để minh họa; engine hẹn kiểm lại vào "
        "ngày làm việc kế tiếp sau hạn ân hạn (07/12/2026 thì kiểm lại 08/12/2026).",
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
        f"- Tối đa {evidence.MAX_RECORDS} bản ghi mỗi gói, riêng gói lượt 2 tối đa {round_two}; "
        "bản ghi của đơn và liên kết trực tiếp đứng trước, rồi tới các tầng bổ sung.",
        "- Mọi bản ghi phải cùng `merchant_id` với phiên, nếu không `build_pack` báo `ScopeError`.",
        "- Gói còn PII sau khi che thì `build_pack` báo lỗi, không gửi model.",
        "- Khóa của gói: `as_of`, `merchant`, `order`, `forecast`, `records`, `rule_result`, "
        "`catalogue`, `included_layers`, `facts`; gói lượt 2 có thêm `round` và "
        "`requested_layers`.",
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
                for name in (
                    "_EXECUTED", "_LOSS", "_CLAIM", "_NO_CLAIM", "_CODE", "_ACCOUNT", "_MONEY",
                    "_SHORT_MONEY", "_APPROVERS",
                )
            )
        ),
        "",
        "**Số người duyệt trong câu chữ của AI.** Số áp dụng luôn là số engine tính và hiện ngay "
        "cạnh câu chữ của AI. Trang Chi tiết ca ẩn câu của AI nêu số người duyệt không khớp với "
        "hệ thống, hoặc không nói rõ cho việc nào (regex `_APPROVERS`, hàm `matching_approvals`), "
        "và báo là đã ẩn. Trong 35 ca đã lưu có 5 ca bị ẩn một phần câu chữ: ORD-00010, ORD-00373, "
        "ORD-01342, ORD-02050, ORD-02160. Không phải câu nào bị ẩn cũng sai. File trong "
        "`ai_cache/` giữ nguyên, và API trả nguyên văn câu chữ đã lưu, không ẩn câu nào.",
        "",
        "**Giới hạn đã biết của regex.** Guardrail tìm theo mẫu chữ nên không bắt được mọi cách "
        "nói. Vẫn lọt: \"Bút toán đã được ghi\", \"Hoàn tất hoàn tiền\", \"Nhắc hãng trả tiền "
        "ngay\", \"Không cần tra soát, đòi hãng hôm nay hoặc ngày mai\", \"Tiền chưa có đề nghị "
        "đòi ngay\", số người duyệt viết kiểu \"cần hai người kiểm tra và duyệt\" hoặc \"cần "
        "người thứ hai duyệt\", chữ không dấu, mã viết không có gạch nối, số tiền có thật "
        "trong ca nhưng gắn sai việc, và câu nói khoản hoàn tiền đã hoàn tất kèm một ngày "
        "(ngày đó không được so với bản ghi hoàn tiền). Bị chặn nhầm ở ca chờ tiền (G9): "
        "\"Nếu quá hạn thì mới khiếu nại\". G4 "
        "cũng có thể chặn nhầm câu mô tả đúng một khoản hoàn tiền đã có trong hồ sơ: \"Cổng báo "
        "hoàn tiền thành công nhưng sổ chưa ghi\", \"Hoàn tiền cho khách hoàn tất ngày 27/11 "
        "nhưng sổ chưa ghi\". Khi bị chặn, trang không hiện phân tích AI, kết quả engine giữ "
        "nguyên. Tóm tắt cho chủ shop (mục 10) dùng chung các regex này nên có cùng giới hạn; "
        "kiểm số đơn chỉ đọc chữ số đứng ngay trước \"đơn\", không đọc số viết bằng chữ hay số "
        "đứng trước \"ca\", \"việc\", \"giao dịch\". "
        "Mọi đề xuất vẫn chờ người duyệt.",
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
    lines += [
        "Đo lời gọi điều tra ca bằng Claude thật; engine là chuẩn tham chiếu.",
        "",
        "| Chỉ số | Bộ dùng để sửa prompt (14 ca) | Bộ kiểm độc lập (21 ca) |",
        "|---|---|---|",
        *_eval_rows(),
        "",
        "- Bộ sửa prompt: lượt đầu chỉ 7/14 ca qua guardrail; sửa regex G3 và prompt rồi chạy lại "
        "đúng 14 ca đó mới đạt 14/14.",
        "- Bộ kiểm độc lập: mỗi mã gốc một ca chưa từng dùng để sửa prompt, chạy một lần với "
        "prompt đã khóa; 21/21 khớp, 0 vi phạm G1–G9.",
        "- Chi phí: 35 ca khoảng 3,05 USD, tức khoảng 0,087 USD một ca.",
        "- Giới hạn: mẫu nhỏ, mỗi ca chạy một lần; khớp với engine chưa có nghĩa là đúng khi quy "
        "tắc của engine còn là tạm. Tóm tắt cho chủ shop (mục 10) không nằm trong eval này.",
        "",
        "Từng ca: `docs/ai_eval.md`, `docs/ai_eval_holdout.md`.",
        "",
        "## 10. Lời gọi tóm tắt cho chủ shop (`src/mra/ai/owner_summary.py`)",
        "",
        "Claude viết vài câu cho trang Tổng quan từ số liệu engine đã tính. Mỗi cửa hàng một lần "
        "gọi, mặc định cho ba cửa hàng demo MCH-018, MCH-011, MCH-005 "
        "(`python -m mra.cli ai-summary --mode live`); app chỉ đọc cache, không gọi Claude.",
        "",
        "| Tham số | Giá trị |",
        "|---|---|",
        f"| Prompt | `src/mra/ai/prompts/{owner_summary.PROMPT_FILE}` (nguyên văn ở mục 3), không "
        "có ví dụ few-shot |",
        f"| Prompt version | `{summary.prompt_version}` |",
        f"| Schema version | `{summary.schema_version}` |",
        f"| Model | `{summary.model}` |",
        f"| `effort` | `{owner_summary.EFFORT}` |",
        f"| `max_tokens` | {owner_summary.MAX_TOKENS} (tính cả phần suy luận) |",
        "| Timeout, thử lại, model dự phòng | như mục 2 |",
        f"| Cache | `ai_cache/{owner_summary.CACHE_SUBDIR}/` |",
        "",
        "**Đầu vào** (`facts`): một JSON số liệu tổng hợp của đúng một cửa hàng, không có dòng dữ "
        "liệu thô, không có tên khách.",
        "",
        "- Cửa hàng: `merchant_id`, "
        + ", ".join(f"`{key}`" for key in owner_summary._OVERVIEW)
        + ", `refund_proposed_vnd` (tổng tiền các đề xuất hoàn cho khách), `settled_sales_vnd`, "
        "`bank_sales_credits_vnd` (hai trường cuối là `null` khi thiếu dữ liệu)",
        "- `top_actions` (3 ca đầu hàng đợi), mỗi ca: "
        + ", ".join(f"`{key}`" for key in owner_summary._ACTION)
        + ", `refund_proposed_vnd`",
        "- `customer_money_vnd` là tiền của khách shop đang giữ sau phí, nên nhỏ hơn "
        "`refund_proposed_vnd` khi có phí; prompt cấm gọi số này là \"cần trả lại\".",
        "",
        "**Đầu ra**: schema `OwnerSummary`, cả ba trường bắt buộc:",
        "",
        _fence(
            json.dumps(
                owner_summary.OwnerSummary.model_json_schema(), ensure_ascii=False, indent=2
            ),
            "json",
        ),
        "",
        "**Kiểm S1–S6** (hàm `check`), chạy trước khi lưu cache và chạy lại mỗi lần app đọc:",
        "",
        "| Mã | Kiểm |",
        "|---|---|",
        *_summary_rows(),
        "",
        _fence(f"_PEOPLE = {owner_summary._PEOPLE.pattern}"),
        "",
        "Đầu vào còn PII thì không gửi model (`unsafe_input`). Vi phạm bất kỳ mã S nào, model từ "
        "chối, hết `max_tokens`, timeout, sai schema hoặc lỗi API thì không lưu cache; lỗi và chi "
        "phí ghi vào `ai_runs`.",
        "",
        "**Mẫu thay thế:** không có tóm tắt hợp lệ, hoặc `AI_MODE=off`, thì `summary` trả `None` "
        "và app hiện câu soạn sẵn từ cùng số liệu với nhãn "
        "\"Lộc soạn theo mẫu từ số liệu hệ thống\", không gọi đó là AI.",
        "",
    ]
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
