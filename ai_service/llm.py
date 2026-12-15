"""Provider-neutral LLM access: DeepSeek first, Gemini second, local rules last.

DeepSeek uses the OpenAI-compatible chat completions API. Gemini keeps its
native generateContent call. Both paths share retries, timeouts, and JSON mode,
so feature code only deals with text plus a provider name.
"""

import asyncio
import json
import os
import sys
import time

import httpx

from ai_service.circuit import CircuitBreaker
from ai_service.limits import llm_budget, upstream_timeout


_BREAKERS = {name: CircuitBreaker() for name in ("deepseek", "gemini")}


def _debug(message: str) -> None:
    if os.getenv("GENAI_DEBUG_LLM") == "1":
        print(f"[llm] {message}", file=sys.stderr, flush=True)


def provider() -> str:
    """Active provider name: deepseek, gemini, or none.

    A forced provider without its key is ignored so a stale LLM_PROVIDER cannot
    silently disable every LLM path.
    """
    forced = os.getenv("LLM_PROVIDER", "").strip().lower()
    if forced in {"deepseek", "gemini"} and _has_key(forced):
        return forced
    if _has_key("deepseek"):
        return "deepseek"
    if _has_key("gemini"):
        return "gemini"
    return "none"


def _has_key(name: str) -> bool:
    key = "DEEPSEEK_API_KEY" if name == "deepseek" else "GEMINI_API_KEY"
    return bool(os.getenv(key))


def available() -> bool:
    return provider() != "none"


def _deepseek_payload(system: str, user: str, json_mode: bool, max_tokens: int) -> dict:
    return {
        "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": max_tokens,
        "temperature": 0.3,
        "stream": False,
        **({"response_format": {"type": "json_object"}} if json_mode else {}),
    }


def _gemini_payload(system: str, user: str, json_mode: bool, max_tokens: int) -> dict:
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"maxOutputTokens": max_tokens},
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    return payload


def _extract(name: str, body: dict) -> str | None:
    try:
        if name == "deepseek":
            content = body["choices"][0]["message"]["content"]
            return content if isinstance(content, str) else None
        candidate = body["candidates"][0]
        if candidate.get("finishReason") not in (None, "STOP"):
            return None
        return "".join(part.get("text", "") for part in candidate["content"]["parts"])
    except (KeyError, IndexError, TypeError, AttributeError):
        return None


async def generate(system: str, user: str, *, json_mode: bool = False, max_tokens: int = 700,
                   preferred_provider: str | None = None,
                   transport: httpx.AsyncBaseTransport | None = None) -> tuple[str | None, str]:
    """Return (text, provider). Text is None when no provider is configured or all retries fail."""
    name = preferred_provider if preferred_provider in _BREAKERS and _has_key(preferred_provider) else provider()
    if name == "none":
        return None, "none"
    if name == "deepseek":
        url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {os.getenv('DEEPSEEK_API_KEY')}", "Content-Type": "application/json"}
        payload = _deepseek_payload(system, user, json_mode, max_tokens)
    else:
        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {"x-goog-api-key": os.getenv("GEMINI_API_KEY", ""), "Content-Type": "application/json"}
        payload = _gemini_payload(system, user, json_mode, max_tokens)

    breaker = _BREAKERS[name]
    admission = breaker.admit()
    if admission is None:
        _debug(f"{name} circuit open")
        return None, name
    transient_failure = True
    try:
        deadline = time.monotonic() + llm_budget()
        for attempt in range(3):
            remaining = deadline - time.monotonic()
            if remaining <= 1.0:
                _debug(f"{name} budget exhausted after {attempt} attempt(s)")
                return None, name
            try:
                async with httpx.AsyncClient(timeout=min(upstream_timeout(), remaining),
                                             transport=transport) as client:
                    response = await client.post(url, headers=headers, json=payload)
            except httpx.HTTPError as error:
                _debug(f"{name} {type(error).__name__} (attempt {attempt + 1})")
            else:
                if response.status_code == 200:
                    try:
                        text = _extract(name, response.json())
                    except ValueError:
                        text = None
                    if text is not None and text.strip():
                        transient_failure = False
                        return text.strip(), name
                    _debug(f"{name} response could not be parsed")
                elif response.status_code != 429 and response.status_code < 500:
                    transient_failure = False
                    _debug(f"{name} status {response.status_code}")
                    return None, name
                else:
                    _debug(f"{name} {response.status_code} (attempt {attempt + 1})")
            pause = min(0.4 * 2 ** attempt, max(0.0, deadline - time.monotonic() - 1.0))
            if attempt == 2 or pause <= 0:
                return None, name
            await asyncio.sleep(pause)
        return None, name
    finally:
        breaker.finish(admission, transient_failure=transient_failure)


async def generate_json(system: str, user: str, *, max_tokens: int = 700,
                        preferred_provider: str | None = None,
                        transport: httpx.AsyncBaseTransport | None = None) -> tuple[dict | None, str]:
    """JSON mode helper; strips code fences so a chat model stays usable."""
    text, name = await generate(system, user, json_mode=True, max_tokens=max_tokens,
                                preferred_provider=preferred_provider, transport=transport)
    if not text:
        return None, name
    cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(cleaned), name
    except json.JSONDecodeError:
        _debug(f"{name} returned non-JSON")
        return None, name
