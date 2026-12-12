"""Kho kết quả + trạng thái app: ``results.sqlite`` (DEV-07).

Bảng: ``cases``, ``actions``, ``approvals``, ``audit_events``. File nằm trong ``data/work/``
(bị ignore). SQLite gốc của BTC không bao giờ bị ghi: kho này là file riêng.

- Ca và đề xuất do engine tính lại mỗi lần; trạng thái duyệt được giữ nguyên.
- Nếu nội dung đề xuất đổi (số tiền, người nhận, bút toán, số người duyệt) thì trạng thái quay
  về ``proposed`` và ghi một audit_event: phiếu duyệt cũ không còn áp dụng cho số mới.
- Mỗi lần đổi trạng thái ghi đúng một ``audit_event``.
- ``make pipeline`` ghi mọi ca trong một giao dịch (``sync_cases``) rồi xóa ca/đề xuất không còn;
  đề xuất đã có phiếu duyệt mà bị rút thì ghi ``action_withdrawn`` trước khi xóa.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from mra import config
from mra.types import CaseResult, ProposedAction

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    case_id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL,
    order_ids TEXT NOT NULL,
    primary_code TEXT NOT NULL,
    secondary_codes TEXT NOT NULL,
    is_exception INTEGER NOT NULL,
    loss_stage TEXT NOT NULL,
    exposure_vnd INTEGER NOT NULL,
    owner_team TEXT,
    priority TEXT NOT NULL,
    days_overdue INTEGER,
    aging_bucket TEXT NOT NULL,
    next_check_date TEXT,
    evidence_ids TEXT NOT NULL,
    needs_review INTEGER NOT NULL DEFAULT 0,
    missing_evidence TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS actions (
    action_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    type TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    recipient TEXT NOT NULL,
    amount_vnd INTEGER NOT NULL,
    changes_books INTEGER NOT NULL,
    required_approvals INTEGER NOT NULL,
    journal_lines TEXT NOT NULL,
    draft_text TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approvals (
    approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
    action_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    approver TEXT NOT NULL,
    role TEXT NOT NULL,
    decision TEXT NOT NULL,
    comment TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    role TEXT NOT NULL,
    event TEXT NOT NULL,
    case_id TEXT,
    action_id TEXT,
    source_ids TEXT NOT NULL,
    before TEXT,
    after TEXT,
    comment TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_actions_case ON actions(case_id);
CREATE INDEX IF NOT EXISTS idx_approvals_action ON approvals(action_id);
CREATE INDEX IF NOT EXISTS idx_audit_merchant ON audit_events(merchant_id, case_id);
"""

SYSTEM_ACTOR = "hệ thống"


def now_iso() -> str:
    return datetime.now(config.TZINFO).isoformat(timespec="seconds")


def _json(value: Any) -> str:
    def default(obj: Any) -> Any:
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        raise TypeError(type(obj).__name__)

    return json.dumps(value, ensure_ascii=False, default=default, sort_keys=True)


def content_hash(action: ProposedAction) -> str:
    """Băm phần nội dung cần duyệt (không gồm trạng thái)."""
    payload = {
        "type": action.type,
        "recipient": action.recipient,
        "amount_vnd": action.amount_vnd,
        "changes_books": action.changes_books,
        "required_approvals": action.required_approvals,
        "journal_lines": [list(line) for line in action.journal_lines],
        "draft_text": action.draft_text,
    }
    return hashlib.sha256(_json(payload).encode("utf-8")).hexdigest()[:16]


