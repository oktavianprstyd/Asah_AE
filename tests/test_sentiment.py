"""Two-class sentiment model: artifact, labels, and endpoint behaviour."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import limits, sentiment
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}


class SentimentModelTests(unittest.TestCase):
    def test_artifact_exists(self):
        self.assertTrue(sentiment.MODEL.is_file(), "jalankan tools/train_sentiment.py")

    def test_positive_and_negative_texts(self):
        positive = sentiment.analyze("Pelayanan ramah dan kualitas bahan bagus serta segar")
        negative = sentiment.analyze("Bahan sering busuk, pengiriman terlambat dan pelayanan kasar")
        self.assertEqual(positive["label"], "positive")
        self.assertEqual(negative["label"], "negative")
        for result in (positive, negative):
            self.assertGreaterEqual(result["confidence"], 0.0)
            self.assertLessEqual(result["confidence"], 1.0)

    def test_missing_artifact_raises_unavailable(self):
        with patch.object(sentiment, "MODEL", sentiment.MODEL.with_name("tidak-ada.joblib")):
            sentiment.load_model.cache_clear()
            with self.assertRaises(sentiment.SentimentUnavailable):
                sentiment.analyze("apa saja")
        sentiment.load_model.cache_clear()


class SentimentEndpointTests(unittest.TestCase):
    def setUp(self):
        limits.reset()
        environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "",
            "DEEPSEEK_API_KEY": "",
            "LLM_PROVIDER": "",
            "GENAI_RATE_LIMIT_PER_MINUTE": "1000",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(limits.reset)
        self.client = TestClient(app)

    def test_endpoint_returns_label_and_confidence(self):
        response = self.client.post("/api/v1/sentiment/analyze",
                                    json={"message": "Kualitas rempah bagus dan pelayanan ramah"},
                                    headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn(body["label"], {"positive", "negative"})
        self.assertGreaterEqual(body["confidence"], 0.0)

    def test_empty_message_is_rejected(self):
        response = self.client.post("/api/v1/sentiment/analyze", json={"message": "   "}, headers=TOKEN)
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
