"""Minimal local chat diagnostics. Never persist prompts, answers, or secrets.

The audit table stores metadata only. Misses (clarification, out-of-scope, or a
fallback answer) are stored separately so they can be replayed later. Miss text
is captured only when AE_USE_SYNTHETIC_DEMO=1 or GENAI_MISS_LOG_TEXT=1; both are
local-development settings, and the text is truncated.
"""

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from ai_service.chat import ChatResponse


DEFAULT_DB = Path(__file__).resolve().parents[1] / ".local_data/chat_audit.sqlite3"


class ChatLogEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str
    created_at: str
    intent: str | None
    outcome: str
    generation_mode: str
    source_ids: list[str]
    draft_item_count: int
    latency_ms: int
    http_status: int


class ChatLogsResponse(BaseModel):
    logs: list[ChatLogEntry]


class ChatMissEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str
    created_at: str
    intent: str | None
    outcome: str
    generation_mode: str
    reason: str
    message_text: str | None
    message_chars: int


class ChatMissesResponse(BaseModel):
    misses: list[ChatMissEntry]
    text_capture: bool


MISS_OUTCOMES = {"needs_clarification": "clarification",
                 "out_of_scope": "out_of_scope"}
MISS_MODES = {"extractive_fallback": "fallback", "no_source": "no_source"}


def miss_reason(response: ChatResponse) -> str | None:
    """Return a label for answers worth reviewing, or None for a clean answer."""
    if response.outcome in MISS_OUTCOMES:
        return MISS_OUTCOMES[response.outcome]
    return MISS_MODES.get(response.generation_mode)


def miss_text_enabled() -> bool:
    value = os.getenv("GENAI_MISS_LOG_TEXT")
    if value is None:
        return os.getenv("AE_USE_SYNTHETIC_DEMO") == "1"
    return value == "1"


def db_path() -> Path:
    return Path(os.getenv("GENAI_AUDIT_DB_PATH") or DEFAULT_DB)


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=5000")
    db.execute("""CREATE TABLE IF NOT EXISTS chat_audit (
        request_id TEXT PRIMARY KEY,
        created_at TEXT NOT NULL,
        intent TEXT,
        outcome TEXT NOT NULL,
        generation_mode TEXT NOT NULL,
        source_ids_json TEXT NOT NULL,
        draft_item_count INTEGER NOT NULL,
        latency_ms INTEGER NOT NULL,
        http_status INTEGER NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS chat_misses (
        request_id TEXT PRIMARY KEY,
        created_at TEXT NOT NULL,
        intent TEXT,
        outcome TEXT NOT NULL,
        generation_mode TEXT NOT NULL,
        reason TEXT NOT NULL,
        message_text TEXT,
        message_chars INTEGER NOT NULL
    )""")
    return db


def record(request_id: str, response: ChatResponse | None, latency_ms: int, http_status: int) -> None:
    entry = (
        request_id,
        datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        response.intent if response else None,
        response.outcome if response else "error",
        response.generation_mode if response else "error",
        json.dumps([source.source_id for source in response.sources]) if response else "[]",
        len(response.draft.draft_items) if response and response.draft else 0,
        latency_ms,
        http_status,
    )
    with closing(connect()) as db:
        with db:
            db.execute("INSERT INTO chat_audit VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", entry)


def recent(limit: int) -> ChatLogsResponse:
    with closing(connect()) as db:
        rows = db.execute("""SELECT request_id, created_at, intent, outcome,
            generation_mode, source_ids_json, draft_item_count, latency_ms,
            http_status FROM chat_audit ORDER BY created_at DESC, rowid DESC LIMIT ?""", (limit,)).fetchall()
    return ChatLogsResponse(logs=[ChatLogEntry(request_id=row[0], created_at=row[1], intent=row[2],
                                               outcome=row[3], generation_mode=row[4],
                                               source_ids=json.loads(row[5]), draft_item_count=row[6],
                                               latency_ms=row[7], http_status=row[8]) for row in rows])


def record_miss(request_id: str, response: ChatResponse | None, message: str) -> None:
    """Store reviewable answers so a failing chat can be replayed and turned into a test.

    The reason and metadata are always stored; the text only under an explicit
    local-development setting.
    """
    if response is None:
        reason = "error"
    else:
        reason = miss_reason(response)
    if reason is None:
        return
    # Without a provider key the extractive path is the normal local mode, not a miss.
    if reason == "fallback" and not os.getenv("GEMINI_API_KEY"):
        return
    snippet = message.strip()[:300] if miss_text_enabled() else None
    entry = (
        request_id,
        datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        response.intent if response else None,
        response.outcome if response else "error",
        response.generation_mode if response else "error",
        reason,
        snippet,
        len(message.strip()),
    )
    with closing(connect()) as db:
        with db:
            db.execute("INSERT OR REPLACE INTO chat_misses VALUES (?, ?, ?, ?, ?, ?, ?, ?)", entry)


def recent_misses(limit: int) -> ChatMissesResponse:
    with closing(connect()) as db:
        rows = db.execute("""SELECT request_id, created_at, intent, outcome, generation_mode,
            reason, message_text, message_chars FROM chat_misses
            ORDER BY created_at DESC, rowid DESC LIMIT ?""", (limit,)).fetchall()
    return ChatMissesResponse(
        misses=[ChatMissEntry(request_id=row[0], created_at=row[1], intent=row[2], outcome=row[3],
                              generation_mode=row[4], reason=row[5], message_text=row[6],
                              message_chars=row[7]) for row in rows],
        text_capture=miss_text_enabled(),
    )
