"""QA-08: compare the independent SQL counts and edge oracle with the engine.

Run scripts/qa_signals.py --check and the pipeline first. Pass --edges when
the edge oracle lives in a separate checkout. No expected values are rewritten.
"""

import argparse
import json
import tempfile
from collections import Counter
from pathlib import Path

import yaml

from mra import api, config

ROOT = Path(__file__).resolve().parents[1]
ORACLES = ROOT / "tests" / "oracle"


def signal_checks(summary, signals):
    """Only compare commensurate counts, never add overlapping signals or money."""
    mapping = {
        "DUPLICATE_CAPTURE": "duplicate_capture",
        "CANCEL_NOT_REFUNDED": "cancel_not_refunded",
        "CHARGEBACK": "chargeback",
        "PROVIDER_HOLD": "held",
        "PAYOUT_NETTING": "penalty",
        "PARTIAL_PAYMENT": "partial",
        "CASH_DRAWER_SHORT": "drawer_short",
        "REFUND_NOT_SYNCED": "refund_completed",
        "TRANSFER_UNMATCHED": "unmatched_credit",
    }
    expected = {code: signals[key]["count"] for code, key in mapping.items()}
    expected["COD_NOT_REMITTED"] = signals["cod_pending"]["groups"]["overdue"]
    expected["ORDER_MAPPING_ERROR"] = len(
        {oid for pair in signals["mapping_conflict"]["ids"] for oid in pair.split(" -> ")}
    )
    expected["FALSE_PAYMENT_SUCCESS"] = len(
        set(signals["paid_no_payment"]["ids"]) | set(signals["paid_failed_only"]["ids"])
    )
    actual = summary["by_primary_code"]
    for code, count in expected.items():
        yield code, count, actual[code]["orders"]
    review = summary["needs_review"]
    cards = signals["card_unresolved"]
    yield "needs_review.orders", cards["count"], review["orders"]
    yield (
        "needs_review.case_ids",
        sorted("CASE-" + oid for oid in cards["ids"]),
        sorted(review["case_ids"]),
    )


def compare_order(row):
    oid, mid = row["order_id"], row["merchant_id"]
    forecast, case = api.forecast(oid, mid), api.case(oid, mid)
    for section, actual in (("forecast", forecast), ("case", case)):
        for name, expected in row[section].items():
            if name not in actual or actual[name] != expected:
                yield f"{section}.{name}", expected, actual.get(name, "<missing>")

    def approvals(items):
        return Counter((a["type"], a["required_approvals"]) for a in items)

    expected, actual = approvals(row["approvals"]), approvals(case["actions"])
    if actual != expected:
        yield "approvals", expected, actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edges", type=Path, default=ORACLES / "edge_cases.yaml")
    parser.add_argument("--report", type=Path, default=ROOT / "reports" / "run_summary.json")
    args = parser.parse_args()
    edges = yaml.safe_load(args.edges.read_text(encoding="utf8"))
    sql = yaml.safe_load((ORACLES / "signal_counts.yaml").read_text(encoding="utf8"))
    summary = json.loads(args.report.read_text(encoding="utf8"))
    if summary["as_of"] != sql["as_of"] or summary["scope"] != "all":
        raise ValueError("Sai ngày chốt hoặc báo cáo không bao gồm toàn bộ merchant")
    if len(edges) < 24 or any(not edge["expect"] for edge in edges):
        raise ValueError("Thiếu oracle ca biên hoặc thiếu kỳ vọng")
    failures = 0
    checks = list(signal_checks(summary, sql["signals"]))
    for code, expected, actual in checks:
        if actual != expected:
            failures += 1
            print(code, "SQL", expected, "pipeline", actual)
    print(f"SQL vs pipeline: {len(checks) - failures}/{len(checks)}")
    counts = Counter()
    checked_orders = mismatched_orders = 0
    # api.case persists proposed actions. Never touch an existing approval store.
    original = config.RESULTS_DB_PATH
    with tempfile.TemporaryDirectory() as tmp:
        try:
            config.RESULTS_DB_PATH = Path(tmp) / "results.sqlite"
            api.reset()
            for edge in edges:
                label = edge.get("status", "standard")
                diffs = []
                for row in edge["expect"]:
                    checked_orders += 1
                    differences = list(compare_order(row))
                    mismatched_orders += bool(differences)
                    for field, expected, actual in differences:
                        diffs.append((row["order_id"], field, expected, actual))
                for oid, field, expected, actual in diffs:
                    print(edge["id"], label, oid, field, "expected", expected, "actual", actual)
                counts[label, "different" if diffs else "matched"] += 1
                failures += int(bool(diffs))
        finally:
            api.reset()
            config.RESULTS_DB_PATH = original
    print("Edge scenarios:", dict(counts))
    print(f"Edge orders: {checked_orders - mismatched_orders}/{checked_orders}")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
