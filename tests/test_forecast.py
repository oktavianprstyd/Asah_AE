"""Stock forecasting: dataset, model comparison, endpoint, and chat routing."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import limits
from ai_service.forecast import forecast, series, trained
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}


class ForecastPipelineTests(unittest.TestCase):
    def test_history_is_labelled_synthetic_and_consistent(self):
        data = series()
        self.assertEqual(len(data), 61)
        for material in data.values():
            self.assertGreaterEqual(len(material["dates"]), 100)
            self.assertEqual(material["dates"], sorted(material["dates"]))
            self.assertGreaterEqual(float(material["stock"][-1]), 0.0)

    def test_two_models_are_compared_with_mae_and_rmse(self):
        model = trained()
        self.assertEqual(set(model["metrics"]["mae"]), {"moving_average", "linear_regression"})
        self.assertEqual(set(model["metrics"]["rmse"]), {"moving_average", "linear_regression"})
        self.assertIn(model["best"], {"moving_average", "linear_regression"})
        self.assertGreater(len(model["fits"]), 50)

    def test_projection_is_sorted_by_urgency(self):
        result = forecast(limit=5)
        self.assertEqual(result["data_label"], "synthetic_demo")
        self.assertEqual(len(result["items"]), 5)
        days = [item["hari_habis"] if item["hari_habis"] is not None else 999
                for item in result["items"]]
        self.assertEqual(days, sorted(days))
        for item in result["items"]:
            self.assertEqual(len(item["proyeksi"]), 7)
            self.assertGreaterEqual(item["rekomendasi_beli"], 0)

    def test_unknown_material_returns_no_items(self):
        self.assertEqual(forecast(limit=5, material_ids=["B999"])["items"], [])

    def test_filters_catalog_names_before_ranking_and_limiting(self):
        result = forecast(limit=1, material_names=[" saffron "])
        self.assertEqual([item["nama_bahan"].casefold() for item in result["items"]], ["saffron"])
        self.assertEqual(forecast(limit=1, material_names=[])["items"], [])


class ForecastEndpointTests(unittest.TestCase):
    def setUp(self):
        limits.reset()
        environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "",
            "DEEPSEEK_API_KEY": "",
            "LLM_PROVIDER": "",
            "AE_USE_SYNTHETIC_DEMO": "1",
            "GENAI_RATE_LIMIT_PER_MINUTE": "1000",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(limits.reset)
        self.client = TestClient(app)

    def test_endpoint_returns_projection(self):
        response = self.client.post("/api/v1/stock/forecast", json={"limit": 3}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["items"]), 3)
        self.assertIn(body["model_terpilih"], {"moving_average", "linear_regression"})
        self.assertIn(body["model_terpilih"], body["metrik"])

    def test_endpoint_validates_horizon(self):
        response = self.client.post("/api/v1/stock/forecast", json={"horizon_hari": 99}, headers=TOKEN)
        self.assertEqual(response.status_code, 422)

    def test_chat_answers_stock_prediction(self):
        response = self.client.post("/api/v1/chat/respond",
                                    json={"message": "prediksi stok besok gimana"}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["intent"], "inventory_status")
        self.assertIn("Proyeksi stok", body["answer"])


if __name__ == "__main__":
    unittest.main()
