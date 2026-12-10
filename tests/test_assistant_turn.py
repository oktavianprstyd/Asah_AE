"""Stateful assistant turns: menu slot, portion slot, context line, next step."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import context, limits, sessions
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}
SESSION = "turn-test-0001"


class AssistantTurnTests(unittest.TestCase):
    def setUp(self):
        context.clear()
        sessions.clear()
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
        self.addCleanup(context.clear)
        self.addCleanup(sessions.clear)
        self.addCleanup(limits.reset)
        self.client = TestClient(app)

    def turn(self, message, session=SESSION):
        response = self.client.post("/api/v1/assistant/turn",
                                    json={"message": message, "session_id": session}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_first_turn_stores_menu_state(self):
        body = self.turn("saya mau beli bahan untuk nasi kebuli kambing")
        state = body["state"]
        self.assertEqual(state["menu_id"], "R001")
        self.assertEqual(state["menu_name"], "Nasi Kebuli Kambing")
        self.assertEqual(state["stage"], "menu")
        self.assertIn("Konteks: Nasi Kebuli Kambing", body["response"]["answer"])

    def test_bare_portion_fills_the_slot(self):
        self.turn("saya mau beli bahan untuk nasi kebuli kambing")
        body = self.turn("30 porsi")
        self.assertEqual(body["state"]["portions"], 30)
        draft = body["response"]["draft"]
        self.assertIsNotNone(draft)
        self.assertEqual(draft["outcome"], "draft_ready")
        self.assertEqual(draft["draft_items"][0]["quantity"], 3000)
        self.assertIn("30 porsi", body["response"]["answer"])

    def test_recommendation_uses_session_portions(self):
        self.turn("saya mau beli bahan untuk nasi kebuli kambing")
        self.turn("30 porsi")
        body = self.turn("rekomendasi yang harus dibeli?")
        self.assertIn("Rekomendasi beli untuk Nasi Kebuli Kambing 30 porsi",
                      body["response"]["answer"])
        self.assertEqual(body["state"]["stage"], "recommendation")

    def test_chat_respond_also_gets_context_line(self):
        self.client.post("/api/v1/chat/respond",
                         json={"message": "bahan untuk nasi kebuli", "session_id": SESSION},
                         headers=TOKEN)
        answer = self.client.post("/api/v1/chat/respond",
                                  json={"message": "prioritas untuk dibeli?", "session_id": SESSION},
                                  headers=TOKEN).json()["answer"]
        self.assertIn("Konteks: Nasi Kebuli Kambing", answer)
        self.assertIn("Langkah lanjut:", answer)


    def test_supplier_recommendation_uses_context_materials(self):
        self.turn("saya mau beli bahan untuk nasi kebuli kambing")
        self.turn("prioritas untuk dibeli?")
        body = self.turn("rekomendasi supplier untuk bahan itu")
        answer = body["response"]["answer"]
        self.assertIn("Rekomendasi supplier per bahan", answer)
        self.assertIn("Beras basmati →", answer)
        self.assertIn("Alternatif:", answer)
        self.assertTrue(any(source["source_id"].startswith("penawaran:")
                            for source in body["response"]["sources"]))

    def test_generic_ranking_still_available_without_context(self):
        body = self.turn("rekomendasi supplier terbaik", session="turn-test-nocontext")
        self.assertIn("Supplier dengan skor terbaik", body["response"]["answer"])

    def test_context_materials_win_over_generic_ranking_wording(self):
        self.turn("saya mau beli bahan untuk nasi kebuli kambing")
        self.turn("prioritas untuk dibeli?")
        body = self.turn("saya mau cari supplier terbaik bisa kamu buatkan daftarnya")
        answer = body["response"]["answer"]
        self.assertIn("Rekomendasi supplier per bahan", answer)
        self.assertIn("Beras basmati →", answer)
        self.assertEqual(body["state"]["stage"], "supplier")

    def test_explicit_request_for_all_suppliers_uses_full_listing(self):
        self.turn("saya mau beli bahan untuk nasi kebuli kambing")
        body = self.turn("daftar semua supplier")
        self.assertIn("Supplier yang tersedia pada data simulasi", body["response"]["answer"])


if __name__ == "__main__":
    unittest.main()
