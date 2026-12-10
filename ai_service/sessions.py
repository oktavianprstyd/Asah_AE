"""Short-lived in-memory draft sessions for multi-turn edits.

Express remains the owner of durable conversation history; this store only keeps
the last draft per session so a follow-up like "tambah 2 kg beras" can be applied
without the browser resending the whole context. Nothing here is written to disk.
"""

import os
import threading
import time

from ai_service.models import GenerateRequest, GenerateResponse


class DraftSession:
    """The last accepted draft and the request snapshot that produced it."""

    __slots__ = ("request", "response", "data_label", "updated_at")

    def __init__(self, request: GenerateRequest, response: GenerateResponse, data_label: str) -> None:
        self.request = request
        self.response = response
        self.data_label = data_label
        self.updated_at = time.monotonic()


_sessions: dict[str, DraftSession] = {}
_lock = threading.Lock()


def ttl_seconds() -> int:
    try:
        return max(30, int(os.getenv("GENAI_SESSION_TTL_SECONDS", "1800")))
    except ValueError:
        return 1800


def max_sessions() -> int:
    try:
        return max(1, int(os.getenv("GENAI_SESSION_MAX", "500")))
    except ValueError:
        return 500


def _purge_expired(now: float) -> None:
    deadline = now - ttl_seconds()
    for key in [key for key, value in _sessions.items() if value.updated_at < deadline]:
        _sessions.pop(key, None)


def save(session_id: str, request: GenerateRequest, response: GenerateResponse,
         data_label: str = "caller_context") -> None:
    now = time.monotonic()
    with _lock:
        _purge_expired(now)
        _sessions[session_id] = DraftSession(request, response, data_label)
        # Drop the oldest entries when a caller reuses many session IDs.
        while len(_sessions) > max_sessions():
            oldest = min(_sessions, key=lambda key: _sessions[key].updated_at)
            _sessions.pop(oldest, None)


def get(session_id: str) -> DraftSession | None:
    if not session_id:
        return None
    now = time.monotonic()
    with _lock:
        _purge_expired(now)
        session = _sessions.get(session_id)
        if session is None:
            return None
        session.updated_at = now
        return session


def clear(session_id: str | None = None) -> None:
    """Test helper and an explicit reset hook."""
    with _lock:
        if session_id is None:
            _sessions.clear()
        else:
            _sessions.pop(session_id, None)
