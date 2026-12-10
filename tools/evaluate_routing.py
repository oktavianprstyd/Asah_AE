"""Routing storm test: typos, English, mixed language, slang, and stock questions.

The LLM is disabled on purpose so this measures the deterministic routing layer.
Every failure printed here should become a new row in `storm_cases.csv`.

    python tools/evaluate_routing.py
"""

import asyncio
import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["GEMINI_API_KEY"] = ""
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = ""
os.environ.setdefault("AE_USE_SYNTHETIC_DEMO", "1")

from ai_service.chat import ChatRequest, chat  # noqa: E402

CASES = ROOT / "data_science/nlp/storm_cases.csv"
OUT = ROOT / "docs/routing-evaluation.json"


def check(expectation: str, body) -> bool:
    kind, _, value = expectation.partition(":")
    if kind == "intent":
        return body.intent == value
    if kind == "outcome":
        return body.outcome == value
    return value.lower() in body.answer.lower()


async def main() -> None:
    with CASES.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    items = []
    per_category = defaultdict(lambda: {"total": 0, "passed": 0})
    for row in rows:
        message = row["teks"].strip()
        expectation = row["harapan"].strip()
        result = await chat(ChatRequest(message=message))
        passed = check(expectation, result)
        category = row["kategori"].strip()
        per_category[category]["total"] += 1
        per_category[category]["passed"] += int(passed)
        items.append({"teks": message, "kategori": category, "harapan": expectation,
                      "intent": result.intent, "outcome": result.outcome,
                      "passed": passed})
    total = len(items)
    passed = sum(1 for item in items if item["passed"])
    report = {
        "dataset": "routing_storm_v1",
        "caveat": ("Kalimat ditulis manual untuk repo ini (typo, Inggris, campuran). "
                   "Bukan benchmark independen dan bukan bukti performa pada pengguna asli."),
        "summary": {
            "total": total,
            "passed": passed,
            "accuracy": round(passed / total, 4) if total else 0.0,
            "per_category": {name: {**stats,
                                    "accuracy": round(stats["passed"] / stats["total"], 4)
                                    if stats["total"] else 0.0}
                             for name, stats in sorted(per_category.items())},
        },
        "items": items,
    }
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Routing accuracy: {passed}/{total} ({report['summary']['accuracy']:.0%})")
    for name, stats in report["summary"]["per_category"].items():
        print(f"  {name:9s} {stats['passed']}/{stats['total']}")
    for item in items:
        if not item["passed"]:
            print(f"FAIL [{item['kategori']}] {item['teks']} -> intent={item['intent']} outcome={item['outcome']} ({item['harapan']})")


if __name__ == "__main__":
    asyncio.run(main())