class Store:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path or config.RESULTS_DB_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:  # commit hoặc rollback
                yield conn
        finally:
            conn.close()

    # ------------------------------------------------------------------ ca + đề xuất
    def sync_case(self, case: CaseResult) -> dict[str, dict[str, Any]]:
        """Ghi ca + đề xuất; giữ trạng thái duyệt nếu nội dung đề xuất không đổi.

        Trả ``{action_id: dòng actions}`` sau khi đồng bộ.
        """
        ts = now_iso()
        with self.connect() as conn:
            self._write_case(conn, case, ts)
            for action in case.actions:
                self._sync_action(conn, case, action, ts)
            rows = conn.execute(
                "SELECT * FROM actions WHERE case_id = ? ORDER BY action_id", (case.case_id,)
            ).fetchall()
        return {row["action_id"]: dict(row) for row in rows}

    def sync_cases(self, cases: Iterable[CaseResult], prune: bool = False) -> dict[str, int]:
        """Ghi nhiều ca trong một giao dịch (pipeline DEV-12), cùng quy tắc với ``sync_case``.

        ``prune=True`` chỉ dùng khi vừa chạy TOÀN BỘ đơn: xóa ca và đề xuất không còn trong lần
        chạy này. Đề xuất bị rút mà đã có người duyệt/từ chối thì ghi một audit_event
        ``action_withdrawn`` trước khi xóa; phiếu duyệt và audit cũ vẫn giữ để tra lịch sử.
        """
        ts = now_iso()
        case_ids: set[str] = set()
        action_ids: set[str] = set()
        removed_cases = removed_actions = 0
        with self.connect() as conn:
            for case in cases:
                self._write_case(conn, case, ts)
                case_ids.add(case.case_id)
                for action in case.actions:
                    self._sync_action(conn, case, action, ts)
                    action_ids.add(action.action_id)
            if prune:
                removed_actions = self._prune_actions(conn, action_ids, ts)
                stale = [
                    row["case_id"]
                    for row in conn.execute("SELECT case_id FROM cases ORDER BY case_id")
                    if row["case_id"] not in case_ids
                ]
                conn.executemany("DELETE FROM cases WHERE case_id = ?", [(c,) for c in stale])
                removed_cases = len(stale)
        return {
            "cases": len(case_ids),
            "actions": len(action_ids),
            "removed_cases": removed_cases,
            "removed_actions": removed_actions,
        }

    def _prune_actions(self, conn: sqlite3.Connection, keep: set[str], ts: str) -> int:
        stale = [
            row
            for row in conn.execute("SELECT * FROM actions ORDER BY action_id").fetchall()
            if row["action_id"] not in keep
        ]
        for row in stale:
            if row["status"] != "proposed":
                case = conn.execute(
                    "SELECT evidence_ids FROM cases WHERE case_id = ?", (row["case_id"],)
                ).fetchone()
                self._audit(
                    conn,
                    merchant_id=row["merchant_id"],
                    actor=SYSTEM_ACTOR,
                    role="engine",
                    event="action_withdrawn",
                    case_id=row["case_id"],
                    action_id=row["action_id"],
                    source_ids=json.loads(case["evidence_ids"]) if case else [],
                    before={"status": row["status"]},
                    after=None,
                    comment="Lần tính lại không còn đề xuất này; phiếu cũ chỉ để tra lịch sử.",
                    ts=ts,
                )
            conn.execute("DELETE FROM actions WHERE action_id = ?", (row["action_id"],))
        return len(stale)

    def _write_case(self, conn: sqlite3.Connection, case: CaseResult, ts: str) -> None:
        conn.execute(
            """INSERT INTO cases VALUES (:case_id, :merchant_id, :order_ids, :primary_code,
                :secondary_codes, :is_exception, :loss_stage, :exposure_vnd, :owner_team,
                :priority, :days_overdue, :aging_bucket, :next_check_date, :evidence_ids,
                :needs_review, :missing_evidence, :updated_at)
               ON CONFLICT(case_id) DO UPDATE SET
                merchant_id=excluded.merchant_id, order_ids=excluded.order_ids,
                primary_code=excluded.primary_code, secondary_codes=excluded.secondary_codes,
                is_exception=excluded.is_exception, loss_stage=excluded.loss_stage,
                exposure_vnd=excluded.exposure_vnd, owner_team=excluded.owner_team,
                priority=excluded.priority, days_overdue=excluded.days_overdue,
                aging_bucket=excluded.aging_bucket, next_check_date=excluded.next_check_date,
                evidence_ids=excluded.evidence_ids, needs_review=excluded.needs_review,
                missing_evidence=excluded.missing_evidence, updated_at=excluded.updated_at""",
            {
                "case_id": case.case_id,
                "merchant_id": case.merchant_id,
                "order_ids": _json(list(case.order_ids)),
                "primary_code": case.primary_code,
                "secondary_codes": _json(list(case.secondary_codes)),
                "is_exception": int(case.is_exception),
                "loss_stage": case.loss_stage,
                "exposure_vnd": case.exposure_vnd,
                "owner_team": case.owner_team,
                "priority": case.priority,
                "days_overdue": case.days_overdue,
                "aging_bucket": case.aging_bucket,
                "next_check_date": case.next_check_date.isoformat()
                if case.next_check_date
                else None,
                "evidence_ids": _json(list(case.evidence_ids)),
                "needs_review": int(case.needs_review),
                "missing_evidence": _json(list(case.missing_evidence)),
                "updated_at": ts,
            },
        )

    def _sync_action(
        self, conn: sqlite3.Connection, case: CaseResult, action: ProposedAction, ts: str
    ) -> None:
        digest = content_hash(action)
        old = conn.execute(
            "SELECT content_hash, status FROM actions WHERE action_id = ?", (action.action_id,)
        ).fetchone()
        status = action.status
        if old is not None and old["content_hash"] == digest:
            status = old["status"]
        values = {
            "action_id": action.action_id,
            "case_id": case.case_id,
            "merchant_id": case.merchant_id,
            "type": action.type,
            "owner_team": action.owner_team,
            "recipient": action.recipient,
            "amount_vnd": action.amount_vnd,
            "changes_books": int(action.changes_books),
            "required_approvals": action.required_approvals,
            "journal_lines": _json([list(line) for line in action.journal_lines]),
            "draft_text": action.draft_text,
            "content_hash": digest,
            "status": status,
            "updated_at": ts,
        }
        conn.execute(
            """INSERT INTO actions VALUES (:action_id, :case_id, :merchant_id, :type, :owner_team,
                :recipient, :amount_vnd, :changes_books, :required_approvals, :journal_lines,
                :draft_text, :content_hash, :status, :updated_at)
               ON CONFLICT(action_id) DO UPDATE SET
                case_id=excluded.case_id, merchant_id=excluded.merchant_id, type=excluded.type,
                owner_team=excluded.owner_team, recipient=excluded.recipient,
                amount_vnd=excluded.amount_vnd, changes_books=excluded.changes_books,
                required_approvals=excluded.required_approvals,
                journal_lines=excluded.journal_lines, draft_text=excluded.draft_text,
                content_hash=excluded.content_hash, status=excluded.status,
                updated_at=excluded.updated_at""",
            values,
        )
        if old is not None and old["content_hash"] != digest and old["status"] != "proposed":
            self._audit(
                conn,
                merchant_id=case.merchant_id,
                actor=SYSTEM_ACTOR,
                role="engine",
                event="action_reset",
                case_id=case.case_id,
                action_id=action.action_id,
                source_ids=case.evidence_ids,
                before={"status": old["status"]},
                after={"status": "proposed"},
                comment="Nội dung đề xuất đổi sau khi tính lại; phiếu duyệt cũ không còn áp dụng.",
            )

    def action(self, action_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM actions WHERE action_id = ?", (action_id,)).fetchone()
        return dict(row) if row else None

    def case_row(self, case_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------ duyệt
    def approvals(self, action_id: str, current_only: bool = True) -> list[dict[str, Any]]:
        """Phiếu duyệt của đề xuất (mặc định chỉ phiếu cho nội dung hiện tại)."""
        sql = "SELECT * FROM approvals WHERE action_id = ?"
        params: list[Any] = [action_id]
        if current_only:
            sql += " AND content_hash = (SELECT content_hash FROM actions WHERE action_id = ?)"
            params.append(action_id)
        with self.connect() as conn:
            rows = conn.execute(sql + " ORDER BY approval_id", params).fetchall()
        return [dict(r) for r in rows]

    def record_decision(
        self,
        *,
        action: dict[str, Any],
        approver: str,
        role: str,
        decision: str,
        comment: str,
        new_status: str,
        source_ids: Sequence[str],
    ) -> dict[str, Any]:
        """Ghi phiếu duyệt + đổi trạng thái + 1 audit_event trong cùng một giao dịch."""
        ts = now_iso()
        with self.connect() as conn:
            current = conn.execute(
                "SELECT status, content_hash FROM actions WHERE action_id = ?",
                (action["action_id"],),
            ).fetchone()
            if current is None or current["content_hash"] != action["content_hash"]:
                raise RuntimeError("Đề xuất vừa thay đổi, hãy mở lại ca trước khi duyệt")
            conn.execute(
                """INSERT INTO approvals (action_id, merchant_id, approver, role, decision,
                    comment, content_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    action["action_id"],
                    action["merchant_id"],
                    approver,
                    role,
                    decision,
                    comment,
                    action["content_hash"],
                    ts,
                ),
            )
            conn.execute(
                "UPDATE actions SET status = ?, updated_at = ? WHERE action_id = ?",
                (new_status, ts, action["action_id"]),
            )
            event_id = self._audit(
                conn,
                merchant_id=action["merchant_id"],
                actor=approver,
                role=role,
                event=decision,
                case_id=action["case_id"],
                action_id=action["action_id"],
                source_ids=source_ids,
                before={"status": current["status"]},
                after={"status": new_status},
                comment=comment,
                ts=ts,
            )
        return {"event_id": event_id, "status": new_status, "ts": ts}

    # ------------------------------------------------------------------ audit
    def _audit(
        self,
        conn: sqlite3.Connection,
        *,
        merchant_id: str,
        actor: str,
        role: str,
        event: str,
        case_id: str | None,
        action_id: str | None,
        source_ids: Sequence[str],
        before: Any,
        after: Any,
        comment: str = "",
        ts: str | None = None,
    ) -> int:
        cursor = conn.execute(
            """INSERT INTO audit_events (ts, merchant_id, actor, role, event, case_id, action_id,
                source_ids, before, after, comment) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                ts or now_iso(),
                merchant_id,
                actor,
                role,
                event,
                case_id,
                action_id,
                _json(list(source_ids)),
                _json(before),
                _json(after),
                comment,
            ),
        )
        return int(cursor.lastrowid)

    def audit_events(self, merchant_id: str, case_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM audit_events WHERE merchant_id = ?"
        params: list[Any] = [merchant_id]
        if case_id is not None:
            sql += " AND case_id = ?"
            params.append(case_id)
        with self.connect() as conn:
            rows = conn.execute(sql + " ORDER BY event_id", params).fetchall()
        out = []
        for row in rows:
            event = dict(row)
            for key in ("source_ids", "before", "after"):
                event[key] = json.loads(event[key]) if event[key] else None
            out.append(event)
        return out


def action_to_dict(action: ProposedAction) -> dict[str, Any]:
    data = asdict(action)
    data["journal_lines"] = [list(line) for line in action.journal_lines]
    return data
