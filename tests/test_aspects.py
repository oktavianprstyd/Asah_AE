"""Supplier aspect scoring and the assess/recommend endpoints."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service import aspects, limits
from ai_service.main import app
from ai_service.recommendation import narrative_is_grounded, template_narrative


TOKEN = {"X-Service-Token": "test-only-token"}


class LexiconTests(unittest.TestCase):
    def test_positive_and_negative_are_separated(self):
        positive = aspects.analyze("Harganya murah dan pelayanannya ramah.")
        self.assertGreater(positive["harga"]["score"], 0)
        self.assertGreater(positive["pelayanan"]["score"], 0)
        negative = aspects.analyze("Harga mahal, pengiriman sering terlambat.")
        self.assertLess(negative["harga"]["score"], 0)
        self.assertLess(negative["pengiriman"]["score"], 0)

    def test_negation_flips_polarity(self):
        flipped = aspects.analyze("Harganya tidak mahal.")
        self.assertGreater(flipped["harga"]["score"], 0)

    def test_unknown_words_do_not_create_aspects(self):
        self.assertEqual(aspects.analyze("Hari ini cerah sekali."), {})

    def test_weights_are_normalized(self):
        merged = aspects.merge_weights({"harga": 2.0})
        self.assertAlmostEqual(sum(merged.values()), 1.0, places=6)
        self.assertGreater(merged["harga"], aspects.DEFAULT_WEIGHTS["harga"])

    def test_composite_uses_only_observed_aspects(self):
        summary = aspects.aggregate(["Harganya murah sekali.", "Pelayanannya ramah."])
        self.assertEqual(summary["aspects"]["harga"]["mentions"], 1)
        self.assertGreater(summary["composite"], 0)
        self.assertIn(summary["label"], {"sangat baik", "baik", "cukup", "perlu perbaikan"})


class AssessmentTests(unittest.TestCase):
    def test_all_suppliers_are_ranked(self):
        ranking = aspects.assess_suppliers()
        self.assertEqual(len(ranking), 16)
        self.assertEqual(ranking, sorted(ranking, key=lambda item: (-item["composite"], item["id_toko"])))

    def test_recommendation_combines_price_and_aspects(self):
        result = aspects.material_recommendations("B001", limit=3)
        self.assertTrue(result["options"])
        self.assertLessEqual(len(result["options"]), 3)
        best = result["options"][0]
        self.assertIn("alasan", best)
        self.assertGreaterEqual(best["skor_akhir"], result["options"][-1]["skor_akhir"])

    def test_template_mentions_synthetic_data(self):
        ranking = aspects.assess_suppliers()
        text = template_narrative(ranking[:3])
        self.assertIn("sintetis", text.lower())
        self.assertIn(ranking[0]["nama_toko"], text)


class NarrativeGroundingTests(unittest.TestCase):
    def setUp(self):
        self.ranking = aspects.assess_suppliers()[:3]

    def test_template_is_grounded(self):
        self.assertTrue(narrative_is_grounded(template_narrative(self.ranking), self.ranking))

    def test_invented_number_is_rejected(self):
        self.assertFalse(narrative_is_grounded("Skor supplier 99.9 dari 100 dan stok habis.", self.ranking))

    def test_citation_or_empty_text_is_rejected(self):
        self.assertFalse(narrative_is_grounded("", self.ranking))
        self.assertFalse(narrative_is_grounded("Lihat [T01] untuk detail.", self.ranking))


class SupplierEndpointTests(unittest.TestCase):
    def setUp(self):
        limits.reset()
        environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "",
            "GENAI_RATE_LIMIT_PER_MINUTE": "1000",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(limits.reset)
        self.client = TestClient(app)

    def test_assess_returns_ranking_and_template_prose(self):
        response = self.client.post("/api/v1/supplier/assess", json={"top": 3}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["ranking"]), 3)
        self.assertEqual(body["generation_mode"], "template")
        self.assertEqual(body["data_label"], "synthetic_demo")
        self.assertIn("sintetis", body["recommendation"].lower())
        self.assertEqual(set(body["ranking"][0]["aspects"]), set(aspects.ASPECTS))

    def test_custom_weights_and_subset(self):
        response = self.client.post("/api/v1/supplier/assess",
                                    json={"weights": {"harga": 0.6, "kualitas": 0.4}, "top": 2},
                                    headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        aspects_ = response.json()["ranking"][0]["aspects"]
        self.assertAlmostEqual(aspects_["harga"]["weight"] + aspects_["kualitas"]["weight"], 1.0, places=3)

    def test_unknown_aspect_weight_is_rejected(self):
        response = self.client.post("/api/v1/supplier/assess",
                                    json={"weights": {"warna": 0.5}}, headers=TOKEN)
        self.assertEqual(response.status_code, 422)

    def test_quick_recommend_returns_price_and_reasons(self):
        response = self.client.post("/api/v1/supplier/recommend",
                                    json={"id_bahan": "B001", "limit": 2}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["id_bahan"], "B001")
        self.assertTrue(body["options"])
        self.assertTrue(body["options"][0]["alasan"])

    def test_unknown_material_returns_empty_options(self):
        response = self.client.post("/api/v1/supplier/recommend",
                                    json={"id_bahan": "B999"}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["options"], [])


if __name__ == "__main__":
    unittest.main()
