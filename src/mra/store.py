"""Kho kết quả + trạng thái app: ``results.sqlite`` (DEV-07).

Bảng: ``cases``, ``actions``, ``approvals``, ``audit_events``, ``consents``,
``ai_runs`` và ``ai_results``.
File riêng nằm trong ``data/work/`` (bị ignore). SQLite gốc của BTC chỉ đọc.

- Ca và đề xuất do engine tính lại mỗi lần; trạng thái duyệt được giữ nguyên.
- Nếu nội dung đề xuất đổi (số tiền, người nhận, bút toán, số người duyệt) thì trạng thái quay
  về ``proposed`` và ghi một audit_event: phiếu duyệt cũ không còn áp dụng cho số mới.
- Mỗi lần đổi trạng thái ghi đúng một ``audit_event``.
- ``make pipeline`` ghi mọi ca trong một giao dịch (``sync_cases``) rồi xóa ca/đề xuất không còn;
  mở ca, trang Duyệt hay trang Theo dõi cũng rút đề xuất không còn của shop đó. Đề xuất đã có
  phiếu duyệt mà bị rút thì ghi ``action_withdrawn`` trước khi xóa.
- Nháp người sửa nằm ở ``draft_override``, người sửa ở ``makers`` (DEV-13). Engine soạn lại y hệt
  thì giữ nguyên; engine đổi nội dung thì bỏ nháp đã sửa và quay về ``proposed``.
- ``consents``: đồng ý của merchant (ai, lúc nào, mục đích, thu hồi lúc nào).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from mra import config
from mra.governance.approvals import ApprovalError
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
    updated_at TEXT NOT NULL,
    draft_override TEXT,
    makers TEXT NOT NULL DEFAULT '[]',
    engine_hash TEXT,
    votes_after INTEGER NOT NULL DEFAULT 0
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
CREATE TABLE IF NOT EXISTS consents (
    consent_id INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_id TEXT NOT NULL,
    granted_by TEXT NOT NULL,
    purpose TEXT NOT NULL,
    granted_at TEXT NOT NULL,
    revoked_by TEXT,
    revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS ai_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    model TEXT NOT NULL,
    cache_key TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    cache_write_tokens INTEGER NOT NULL,
    cache_read_tokens INTEGER NOT NULL,
    estimated_cost_usd REAL NOT NULL,
    error TEXT
);
CREATE TABLE IF NOT EXISTS ai_results (
    merchant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    case_id TEXT NOT NULL,
    cache_key TEXT NOT NULL,
    mode TEXT NOT NULL,
    source TEXT NOT NULL,
    result_json TEXT,
    error TEXT,
    violations_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (merchant_id, order_id, cache_key, mode)
);
CREATE INDEX IF NOT EXISTS idx_actions_case ON actions(case_id);
CREATE INDEX IF NOT EXISTS idx_consents_merchant ON consents(merchant_id, purpose);
CREATE INDEX IF NOT EXISTS idx_approvals_action ON approvals(action_id);
CREATE INDEX IF NOT EXISTS idx_audit_merchant ON audit_events(merchant_id, case_id);
"""

# Cột thêm sau bản đầu: file results.sqlite cũ được bổ sung khi mở. ``votes_after`` = mã phiếu cuối
# lúc nội dung đổi; chỉ phiếu sau mốc này còn hiệu lực, kể cả khi nội dung quay về y như cũ.
ACTION_COLUMNS_V2 = {
    "draft_override": "TEXT",
    "makers": "TEXT NOT NULL DEFAULT '[]'",
    "engine_hash": "TEXT",
    "votes_after": "INTEGER NOT NULL DEFAULT 0",
}

SYSTEM_ACTOR = "hệ thống"


def now_iso() -> str:
    return datetime.now(config.TZINFO).isoformat(timespec="seconds")


def _json(value: Any) -> str:
    def default(obj: Any) -> Any:
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        raise TypeError(type(obj).__name__)

    return json.dumps(value, ensure_ascii=False, default=default, sort_keys=True)


