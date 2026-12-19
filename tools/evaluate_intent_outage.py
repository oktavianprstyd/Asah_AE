"""Run individual fallback scenarios without making cloud provider calls."""

import argparse
import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import joblib

from ai_service import intent
from ai_service.interpret import InterpretRequest, interpret
from tools.train_intent_repair import MODELS, REGRESSION, read


EXPECTED = {
    "supplier_inquiry": {"supplier"},
    "urgent_stockout": {"low"},
    "inventory_status": {"catalog", "stock", "safe", "available"},
    "procurement_request": {"draft"},
    "general_faq": {"knowledge"},
    "out_of_scope": {"out_of_scope"},
}
STOCK_EXPECTED = {
    "INV-01": "stock", "INV-02": "safe", "INV-03": "stock",
    "INV-04": "stock", "INV-05": "low", "INV-06": "safe",
}


async def evaluate(model):
    cases = []
    provider = AsyncMock(side_effect=TimeoutError("Simulated provider outage"))
    with patch.object(intent, "load_model", return_value=model), patch("ai_service.interpret.llm.generate_json", provider):
        for row in read(REGRESSION):
            response = await interpret(InterpretRequest(message=row["text"], routing_mode="actions", cart_enabled=True))
            expected = {STOCK_EXPECTED[row["id"]]} if row["id"] in STOCK_EXPECTED else EXPECTED[row["label"]]
            cases.append({
                "id": row["id"], "intent": row["label"], "message": row["text"],
                "expected": sorted(expected), "action": response.action, "routing_source": response.routing_source,
                "material_query": response.message if response.action in {"stock", "supplier"} else None,
                "passed": response.action in expected and response.routing_source == "intent_classifier",
            })
    return {
        "mode": "Simulated timeout from both cloud providers. No network calls.",
        "cloud_attempts_mocked": provider.await_count,
        "total": len(cases), "passed": sum(case["passed"] for case in cases), "cases": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=MODELS / "linear_svm_routing_v2.joblib")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = asyncio.run(evaluate(joblib.load(args.model)))
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f'{report["passed"]}/{report["total"]} fallback scenarios')
