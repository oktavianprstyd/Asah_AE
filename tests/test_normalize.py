"""Normalisation and typo/multilingual routing."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import limits, menu, normalize as nlp
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}


class NormalizeUnitTests(unittest.TestCase):
    def test_typos_and_slang_are_mapped(self):
        self.assertEqual(nlp.normalize("kekurangaan bahan baku"), "kurang bahan")
        self.assertEqual(nlp.normalize("stooock"), "stok")
        self.assertEqual(nlp.normalize("brp harga kapulaga"), "berapa harga kapulaga")
        self.assertEqual(nlp.normalize("yg kurang apaan"), "yang kurang apa")

    def test_english_terms_are_mapped(self):
        self.assertEqual(nlp.normalize("what ingredients for nasi kebuli"),
                         "apa bahan untuk nasi kebuli")
        self.assertEqual(nlp.normalize("which menu is out of stock"), "menu apa habis")
        self.assertEqual(nlp.normalize("price of beras basmati"), "harga beras basmati")

    def test_fuzzy_contains_survives_a_typo(self):
        self.assertTrue(nlp.contains_fuzzy("stok kurng", ("kurang", "habis")))
        self.assertFalse(nlp.contains_fuzzy("stok aman", ("kurang", "habis")))

    def test_menu_matching_survives_typos(self):
        self.assertEqual(menu.find_recipe("nasi kebli 30 porsi")["recipe_id"], "R001")
        self.assertEqual(menu.find_recipe("nasi kebulii")["recipe_id"], "R001")
        self.assertIsNone(menu.find_recipe("bahan untuk pizza"))


class StormChatTests(unittest.TestCase):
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

    def ask(self, message):
        response = self.client.post("/api/v1/chat/respond", json={"message": message}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_typo_menu_request_still_drafts(self):
        body = self.ask("nasi kebli 30 porsi")
        self.assertEqual(body["outcome"], "draft_ready")

    def test_english_stock_question_answers_at_menu_level(self):
        body = self.ask("which menu is out of stock")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertIn("Menu yang kehabisan bahan", body["answer"])

    def test_english_ingredient_question_lists_ingredients(self):
        body = self.ask("what ingredients for nasi kebuli")
        self.assertIn("Bahan untuk Nasi Kebuli Kambing", body["answer"])

    def test_english_off_topic_is_rejected(self):
        body = self.ask("how to make pizza")
        self.assertEqual(body["outcome"], "out_of_scope")

    def test_supplier_listing_survives_typo(self):
        body = self.ask("supllier yang tersedia apa")
        self.assertEqual(body["outcome"], "answered")
        self.assertIn("Supplier yang tersedia", body["answer"])
        self.assertIn("Pasar Beringharjo", body["answer"])
        self.assertTrue(any(source["source_id"].startswith("toko:") for source in body["sources"]))

    def test_nonexistent_menu_variant_is_not_silently_replaced(self):
        body = self.ask("saya ingin menambah stock untuk nasi kebuli ayam")
        self.assertEqual(body["outcome"], "needs_clarification")
        self.assertIn("Belum ada menu dengan ayam", body["answer"])
        self.assertIn("Nasi Kebuli Kambing", body["answer"])

    def test_draft_offers_purchase_message_action(self):
        body = self.ask("beli 2 kg beras basmati")
        labels = [action["label"] for action in body["quick_actions"]]
        self.assertIn("Kirim permintaan beli ke grup staf", labels)


if __name__ == "__main__":
    unittest.main()
