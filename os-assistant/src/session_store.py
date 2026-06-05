from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from pydantic import BaseModel

from src.config import get_settings
from src.errors import SessionNotFoundError
from src.schemas import (
    SessionRecord,
    SessionState,
    TeachingAnswer,
    ToolAuditRecord,
    TraceResponse,
    TurnRecord,
    UserPreferenceMemory,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _json_safe(value):  # noqa: ANN001
    if isinstance(value, BaseModel):
        return _json_safe(value.model_dump(mode="json"))
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return repr(value)


def _safe_json_dumps(value) -> str:  # noqa: ANN001
    return json.dumps(_json_safe(value), ensure_ascii=False)


class SessionStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.settings = get_settings()
        self.db_path = db_path or self.settings.session_db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _columns(self, conn: sqlite3.Connection, table: str) -> set[str]:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {str(row["name"]) for row in rows}

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            if "user_id" not in self._columns(conn, "sessions"):
                conn.execute("ALTER TABLE sessions ADD COLUMN user_id TEXT")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS turns (
                    turn_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    turn_index INTEGER NOT NULL,
                    user_message TEXT NOT NULL,
                    answer_json TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    trace_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_memories (
                    memory_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    source_turn_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    archived INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tool_audits (
                    audit_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    turn_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    args_json TEXT NOT NULL,
                    policy_json TEXT NOT NULL,
                    outcome_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id),
                    FOREIGN KEY(turn_id) REFERENCES turns(turn_id)
                )
                """
            )

    def create_session(self, initial_state: SessionState | None = None, *, user_id: str | None = None) -> SessionRecord:
        now = _utcnow()
        state = initial_state or SessionState()
        if user_id:
            state = state.model_copy(update={"active_user_id": user_id})
        record = SessionRecord(
            session_id=str(uuid.uuid4()),
            status="active",
            state=state,
            created_at=now,
            updated_at=now,
            user_id=user_id,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions(session_id, status, state_json, created_at, updated_at, user_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    record.session_id,
                    record.status,
                    record.state.model_dump_json(ensure_ascii=False),
                    record.created_at.isoformat(),
                    record.updated_at.isoformat(),
                    record.user_id,
                ),
            )
        return record

    def get_session(self, session_id: str) -> SessionRecord:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
        if row is None:
            raise SessionNotFoundError(f"session not found: {session_id}")
        return SessionRecord(
            session_id=str(row["session_id"]),
            status=str(row["status"]),  # type: ignore[arg-type]
            state=SessionState.model_validate_json(str(row["state_json"])),
            created_at=datetime.fromisoformat(str(row["created_at"])),
            updated_at=datetime.fromisoformat(str(row["updated_at"])),
            user_id=str(row["user_id"]) if row["user_id"] is not None else None,
        )

    def list_sessions(self, *, limit: int = 20) -> list[SessionRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            SessionRecord(
                session_id=str(row["session_id"]),
                status=str(row["status"]),  # type: ignore[arg-type]
                state=SessionState.model_validate_json(str(row["state_json"])),
                created_at=datetime.fromisoformat(str(row["created_at"])),
                updated_at=datetime.fromisoformat(str(row["updated_at"])),
                user_id=str(row["user_id"]) if row["user_id"] is not None else None,
            )
            for row in rows
        ]

    def save_session(self, record: SessionRecord) -> SessionRecord:
        updated = record.model_copy(update={"updated_at": _utcnow()})
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE sessions
                SET status = ?, state_json = ?, updated_at = ?, user_id = ?
                WHERE session_id = ?
                """,
                (
                    updated.status,
                    updated.state.model_dump_json(ensure_ascii=False),
                    updated.updated_at.isoformat(),
                    updated.user_id,
                    updated.session_id,
                ),
            )
        return updated

    def append_turn(
        self,
        session_id: str,
        *,
        user_message: str,
        answer: TeachingAnswer,
        state: SessionState,
        trace: dict,
        tool_audits: list[ToolAuditRecord] | None = None,
    ) -> TurnRecord:
        session = self.get_session(session_id)
        turn_index = len(self.list_turns(session_id))
        turn = TurnRecord(
            turn_id=str(uuid.uuid4()),
            session_id=session_id,
            turn_index=turn_index,
            user_message=user_message,
            assistant_answer=answer,
            session_state_snapshot=state,
            retrieval_trace=trace,
            created_at=_utcnow(),
        )
        safe_trace_json = _safe_json_dumps(trace)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO turns(turn_id, session_id, turn_index, user_message, answer_json, state_json, trace_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    turn.turn_id,
                    session_id,
                    turn.turn_index,
                    user_message,
                    answer.model_dump_json(ensure_ascii=False),
                    state.model_dump_json(ensure_ascii=False),
                    safe_trace_json,
                    turn.created_at.isoformat(),
                ),
            )
        self.save_session(session.model_copy(update={"state": state}))
        if tool_audits:
            try:
                self.save_tool_audits(session_id, turn.turn_id, tool_audits)
            except Exception:
                pass
        return turn

    def update_turn_trace(self, session_id: str, turn_id: str, trace: dict) -> None:
        del session_id
        with self._connect() as conn:
            conn.execute(
                "UPDATE turns SET trace_json = ? WHERE turn_id = ?",
                (_safe_json_dumps(trace), turn_id),
            )

    def list_turns(self, session_id: str) -> list[TurnRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM turns WHERE session_id = ? ORDER BY turn_index ASC",
                (session_id,),
            ).fetchall()
        turns: list[TurnRecord] = []
        for row in rows:
            turns.append(
                TurnRecord(
                    turn_id=str(row["turn_id"]),
                    session_id=str(row["session_id"]),
                    turn_index=int(row["turn_index"]),
                    user_message=str(row["user_message"]),
                    assistant_answer=TeachingAnswer.model_validate_json(str(row["answer_json"])),
                    session_state_snapshot=SessionState.model_validate_json(str(row["state_json"])),
                    retrieval_trace=json.loads(str(row["trace_json"])),
                    created_at=datetime.fromisoformat(str(row["created_at"])),
                )
            )
        return turns

    def save_user_memory(self, memory: UserPreferenceMemory) -> UserPreferenceMemory:
        now = _utcnow()
        memory_id = memory.memory_id or str(uuid.uuid4())
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE user_memories
                SET archived = 1, last_seen_at = ?
                WHERE user_id = ? AND key = ? AND archived = 0
                """,
                (now.isoformat(), memory.user_id, memory.key),
            )
            persisted = memory.model_copy(
                update={
                    "memory_id": memory_id,
                    "created_at": memory.created_at or now,
                    "last_seen_at": now,
                    "archived": False,
                }
            )
            conn.execute(
                """
                INSERT INTO user_memories(memory_id, user_id, key, value, confidence, source_turn_id, created_at, last_seen_at, archived)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    persisted.memory_id,
                    persisted.user_id,
                    persisted.key,
                    persisted.value,
                    persisted.confidence,
                    persisted.source_turn_id,
                    persisted.created_at.isoformat(),
                    persisted.last_seen_at.isoformat(),
                    int(persisted.archived),
                ),
            )
        return persisted

    def list_user_memories(
        self,
        user_id: str,
        *,
        active_only: bool = True,
        limit: int | None = None,
    ) -> list[UserPreferenceMemory]:
        query = "SELECT * FROM user_memories WHERE user_id = ?"
        params: list[object] = [user_id]
        if active_only:
            query += " AND archived = 0"
        query += " ORDER BY last_seen_at DESC"
        if limit:
            query += " LIMIT ?"
            params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        memories: list[UserPreferenceMemory] = []
        for row in rows:
            memories.append(
                UserPreferenceMemory(
                    memory_id=str(row["memory_id"]),
                    user_id=str(row["user_id"]),
                    key=str(row["key"]),  # type: ignore[arg-type]
                    value=str(row["value"]),
                    confidence=float(row["confidence"]),
                    source_turn_id=str(row["source_turn_id"]),
                    created_at=datetime.fromisoformat(str(row["created_at"])),
                    last_seen_at=datetime.fromisoformat(str(row["last_seen_at"])),
                    archived=bool(row["archived"]),
                )
            )
        return memories

    def save_tool_audits(self, session_id: str, turn_id: str, audits: list[ToolAuditRecord]) -> None:
        if not audits:
            return
        with self._connect() as conn:
            for audit in audits:
                persisted = audit.model_copy(update={"audit_id": audit.audit_id or str(uuid.uuid4())})
                conn.execute(
                    """
                    INSERT INTO tool_audits(audit_id, session_id, turn_id, tool_name, status, args_json, policy_json, outcome_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        persisted.audit_id,
                        session_id,
                        turn_id,
                        persisted.tool_name,
                        persisted.status,
                        _safe_json_dumps(persisted.args),
                        _safe_json_dumps(persisted.policy),
                        _safe_json_dumps(persisted.outcome),
                        persisted.created_at.isoformat(),
                    ),
                )

    def list_tool_audits(self, session_id: str, *, turn_id: str | None = None) -> list[ToolAuditRecord]:
        query = "SELECT * FROM tool_audits WHERE session_id = ?"
        params: list[object] = [session_id]
        if turn_id:
            query += " AND turn_id = ?"
            params.append(turn_id)
        query += " ORDER BY created_at ASC"
        with self._connect() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        audits: list[ToolAuditRecord] = []
        for row in rows:
            audits.append(
                ToolAuditRecord(
                    audit_id=str(row["audit_id"]),
                    tool_name=str(row["tool_name"]),
                    status=str(row["status"]),  # type: ignore[arg-type]
                    args=json.loads(str(row["args_json"])),
                    policy=json.loads(str(row["policy_json"])),
                    outcome=json.loads(str(row["outcome_json"])),
                    created_at=datetime.fromisoformat(str(row["created_at"])),
                )
            )
        return audits

    def get_trace(self, session_id: str, turn_id: str) -> TraceResponse:
        turns = self.list_turns(session_id)
        for turn in turns:
            if turn.turn_id != turn_id:
                continue
            contexts = [item.snippet for item in turn.assistant_answer.evidence]
            retrieval_trace = turn.retrieval_trace if isinstance(turn.retrieval_trace, dict) else {}
            return TraceResponse(
                session_id=session_id,
                turn_id=turn_id,
                retrieval_trace=retrieval_trace,
                session_state_snapshot=turn.session_state_snapshot,
                answer_text=turn.assistant_answer.direct_answer,
                contexts=contexts,
                evidence_items=turn.assistant_answer.evidence,
                planner_trace=retrieval_trace.get("planner_trace", {}),
                executor_trace=retrieval_trace.get("executor_trace", {}),
                memory_trace=retrieval_trace.get("memory_trace", {}),
                tool_audits=self.list_tool_audits(session_id, turn_id=turn_id),
            )
        raise SessionNotFoundError(f"turn not found: {turn_id}")
