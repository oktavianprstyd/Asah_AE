"""Supplier recommendation agent: need detection, weights, LLM pick, chat chain."""

import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from ai_service import agent, aspects, limits, needs
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}


class NeedDetectionTests(unittest.TestCase):
    def test_profiles_are_detected_in_priority_order(self):
        self.assertEqual(needs.detect("stok menipis, cari supplier segera")["profile"], "mendesak")
        self.assertEqual(needs.detect("cari supplier paling murah")["profile"], "hemat")
        self.assertEqual(needs.detect("supplier dengan kualitas terbaik")["profile"], "kualitas")
        self.assertEqual(needs.detect("cari supplier")["profile"], "default")

    def test_weights_are_normalized(self):
        for profile, weights in needs.PROFILES.items():
            self.assertAlmostEqual(sum(weights.values()), 1.0, places=6, msg=profile)


class ScoringTests(unittest.TestCase):
    def test_cheapest_offer_keeps_its_display_price(self):
        result = aspects.material_recommendations("B001", limit=3)
        prices = {option["nama_toko"]: option for option in result["options"]}
        cheapest = min(result["options"], key=lambda option: option["harga_per_satuan_baku"])
        self.assertEqual(cheapest["harga_per_satuan"], 50500.0)
        self.assertEqual(cheapest["harga_per_satuan_baku"], 50.5)
        self.assertIn(cheapest["nama_toko"], prices)

    def test_need_weights_change_the_ranking(self):
        cheap = aspects.material_recommendations("B001", needs.PROFILES["hemat"], limit=3)
        quality = aspects.material_recommendations("B001", needs.PROFILES["kualitas"], limit=3)
        self.assertNotEqual([option["skor_akhir"] for option in cheap["options"]],
                            [option["skor_akhir"] for option in quality["options"]])

    def test_single_recommendation_explains_strengths(self):
        payload = agent.single_recommendation("B001", "rekomendasi supplier termurah")
        self.assertTrue(payload["options"])
        for option in payload["options"]:
            self.assertIn("kekuatan", option)
            self.assertIn("kelemahan", option)
        self.assertEqual(payload["need"]["profile"], "hemat")


class LlmPickTests(unittest.TestCase):
    def setUp(self):
        self.options = agent.single_recommendation("B001", "rekomendasi supplier termurah")["options"]

    def test_without_key_it_uses_the_local_top_pick(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            picked = asyncio.run(agent.llm_pick(self.options, {"profile": "hemat"}))
        self.assertEqual(picked["mode"], "rule")
        self.assertEqual(picked["id_toko"], self.options[0]["id_toko"])

    def test_valid_model_choice_is_accepted(self):
        target = self.options[-1]

        def handler(_request: httpx.Request) -> httpx.Response:
            body = {"id_toko": target["id_toko"], "reason": "Paling sesuai kebutuhan pengiriman."}
            return httpx.Response(200, json={"candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": json.dumps(body)}]}}]})

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}):
            picked = asyncio.run(agent.llm_pick(self.options, {"profile": "mendesak"},
                                                transport=httpx.MockTransport(handler)))
        self.assertEqual(picked["mode"], "gemini")
        self.assertEqual(picked["id_toko"], target["id_toko"])

    def test_unknown_supplier_or_invented_number_falls_back(self):
        def unknown(_request: httpx.Request) -> httpx.Response:
            body = {"id_toko": "T99", "reason": "Supplier baru."}
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(body)}]},
                                                             "finishReason": "STOP"}]})

        def invented(_request: httpx.Request) -> httpx.Response:
            body = {"id_toko": self.options[0]["id_toko"], "reason": "Skornya 99.9 dan stok 777 kg."}
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(body)}]},
                                                             "finishReason": "STOP"}]})

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}):
            first = asyncio.run(agent.llm_pick(self.options, {"profile": "hemat"},
                                               transport=httpx.MockTransport(unknown)))
            second = asyncio.run(agent.llm_pick(self.options, {"profile": "hemat"},
                                                transport=httpx.MockTransport(invented)))
        self.assertEqual(first["mode"], "rule")
        self.assertEqual(second["mode"], "rule")


