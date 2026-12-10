"""Automatic miss logging for chat answers that need review."""

import os
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import limits
from ai_service.audit import miss_reason
from ai_service.chat import ChatResponse
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}
STORE = Path(__file__).parent / ".audit_test"


def response(outcome: str, mode: str) -> ChatResponse:
    return ChatResponse(outcome=outcome, intent="general_faq", answer="ok", sources=[],
                        generation_mode=mode)


class MissReasonTests(unittest.TestCase):
    def test_reviewable_answers_are_labelled(self):
        self.assertEqual(miss_reason(response("needs_clarification", "rule")), "clarification")
        self.assertEqual(miss_reason(response("out_of_scope", "rule")), "out_of_scope")
        self.assertEqual(miss_reason(response("answered", "extractive_fallback")), "fallback")
        self.assertEqual(miss_reason(response("needs_clarification", "no_source")), "clarification")

    def test_clean_answers_are_not_logged(self):
        self.assertIsNone(miss_reason(response("answered", "structured_data")))
        self.assertIsNone(miss_reason(response("draft_ready", "deterministic_fallback")))


class MissEndpointTests(unittest.TestCase):
    def setUp(self):
        limits.reset()
        STORE.mkdir(parents=True, exist_ok=True)
        self.db = STORE / f"{uuid.uuid4().hex}.sqlite3"
        self.addCleanup(lambda: self.db.unlink(missing_ok=True))
        environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "",
            "AE_USE_SYNTHETIC_DEMO": "1",
            "GENAI_AUDIT_DB_PATH": str(self.db),
            "GENAI_RATE_LIMIT_PER_MINUTE": "1000",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(limits.reset)
        self.client = TestClient(app)

    def test_clarification_is_recorded_with_text_and_replayable(self):
        sent = self.client.post("/api/v1/chat/respond", json={"message": "berapa harga kapulaga?"}, headers=TOKEN)
        self.assertEqual(sent.status_code, 200)
        self.assertEqual(sent.json()["outcome"], "needs_clarification")

        misses = self.client.get("/api/v1/chat/misses?limit=5", headers=TOKEN)
        self.assertEqual(misses.status_code, 200)
        body = misses.json()
        self.assertTrue(body["text_capture"])
        entry = body["misses"][0]
        self.assertEqual(entry["reason"], "clarification")
        self.assertEqual(entry["message_text"], "berapa harga kapulaga?")
        self.assertEqual(entry["message_chars"], len("berapa harga kapulaga?"))

    def test_clean_answer_is_not_a_miss(self):
        self.client.post("/api/v1/chat/respond", json={"message": "resep nasi mandhi ayam apa saja?"}, headers=TOKEN)
        misses = self.client.get("/api/v1/chat/misses?limit=5", headers=TOKEN)
        self.assertEqual(misses.json()["misses"], [])

    def test_text_can_be_disabled(self):
        with patch.dict(os.environ, {"GENAI_MISS_LOG_TEXT": "0"}):
            self.client.post("/api/v1/chat/respond", json={"message": "berapa harga kapulaga?"}, headers=TOKEN)
            misses = self.client.get("/api/v1/chat/misses?limit=5", headers=TOKEN)
        self.assertFalse(misses.json()["text_capture"])
        self.assertIsNone(misses.json()["misses"][0]["message_text"])

    def test_misses_require_service_token(self):
        self.assertEqual(self.client.get("/api/v1/chat/misses").status_code, 401)

    def test_fallback_counts_only_when_a_provider_key_is_configured(self):
        from ai_service.audit import recent_misses, record_miss
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}):
            record_miss("req-fallback", response("answered", "extractive_fallback"), "tanya resep")
        stored = recent_misses(5)
        self.assertEqual([item.reason for item in stored.misses], ["fallback"])


if __name__ == "__main__":
    unittest.main()
