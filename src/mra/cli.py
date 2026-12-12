"""Dòng lệnh: ``python -m mra.cli <lệnh>``.

- ``forecast [--check-practice] [--out reports/forecast.csv]``: forecast cho mọi đơn, ghi CSV
  (file bị ignore vì chứa dữ liệu đơn), so với tập luyện tập nếu có ``--check-practice``.

Không in tên người mua, tên người trả hay số tài khoản.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from mra import config, loader
from mra.forecast import (
    check_practice,
    forecast_all,
    practice_path,
    read_practice,
    write_forecast_csv,
)
from mra.linking import links_for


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m mra.cli", description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=None, help="SQLite (mặc định data/work/)")
    sub = parser.add_subparsers(dest="command", required=True)

    fc = sub.add_parser("forecast", help="forecast net + ngày payout cho mọi đơn")
    fc.add_argument("--check-practice", action="store_true", help="so với practice_t2_payouts.csv")
    fc.add_argument("--practice", type=Path, default=None, help="đường dẫn CSV luyện tập khác")
    fc.add_argument("--out", type=Path, default=config.REPORTS_DIR / "forecast.csv")
    fc.set_defaults(func=cmd_forecast)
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