class ChainPickTests(unittest.TestCase):
    def setUp(self):
        self.chain = agent.chain_recommendation("cari supplier untuk bahan yang menipis")

    def test_without_key_each_material_falls_back_to_top_candidate(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            picks = asyncio.run(agent.llm_pick_chain(self.chain))
        self.assertEqual(len(picks), len(self.chain["items"]))
        for entry in self.chain["items"]:
            material_id = entry["material"]["id_bahan"]
            self.assertEqual(picks[material_id]["mode"], "rule")
            self.assertEqual(picks[material_id]["id_toko"], entry["options"][0]["id_toko"])

    def test_one_batched_call_can_pick_per_material(self):
        entries = [entry for entry in self.chain["items"] if entry["options"]]
        answer = {"picks": [{"id_bahan": entry["material"]["id_bahan"],
                             "id_toko": entry["options"][-1]["id_toko"],
                             "reason": "Sesuai kebutuhan pengiriman saat ini."} for entry in entries]}

        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": json.dumps(answer)}]}}]})

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}):
            picks = asyncio.run(agent.llm_pick_chain(self.chain, transport=httpx.MockTransport(handler)))
        for entry in entries:
            material_id = entry["material"]["id_bahan"]
            self.assertEqual(picks[material_id]["mode"], "gemini")
            self.assertEqual(picks[material_id]["id_toko"], entry["options"][-1]["id_toko"])
        rendered = agent.recap_answer(self.chain, picks)
        self.assertIn("Pilihan:", rendered)

    def test_unknown_supplier_or_invented_number_is_ignored(self):
        entries = [entry for entry in self.chain["items"] if entry["options"]]
        answer = {"picks": [{"id_bahan": entries[0]["material"]["id_bahan"], "id_toko": "T99",
                             "reason": "Supplier baru."},
                            {"id_bahan": entries[-1]["material"]["id_bahan"],
                             "id_toko": entries[-1]["options"][0]["id_toko"],
                             "reason": "Skornya 999.9 dan stok 777 kg."}]}

        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": json.dumps(answer)}]}}]})

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}):
            picks = asyncio.run(agent.llm_pick_chain(self.chain, transport=httpx.MockTransport(handler)))
        for entry in entries:
            material_id = entry["material"]["id_bahan"]
            self.assertEqual(picks[material_id]["mode"], "rule")
            self.assertEqual(picks[material_id]["id_toko"], entry["options"][0]["id_toko"])


class ComposeChainTests(unittest.TestCase):
    def setUp(self):
        self.chain = agent.chain_recommendation("cari supplier untuk bahan yang menipis")
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            self.picks = asyncio.run(agent.llm_pick_chain(self.chain))
        for pick in self.picks.values():
            pick["mode"] = "gemini"

    def test_without_key_it_returns_the_deterministic_recap(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            text, mode = asyncio.run(agent.compose_chain(self.chain, self.picks))
        self.assertEqual(mode, "structured_data")
        self.assertIn("Bahan menipis dan kandidat supplier", text)

    def test_valid_narrative_is_used(self):
        chosen = [pick for pick in self.picks.values()]
        names = []
        for entry in self.chain["items"]:
            pick = self.picks.get(entry["material"]["id_bahan"])
            option = next((o for o in entry["options"] if o["id_toko"] == pick["id_toko"]), None)
            if option:
                names.append(option["nama_toko"])
        body = ("Kebutuhan mendesak. " + ", ".join(names) + " dipilih karena pengiriman cepat. "
                "Harga dan skor mengikuti data simulasi, konfirmasi ke manusia.")
        self.assertTrue(chosen)

        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": body}]}}]})

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}):
            text, mode = asyncio.run(agent.compose_chain(self.chain, self.picks,
                                                         transport=httpx.MockTransport(handler)))
        self.assertEqual(mode, "gemini")
        self.assertEqual(text, body)

    def test_invented_number_falls_back(self):
        def handler(_request: httpx.Request) -> httpx.Response:
            body = "Semua aman, stok 777 kg dan harga Rp9.999."
            return httpx.Response(200, json={"candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": body}]}}]})

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}):
            text, mode = asyncio.run(agent.compose_chain(self.chain, self.picks,
                                                         transport=httpx.MockTransport(handler)))
        self.assertEqual(mode, "structured_data")
        self.assertIn("Bahan menipis dan kandidat supplier", text)

    def test_missing_chosen_supplier_falls_back(self):
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": "Belilah dari supplier mana saja."}]}}]})

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}):
            text, mode = asyncio.run(agent.compose_chain(self.chain, self.picks,
                                                         transport=httpx.MockTransport(handler)))
        self.assertEqual(mode, "structured_data")
        self.assertIn("Bahan menipis dan kandidat supplier", text)


class AgentChatTests(unittest.TestCase):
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

    def test_material_recommendation_uses_weights_and_explains(self):
        body = self.ask("rekomendasi supplier beras basmati termurah")
        self.assertEqual(body["intent"], "supplier_inquiry")
        self.assertIn("Rekomendasi supplier Beras basmati", body["answer"])
        self.assertIn("prioritas harga", body["answer"])
        self.assertIn("Rp50.500/kg", body["answer"])
        self.assertIn("Andal:", body["answer"])
        self.assertTrue(any(source["source_id"].startswith("penawaran:") for source in body["sources"]))

    def test_low_stock_chain_recommends_per_material(self):
        body = self.ask("cari supplier untuk bahan yang menipis")
        self.assertIn("Bahan menipis dan kandidat supplier", body["answer"])
        self.assertIn("butuh cepat dan tersedia", body["answer"])
        self.assertEqual(body["generation_mode"], "structured_data")
        self.assertTrue(any(source["source_id"].startswith("stok:") for source in body["sources"]))

    def test_overall_ranking_without_material(self):
        body = self.ask("rekomendasi supplier terbaik")
        self.assertIn("Supplier dengan skor terbaik", body["answer"])
        self.assertTrue(any(source["source_id"].startswith("toko:") for source in body["sources"]))

    def test_named_urgent_material_still_uses_offer_path(self):
        body = self.ask("stok kapulaga hijau di dapur habis, cari supplier segera")
        self.assertEqual(body["intent"], "urgent_stockout")
        self.assertIn("Data simulasi Kapulaga hijau", body["answer"])


if __name__ == "__main__":
    unittest.main()
