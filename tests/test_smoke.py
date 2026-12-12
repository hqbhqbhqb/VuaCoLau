"""DEV-01: kiểm khung repo, cấu hình và quy tắc .gitignore (không cần dữ liệu)."""

from __future__ import annotations

import dataclasses
import py_compile
import shutil
import sqlite3
import subprocess
from contextlib import closing
from datetime import date

import pytest

import mra
from mra import config
from mra.types import CaseResult, Forecast, ProposedAction, ScopeError, Signal


def test_package_importable():
    assert mra.__version__
    assert isinstance(mra.commit_hash(), str)


def test_business_parameters():
    assert config.AS_OF == date(2026, 12, 2)
    assert config.TZ == "Asia/Ho_Chi_Minh"
    assert config.AS_OF_END.utcoffset().total_seconds() == 7 * 3600
    assert config.HOLIDAYS == {date(2026, 9, 2)}
    assert config.APPROVAL_THRESHOLD_VND == 1_000_000
    assert config.GRACE_BUSINESS_DAYS == 1
    assert config.COD_SLA_BUSINESS_DAYS == 7
    assert config.TRANSFER_MATCH_WINDOW_BD == 3
    assert config.CHARGEBACK_RESPONSE_DAYS > 0


def test_code_precedence_is_the_22_code_catalogue():
    codes = config.CODE_PRECEDENCE
    assert len(codes) == len(set(codes)) == 22
    assert codes[0] == "DUPLICATE_CAPTURE"  # tiền của khách trước
    assert codes[-2:] == ("IN_TRANSIT", "NONE")


def test_priority_by_loss_stage():
    p = config.PRIORITY_BY_LOSS_STAGE
    assert p["excess"] == "P1"
    assert p["realized"] == p["at_risk"] == "P2"
    assert p["unapplied"] == p["allocation"] == "P3"
    assert p["accounting"] == "P4"
    assert p["in_transit"] == "P5"
    assert p["none"] == "P6"


def test_ai_mode_is_off_in_tests():
    assert config.ai_mode() == "off"


def test_engine_results_are_immutable():
    for cls in (Forecast, Signal):
        assert dataclasses.is_dataclass(cls)
        assert cls.__dataclass_params__.frozen
    assert issubclass(ScopeError, Exception)
    action = ProposedAction(
        action_id="A1", case_id="C1", type="claim", owner_team="carrier_ops",
        recipient="Hãng vận chuyển", amount_vnd=1, changes_books=False, required_approvals=1,
    )
    assert action.status == "proposed"  # chỉ đề xuất, không có trạng thái "đã thực hiện"
    fields = {f.name for f in dataclasses.fields(CaseResult)}
    assert {"needs_review", "missing_evidence", "primary_code", "exposure_vnd"} <= fields


def test_app_home_compiles():
    py_compile.compile(str(config.ROOT / "app" / "Home.py"), doraise=True)


@pytest.mark.skipif(shutil.which("git") is None, reason="cần git")
def test_gitignore_blocks_dataset_and_secrets():
    paths = ["data/raw/x.csv", "data/work/x.sqlite", ".env", "dataset.zip", "reports/forecast.csv"]
    out = subprocess.run(
        ["git", "check-ignore", *paths], cwd=config.ROOT, capture_output=True, text=True
    )
    if out.returncode == 128:
        pytest.skip("không phải git checkout")
    assert out.stdout.split() == paths
    keep = subprocess.run(["git", "check-ignore", ".env.example"], cwd=config.ROOT)
    assert keep.returncode == 1  # .env.example phải được commit


@pytest.mark.data
def test_code_precedence_matches_dataset_catalogue(db_path):
    with closing(sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        codes = {row[0] for row in conn.execute("SELECT root_cause_code FROM root_causes")}
    assert codes == set(config.CODE_PRECEDENCE)
