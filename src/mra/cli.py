"""Dòng lệnh: ``python -m mra.cli <lệnh>``.

- ``forecast [--check-practice] [--out reports/forecast.csv]``: forecast cho mọi đơn, ghi CSV
  (file bị ignore vì chứa dữ liệu đơn), so với tập luyện tập nếu có ``--check-practice``.
- ``case <order_id> --merchant <merchant_id>``: ca của một đơn (mã, exposure, owner, tuổi nợ,
  bằng chứng, đề xuất + nháp). Chỉ in số liệu và mã, không in tên người.
- ``run --all [--report reports/run_summary.json] [--csv reports/order_results.csv]``: chạy mọi đơn
  (DEV-12), ghi run_summary.json, order_results.csv (bị ignore) và bảng cases/actions của
  results.sqlite. ``run --merchant <id>``: chỉ kết quả của một merchant. Mã thoát 1 nếu còn đơn
  UNCLASSIFIED (mục tiêu 0).
- ``ai --cases demo|hard|eval|holdout|all [--mode live|cache]``: điều tra, lưu kết quả đã kiểm.

Không in tên người mua, tên người trả hay số tài khoản.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from contextlib import nullcontext
from pathlib import Path

from mra import api, config, loader, pipeline
from mra.fmt import dmy, vnd
from mra.forecast import (
    check_practice,
    forecast_all,
    practice_path,
    read_practice,
    write_forecast_csv,
)
from mra.linking import links_for
from mra.store import Store
from mra.types import ScopeError


def cmd_forecast(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    ds = loader.load(args.db)
    forecasts = forecast_all(ds, links_for(ds))
    out = write_forecast_csv(forecasts.values(), args.out)
    with_net = sum(f.contractual_net_vnd is not None for f in forecasts.values())
    with_date = sum(f.expected_payout_date is not None for f in forecasts.values())
    print(
        f"Forecast {len(forecasts)} đơn ({with_net} có net, {with_date} có ngày payout) → {out}"
    )
    status = 0
    if args.check_practice:
        path = args.practice or practice_path()
        if not path.is_file():
            print(f"LỖI: không thấy {path}. Chạy make setup trước.", file=sys.stderr)
            return 1
        matched, total, mismatches = check_practice(forecasts, read_practice(path))
        print(f"practice match: {matched}/{total}")
        for m in mismatches:
            print(f"  LỆCH {m.order_id} {m.column}: kỳ vọng {m.expected!r}, tính ra {m.actual!r}")
        status = 0 if matched == total else 1
    print(f"Thời gian: {time.perf_counter() - started:.2f} s")
    return status


def _date(text: str | None) -> str:
    from datetime import date

    return dmy(date.fromisoformat(text)) if text else "—"


def cmd_case(args: argparse.Namespace) -> int:
    if args.db is not None:
        config.DB_PATH = args.db
        api.reset()
    try:
        fc = api.forecast(args.order_id, args.merchant)
        c = api.case(args.order_id, args.merchant)
    except api.ScopeError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    except NotImplementedError as exc:
        print(f"Chưa hỗ trợ: {exc}", file=sys.stderr)
        return 2
    overdue = "—" if c["days_overdue"] is None else f"{c['days_overdue']} ngày"
    print(f"Ca {c['case_id']} · đơn {args.order_id} · {c['merchant_id']}")
    print(
        f"Mã chính: {c['primary_code']} ({c['primary_name']}) · {c['priority']} · "
        f"{c['loss_stage']}" + (" · ngoại lệ" if c["is_exception"] else "")
    )
    if c["secondary_codes"]:
        print(f"Mã phụ: {', '.join(c['secondary_codes'])}")
    print(
        f"Exposure: {vnd(c['exposure_vnd'], signed=True)} · Owner: {c['owner_team'] or '—'} · "
        f"Quá hạn: {overdue} ({c['aging_bucket']}) · Kiểm lại: {_date(c['next_check_date'])}"
    )
    print(
        f"Forecast: net {vnd(fc['contractual_net_vnd'])} · payout "
        f"{_date(fc['expected_payout_date'])} · hết ân hạn {_date(fc['grace_end_date'])}"
    )
    print(f"Bằng chứng: {', '.join(c['evidence_ids'])}")
    if not c["actions"]:
        print("Đề xuất: không có (không hành động)")
    for i, action in enumerate(c["actions"], 1):
        print(
            f"Đề xuất {i} [{action['action_id']}]: {action['type']} → {action['recipient']} · "
            f"{vnd(action['amount_vnd'])} · {action['required_approvals']} người duyệt · "
            f"{'có' if action['changes_books'] else 'không'} đổi sổ · trạng thái {action['status']}"
        )
        for line in action["journal_lines"]:
            print(f"    Bút toán đề xuất: TK {line[0]} Nợ {vnd(line[1])} / Có {vnd(line[2])}")
        if action["draft_text"]:
            print("    --- nháp ---")
            for text in action["draft_text"].splitlines():
                print(f"    {text}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    ds = loader.load(args.db or config.DB_PATH)
    loaded = time.perf_counter()
    try:
        result = pipeline.run(ds, merchant_id=args.merchant)
    except ScopeError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    evaluated = time.perf_counter()
    synced = None
    if not args.no_store:
        # chỉ dọn ca cũ khi chạy toàn bộ đơn; chạy một merchant không đụng ca của merchant khác
        kb = Store(args.results_db)
        synced = kb.sync_cases(result.cases, prune=result.merchant_id is None)
        if result.merchant_id is not None:
            synced["removed_actions"] += kb.withdraw_missing(result.merchant_id, result.cases)
    stored = time.perf_counter()
    csv_path = pipeline.write_order_csv(result.orders, args.csv)
    finished = time.perf_counter()
    summary = pipeline.summarize(
        result,
        runtime_seconds=finished - started,
        timings={
            "load": loaded - started,
            "evaluate": evaluated - loaded,
            "store": stored - evaluated,
            "csv": finished - stored,
        },
    )
    report = pipeline.write_summary(summary, args.report)

    review = summary["needs_review"]["cases"]
    print(
        f"Chạy {summary['orders']} đơn ({summary['scope']}) · {summary['cases']} ca · "
        f"UNCLASSIFIED {summary['unclassified']} · cần xem lại {review} ca"
    )
    print(
        f"Exposure: {vnd(summary['exposure_positive_vnd'], signed=True)} / "
        f"{vnd(summary['exposure_negative_vnd'])} · Đang về (IN_TRANSIT): "
        f"{summary['in_transit']['orders']} đơn, {vnd(summary['in_transit']['amount_vnd'])}"
    )
    counts = [(code, b["orders"]) for code, b in summary["by_primary_code"].items() if b["orders"]]
    counts.sort(key=lambda item: (-item[1], item[0]))
    print("Theo mã chính: " + " · ".join(f"{code} {n}" for code, n in counts))
    for order_id, reason in summary["unclassified_orders"].items():
        print(f"  UNCLASSIFIED {order_id}: {reason}")
    outputs = [str(report), str(csv_path)]
    if synced is not None:
        outputs.append(f"{args.results_db} ({synced['cases']} ca, {synced['actions']} đề xuất)")
    print("→ " + " · ".join(outputs))
    print(f"Thời gian: {summary['runtime_seconds']:.2f} s (commit {summary['commit'][:12]})")
    return 1 if summary["unclassified"] else 0


def cmd_ai(args: argparse.Namespace) -> int:
    from mra.ai import config as ai_config
    from mra.ai.investigator import MODEL_SOURCES, run_case, select_cases

    mode = args.mode or config.ai_mode()
    if mode == "off":
        print("AI_MODE=off. Chọn --mode cache hoặc --mode live để chạy điều tra.")
        return 2
    previous_mode = os.environ.get("AI_MODE")
    previous_db = config.DB_PATH
    os.environ["AI_MODE"] = mode
    if args.db is not None:
        config.DB_PATH = args.db
        api.reset()
    try:
        selected = select_cases(args.cases)
        store = Store(args.results_db)
        total_cost = 0.0
        results = needs_review = unavailable = 0
        session = ai_config.make_client() if mode == "live" else nullcontext()
        with session as client:
            for order_id, merchant_id in selected:
                try:
                    outcome = run_case(
                        order_id, merchant_id, store=store, directory=args.cache_dir, client=client
                    )
                except (ScopeError, NotImplementedError, ValueError) as exc:
                    unavailable += 1
                    print(f"{order_id} · chưa có phân tích AI · {type(exc).__name__}")
                    continue
                total_cost += outcome.estimated_cost_usd
                if outcome.source not in MODEL_SOURCES or outcome.result is None:
                    unavailable += 1
                    print(f"{order_id} · chưa có phân tích AI · {outcome.error or outcome.source}")
                    continue
                results += 1
                status = outcome.result["status"]
                needs_review += status == "human_review"
                issues = ", ".join(filter(None, [*outcome.violations, outcome.error]))
                detail = f" · {issues}" if issues else ""
                print(f"{order_id} · {outcome.source} · {status}{detail}")
                unavailable += int(outcome.error is not None)
        print(
            f"AI_MODE={mode} · {results}/{len(selected)} ca có kết quả · "
            f"cần người duyệt {needs_review} · lỗi hoặc thiếu cache {unavailable} · "
            f"chi phí ước tính {total_cost:.6f} USD"
        )
        return int(bool(unavailable) or not selected)
    finally:
        if previous_mode is None:
            os.environ.pop("AI_MODE", None)
        else:
            os.environ["AI_MODE"] = previous_mode
        if args.db is not None:
            config.DB_PATH = previous_db
            api.reset()


def cmd_ai_summary(args: argparse.Namespace) -> int:
    """EXT-06: tóm tắt cho chủ shop. live gọi Claude và lưu cache; cache chỉ đọc lại."""
    from mra.ai import config as ai_config
    from mra.ai import owner_summary

    mode = args.mode or config.ai_mode()
    if mode == "off":
        print("AI_MODE=off. Chọn --mode cache hoặc --mode live.")
        return 2
    previous = os.environ.get("AI_MODE")
    os.environ["AI_MODE"] = mode
    try:
        missing, total_cost = 0, 0.0
        store = Store(args.results_db)
        session = ai_config.make_client() if mode == "live" else nullcontext()
        with session as client:
            for merchant_id in args.merchants:
                if mode == "live":
                    result, violations, cost, error = owner_summary.generate(
                        merchant_id, client=client, store=store
                    )
                    total_cost += cost
                else:
                    result, violations, error = owner_summary.summary(merchant_id), (), None
                missing += result is None
                state = "có tóm tắt" if result else f"dùng mẫu soạn sẵn · {error or 'chưa có'}"
                issues = f" · {', '.join(violations)}" if violations else ""
                print(f"{merchant_id} · {state}{issues}")
        print(f"AI_MODE={mode} · chi phí ước tính {total_cost:.6f} USD")
        return int(bool(missing))
    finally:
        if previous is None:
            os.environ.pop("AI_MODE", None)
        else:
            os.environ["AI_MODE"] = previous


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m mra.cli", description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=None, help="SQLite (mặc định data/work/)")
    sub = parser.add_subparsers(dest="command", required=True)

    fc = sub.add_parser("forecast", help="forecast net + ngày payout cho mọi đơn")
    fc.add_argument("--check-practice", action="store_true", help="so với practice_t2_payouts.csv")
    fc.add_argument("--practice", type=Path, default=None, help="đường dẫn CSV luyện tập khác")
    fc.add_argument("--out", type=Path, default=config.REPORTS_DIR / "forecast.csv")
    fc.set_defaults(func=cmd_forecast)

    cs = sub.add_parser("case", help="ca của một đơn: mã, exposure, đề xuất")
    cs.add_argument("order_id")
    cs.add_argument("--merchant", required=True, help="merchant_id của phiên (bắt buộc)")
    cs.set_defaults(func=cmd_case)

    rn = sub.add_parser("run", help="chạy mọi đơn, ghi run_summary.json + order_results.csv")
    scope = rn.add_mutually_exclusive_group(required=True)
    scope.add_argument("--all", action="store_true", help="toàn bộ 2.400 đơn")
    scope.add_argument("--merchant", default=None, help="chỉ kết quả của một merchant")
    rn.add_argument("--report", type=Path, default=config.REPORTS_DIR / "run_summary.json")
    rn.add_argument("--csv", type=Path, default=config.REPORTS_DIR / "order_results.csv")
    rn.add_argument(
        "--results-db", type=Path, default=config.RESULTS_DB_PATH, help="kho kết quả SQLite"
    )
    rn.add_argument("--no-store", action="store_true", help="không ghi bảng cases/actions")
    rn.set_defaults(func=cmd_run)

    ai = sub.add_parser("ai", help="điều tra ca qua Claude hoặc đọc cache")
    ai.add_argument("--cases", choices=("demo", "hard", "eval", "holdout", "all"), required=True)
    ai.add_argument("--mode", choices=("live", "cache"), help="mặc định theo AI_MODE")
    ai.add_argument("--results-db", type=Path, default=config.RESULTS_DB_PATH)
    ai.add_argument("--cache-dir", type=Path, default=config.AI_CACHE_DIR)
    ai.set_defaults(func=cmd_ai)

    sm = sub.add_parser("ai-summary", help="tóm tắt AI cho chủ shop (EXT-06)")
    sm.add_argument("--merchants", nargs="+", default=["MCH-018", "MCH-011", "MCH-005"])
    sm.add_argument("--mode", choices=("live", "cache"), help="mặc định theo AI_MODE")
    sm.add_argument("--results-db", type=Path, default=config.RESULTS_DB_PATH)
    sm.set_defaults(func=cmd_ai_summary)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