def _digest(
    type_: str,
    recipient: str,
    amount_vnd: int,
    changes_books: bool,
    required_approvals: int,
    journal_lines: Sequence[Sequence[Any]],
    draft_text: str,
) -> str:
    payload = {
        "type": type_,
        "recipient": recipient,
        "amount_vnd": int(amount_vnd),
        "changes_books": bool(changes_books),
        "required_approvals": int(required_approvals),
        "journal_lines": [list(line) for line in journal_lines],
        "draft_text": draft_text,
    }
    return hashlib.sha256(_json(payload).encode("utf-8")).hexdigest()[:16]


def content_hash(action: ProposedAction, draft_text: str | None = None) -> str:
    """Băm phần nội dung cần duyệt (không gồm trạng thái); ``draft_text`` = nháp đã sửa nếu có."""
    return _digest(
        action.type,
        action.recipient,
        action.amount_vnd,
        action.changes_books,
        action.required_approvals,
        action.journal_lines,
        action.draft_text if draft_text is None else draft_text,
    )


def row_content_hash(row: Mapping[str, Any], draft_text: str) -> str:
    """Như ``content_hash`` nhưng từ một dòng ``actions`` (dùng khi sửa nháp)."""
    return _digest(
        row["type"],
        row["recipient"],
        row["amount_vnd"],
        bool(row["changes_books"]),
        row["required_approvals"],
        json.loads(row["journal_lines"]),
        draft_text,
    )


def effective_draft(row: Mapping[str, Any]) -> str:
    """Nháp đang có hiệu lực: bản người sửa nếu có, không thì bản engine soạn."""
    override = row["draft_override"]
    return row["draft_text"] if override is None else override


def _last_vote(conn: sqlite3.Connection, action_id: str) -> int:
    return conn.execute(
        "SELECT COALESCE(MAX(approval_id), 0) FROM approvals WHERE action_id = ?", (action_id,)
    ).fetchone()[0]


def _changed(current: Mapping[str, Any], seen: Mapping[str, Any]) -> bool:
    """Đề xuất đã đổi nội dung, trạng thái, lượt duyệt, bộ phận duyệt hoặc maker từ lúc đọc."""
    keys = ("content_hash", "status", "votes_after", "owner_team", "makers")
    return any(current[k] != seen[k] for k in keys)


