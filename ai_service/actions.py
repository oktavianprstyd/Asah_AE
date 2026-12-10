"""Quick actions proposed by the assistant and executed only after confirmation.

A proposed action is a small in-memory ticket. The client shows a button; the
button calls the execute endpoint with confirmed=true. Without that flag nothing
is sent anywhere. Tickets are single-use and expire, so a stale button cannot
replay an old draft.
"""

import os
import threading
import time
import uuid


KIND_TELEGRAM_SUMMARY = "telegram_summary"
KIND_SUPPLIER_ASSESS = "supplier_assess"
KIND_SUPPLIER_RECOMMEND = "supplier_recommend"
KINDS = {KIND_TELEGRAM_SUMMARY, KIND_SUPPLIER_ASSESS, KIND_SUPPLIER_RECOMMEND}


class PendingAction:
    __slots__ = ("id", "kind", "label", "payload", "created_at", "used")

    def __init__(self, kind: str, label: str, payload: dict) -> None:
        self.id = "act_" + uuid.uuid4().hex
        self.kind = kind
        self.label = label
        self.payload = payload
        self.created_at = time.monotonic()
        self.used = False


_store: dict[str, PendingAction] = {}
_lock = threading.Lock()


def ttl_seconds() -> int:
    try:
        return max(30, int(os.getenv("GENAI_ACTION_TTL_SECONDS", "900")))
    except ValueError:
        return 900


def _purge(now: float) -> None:
    deadline = now - ttl_seconds()
    for key in [key for key, value in _store.items() if value.created_at < deadline]:
        _store.pop(key, None)


def propose(kind: str, label: str, payload: dict) -> dict:
    if kind not in KINDS:
        raise ValueError(f"Jenis aksi tidak dikenal: {kind}")
    action = PendingAction(kind, label, payload)
    with _lock:
        _purge(time.monotonic())
        _store[action.id] = action
    return {"id": action.id, "kind": kind, "label": label, "requires_confirmation": True}


def take(action_id: str) -> PendingAction:
    """Consume a ticket once; raise KeyError when it is unknown, expired, or already used."""
    now = time.monotonic()
    with _lock:
        _purge(now)
        action = _store.get(action_id)
        if action is None:
            raise KeyError("Aksi tidak ditemukan atau sudah kedaluwarsa.")
        if action.used:
            raise KeyError("Aksi ini sudah dijalankan.")
        action.used = True
        return action


def clear() -> None:
    with _lock:
        _store.clear()
