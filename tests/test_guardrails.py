"""Domain guardrail: off-topic questions must not reach the procurement chat."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import limits
from ai_service.guardrails import in_domain
from ai_service.intent import route
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}

OUT_OF_SCOPE = [
    "siapa presiden indonesia sekarang",
    "berapa harga saham telkom",
    "jelaskan teori relativitas",
    "apa ibukota jepang",
    "bagaimana cara daftar cpns",
    "harga bitcoin sekarang berapa",
    "buatkan surat lamaran kerja",
    "siapa penemu lampu pijar",
]

IN_SCOPE = [
    "beli 2 kg beras basmati",
    "stok kapulaga hijau di dapur habis, cari supplier segera",
    "alamat pasar beringharjo",
    "resep nasi mandhi ayam apa saja?",
    "berapa harga kapulaga?",
    "siapa supplier kapulaga?",
    "berapa stok gudang beras?",
    "halo stock yang masih kurang apa aja",
    "bahan menu yang kurang apa",
]


class GuardrailUnitTests(unittest.TestCase):
    def test_off_topic_questions_are_rejected(self):
        for message in OUT_OF_SCOPE:
            self.assertFalse(in_domain(message), message)

    def test_procurement_questions_are_accepted(self):
        for message in IN_SCOPE:
            self.assertTrue(in_domain(message), message)

    def test_the_intent_model_alone_still_leaks(self):
        # This documents why the guardrail exists instead of relying on the model.
        leaks = [message for message in OUT_OF_SCOPE if route(message).intent]
        self.assertTrue(leaks, "model seharusnya masih meloloskan sebagian pertanyaan luar konteks")

    def test_affirmation_is_not_treated_as_off_topic(self):
        self.assertTrue(in_domain("ya"))
        self.assertTrue(in_domain("oke, lanjut"))
        self.assertTrue(in_domain("halo"))


class GuardrailChatTests(unittest.TestCase):
    def setUp(self):
        limits.reset()
        environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "",
            "AE_USE_SYNTHETIC_DEMO": "1",
            "GENAI_RATE_LIMIT_PER_MINUTE": "1000",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(limits.reset)
        self.client = TestClient(app)

    def test_off_topic_chat_returns_out_of_scope_without_sources(self):
        response = self.client.post("/api/v1/chat/respond",
                                    json={"message": "berapa harga saham telkom"}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["outcome"], "out_of_scope")
        self.assertEqual(body["sources"], [])
        self.assertEqual(body["generation_mode"], "rule")

    def test_in_scope_chat_still_answers(self):
        response = self.client.post("/api/v1/chat/respond",
                                    json={"message": "siapa supplier kapulaga hijau?"}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.json()["outcome"], "out_of_scope")


if __name__ == "__main__":
    unittest.main()