class Store:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path or config.RESULTS_DB_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            self._migrate(conn)

    def _migrate(self, conn: sqlite3.Connection) -> None:
        # Khóa ghi trước khi xem cột: nhiều phiên cùng mở file cũ hay dừng giữa chừng vẫn an toàn.
        conn.execute("BEGIN IMMEDIATE")
        have = {row["name"] for row in conn.execute("PRAGMA table_info(actions)")}
        for column, ddl in ACTION_COLUMNS_V2.items():
            if column not in have:
                conn.execute(f"ALTER TABLE actions ADD COLUMN {column} {ddl}")
        if "votes_after" not in have:
            # Bản cũ có thể đã làm phiếu cũ sống lại. Đề xuất chờ duyệt thì không phiếu nào còn hiệu
            # lực; phiếu đầu của bộ phận khác, hoặc nháp bị sửa hay đề xuất bị rút sau phiếu đầu,
            # thì phải duyệt lại.
            first = """SELECT {} FROM approvals v WHERE v.action_id = a.action_id
                AND v.content_hash = a.content_hash ORDER BY approval_id LIMIT 1"""
            for row in conn.execute(
                f"""SELECT * FROM actions a WHERE status = 'proposed' OR (status <> 'rejected' AND (
                    owner_team <> ({first.format("role")}) OR EXISTS (
                        SELECT 1 FROM audit_events e WHERE e.action_id = a.action_id
                        AND e.event IN ('draft_edited', 'action_reset', 'action_withdrawn')
                        AND e.ts >= ({first.format("created_at")}))))"""
            ).fetchall():
                conn.execute(
                    "UPDATE actions SET status = 'proposed', votes_after = ? WHERE action_id = ?",
                    (_last_vote(conn, row["action_id"]), row["action_id"]),
                )
                if row["status"] != "proposed":
                    case = conn.execute(
                        "SELECT evidence_ids FROM cases WHERE case_id = ?", (row["case_id"],)
                    ).fetchone()
                    self._audit(
                        conn,
                        merchant_id=row["merchant_id"],
                        actor=SYSTEM_ACTOR,
                        role="engine",
                        event="action_reset",
                        case_id=row["case_id"],
                        action_id=row["action_id"],
                        source_ids=json.loads(case["evidence_ids"]) if case else [],
                        before={"status": row["status"]},
                        after={"status": "proposed"},
                        comment="Nâng cấp kho kết quả: phiếu duyệt cũ không chắc còn đúng, cần "
                        "duyệt lại.",
                    )
        # Trước DEV-13 content_hash chính là băm nội dung engine.
        conn.execute("UPDATE actions SET engine_hash = content_hash WHERE engine_hash IS NULL")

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

        Đề xuất cũ của ca mà engine không còn đưa ra thì bị rút. Trả ``{action_id: dòng actions}``
        sau khi đồng bộ.
        """
        ts = now_iso()
        with self.connect() as conn:
            self._write_case(conn, case, ts)
            for action in case.actions:
                self._sync_action(conn, case, action, ts)
            keep = {a.action_id for a in case.actions}
            self._prune_actions(conn, keep, ts, "case_id", {case.case_id})
            rows = conn.execute(
                "SELECT * FROM actions WHERE case_id = ? ORDER BY action_id", (case.case_id,)
            ).fetchall()
        return {row["action_id"]: dict(row) for row in rows}

    def sync_cases(self, cases: Iterable[CaseResult], prune: bool = False) -> dict[str, int]:
        """Ghi nhiều ca trong một giao dịch (pipeline DEV-12), cùng quy tắc với ``sync_case``.

        ``prune=True`` chỉ dùng khi vừa chạy TOÀN BỘ đơn: xóa cả ca không còn trong lần chạy này,
        cùng đề xuất của nó. Đề xuất bị rút mà đã có người duyệt/từ chối thì ghi một audit_event
        ``action_withdrawn`` trước khi xóa; phiếu duyệt và audit cũ vẫn giữ để tra lịch sử.
        """
        ts = now_iso()
        case_ids: set[str] = set()
        action_ids: set[str] = set()
        removed_cases = 0
        with self.connect() as conn:
            for case in cases:
                self._write_case(conn, case, ts)
                case_ids.add(case.case_id)
                for action in case.actions:
                    self._sync_action(conn, case, action, ts)
                    action_ids.add(action.action_id)
            removed_actions = self._prune_actions(
                conn, action_ids, ts, "case_id", None if prune else case_ids
            )
            if prune:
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

    def withdraw_missing(self, merchant_id: str, cases: Iterable[CaseResult]) -> int:
        """Rút đề xuất của merchant mà ``cases`` (mọi ca hiện tại của merchant) không còn đưa ra."""
        keep = {action.action_id for case in cases for action in case.actions}
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT action_id FROM actions WHERE merchant_id = ?", (merchant_id,)
            )
            if {row["action_id"] for row in rows} <= keep:
                return 0
            conn.execute("BEGIN IMMEDIATE")  # giữ khóa rồi đọc lại: hai trang không cùng rút
            return self._prune_actions(conn, keep, now_iso(), "merchant_id", {merchant_id})

    def _prune_actions(
        self,
        conn: sqlite3.Connection,
        keep: set[str],
        ts: str,
        column: str,
        scope: set[str] | None,
    ) -> int:
        """Rút đề xuất không còn trong ``keep``, chỉ xét dòng có ``column`` thuộc ``scope``
        (None = mọi dòng)."""
        stale = [
            row
            for row in conn.execute("SELECT * FROM actions ORDER BY action_id").fetchall()
            if row["action_id"] not in keep and (scope is None or row[column] in scope)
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
        engine_digest = content_hash(action)
        old = conn.execute(
            """SELECT content_hash, engine_hash, status, draft_override, makers, owner_team,
                votes_after FROM actions WHERE action_id = ?""",
            (action.action_id,),
        ).fetchone()
        # Engine soạn lại y hệt, cùng bộ phận duyệt → giữ trạng thái duyệt, nháp đã sửa và maker.
        keep = (
            old is not None
            and old["engine_hash"] == engine_digest
            and old["owner_team"] == action.owner_team
        )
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
            "content_hash": old["content_hash"] if keep else engine_digest,
            "status": old["status"] if keep else action.status,
            "updated_at": ts,
            "draft_override": old["draft_override"] if keep else None,
            "makers": old["makers"] if keep else "[]",
            "engine_hash": engine_digest,
            "votes_after": old["votes_after"] if keep else _last_vote(conn, action.action_id),
        }
        conn.execute(
            """INSERT INTO actions (action_id, case_id, merchant_id, type, owner_team, recipient,
                amount_vnd, changes_books, required_approvals, journal_lines, draft_text,
                content_hash, status, updated_at, draft_override, makers, engine_hash, votes_after)
               VALUES (:action_id, :case_id, :merchant_id, :type, :owner_team, :recipient,
                :amount_vnd, :changes_books, :required_approvals, :journal_lines, :draft_text,
                :content_hash, :status, :updated_at, :draft_override, :makers, :engine_hash,
                :votes_after)
               ON CONFLICT(action_id) DO UPDATE SET
                case_id=excluded.case_id, merchant_id=excluded.merchant_id, type=excluded.type,
                owner_team=excluded.owner_team, recipient=excluded.recipient,
                amount_vnd=excluded.amount_vnd, changes_books=excluded.changes_books,
                required_approvals=excluded.required_approvals,
                journal_lines=excluded.journal_lines, draft_text=excluded.draft_text,
                content_hash=excluded.content_hash, status=excluded.status,
                updated_at=excluded.updated_at, draft_override=excluded.draft_override,
                makers=excluded.makers, engine_hash=excluded.engine_hash,
                votes_after=excluded.votes_after""",
            values,
        )
        if old is None:  # từng có phiếu, bị rút rồi xuất hiện lại
            touched = values["votes_after"] > 0
        else:
            touched = old["status"] != "proposed" or old["draft_override"] is not None
        if touched and not keep:
            self._audit(
                conn,
                merchant_id=case.merchant_id,
                actor=SYSTEM_ACTOR,
                role="engine",
                event="action_reset",
                case_id=case.case_id,
                action_id=action.action_id,
                source_ids=case.evidence_ids,
                before={"status": old["status"] if old else "proposed"},
                after={"status": "proposed"},
                comment="Nội dung đề xuất đổi sau khi tính lại; phiếu duyệt cũ và nháp đã sửa "
                "không còn áp dụng."
                if old
                else "Đề xuất xuất hiện lại sau khi bị rút; phiếu duyệt cũ không còn áp dụng.",
            )

    def edit_draft(
        self,
        *,
        action: Mapping[str, Any],
        editor: str,
        role: str,
        draft_text: str,
        source_ids: Sequence[str],
    ) -> dict[str, Any]:
        """Lưu nháp người sửa: người sửa thành maker, phiếu duyệt cũ hết hiệu lực (→ proposed).

        ``RuntimeError`` nếu đề xuất đã đổi (``_changed``) từ lúc ``action`` được đọc.
        """
        ts = now_iso()
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")  # khóa ghi trước khi đọc, như ``record_decision``
            current = conn.execute(
                "SELECT * FROM actions WHERE action_id = ?", (action["action_id"],)
            ).fetchone()
            if current is None or _changed(current, action):
                raise RuntimeError("Đề xuất vừa thay đổi, hãy mở lại ca trước khi sửa nháp")
            makers = json.loads(current["makers"])
            if not any(m.casefold() == editor.casefold() for m in makers):
                makers.append(editor)
            conn.execute(
                """UPDATE actions SET draft_override = ?, makers = ?, content_hash = ?,
                    status = 'proposed', updated_at = ?, votes_after = ? WHERE action_id = ?""",
                (
                    draft_text,
                    _json(makers),
                    row_content_hash(current, draft_text),
                    ts,
                    _last_vote(conn, current["action_id"]),
                    current["action_id"],
                ),
            )
            event_id = self._audit(
                conn,
                merchant_id=current["merchant_id"],
                actor=editor,
                role=role,
                event="draft_edited",
                case_id=current["case_id"],
                action_id=current["action_id"],
                source_ids=source_ids,
                before={"status": current["status"]},
                after={"status": "proposed"},
                comment="Sửa nháp: người sửa là maker, không được duyệt đề xuất này; phiếu duyệt "
                "trước đó (nếu có) không còn áp dụng.",
                ts=ts,
            )
        return {"event_id": event_id, "status": "proposed", "ts": ts, "makers": makers}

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
            sql += (
                " AND content_hash = (SELECT content_hash FROM actions WHERE action_id = ?)"
                " AND approval_id > (SELECT votes_after FROM actions WHERE action_id = ?)"
            )
            params += [action_id, action_id]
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
        """Ghi phiếu duyệt + đổi trạng thái + 1 audit_event trong cùng một giao dịch.

        ``RuntimeError`` nếu đề xuất đã đổi (``_changed``) từ lúc ``action`` được đọc.
        PARTIAL_PAYMENT: hai đề xuất (thu nốt / giảm công nợ) thay thế nhau, chỉ duyệt được một.
        """
        ts = now_iso()
        with self.connect() as conn:
            # Khóa ghi trước khi đọc: hai quyết định cùng lúc thì chỉ một được nhận.
            conn.execute("BEGIN IMMEDIATE")
            current = conn.execute(
                "SELECT * FROM actions WHERE action_id = ?", (action["action_id"],)
            ).fetchone()
            if current is None or _changed(current, action):
                raise RuntimeError("Đề xuất vừa thay đổi, hãy mở lại ca trước khi duyệt")
            if decision == "approve" and conn.execute(
                "SELECT 1 FROM actions JOIN cases USING (case_id) WHERE case_id = ? "
                "AND primary_code = 'PARTIAL_PAYMENT' AND action_id <> ? "
                "AND status IN ('approved', 'approved_1', 'ready_manual')",
                (action["case_id"], action["action_id"]),
            ).fetchone():
                raise ApprovalError(
                    "Ca này đã duyệt phương án còn lại (thu nốt hoặc giảm công nợ); "
                    "hai phương án thay thế nhau nên hãy từ chối đề xuất này"
                )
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

    def log_event(
        self,
        *,
        merchant_id: str,
        actor: str,
        role: str,
        event: str,
        source_ids: Sequence[str],
        before: Any = None,
        after: Any = None,
        comment: str = "",
        case_id: str | None = None,
        action_id: str | None = None,
        active_consent_id: int | None = None,
    ) -> int:
        """Ghi một audit_event riêng lẻ (vd. xem gói doanh thu đã xác minh)."""
        with self.connect() as conn:
            if active_consent_id is not None:
                # Quyền có thể đã bị thu hồi trong lúc tính doanh thu.
                conn.execute("BEGIN IMMEDIATE")
                if not conn.execute(
                    "SELECT 1 FROM consents WHERE consent_id=? AND merchant_id=? "
                    "AND revoked_at IS NULL",
                    (active_consent_id, merchant_id),
                ).fetchone():
                    raise PermissionError("Đồng ý không còn hiệu lực")
            return self._audit(
                conn,
                merchant_id=merchant_id,
                actor=actor,
                role=role,
                event=event,
                case_id=case_id,
                action_id=action_id,
                source_ids=source_ids,
                before=before,
                after=after,
                comment=comment,
            )

    def audit_events(
        self,
        merchant_id: str,
        case_id: str | None = None,
        *,
        actor: str | None = None,
        event: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[dict[str, Any]]:
        """Audit của merchant; lọc theo ca, người, loại việc, ngày (``YYYY-MM-DD``, gồm hai đầu)."""
        sql = "SELECT * FROM audit_events WHERE merchant_id = ?"
        params: list[Any] = [merchant_id]
        for clause, value in (
            ("case_id = ?", case_id),
            ("actor = ? COLLATE NOCASE", actor),
            ("event = ?", event),
            ("substr(ts, 1, 10) >= ?", date_from),
            ("substr(ts, 1, 10) <= ?", date_to),
        ):
            if value is not None:
                sql += f" AND {clause}"
                params.append(value)
        with self.connect() as conn:
            rows = conn.execute(sql + " ORDER BY event_id", params).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            for key in ("source_ids", "before", "after"):
                item[key] = json.loads(item[key]) if item[key] else None
            out.append(item)
        return out

    # ------------------------------------------------------------------ đồng ý (consent)
    def add_consent(self, *, merchant_id: str, by: str, role: str, purpose: str) -> dict[str, Any]:
        """Ghi đồng ý + 1 audit_event trong cùng giao dịch."""
        ts = now_iso()
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute(
                "SELECT 1 FROM consents WHERE merchant_id=? AND purpose=? AND revoked_at IS NULL",
                (merchant_id, purpose),
            ).fetchone():
                raise ValueError("Đã có đồng ý cho mục đích này")
            cursor = conn.execute(
                """INSERT INTO consents (merchant_id, granted_by, purpose, granted_at)
                   VALUES (?, ?, ?, ?)""",
                (merchant_id, by, purpose, ts),
            )
            consent_id = int(cursor.lastrowid)
            self._audit(
                conn,
                merchant_id=merchant_id,
                actor=by,
                role=role,
                event="consent_granted",
                case_id=None,
                action_id=None,
                source_ids=[f"consent:{consent_id}"],
                before=None,
                after={"consent_id": consent_id, "purpose": purpose, "active": True},
                comment="Merchant đồng ý cho mục đích đã nêu; có thể thu hồi bất kỳ lúc nào.",
                ts=ts,
            )
            row = conn.execute(
                "SELECT * FROM consents WHERE consent_id = ?", (consent_id,)
            ).fetchone()
        return dict(row)

    def revoke_consent(
        self, *, merchant_id: str, consent_id: int, by: str, role: str
    ) -> dict[str, Any]:
        ts = now_iso()
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM consents WHERE consent_id = ? AND merchant_id = ?",
                (consent_id, merchant_id),
            ).fetchone()
            if row is None:
                raise LookupError(f"Không có đồng ý {consent_id} của {merchant_id}")
            if row["revoked_at"] is not None:
                raise ValueError(f"Đồng ý {consent_id} đã bị thu hồi lúc {row['revoked_at']}")
            conn.execute(
                "UPDATE consents SET revoked_by = ?, revoked_at = ? WHERE consent_id = ?",
                (by, ts, consent_id),
            )
            self._audit(
                conn,
                merchant_id=merchant_id,
                actor=by,
                role=role,
                event="consent_revoked",
                case_id=None,
                action_id=None,
                source_ids=[f"consent:{consent_id}"],
                before={"consent_id": consent_id, "purpose": row["purpose"], "active": True},
                after={"consent_id": consent_id, "purpose": row["purpose"], "active": False},
                comment="Merchant thu hồi đồng ý; từ nay không dùng doanh thu đã xác minh nữa.",
                ts=ts,
            )
            updated = conn.execute(
                "SELECT * FROM consents WHERE consent_id = ?", (consent_id,)
            ).fetchone()
        return dict(updated)

    def consents(self, merchant_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM consents WHERE merchant_id = ? ORDER BY consent_id", (merchant_id,)
            ).fetchall()
        return [dict(r) for r in rows]

    def active_consent(self, merchant_id: str, purpose: str) -> dict[str, Any] | None:
        """Đồng ý còn hiệu lực mới nhất cho mục đích (``None`` nếu chưa có hoặc đã thu hồi)."""
        with self.connect() as conn:
            row = conn.execute(
                """SELECT * FROM consents WHERE merchant_id = ? AND purpose = ?
                   AND revoked_at IS NULL ORDER BY consent_id DESC LIMIT 1""",
                (merchant_id, purpose),
            ).fetchone()
        return dict(row) if row else None


def action_to_dict(action: ProposedAction) -> dict[str, Any]:
    data = asdict(action)
    data["journal_lines"] = [list(line) for line in action.journal_lines]
    return data
