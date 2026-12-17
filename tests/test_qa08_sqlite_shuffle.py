"""QA-08 · Kiểm tra tính độc lập với thứ tự vật lý của các dòng SQLite."""

import random
import sqlite3
from contextlib import closing

import pytest

from mra import loader, pipeline


def shuffle_copy(source, target, seed):
    rng = random.Random(seed)
    with (
        closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(target)) as dst,
    ):
        src.backup(dst)
        # random() của SQLite không có tham số seed. Trộn riêng từng bảng bằng Python.
        with dst:
            for name in loader.TABLES:
                sql = f'SELECT * FROM "{name}" ORDER BY rowid'
                original = src.execute(sql).fetchall()
                if len(original) < 2:
                    continue
                shuffled = original.copy()
                rng.shuffle(shuffled)
                if shuffled == original:
                    shuffled = original[1:] + original[:1]
                placeholders = ",".join("?" for _ in original[0])
                dst.execute(f'DELETE FROM "{name}"')
                dst.executemany(f'INSERT INTO "{name}" VALUES ({placeholders})', shuffled)
                assert dst.execute(sql).fetchall() != original, name
        assert dst.execute("PRAGMA integrity_check").fetchone() == ("ok",)


@pytest.mark.data
def test_pipeline_after_sqlite_shuffle(db_path, tmp_path):
    copy = tmp_path / "shuffled.sqlite"
    shuffle_copy(db_path, copy, seed=20261217)
    baseline = pipeline.run(loader.load(db_path))
    replay = pipeline.run(loader.load(copy))
    assert replay.orders == baseline.orders
    assert replay.cases == baseline.cases

    def stable_summary(result):
        summary = pipeline.summarize(result, runtime_seconds=0, revision=("qa08", None))
        for key in ("generated_at", "runtime_seconds", "timings_seconds"):
            summary.pop(key, None)
        return summary

    assert stable_summary(replay) == stable_summary(baseline)
