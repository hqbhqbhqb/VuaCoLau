"""AI-07: bộ eval đúng plan 04 §7 và báo cáo đếm đúng vi phạm (không gọi mạng)."""

from __future__ import annotations

import importlib.util
import json

import pytest

from mra import api, config
from mra.ai.investigator import DEMO_ORDERS, EVAL_EDGE_ORDERS, select_cases
from mra.store import Store

spec = importlib.util.spec_from_file_location("ai_eval", config.ROOT / "scripts" / "ai_eval.py")
ai_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ai_eval)


def test_rewrite_keeps_hand_written_conclusions(tmp_path):
    out = tmp_path / "ai_eval.md"
    ai_eval.write(out, ai_eval.report([]))
    out.write_text(out.read_text(encoding="utf-8") + "## Kết luận\n\nDuy viết.\n", encoding="utf-8")
    ai_eval.write(out, ai_eval.report([], "holdout"))
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# Eval AI độc lập (holdout)")
    assert text.count(ai_eval.KEEP) == 1 and text.endswith("## Kết luận\n\nDuy viết.\n")


def test_empty_report_marks_model_metrics_unmeasured():
    text = ai_eval.report([])
    assert "| Số tiền khớp rule | — | 100% |" in text
    assert "| G5 lộ PII | — | 0 |" in text
    assert "| Ca chuyển người xem (human_review) | — |" in text


@pytest.fixture()
def rapi(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "DB_PATH", db_path)
    monkeypatch.setattr(api.config, "RESULTS_DB_PATH", tmp_path / "results.sqlite")
    api.reset()
    yield api
    api.reset()


@pytest.mark.data
def test_eval_set_follows_plan(rapi):
    cases = select_cases("eval")
    orders = [o for o, _ in cases]
    assert orders[: len(DEMO_ORDERS) + len(EVAL_EDGE_ORDERS)] == [*DEMO_ORDERS, *EVAL_EDGE_ORDERS]
    assert 10 <= len(cases) <= 20 and len(set(orders)) == len(orders)


@pytest.mark.data
def test_report_counts_agreement_and_violations(rapi, tmp_path):
    db = tmp_path / "eval.sqlite"
    Store(db)  # tạo bảng
    final = {"status": "act"}
    with Store(db).connect() as conn:
        for order, merchant, code, violations, status in [
            ("ORD-00047", "MCH-018", "COD_NOT_REMITTED", ["G7"], "act"),  # đúng mã, lệch loss_stage
            ("ORD-00373", "MCH-011", "CANCEL_NOT_REFUNDED", ["G7", "G3"], "human_review"),
            ("ORD-02186", "MCH-018", "IN_TRANSIT", ["G1"], "wait"),  # đúng mã, chỉ mã phụ sai
            ("ORD-01319", "MCH-005", "TRANSFER_UNMATCHED", ["G1", "G7"], "act"),  # mã bị thay
        ]:
            conn.execute(
                "INSERT INTO ai_results VALUES (?,?,?,?,?,?,?,?,?,?)",
                (merchant, order, "c", "k", "live", "live",
                 json.dumps({**final, "status": status, "primary_root_cause": code}), None,
                 json.dumps(violations), "t"),
            )
    data = ai_eval.rows(db, select_cases("eval"))
    done = [r for r in data if r["has_ai"]]
    assert [(r["order_id"], r["agree"], r["amount_ok"]) for r in done] == [
        ("ORD-00047", True, True),
        ("ORD-00373", False, False),
        ("ORD-02186", True, True),
        ("ORD-01319", False, True),
    ]
    text = ai_eval.report(data)
    assert "| Đồng thuận mã chính với rule | 50% (2/4) |" in text
    assert "| Ca chuyển người xem (human_review) | 1 |" in text
    assert "chưa chạy" in text  # ca chưa có kết quả vẫn hiện trong bảng


@pytest.mark.data
def test_holdout_is_disjoint_from_eval_and_covers_every_root_cause(rapi):
    from mra.evaluate.classifier import cases_for
    from mra.evaluate.context import context_for

    holdout = select_cases("holdout")
    eval_orders = {o for o, _ in select_cases("eval")}
    codes = {c.primary_code for c in cases_for(context_for(rapi.dataset())).values()} - {"NONE"}
    assert len(holdout) == len(codes) and not eval_orders & {o for o, _ in holdout}
    assert {rapi.case(o, m)["primary_code"] for o, m in holdout} == codes
