"""Supplier contacts in RAG answers, and contact redaction before any LLM call."""

import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from ai_service import limits, redaction
from ai_service.chat import grounded_answer
from ai_service.main import app
from ai_service.rag import retrieve
from ai_service.supplier import shop_contact_reply, supplier_reply


TOKEN = {"X-Service-Token": "test-only-token"}


class ContactDataTests(unittest.TestCase):
    def test_shop_document_contains_synthetic_contact(self):
        hits = retrieve("kontak pasar beringharjo", limit=5)
        shop = next(hit for hit in hits if hit["source_id"] == "toko:T01")
        self.assertIn("0812-0000-0001", shop["content"])
        self.assertIn("Jam operasional", shop["content"])

    def test_shop_contact_reply_is_structured(self):
        answer, source_ids = shop_contact_reply("kontak Pasar Beringharjo")
        self.assertIn("0812-0000-0001", answer)
        self.assertIn("toko:T01", source_ids)
        self.assertIn("fiktif", answer.lower())

    def test_material_reply_includes_shop_contact(self):
        answer, source_ids = supplier_reply("harga kapulaga hijau", "B006")
        self.assertIn("Kontak WA", answer)
        self.assertTrue(any(source_id.startswith("toko:") for source_id in source_ids))

    def test_unknown_shop_returns_nothing(self):
        self.assertEqual(shop_contact_reply("kontak toko yang tidak ada"), ("", []))


class RedactionTests(unittest.TestCase):
    def test_contacts_are_masked_but_prices_survive(self):
        text = ("Toko A. Harga 50.500 rupiah per kg pada 2026-12-01. "
                "Kontak WhatsApp 0812-0000-0001, telepon (0274) 0000001, email a@contoh-sintetis.id.")
        masked = redaction.redact(text)
        self.assertNotIn("0812-0000-0001", masked)
        self.assertNotIn("0000001", masked)
        self.assertNotIn("a@contoh-sintetis.id", masked)
        self.assertIn("50.500", masked)
        self.assertIn("2026-12-01", masked)
        self.assertTrue(redaction.contains_contact(text))
        self.assertFalse(redaction.contains_contact("Harga 50.500 rupiah."))

    def test_gemini_rag_payload_has_no_contact(self):
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["body"] = request.content.decode("utf-8")
            return httpx.Response(200, json={"candidates": [{
                "finishReason": "STOP",
                "content": {"parts": [{"text": "Harga 50.500 rupiah [toko:T01]."}]},
            }]})

        hits = [{"source_id": "toko:T01", "source_type": "supplier", "score": 0.9,
                 "content": "Toko A. Harga 50.500 rupiah per kg. WhatsApp 0812-0000-0001."}]
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}):
            answer, mode = asyncio.run(grounded_answer("harga beras?", hits,
                                                       transport=httpx.MockTransport(handler)))
        self.assertEqual(mode, "gemini_rag")
        self.assertNotIn("0812-0000-0001", captured["body"])
        self.assertIn("50.500", captured["body"])
        self.assertIn("[toko:T01]", answer)


class ChatContactTests(unittest.TestCase):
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

    def test_contact_question_is_answered_from_structured_data(self):
        response = self.client.post("/api/v1/chat/respond",
                                    json={"message": "kontak Pasar Beringharjo"}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["generation_mode"], "structured_data")
        self.assertIn("0812-0000-0001", body["answer"])
        self.assertIn("toko:T01", [source["source_id"] for source in body["sources"]])


if __name__ == "__main__":
    unittest.main()
