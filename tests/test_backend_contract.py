"""Regression for the Express payload rejected by the older VPS AE runtime."""

import json
import os
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from ai_service.main import app


class BackendInterpretContractTests(unittest.TestCase):
    def test_full_express_context_payload_is_accepted_and_forwarded(self):
        payload = {
            "message": "cek stok daging kambing",
            "recent_requests": ["saya mau belanja"],
            "routing_mode": "actions",
            "cart_enabled": True,
            "public_supplier_directory": True,
            "has_recipe_draft": True,
            "has_supplier_offer": True,
            "previous_assistant_reply": "Pilih bahan yang mau dicek.",
            "previous_action": "supplier",
            "forecast_materials": ["Daging Kambing"],
            "purchase_parts": ["daging kambing 4,5 kg"],
        }
        token = "backend-contract-test"
        model = AsyncMock(return_value=({"action": "stock", "message": "Daging Kambing"}, "deepseek"))
        with patch.dict(os.environ, {"GENAI_SERVICE_TOKEN": token, "GENAI_RATE_LIMIT_PER_MINUTE": "1000"}), \
                patch("ai_service.interpret.llm.generate_json", model), TestClient(app) as client:
            response = client.post("/api/v1/assistant/interpret", json=payload,
                                   headers={"X-Service-Token": token})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["action"], "stock")
        self.assertEqual(response.json()["routing_provider"], "deepseek")
        forwarded = json.loads(model.await_args.args[1])
        for key in ("recent_requests", "previous_assistant_reply", "previous_action",
                    "forecast_materials", "has_recipe_draft", "has_supplier_offer", "purchase_parts"):
            self.assertEqual(forwarded[key], payload[key])
        self.assertEqual(model.await_args.kwargs["preferred_provider"], "deepseek")
