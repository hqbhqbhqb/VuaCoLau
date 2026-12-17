"""QA-07. Chạy sau make setup. Dùng --check để đối chiếu mà không ghi đè oracle."""

import argparse
import csv
import os
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DB = Path(os.getenv("MRA_DATA_DIR", DATA / "work")) / "revenue_assurance.sqlite"
CSV = DATA / "raw/ai-merchant-revenue-assurance/practice_set/practice_t2_payouts.csv"
OUTPUT = ROOT / "tests/oracle/signal_counts.yaml"


def measure(db, practice):
    db.execute("CREATE TEMP TABLE practice(order_id TEXT PRIMARY KEY, net INTEGER, payout TEXT)")
    with practice.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        db.executemany(
            "INSERT INTO practice VALUES (?,?,?)",
            (
                (r["order_id"], r["contractual_net_vnd"] or None, r["expected_payout_date"] or None)
                for r in reader
            ),
        )
    setup, *queries = Path(__file__).with_suffix(".sql").read_text(encoding="utf8").split("\n-- @ ")
    db.executescript(setup)
    signals = {}
    for part in queries:
        title, query = part.split("\n", 1)
        key, description = title.split(" | ")
        rows = sorted(db.execute(query))
        ids = [r[0] for r in rows]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{key} có ID trùng")
        amounts = [int(r[1]) for r in rows if r[1] is not None]
        record = dict(description=description, count=len(rows), total_vnd=sum(amounts))
        if key in ("chargeback", "capital") and amounts:
            record.update(min_vnd=min(amounts), max_vnd=max(amounts))
        if rows and len(rows[0]) == 3:
            record["groups"] = dict(sorted(Counter(r[2] for r in rows).items()))
            if key == "practice":
                record["mismatch_ids"] = [r[0] for r in rows if r[2] != "match"]
        record["ids"] = ids
        signals[key] = record
    return signals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--practice", type=Path, default=CSV)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with closing(sqlite3.connect(DB.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        signals = measure(db, args.practice)
    if args.check:
        expected = yaml.safe_load(OUTPUT.read_text(encoding="utf8"))["signals"]
        diff = [
            k for k in sorted(expected.keys() | signals.keys()) if expected.get(k) != signals.get(k)
        ]
        if diff:
            raise SystemExit("Khác oracle: " + ", ".join(diff))
        print(f"OK: {len(signals)} queries")
    else:
        if OUTPUT.exists():
            raise SystemExit("Đã có oracle. Dùng --check hoặc lưu bản cũ trước khi tạo lại.")
        OUTPUT.parent.mkdir(exist_ok=True)
        with OUTPUT.open("x", encoding="utf8") as f:
            yaml.safe_dump(
                {"as_of": "2026-12-02", "signals": signals},
                f,
                sort_keys=False,
                allow_unicode=True,
                width=100,
            )


if __name__ == "__main__":
    main()
