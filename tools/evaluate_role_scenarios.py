"""Replay role-based procurement conversations against local FastAPI."""

import argparse
from collections import Counter
from pathlib import Path
import json
import os
import tempfile
import time
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from ai_service import context, limits, sessions
from ai_service.main import app


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/role_scenarios.json"
ENDPOINTS = {
    "chat": "/api/v1/assistant/turn",
    "knowledge": "/api/v1/assistant/knowledge",
    "forecast": "/api/v1/stock/forecast",
    "assess": "/api/v1/supplier/assess",
    "recommend": "/api/v1/supplier/recommend",
    "action": "/api/v1/actions/execute",
    "interpret": "/api/v1/assistant/interpret",
}
TOKEN = {"X-Service-Token": "local-role-suite-only"}
MISSING = object()


def field(body, path):
    current = body
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return MISSING
        current = current[part]
    return current


def check(body, assertions):
    failures = []
    for name, expected in assertions.get("equals", {}).items():
        actual = field(body, name)
        if actual != expected:
            failures.append(f"{name}: expected {expected!r}, got {None if actual is MISSING else actual!r}")
    for name, phrases in assertions.get("contains", {}).items():
        actual = str(field(body, name)).casefold()
        failures.extend(f"{name}: missing {phrase!r}" for phrase in phrases if phrase.casefold() not in actual)
    for name, phrases in assertions.get("excludes", {}).items():
        actual = str(field(body, name)).casefold()
        failures.extend(f"{name}: unexpected {phrase!r}" for phrase in phrases if phrase.casefold() in actual)
    if "items" in assertions:
        items = field(body, "response.draft_display_items")
        actual = {item["name"].casefold(): item["quantity"] for item in items} if isinstance(items, list) else {}
        for name, quantity in assertions["items"].items():
            if actual.get(name.casefold(), MISSING) != quantity:
                failures.append(f"draft item {name}: expected {quantity!r}, got {actual.get(name.casefold())!r}")
    if "source" in assertions:
        result = body.get("response", body)
        ids = [source["source_id"] for source in result.get("sources", [])]
        if not any(source.startswith(assertions["source"]) for source in ids):
            failures.append(f"source: expected prefix {assertions['source']!r}, got {ids!r}")
    for name, size in assertions.get("length", {}).items():
        actual = field(body, name)
        if not isinstance(actual, list) or len(actual) != size:
            failures.append(f"{name}: expected {size} entries")
    if "forecast_names" in assertions:
        items = body.get("items", [])
        names = {item["nama_bahan"].casefold() for item in items}
        if names != {name.casefold() for name in assertions["forecast_names"]}:
            failures.append(f"forecast materials: got {sorted(names)!r}")
        for item in items:
            projection = item["proyeksi"]
            if len(projection) != body["horizon_hari"]:
                failures.append(f"forecast horizon mismatch for {item['nama_bahan']}")
            if any(earlier < later or later < 0 for earlier, later in zip(
                [item["stok_sekarang"], *projection], projection
            )):
                failures.append(f"invalid projection for {item['nama_bahan']}")
    return failures


def replay(client, case):
    prefix = f"uat-{uuid4().hex[:12]}"
    captured_actions = {}
    turns = []
    for step in case["turns"]:
        endpoint = step["endpoint"]
        channel = step.get("session", "main")
        payload = dict(step.get("payload", {}))
        if endpoint == "chat":
            payload.update(message=step["message"], session_id=f"{prefix}-{channel}")
        elif endpoint == "knowledge":
            payload["message"] = step["message"]
        elif endpoint == "interpret":
            payload.update(message=step["message"], routing_mode="actions")
        elif endpoint == "action":
            action_id = captured_actions.get(step["action_from"])
            if not action_id:
                turns.append({"message": step["message"], "status": "blocked",
                              "failures": ["Previous turn did not return the required action ID."]})
                continue
            payload.update(action_id=action_id)
        started = time.perf_counter()
        result = client.post(ENDPOINTS[endpoint], json=payload, headers={} if step.get("without_token") else TOKEN)
        status = step.get("http", 200)
        failures = ([] if result.status_code == status else [f"HTTP {result.status_code}, expected {status}"])
        try:
            body = result.json()
        except ValueError:
            body = {}
            failures.append("Response was not JSON")
        if not isinstance(body, dict):
            body = {}
            failures.append("Response body was not an object")
        if not failures:
            failures.extend(check(body, step["check"]))
        if "save_action" in step:
            pending = field(body, "response.quick_actions")
            pending = pending if isinstance(pending, list) else []
            match = next((action["id"] for action in pending
                          if action["kind"] == "telegram_summary"), None)
            if match:
                captured_actions[step["save_action"]] = match
            else:
                failures.append("No Telegram summary action in response")
        observed = body.get("response", body)
        turns.append({
            "endpoint": endpoint, "message": step["message"], "status_code": result.status_code,
            "elapsed_ms": round(1000 * (time.perf_counter() - started), 1),
            "outcome": observed.get("outcome"), "mode": observed.get("generation_mode"),
            "data_label": observed.get("data_label"), "state": body.get("state"),
            "answer": observed.get("answer"), "failures": failures,
        })
    return {"id": case["id"], "role": case["role"], "topic": case["topic"],
            "passed": all(not turn["failures"] for turn in turns), "turns": turns}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "docs/role-scenario-results.json")
    parser.add_argument("--role", choices=["Koki", "Manajemen"])
    args = parser.parse_args()
    cases = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert Counter(case["role"] for case in cases) == {"Koki": 50, "Manajemen": 50}
    assert len({case["id"] for case in cases}) == 100
    assert len({tuple(turn["message"] for turn in case["turns"]) for case in cases}) == 100
    assert all(len(case["turns"]) >= 4 and all(turn.get("check") for turn in case["turns"]) for case in cases)
    cases = [case for case in cases if not args.role or case["role"] == args.role]
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
        "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"], "GEMINI_API_KEY": "", "DEEPSEEK_API_KEY": "",
        "LLM_PROVIDER": "", "GENAI_PROVIDER": "", "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "",
        "AE_USE_SYNTHETIC_DEMO": "1", "GENAI_RATE_LIMIT_PER_MINUTE": "10000",
        "GENAI_AUDIT_DB_PATH": str(Path(tmp) / "audit.sqlite3"), "GENAI_MISS_LOG_TEXT": "0",
        "AE_RAG_EMBEDDING_MODE": "tfidf",
    }), TestClient(app, raise_server_exceptions=False) as client:
        context.clear()
        sessions.clear()
        limits.reset()
        results = [replay(client, case) for case in cases]
    summary = {}
    for result in results:
        by_role = summary.setdefault(result["role"], {"scenarios": 0, "passed": 0,
                                                     "turns": 0, "failed_turns": 0})
        by_role["scenarios"] += 1
        by_role["passed"] += result["passed"]
        by_role["turns"] += len(result["turns"])
        by_role["failed_turns"] += sum(bool(step["failures"]) for step in result["turns"])
    args.out.write_text(json.dumps({
        "scope": "Local FastAPI with synthetic inventory, public supplier directory, cloud LLM disabled and Telegram mocked. Role names identify journeys. Express RBAC and writes are outside this run.",
        "summary": summary, "scenarios": results,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for result in results:
        for number, turn in enumerate(result["turns"], 1):
            if turn["failures"]:
                print(f"{result['id']}.{number}: {'; '.join(turn['failures'])}")
    if any(not result["passed"] for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
