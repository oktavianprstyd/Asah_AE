"""Multi-turn draft editing: session store, edit parsing, and chat flow."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import sessions
from ai_service.logic import apply_edit, build_draft, is_edit_message
from ai_service.main import app
from ai_service.models import GenerateRequest
from ai_service.demo_data import load_demo_context


TOKEN = {"X-Service-Token": "test-only-token"}
SESSION = "sess-test-0001"


def demo_context() -> dict:
    return load_demo_context()


class EditParsingTests(unittest.TestCase):
    def setUp(self):
        sessions.clear()
        context = demo_context()
        self.request = GenerateRequest.model_validate(
            {"message": "beli 2 kg beras basmati dan 1 kg kapulaga hijau", **context}
        )
        self.draft = build_draft(self.request)

    def test_draft_starts_ready(self):
        self.assertEqual(self.draft.outcome, "draft_ready")
        self.assertEqual(len(self.draft.draft_items), 2)

    def test_edit_words_are_detected(self):
        for message in ("ubah beras jadi 3 kg", "tambah 1 kg telur", "hapus beras", "kurangi 500 gram"):
            self.assertTrue(is_edit_message(message), message)
        self.assertFalse(is_edit_message("beli 2 kg beras basmati"))

    def test_set_quantity_keeps_unit_and_cost(self):
        _, edited = apply_edit(self.request, self.draft, "ubah beras basmati jadi 5 kg")
        basmati = next(item for item in edited.draft_items if item.id_bahan == self.draft.draft_items[0].id_bahan)
        self.assertEqual(basmati.quantity, 5000)
        self.assertEqual(edited.outcome, "draft_ready")
        self.assertIsNotNone(edited.total_estimated_cost_idr)

    def test_add_and_subtract_update_quantity(self):
        _, added = apply_edit(self.request, self.draft, "tambah 500 gram kapulaga hijau")
        cardamom = next(item for item in added.draft_items if item.id_bahan == self.draft.draft_items[1].id_bahan)
        self.assertEqual(cardamom.quantity, 1500)
        _, reduced = apply_edit(self.request, added, "kurangi 1 kg kapulaga hijau")
        cardamom = next(item for item in reduced.draft_items if item.id_bahan == self.draft.draft_items[1].id_bahan)
        self.assertEqual(cardamom.quantity, 500)

    def test_delete_removes_item(self):
        _, edited = apply_edit(self.request, self.draft, "hapus beras basmati")
        self.assertEqual(len(edited.draft_items), 1)
        self.assertNotEqual(edited.draft_items[0].id_bahan, self.draft.draft_items[0].id_bahan)

    def test_ambiguous_or_missing_detail_is_rejected(self):
        with self.assertRaises(ValueError):
            apply_edit(self.request, self.draft, "ubah jumlahnya")
        with self.assertRaises(ValueError):
            apply_edit(self.request, self.draft, "ubah beras basmati jadi 1 butir")
        with self.assertRaises(ValueError):
            apply_edit(self.request, self.draft, "ubah bahan fiktif zzz jadi 1 kg")


class ChatEditFlowTests(unittest.TestCase):
    def setUp(self):
        sessions.clear()
        self.environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "",
            "AE_USE_SYNTHETIC_DEMO": "1",
            "GENAI_RATE_LIMIT_PER_MINUTE": "1000",
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.addCleanup(sessions.clear)
        self.client = TestClient(app)

    def ask(self, message, session=SESSION):
        return self.client.post("/api/v1/chat/respond", json={"message": message, "session_id": session},
                                headers=TOKEN)

    def test_follow_up_edit_updates_previous_draft(self):
        first = self.ask("beli 2 kg beras basmati dan 1 kg kapulaga hijau")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["outcome"], "draft_ready")

        second = self.ask("ubah beras basmati jadi 5 kg")
        self.assertEqual(second.status_code, 200)
        body = second.json()
        self.assertEqual(body["outcome"], "draft_ready")
        self.assertIn("diperbarui", body["answer"])
        basmati = next(item for item in body["draft_display_items"] if item["name"] == "Beras basmati")
        self.assertEqual(basmati["quantity"], 5000)
        self.assertEqual(body["data_label"], "synthetic_demo")

    def test_edit_without_session_asks_for_full_request(self):
        response = self.ask("ubah beras basmati jadi 5 kg", session="sess-missing-01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["outcome"], "needs_clarification")

    def test_invalid_session_id_is_rejected(self):
        response = self.client.post("/api/v1/chat/respond",
                                    json={"message": "beli 1 kg beras", "session_id": "bad id with spaces!"},
                                    headers=TOKEN)
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
