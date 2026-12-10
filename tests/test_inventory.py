"""Kitchen stock summary: direct answers for "bahan apa yang kurang"."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import inventory, limits
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}

SHORTAGE_QUESTIONS = [
    "bahan menu yang kurang apa",
    "ya dari semua menu yang ada kira kira mana yang kurang",
    "stok apa saja yang menipis?",
    "bahan apa yang perlu dibeli lagi",
    "apa yang perlu dibeli",
    "apa aja yang perlu dibeli",
    "apa yang kurang",
    "restock apa aja",
    "bahan apa yang harus di restock",
    "sisa stok apa aja",
    "mana yang stoknya tipis",
    "bahan yang stoknya tinggal sedikit",
    "cek stok dong",
    "daftar belanja apa",
    "bahan apa yang kosong",
    "stock opname gimana",
]

PROCUREMENT_QUESTIONS = [
    "beli 2 kg beras basmati",
    "besok masak nasi kebuli kambing 50 porsi, belanja apa aja",
    "berapa harga kapulaga hijau",
    "resep nasi mandhi apa saja",
    "daftar belanja nasi mandhi ayam 20 porsi",
]


class InventoryUnitTests(unittest.TestCase):
    def test_low_stock_is_sorted_and_under_minimum(self):
        items = inventory.low_stock()
        self.assertEqual(len(items), 11)
        self.assertEqual(items, sorted(items, key=lambda item: (item["rasio"], item["id_bahan"])))
        for item in items:
            self.assertLessEqual(item["stok_saat_ini"], item["stok_minimum"])
            self.assertIn(item["status"], {"habis", "kritis", "menipis"})

    def test_severity_tiers_are_reported_separately(self):
        payload = inventory.summary()
        counts = payload["counts"]
        self.assertEqual(counts["habis"], 2)
        self.assertEqual(counts["kritis"], 4)
        self.assertEqual(counts["menipis"], 5)
        self.assertEqual(counts["aman"], 50)
        self.assertIn("Habis:", payload["answer"])
        self.assertIn("Kritis", payload["answer"])
        self.assertIn("Menipis", payload["answer"])
        self.assertIn("aman (di atas minimum)", payload["answer"])

    def test_summary_lists_items_and_menus(self):
        payload = inventory.summary()
        self.assertEqual(payload["below_minimum"], 11)
        self.assertIn("data simulasi", payload["answer"])
        self.assertIn(payload["shown"][0]["nama_bahan"], payload["answer"])
        self.assertTrue(payload["menus"])
        self.assertGreater(payload["menus"][0]["bahan_kurang"], 0)
        self.assertTrue(all(source.startswith("stok:") for source in inventory.source_ids(payload)))

    def test_matches_only_generic_shortage_questions(self):
        for message in SHORTAGE_QUESTIONS:
            self.assertTrue(inventory.matches(message), message)
        for message in PROCUREMENT_QUESTIONS:
            self.assertFalse(inventory.matches(message), message)


class InventoryChatTests(unittest.TestCase):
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

    def ask(self, message):
        response = self.client.post("/api/v1/chat/respond", json={"message": message}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_shortage_question_is_answered_directly(self):
        body = self.ask("bahan menu yang kurang apa")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertEqual(body["generation_mode"], "structured_data")
        self.assertEqual(body["outcome"], "answered")
        self.assertIn("stok minimum", body["answer"])
        self.assertIn("Menu paling terdampak", body["answer"])
        self.assertTrue(body["sources"][0]["source_id"].startswith("stok:"))
        self.assertTrue(body["quick_actions"])

    def test_follow_up_without_material_name_still_answers(self):
        body = self.ask("ya dari semua menu yang ada kira kira mana yang kurang")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertTrue("Menu paling terdampak" in body["answer"]
                        or "Menu yang kehabisan bahan" in body["answer"])

    def test_named_material_still_uses_urgent_supplier_path(self):
        body = self.ask("stok kapulaga hijau di dapur habis, cari supplier segera")
        self.assertEqual(body["intent"], "urgent_stockout")
        self.assertTrue(any(source["source_id"].startswith("penawaran:") for source in body["sources"]))


    def test_english_stock_wording_is_not_rejected(self):
        body = self.ask("halo stock yang masih kurang apa aja")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertIn("stok minimum", body["answer"])

    def test_needs_wording_without_stock_word(self):
        body = self.ask("apa yang perlu dibeli")
        self.assertEqual(body["intent"], "inventory_status")
        self.assertIn("stok minimum", body["answer"])


if __name__ == "__main__":
    unittest.main()
