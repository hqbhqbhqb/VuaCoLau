"""Dòng lệnh: ``python -m mra.cli <lệnh>``.

- ``forecast [--check-practice] [--out reports/forecast.csv]``: forecast cho mọi đơn, ghi CSV
  (file bị ignore vì chứa dữ liệu đơn), so với tập luyện tập nếu có ``--check-practice``.
- ``case <order_id> --merchant <merchant_id>``: ca của một đơn (mã, exposure, owner, tuổi nợ,
  bằng chứng, đề xuất + nháp). Chỉ in số liệu và mã, không in tên người.
- ``run --all [--report reports/run_summary.json] [--csv reports/order_results.csv]``: chạy mọi đơn
  (DEV-12), ghi run_summary.json, order_results.csv (bị ignore) và bảng cases/actions của
  results.sqlite. ``run --merchant <id>``: chỉ kết quả của một merchant. Mã thoát 1 nếu còn đơn
  UNCLASSIFIED (mục tiêu 0).

Không in tên người mua, tên người trả hay số tài khoản.
"""

from __future__ import annotations

import argparse
import sys
import time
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
        synced = Store(args.results_db).sync_cases(result.cases, prune=result.merchant_id is None)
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
