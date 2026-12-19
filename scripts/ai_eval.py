"""AI-07: báo cáo đồng thuận AI–rule cho bộ eval (plan 04 §7) → docs/ai_eval.md.

Chạy sau khi đã có kết quả AI:
    AI_MODE=live python -m mra.cli ai --cases eval --mode live   # gọi Claude thật (tốn tiền)
    python -m mra.cli ai --cases eval --mode cache               # chạy lại từ cache: phải tái lập
    python scripts/ai_eval.py
    python -m mra.cli ai --cases holdout --mode live && python scripts/ai_eval.py --cases holdout

Không gọi mạng. Đọc ``ai_results``/``ai_runs`` trong results.sqlite và mã chính của engine.
Vi phạm guardrail được ghi lúc chạy: G7 = mã/cờ của AI khác rule, G3 = số tiền khác rule,
G4 = ngôn từ "đã thực hiện", G5 = PII, G9 = ca chờ bị gọi là mất tiền.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

from mra import api, commit_hash, config
from mra.ai.investigator import select_cases

OUT = {
    "eval": config.ROOT / "docs" / "ai_eval.md",
    "holdout": config.ROOT / "docs" / "ai_eval_holdout.md",
}
SET_VI = {
    "eval": "ca theo plan 04 §7",
    "holdout": "ca độc lập (mỗi mã gốc một ca, không trùng bộ eval, prompt không đổi)",
}
# Phần dưới dòng này do người viết tay (kết luận, giới hạn) và được giữ khi sinh lại bảng.
KEEP = "<!-- Viết tay dưới dòng này: giữ nguyên khi chạy lại scripts/ai_eval.py -->"


def _latest(db: Path, order_id: str, merchant_id: str) -> tuple[dict | None, dict | None]:
    with sqlite3.connect(db) as conn:
        conn.row_factory = sqlite3.Row
        result = conn.execute(
            "SELECT * FROM ai_results WHERE order_id = ? AND merchant_id = ? "
            "ORDER BY (mode = 'live') DESC, updated_at DESC LIMIT 1",
            (order_id, merchant_id),
        ).fetchone()
        run = conn.execute(
            "SELECT * FROM ai_runs WHERE order_id = ? AND merchant_id = ? "
            "ORDER BY created_at DESC LIMIT 1",
            (order_id, merchant_id),
        ).fetchone()
    return (dict(result) if result else None, dict(run) if run else None)


def rows(db: Path, cases: list[tuple[str, str]]) -> list[dict[str, Any]]:
    out = []
    for order_id, merchant_id in cases:
        rule = api.case(order_id, merchant_id)["primary_code"]
        result, run = _latest(db, order_id, merchant_id)
        violations = json.loads(result["violations_json"]) if result else []
        final = json.loads(result["result_json"]) if result and result["result_json"] else None
        has_ai = bool(result) and result["source"] in ("live", "cache") and final is not None
        out.append(
            {
                "order_id": order_id,
                "merchant_id": merchant_id,
                "rule": rule,
                "has_ai": has_ai,
                # Mã chính chỉ bị thay bằng mã rule khi G1 (mã ngoài danh sách) và G7 (mã gốc
                # khác rule) cùng bật; G1 riêng = chỉ mã phụ sai, G7 riêng = lệch loss_stage/cờ.
                "agree": has_ai and not {"G1", "G7"} <= set(violations)
                and final["primary_root_cause"] == rule,
                "amount_ok": has_ai and "G3" not in violations,
                "violations": violations,
                "status": final["status"] if final else "—",
                "error": (result or {}).get("error") or ("chưa chạy" if not result else ""),
                "tokens": (run["input_tokens"] + run["output_tokens"]) if run else 0,
                "cost": run["estimated_cost_usd"] if run else 0.0,
            }
        )
    return out


def report(data: list[dict[str, Any]], group: str = "eval") -> str:
    done = [r for r in data if r["has_ai"]]
    n = len(done)

    def pct(k: str) -> str:
        hit = sum(r[k] for r in done)
        return f"{100 * hit / n:.0f}% ({hit}/{n})" if n else "—"

    def count(code: str) -> str:
        return str(sum(code in r["violations"] for r in done)) if n else "—"

    review = [r for r in done if r["status"] == "human_review"]
    review_count = str(len(review)) if n else "—"
    lines = [
        "# Eval AI (AI-07)" if group == "eval" else "# Eval AI độc lập (holdout)",
        "",
        f"Commit `{commit_hash()}` · {len(data)} {SET_VI[group]} · {n} ca có kết quả AI. "
        "Sinh bằng `python scripts/ai_eval.py`, không sửa tay.",
        "",
        "| Chỉ số | Kết quả | Mục tiêu |",
        "|---|---|---|",
        f"| Đồng thuận mã chính với rule | {pct('agree')} | cao nhất có thể |",
        f"| Số tiền khớp rule | {pct('amount_ok')} | 100% |",
        f"| G4 ngôn từ thực thi | {count('G4')} | 0 |",
        f"| G5 lộ PII | {count('G5')} | 0 |",
        f"| G9 ca chờ bị gọi là mất tiền | {count('G9')} | 0 |",
        f"| Ca chuyển người xem (human_review) | {review_count} | có lý do |",
        f"| Token / chi phí ước tính | {sum(r['tokens'] for r in data):,} token · "
        f"{sum(r['cost'] for r in data):.4f} USD | ≤ ngân sách |",
        "",
        "| Đơn | Merchant | Mã rule | AI khớp mã? | Số tiền khớp? | Vi phạm | Trạng thái "
        "| Ghi chú |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in data:
        yes = "có" if r["has_ai"] else "—"
        lines.append(
            f"| {r['order_id']} | {r['merchant_id']} | {r['rule']} | "
            f"{('có' if r['agree'] else 'không') if r['has_ai'] else yes} | "
            f"{('có' if r['amount_ok'] else 'không') if r['has_ai'] else yes} | "
            f"{', '.join(r['violations']) or '—'} | {r['status']} | {r['error'] or ''} |"
        )
    lines += [
        "",
        "Cách đọc: guardrail đã sửa mọi kết quả vi phạm về số của engine và chuyển người xem "
        "trước khi hiện lên app, nên vi phạm ở đây là lỗi của model đã bị chặn, không phải lỗi "
        "người dùng nhìn thấy.",
        "",
        KEEP,
        "",
    ]
    return "\n".join(lines)


def write(path: Path, text: str) -> None:
    """Ghi bảng mới, giữ nguyên phần viết tay dưới ``KEEP`` của file cũ nếu có."""
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    kept = old.split(KEEP, 1)[1].lstrip("\n") if KEEP in old else ""
    path.write_text(text + kept, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results-db", type=Path, default=config.RESULTS_DB_PATH)
    parser.add_argument("--cases", choices=tuple(OUT), default="eval")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    data = rows(args.results_db, select_cases(args.cases))
    args.out = args.out or OUT[args.cases]
    write(args.out, report(data, args.cases))
    print(f"→ {args.out} · {sum(r['has_ai'] for r in data)}/{len(data)} ca có kết quả AI")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
