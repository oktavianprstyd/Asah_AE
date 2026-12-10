"""Conversation state for the procurement assistant.

One named flow: which menu is being discussed, for how many portions, and how
far the conversation has gone. Follow-ups such as "30 porsi" or "prioritas?"
fill the same slots instead of guessing a fresh intent. Memory only; Express
remains the owner of durable history.
"""

import os
import threading
import time


_state: dict[str, dict] = {}
_lock = threading.Lock()


def ttl_seconds() -> int:
    try:
        return max(30, int(os.getenv("GENAI_SESSION_TTL_SECONDS", "1800")))
    except ValueError:
        return 1800


def _purge(now: float) -> None:
    deadline = now - ttl_seconds()
    for key in [key for key, value in _state.items() if value["updated_at"] < deadline]:
        _state.pop(key, None)


def _entry(session_id: str) -> dict:
    now = time.monotonic()
    _purge(now)
    entry = _state.setdefault(session_id, {"updated_at": now})
    entry["updated_at"] = now
    return entry


def remember_menu(session_id: str | None, recipe_id: str, recipe_name: str | None = None) -> None:
    if not session_id:
        return
    with _lock:
        entry = _entry(session_id)
        if entry.get("menu_id") != recipe_id:
            entry["portions"] = None
            entry["stage"] = "menu"
        entry["menu_id"] = recipe_id
        entry["menu_name"] = recipe_name or entry.get("menu_name")


def remember_portions(session_id: str | None, portions: int) -> None:
    if not session_id:
        return
    with _lock:
        _entry(session_id)["portions"] = portions


def remember_materials(session_id: str | None, material_ids: list[str]) -> None:
    if not session_id:
        return
    with _lock:
        _entry(session_id)["materials"] = list(dict.fromkeys(material_ids))


def remember_shopping(session_id: str | None) -> None:
    if not session_id:
        return
    with _lock:
        _entry(session_id)["shopping"] = True


def set_stage(session_id: str | None, stage: str) -> None:
    if not session_id:
        return
    with _lock:
        _entry(session_id)["stage"] = stage


def state(session_id: str | None) -> dict | None:
    if not session_id:
        return None
    with _lock:
        entry = _state.get(session_id)
        if entry is None:
            return None
        if time.monotonic() - entry["updated_at"] > ttl_seconds():
            _state.pop(session_id, None)
            return None
        entry["updated_at"] = time.monotonic()
        return {key: value for key, value in entry.items() if key != "updated_at"}


def last_menu(session_id: str | None) -> str | None:
    entry = state(session_id)
    return entry.get("menu_id") if entry else None


def clear() -> None:
    with _lock:
        _state.clear()
