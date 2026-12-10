"""In-process request budget and upstream timeout policy.

The limiter protects the local service and the Gemini quota from a caller that
loops or retries aggressively. It is deliberately simple: a fixed window per
caller key, no shared storage. Express still owns real quota and retry policy.
"""

import os
import threading
import time


_WINDOWS: dict[str, list[float]] = {}
_lock = threading.Lock()
WINDOW_SECONDS = 60.0


def per_minute() -> int:
    try:
        return max(1, int(os.getenv("GENAI_RATE_LIMIT_PER_MINUTE", "120")))
    except ValueError:
        return 120


def upstream_timeout() -> float:
    try:
        return max(1.0, float(os.getenv("GENAI_UPSTREAM_TIMEOUT_SECONDS", "12")))
    except ValueError:
        return 12.0


def upstream_retries() -> int:
    try:
        return min(5, max(0, int(os.getenv("GENAI_UPSTREAM_RETRIES", "2"))))
    except ValueError:
        return 2


def llm_budget() -> float:
    """Total time budget for one LLM request, including retries (NFR-05: <=15s)."""
    try:
        return max(2.0, float(os.getenv("GENAI_LLM_BUDGET_SECONDS", "14")))
    except ValueError:
        return 14.0


def upstream_strict() -> bool:
    """When set, an upstream timeout/quota error is returned as 504/429 instead of a silent fallback."""
    return os.getenv("GENAI_UPSTREAM_STRICT") == "1"


def check(key: str) -> tuple[bool, int]:
    """Return (allowed, retry_after_seconds) for one request against the fixed window."""
    now = time.monotonic()
    limit = per_minute()
    with _lock:
        stamps = [stamp for stamp in _WINDOWS.get(key, []) if stamp > now - WINDOW_SECONDS]
        if len(stamps) >= limit:
            retry_after = max(1, int(WINDOW_SECONDS - (now - stamps[0])) + 1)
            _WINDOWS[key] = stamps
            return False, retry_after
        stamps.append(now)
        _WINDOWS[key] = stamps
        return True, 0


def reset() -> None:
    with _lock:
        _WINDOWS.clear()
