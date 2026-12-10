"""Realistic menu requests: ingredient info before a portion count, scaling after it."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import limits
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}


class MenuCaseTests(unittest.TestCase):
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

    def ask(self, message, session=None):
        payload = {"message": message}
        if session:
            payload["session_id"] = session
        response = self.client.post("/api/v1/chat/respond", json=payload, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_purchase_recommendation_uses_session_menu_and_suppliers(self):
        session = "ctx-rec-0001"
        self.ask("saya mau beli bahan untuk nasi kebuli kambing", session=session)
        body = self.ask("rekomendasi yang harus dibeli?", session=session)
        self.assertIn("Rekomendasi beli untuk Nasi Kebuli Kambing", body["answer"])
        self.assertIn("dari Indogrosir Yogyakarta", body["answer"])
        self.assertIn("Estimasi total", body["answer"])
        self.assertTrue(body["quick_actions"])

    def test_purchase_recommendation_without_context_uses_pantry(self):
        body = self.ask("rekomendasi yang harus dibeli?")
        self.assertIn("Rekomendasi beli berdasarkan stok saat ini", body["answer"])

    def test_priority_follow_up_uses_session_menu_context(self):
        session = "ctx-test-0001"
        first = self.ask("saya mau membeli bahan untuk nasi kebuli kambing", session=session)
        self.assertIn("Bahan untuk Nasi Kebuli Kambing", first["answer"])
        follow = self.ask("prioritas untuk dibeli?", session=session)
        self.assertEqual(follow["intent"], "inventory_status")
        self.assertIn("Prioritas beli untuk Nasi Kebuli Kambing", follow["answer"])
        self.assertTrue(follow["answer"].splitlines()[1].startswith("1. Beras basmati"))

    def test_priority_without_context_uses_whole_pantry(self):
        body = self.ask("prioritas untuk dibeli?")
        self.assertIn("Prioritas beli berdasarkan stok saat ini", body["answer"])

    def test_ingredients_for_named_menu_without_portions(self):
        body = self.ask("saya ingin membeli bahan untuk nasi kebuli")
        self.assertEqual(body["outcome"], "answered")
        self.assertIn("Bahan untuk Nasi Kebuli Kambing", body["answer"])
        self.assertIn("takaran resep dasar 10 porsi", body["answer"])
        self.assertIn("Bahan yang perlu diperhatikan", body["answer"])
        self.assertIn("habis", body["answer"])
        self.assertIn("resep:R001", [source["source_id"] for source in body["sources"]])
        self.assertTrue(any(source["source_id"].startswith("stok:") for source in body["sources"]))
        self.assertTrue(body["quick_actions"])

    def test_short_mention_also_lists_ingredients(self):
        body = self.ask("bahan untuk nasi kebuli")
        self.assertIn("Bahan untuk Nasi Kebuli Kambing", body["answer"])

    def test_portion_count_switches_to_scaled_draft(self):
        body = self.ask("nasi kebuli 30 porsi")
        self.assertEqual(body["outcome"], "draft_ready")
        self.assertEqual(body["intent"], "procurement_request")
        self.assertTrue(body["draft_display_items"])
        basmati = next(item for item in body["draft_display_items"] if "Beras" in item["name"])
        self.assertEqual(basmati["quantity"], 3000)  # 1000 g per 10 porsi x 30

    def test_ambiguous_menu_asks_which_variant(self):
        body = self.ask("bahan untuk nasi mandhi")
        self.assertEqual(body["outcome"], "needs_clarification")
        self.assertIn("Nasi Mandhi Ayam", body["answer"])
        self.assertIn("Nasi Mandhi Kambing", body["answer"])

    def test_unknown_menu_lists_available_menus(self):
        body = self.ask("bahan untuk pizza")
        self.assertEqual(body["outcome"], "needs_clarification")
        self.assertIn("belum ada di data resep", body["answer"])
        self.assertIn("Nasi Kebuli Kambing", body["answer"])

    def test_other_menu_with_portions_is_scaled(self):
        body = self.ask("bahan untuk nasi kabsah 15 porsi")
        self.assertEqual(body["outcome"], "draft_ready")
        self.assertTrue(body["draft_display_items"])

    def test_generic_stock_question_still_uses_inventory(self):
        body = self.ask("bahan apa yang stoknya kurang")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertIn("stok minimum", body["answer"])

    def test_menu_shortage_question_answers_at_menu_level(self):
        body = self.ask("menu apa yang stoknya kurang")
        self.assertIn("Menu yang kehabisan bahan", body["answer"])


    def test_menu_shortage_question_lists_only_short_items(self):
        body = self.ask("untuk nasi kebuli yang kurang apa aja")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertEqual(body["outcome"], "answered")
        self.assertIn("Bahan Nasi Kebuli Kambing yang perlu dibeli", body["answer"])
        self.assertIn("Beras basmati — habis", body["answer"])
        self.assertIn("kebutuhan resep", body["answer"])
        self.assertIn("bahan lain stoknya aman", body["answer"])
        source_ids = [source["source_id"] for source in body["sources"]]
        self.assertIn("resep:R001", source_ids)
        self.assertTrue(any(source_id.startswith("stok:") for source_id in source_ids))

    def test_stock_wording_for_menu_also_lists_short_items(self):
        body = self.ask("stok nasi kebuli yang habis apa aja")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertIn("yang perlu dibeli", body["answer"])

    def test_menu_stockout_question_lists_menus(self):
        body = self.ask("menu makan yang kehabisan stock")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertIn("Menu yang kehabisan bahan", body["answer"])
        self.assertIn("Nasi Kebuli Kambing", body["answer"])
        self.assertIn("habis:", body["answer"])
        self.assertTrue(any(source["source_id"].startswith("resep:") for source in body["sources"]))

    def test_menu_stockout_typo_still_works(self):
        body = self.ask("menu makan yang kehabisaan stock")
        self.assertIn("Menu yang kehabisan bahan", body["answer"])

    def test_shortage_for_explicit_portions_is_pure_arithmetic(self):
        body = self.ask("untuk nasi kebuli 30 porsi yang kurang apa")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertEqual(body["generation_mode"], "structured_data")
        self.assertIn("Kebutuhan Nasi Kebuli Kambing untuk 30 porsi", body["answer"])
        self.assertIn("butuh 4.500 g", body["answer"])
        self.assertIn("kurang 4.500 g", body["answer"])
        self.assertIn("bahan lain cukup", body["answer"])

    def test_menu_question_with_typo_and_bahan_baku(self):
        body = self.ask("menu apa aja yang kekurangaan bahan baku")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertIn("Menu yang kehabisan bahan", body["answer"])
        self.assertIn("Nasi Kebuli Kambing", body["answer"])

    def test_menu_question_with_bahan_baku_phrasing(self):
        body = self.ask("menu apa yang kekurangan bahan baku")
        self.assertIn("Menu yang kehabisan bahan", body["answer"])

    def test_purchase_quantity_is_recommended_for_menu(self):
        body = self.ask("untuk nasi kebuli saya harus beli berapa")
        self.assertIn("aman-nya beli", body["answer"])
        self.assertIn("Beras basmati: 4.500 g", body["answer"])
        self.assertNotIn("Ayam broiler", body["answer"])

    def test_purchase_quantity_without_menu_uses_stock_targets(self):
        body = self.ask("saya harus beli berapa")
        self.assertIn("aman-nya beli", body["answer"])
        self.assertIn("Beras basmati", body["answer"])

    def test_plain_recipe_question_is_not_treated_as_shortage(self):
        body = self.ask("resep nasi kebuli apa saja")
        self.assertNotEqual(body["intent"], "inventory_status")
        self.assertIn("Nasi Kebuli Kambing", body["answer"])


if __name__ == "__main__":
    unittest.main()
