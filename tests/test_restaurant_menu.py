"""Regression checks for the restaurant-scoped menu snapshot API."""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from ai_service.main import app


FIXTURE = Path(__file__).resolve().parents[1] / "data_science/restaurant_samples/sultaf_public.json"
HEADERS = {"X-Service-Token": "restaurant-api-test"}


class RestaurantMenuTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": HEADERS["X-Service-Token"],
            "GENAI_RATE_LIMIT_PER_MINUTE": "1000",
            "AE_USE_SYNTHETIC_DEMO": "1",
        })
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.sultaf = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def call(self, snapshot, **updates):
        response = self.client.post("/api/v1/restaurant/menu", json={**snapshot, **updates}, headers=HEADERS)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_public_recipe_and_estimate_carry_reference_sources(self):
        listed = self.call(self.sultaf)
        self.assertEqual(len(listed["menus"]), 12)
        self.assertEqual(listed["menus_without_recipe"], 1)
        recipe = self.call(self.sultaf, action="recipe", menu_id="zurbiyan")
        self.assertTrue(recipe["recipe"]["recipe_source"].startswith("https://"))
        self.assertIn("rujukan", recipe["answer"].casefold())
        draft = self.call(self.sultaf, action="draft", menu_id="zurbiyan", portions=12)
        self.assertEqual(draft["outcome"], "estimate_only")
        self.assertIsNone(draft["draft"]["total_estimated_cost_idr"])
        self.assertEqual(draft["draft"]["draft_items"][0]["quantity"], 2100)
        unavailable = self.call(self.sultaf, action="draft", menu_id="tufaiah-jubon", portions=4)
        self.assertEqual(unavailable["outcome"], "needs_clarification")
        self.assertIsNone(unavailable["draft"])

    def test_two_restaurants_with_same_menu_id_keep_their_own_composition(self):
        flour_id, other_id = str(uuid4()), str(uuid4())
        first = {
            "restaurant_id": str(uuid4()),
            "catalog": [{"id_bahan": flour_id, "nama_bahan": "Tepung", "satuan": "g"}],
            "menus": [{"menu_id": "spesial", "name": "Roti Panggang", "base_portions": 4,
                       "ingredients": [{"id_bahan": flour_id, "quantity": 200, "unit": "g"}]}],
        }
        second = {
            "restaurant_id": str(uuid4()),
            "catalog": [{"id_bahan": other_id, "nama_bahan": "Kentang", "satuan": "g"}],
            "menus": [{"menu_id": "spesial", "name": "Kentang Panggang", "base_portions": 4,
                       "ingredients": [{"id_bahan": other_id, "quantity": 320, "unit": "g"}]}],
        }
        for snapshot, material, expected in ((first, flour_id, 400), (second, other_id, 640), (first, flour_id, 400)):
            body = self.call(snapshot, action="draft", menu_id="spesial", portions=8)
            self.assertEqual(body["restaurant_id"], snapshot["restaurant_id"])
            self.assertEqual(body["outcome"], "draft_ready")
            item = body["draft"]["draft_items"][0]
            self.assertEqual((item["id_bahan"], item["quantity"]), (material, expected))
        miss = self.call(second, action="menu_impact", id_bahan=flour_id)
        self.assertEqual(miss["outcome"], "needs_clarification")
        self.assertFalse(miss["menus"])

    def test_impact_informs_incomplete_composition(self):
        chicken = next(item for item in self.sultaf["catalog"] if item["nama_bahan"] == "Ayam potong")
        response = self.call(self.sultaf, action="menu_impact", id_bahan=chicken["id_bahan"])
        ids = {item["menu_id"] for item in response["menus"]}
        self.assertEqual(ids, {"chicken-biryani", "chicken-karahi", "white-karahi", "zurbiyan"})
        self.assertIn("1 menu tanpa komposisi", response["answer"])

    def test_invalid_composition_cannot_read_outside_the_snapshot(self):
        snapshot = {**self.sultaf, "catalog": self.sultaf["catalog"][1:]}
        response = self.client.post("/api/v1/restaurant/menu", json=snapshot, headers=HEADERS)
        self.assertEqual(response.status_code, 422)
        response = self.client.post("/api/v1/restaurant/menu", json=self.sultaf)
        self.assertEqual(response.status_code, 401)
