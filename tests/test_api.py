"""Behavior checks for the data-free API prototype."""

import json
import os
import asyncio
import unittest
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from ai_service.embeddings import EmbeddingUnavailable
from ai_service.gemini import GeminiError, Interpretation, interpret_with_gemini, request_payload
from ai_service.logic import build_draft_from_interpretation
from ai_service.main import app
from ai_service.models import GenerateRequest


FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_request.json"
TOKEN = {"X-Service-Token": "test-only-token"}


def sample_request() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {"GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"], "GEMINI_API_KEY": "", "GENAI_RATE_LIMIT_PER_MINUTE": "1000"})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.client = TestClient(app)

    def test_recipe_portions_and_price_are_calculated_from_supplied_data(self):
        response = self.client.post("/api/v1/procurement/generate", json=sample_request(), headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["outcome"], "draft_ready")
        self.assertEqual(body["draft_items"][0]["quantity"], 50)
        self.assertEqual(body["draft_items"][0]["estimated_cost_idr"], 15000)
        self.assertEqual(body["total_estimated_cost_idr"], 15000)
        self.assertEqual(body["generation_mode"], "deterministic_fallback")

    def test_direct_request_converts_kg_and_missing_price_stays_null(self):
        payload = sample_request()
        payload["message"] = "Beli 2 kg kayu manis"
        response = self.client.post("/api/v1/procurement/generate", json=payload, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        item = response.json()["draft_items"][0]
        self.assertEqual(item["quantity"], 2000)
        self.assertIsNone(item["id_toko"])
        self.assertIsNone(item["estimated_cost_idr"])

    def test_multiple_direct_items_follow_message_order(self):
        payload = sample_request()
        payload["message"] = "Beli 2 kg kapulaga dan 1 kg kayu manis"
        body = self.client.post("/api/v1/procurement/generate", json=payload, headers=TOKEN).json()
        self.assertEqual(body["outcome"], "draft_ready")
        self.assertEqual([item["quantity"] for item in body["draft_items"]], [2000, 1000])
        self.assertEqual(body["draft_items"][0]["id_bahan"], payload["catalog"][0]["id_bahan"])
        self.assertEqual(body["unmatched_mentions"], [])

    def test_missing_portions_requires_review(self):
        payload = sample_request()
        payload["message"] = "Siapkan Nasi Mandhi besok"
        body = self.client.post("/api/v1/procurement/generate", json=payload, headers=TOKEN).json()
        self.assertEqual(body["outcome"], "needs_clarification")
        self.assertEqual(body["draft_items"], [])

    def test_unknown_material_does_not_invent_catalog_id(self):
        payload = sample_request()
        payload["message"] = "Beli 2 kg saffron"
        body = self.client.post("/api/v1/procurement/generate", json=payload, headers=TOKEN).json()
        self.assertEqual(body["outcome"], "needs_clarification")
        self.assertEqual(body["source_catalog_ids"], [])
        self.assertEqual(body["unmatched_mentions"], ["saffron"])

    def test_zero_quantity_requires_clarification(self):
        payload = sample_request()
        payload["message"] = "Beli 0 g kapulaga"
        body = self.client.post("/api/v1/procurement/generate", json=payload, headers=TOKEN).json()
        self.assertEqual(body["outcome"], "needs_clarification")
        self.assertIsNone(body["draft_items"][0]["quantity"])

    def test_invalid_input_and_bad_token_have_contract_errors(self):
        payload = sample_request()
        payload["message"] = "   "
        invalid = self.client.post("/api/v1/procurement/generate", json=payload, headers=TOKEN)
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.json()["error"]["code"], "VALIDATION_ERROR")
        unauthorized = self.client.post("/api/v1/procurement/generate", json=sample_request())
        self.assertEqual(unauthorized.status_code, 401)
        self.assertEqual(unauthorized.json()["error"]["code"], "UNAUTHORIZED")

    def test_intent_routes_kitchen_stockout_but_not_supplier_question(self):
        urgent = self.client.post("/api/v1/intent/route", json={"message": "stok kapulaga di dapur habis, cari pengganti segera"}, headers=TOKEN)
        supplier = self.client.post("/api/v1/intent/route", json={"message": "kapulaga di toko masih ada?"}, headers=TOKEN)
        self.assertEqual(urgent.status_code, 200)
        self.assertEqual(urgent.json()["intent"], "urgent_stockout")
        self.assertEqual(supplier.json()["intent"], "supplier_inquiry")

    def test_sentiment_returns_a_trained_two_class_label(self):
        response = self.client.post("/api/v1/sentiment/analyze", json={"message": "Kapulaga bagus"}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn(body["label"], {"positive", "negative"})
        self.assertGreaterEqual(body["confidence"], 0.0)
        self.assertLessEqual(body["confidence"], 1.0)

    def test_chat_routes_draft_and_grounded_recipe(self):
        with patch.dict(os.environ, {"AE_USE_SYNTHETIC_DEMO": "1"}):
            draft = self.client.post("/api/v1/chat/respond", json={"message": "tolong buat daftar belanja nasi mandhi ayam 20 porsi"}, headers=TOKEN)
            recipe = self.client.post("/api/v1/chat/respond", json={"message": "resep nasi mandhi ayam apa saja?"}, headers=TOKEN)
        self.assertEqual(draft.status_code, 200)
        self.assertEqual(draft.json()["outcome"], "draft_ready")
        self.assertIn("Draft belanja Nasi Mandhi Ayam siap", draft.json()["answer"])
        self.assertIn("Estimasi total Rp", draft.json()["answer"])
        self.assertGreater(len(draft.json()["draft"]["draft_items"]), 0)
        self.assertEqual(recipe.status_code, 200)
        self.assertEqual([source["source_id"] for source in recipe.json()["sources"]], ["resep:R002"])
        self.assertIn("[resep:R002]", recipe.json()["answer"])

    def test_knowledge_metadata_filter_and_draft_disclaimer(self):
        filtered = self.client.post("/api/v1/knowledge/search", json={
            "message": "alur draft belanja", "source_type": "knowledge", "status": "draft"
        }, headers=TOKEN)
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(filtered.json()["results"])
        self.assertTrue(all(item["source_id"].startswith("kb:") and item["status"] == "draft"
                            for item in filtered.json()["results"]))
        category = self.client.post("/api/v1/knowledge/search", json={
            "message": "alur draft belanja", "source_type": "knowledge", "category": "procurement"
        }, headers=TOKEN)
        self.assertEqual([item["source_id"] for item in category.json()["results"]], ["kb:alur-draft-belanja"])
        approved = self.client.post("/api/v1/knowledge/search", json={
            "message": "alur draft belanja", "source_type": "knowledge", "status": "approved"
        }, headers=TOKEN)
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["results"], [])
        with patch.dict(os.environ, {"AE_USE_SYNTHETIC_DEMO": "1"}):
            answer = self.client.post("/api/v1/chat/respond", json={"message": "Bagaimana alur draft belanja?"}, headers=TOKEN)
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.json()["intent"], "general_faq")
        self.assertIn("belum divalidasi mitra", answer.json()["answer"])
        self.assertTrue(any(source["source_id"].startswith("kb:") for source in answer.json()["sources"]))

    def test_knowledge_offer_filters_by_material_store_and_region(self):
        payload = {
            "message": "catatan harga beras Beringharjo", "source_kind": "offer",
            "id_bahan": "b001", "id_toko": "t01", "region": " GONDOMANAN ",
        }
        response = self.client.post("/api/v1/knowledge/search", json=payload, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["source_id"] for item in response.json()["results"]], ["penawaran:T01:B001"])
        payload["region"] = "Mlati"
        response = self.client.post("/api/v1/knowledge/search", json=payload, headers=TOKEN)
        self.assertEqual(response.json()["results"], [])

    def test_public_directory_connects_web_interpretation_to_only_public_sources(self):
        message = "Cari supplier Jogja untuk 4,5 kg daging kambing yang bisa antar"
        model = AsyncMock(return_value=({
            "action": "knowledge", "message": message, "source_type": "supplier",
        }, "test"))
        with patch("ai_service.interpret.llm.generate_json", model):
            routed = self.client.post("/api/v1/assistant/interpret", headers=TOKEN, json={
                "message": "Yang bisa antar 4,5 kg ada?",
                "recent_requests": ["Cari supplier publik di Jogja untuk daging kambing"],
                "routing_mode": "actions", "public_supplier_directory": True,
            })
        self.assertEqual(routed.status_code, 200)
        self.assertEqual(routed.json()["action"], "knowledge")
        answer = self.client.post("/api/v1/assistant/knowledge", headers=TOKEN, json={
            "message": routed.json()["message"], "source_type": routed.json()["source_type"],
        })
        self.assertEqual(answer.status_code, 200)
        body = answer.json()
        self.assertEqual(body["data_label"], "public_directory")
        self.assertIn("Konfirmasi harga, stok, jumlah, dan pengiriman", body["answer"])
        self.assertTrue(body["sources"])
        self.assertTrue({row["source_id"] for row in body["sources"]} <= {
            "supplier-public:JOG-01", "supplier-public:JOG-02", "supplier-public:JOG-13",
            "supplier-public:JOG-14", "supplier-public:JOG-15",
        })
        self.assertTrue(all(row["url"].startswith("https://") for row in body["sources"]))

    def test_public_directory_preserves_rating_provenance_and_conflicting_filters(self):
        payload = {"message": "rating Sayur Pawon Jogja", "source_type": "supplier"}
        response = self.client.post("/api/v1/assistant/knowledge", headers=TOKEN, json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("4,6/5 dari 535 penilaian di Blibli", response.json()["answer"])
        self.assertIsNotNone(response.json()["sources"][0]["rating_url"])
        for message, filters in [
            ("kapulaga hijau", {}),
            ("daging kambing", {"id_toko": "JOG-04"}),
            ("beras basmati Toko Hamidah", {"region": "Mlati"}),
        ]:
            with self.subTest(message=message):
                miss = self.client.post("/api/v1/assistant/knowledge", headers=TOKEN, json={
                    **payload, **filters, "message": message,
                })
                self.assertEqual(miss.status_code, 200)
                self.assertEqual(miss.json()["generation_mode"], "no_source")

    def test_knowledge_with_insufficient_evidence_abstains(self):
        with (
            patch("ai_service.rag.retrieve", return_value=[
                {"source_id": "bahan:B006", "score": 0.9, "content": "Kapulaga hijau berupa biji utuh."},
            ]),
            patch("ai_service.chat.llm.available", return_value=True),
            patch("ai_service.chat.llm.generate", return_value=("NO_SUPPORTED_SOURCE", "test")),
        ):
            response = self.client.post("/api/v1/assistant/knowledge", json={
                "message": "Berapa harga kapulaga hijau?", "source_type": "catalog",
            }, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["generation_mode"], "no_source")
        self.assertEqual(response.json()["outcome"], "needs_clarification")
        self.assertEqual(response.json()["sources"], [])
        self.assertEqual(response.json()["data_label"], "none")

    def test_knowledge_reports_unavailable_embedding(self):
        with patch("ai_service.rag.retrieve", side_effect=EmbeddingUnavailable("Missing model")):
            response = self.client.post("/api/v1/knowledge/search", json={"message": "rempah"}, headers=TOKEN)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "SERVICE_UNAVAILABLE")

    def test_chat_urgent_requires_specific_material_and_only_returns_its_offers(self):
        with patch.dict(os.environ, {"AE_USE_SYNTHETIC_DEMO": "1"}):
            ambiguous = self.client.post("/api/v1/chat/respond", json={"message": "stok kapulaga di dapur habis, cari supplier segera"}, headers=TOKEN)
            specific = self.client.post("/api/v1/chat/respond", json={"message": "stok kapulaga hijau di dapur habis, cari supplier segera"}, headers=TOKEN)
        self.assertEqual(ambiguous.json()["outcome"], "needs_clarification")
        self.assertEqual(specific.status_code, 200)
        self.assertTrue(specific.json()["sources"])
        source_ids = [source["source_id"] for source in specific.json()["sources"]]
        offers = [source_id for source_id in source_ids if source_id.startswith("penawaran:")]
        self.assertTrue(offers)
        self.assertTrue(all(source_id.endswith(":B006") for source_id in offers))
        # Shop rows carry the demo contact details for the chosen offers.
        self.assertTrue(any(source_id.startswith("toko:") for source_id in source_ids))

    def test_chat_audit_records_mode_without_prompt_or_secret(self):
        # A workspace-owned file keeps this test independent of OS temp-dir permissions.
        store = Path(__file__).parent / ".audit_test"
        store.mkdir(parents=True, exist_ok=True)
        db = store / f"{uuid.uuid4().hex}.sqlite3"
        self.addCleanup(lambda: db.unlink(missing_ok=True))
        with patch.dict(os.environ, {"AE_USE_SYNTHETIC_DEMO": "1", "GENAI_AUDIT_DB_PATH": str(db)}):
                sent = self.client.post("/api/v1/chat/respond", json={"message": "resep nasi mandhi ayam apa saja?"}, headers=TOKEN)
                history = self.client.get("/api/v1/chat/logs?limit=5", headers=TOKEN)
                denied = self.client.get("/api/v1/chat/logs?limit=5")
                self.assertEqual(sent.status_code, 200)
                self.assertEqual(history.status_code, 200)
                self.assertEqual(denied.status_code, 401)
                entry = history.json()["logs"][0]
                self.assertEqual(entry["request_id"], sent.headers["X-Request-ID"])
                self.assertEqual(entry["generation_mode"], "extractive_fallback")
                self.assertEqual(entry["source_ids"], ["resep:R002"])
                self.assertNotIn("resep nasi mandhi ayam apa saja?", json.dumps(history.json()).lower())
                self.assertNotIn(TOKEN["X-Service-Token"], json.dumps(history.json()))

    def test_chat_does_not_guess_menu_unit_or_material_variant(self):
        with patch.dict(os.environ, {"AE_USE_SYNTHETIC_DEMO": "1"}):
            def ask(message):
                response = self.client.post("/api/v1/chat/respond", json={"message": message}, headers=TOKEN)
                self.assertEqual(response.status_code, 200)
                return response.json()

            self.assertEqual(ask("halo")["outcome"], "answered")
            egg = ask("beli telur 2 kg")
            self.assertEqual(egg["intent"], "procurement_request")
            self.assertEqual(egg["outcome"], "needs_clarification")
            self.assertIn("tidak dapat dikonversi", egg["answer"])
            self.assertEqual(ask("berapa harga kapulaga?")["outcome"], "needs_clarification")
            mandhi = ask("besok nasi mandhi 30 porsi")
            self.assertIn("Nasi Mandhi Kambing", mandhi["answer"])
            self.assertEqual(mandhi["outcome"], "needs_clarification")
            cheapest = ask("ada beras basmati di toko mana yang paling murah?")
            self.assertEqual(cheapest["generation_mode"], "structured_data")
            self.assertIn("Rp50.500/kg", cheapest["answer"])
            directory = ask("dimana Pasar Beringharjo?")
            self.assertEqual(directory["outcome"], "answered")

    def test_openapi_contains_contract_paths(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertIn("/api/v1/procurement/generate", paths)
        self.assertIn("/api/v1/intent/route", paths)
        self.assertIn("/api/v1/chat/respond", paths)
        self.assertIn("/api/v1/sentiment/analyze", paths)

    def test_supplier_lookup_is_not_an_urgent_stockout(self):
        response = self.client.post("/api/v1/intent/route", json={"message": "Cari supplier daging kambing"}, headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["intent"], "supplier_inquiry")

    def test_intent_fallback_when_neither_provider_has_a_key(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "GEMINI_API_KEY": ""}):
            for message, action, entity in (
                ("Cari supplier daging kambing", "supplier", "Daging kambing"),
                ("Cek persediaan cabai di gudang sekarang", "stock", "cabai"),
                ("Tampilkan bahan dapur dengan jumlah di atas minimum", "safe", ""),
            ):
                with self.subTest(message=message):
                    response = self.client.post("/api/v1/assistant/interpret", json={
                        "message": message, "routing_mode": "actions", "cart_enabled": True,
                    }, headers=TOKEN)
                    self.assertEqual(response.status_code, 200)
                    result = response.json()
                    self.assertEqual(result["action"], action)
                    self.assertEqual(result["message"].casefold(), entity.casefold())
                    self.assertEqual(result["routing_source"], "intent_classifier")

    def test_gemini_payload_sends_no_prices_or_supplier_contacts(self):
        payload = request_payload(GenerateRequest.model_validate(sample_request()))
        encoded = json.dumps(payload)
        self.assertNotIn("price_per_unit_idr", encoded)
        self.assertNotIn("nama_toko", encoded)
        self.assertNotIn("Toko Fiktif A", encoded)
        self.assertNotIn("quantity\": 25", encoded)

    def test_gemini_response_is_reconciled_with_local_recipe_and_price(self):
        captured = {}

        def fake_provider(request: httpx.Request) -> httpx.Response:
            captured["path"] = request.url.path
            captured["key"] = request.headers.get("x-goog-api-key")
            captured["body"] = json.loads(request.content)
            interpretation = {"out_of_scope": False, "recipe_id": "nasi-mandhi-sintetis", "portions": 20, "items": [], "unmatched_mentions": []}
            return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(interpretation)}]}}]})

        request = GenerateRequest.model_validate(sample_request())
        parsed = asyncio.run(interpret_with_gemini(request, api_key="fake-key", transport=httpx.MockTransport(fake_provider)))
        result = build_draft_from_interpretation(request, parsed)
        self.assertTrue(captured["path"].endswith(":generateContent"))
        self.assertEqual(captured["key"], "fake-key")
        self.assertEqual(captured["body"]["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(result.generation_mode, "gemini")
        self.assertEqual(result.draft_items[0].quantity, 50)
        self.assertEqual(result.total_estimated_cost_idr, 15000)

    def test_invalid_gemini_item_falls_back_without_invented_id(self):
        parsed = Interpretation.model_validate({"out_of_scope": False, "recipe_id": "", "portions": 0, "items": [{"id_bahan": "a15dce65-0286-4622-aa8c-5665d993bd58", "quantity": 2, "unit": "g"}], "unmatched_mentions": []})
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}), patch("ai_service.main.interpret_with_gemini", new=AsyncMock(return_value=parsed)):
            response = self.client.post("/api/v1/procurement/generate", json=sample_request(), headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["generation_mode"], "deterministic_fallback")
        self.assertEqual(response.json()["draft_items"][0]["id_bahan"], sample_request()["catalog"][0]["id_bahan"])

    def test_draft_can_use_deepseek_without_a_gemini_key(self):
        parsed = {"out_of_scope": False, "recipe_id": "nasi-mandhi-sintetis", "portions": 20,
                  "items": [], "unmatched_mentions": []}
        provider = AsyncMock(return_value=(parsed, "deepseek"))
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "fake-key", "GEMINI_API_KEY": "", "LLM_PROVIDER": "deepseek"}), \
             patch("ai_service.llm.generate_json", new=provider):
            response = self.client.post("/api/v1/procurement/generate", json=sample_request(), headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["generation_mode"], "deepseek")
        provider.assert_awaited_once()

    def test_gemini_direct_item_uses_local_unit_conversion(self):
        request = GenerateRequest.model_validate(sample_request())
        parsed = Interpretation.model_validate({"out_of_scope": False, "recipe_id": "", "portions": 0, "items": [{"id_bahan": str(request.catalog[1].id_bahan), "quantity": 2, "unit": "kg"}], "unmatched_mentions": []})
        result = build_draft_from_interpretation(request, parsed)
        self.assertEqual(result.generation_mode, "gemini")
        self.assertEqual(result.draft_items[0].quantity, 2000)
        self.assertIsNone(result.draft_items[0].estimated_cost_idr)

    def test_gemini_failure_uses_deterministic_fallback(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}), patch("ai_service.main.interpret_with_gemini", new=AsyncMock(side_effect=GeminiError("timeout"))):
            response = self.client.post("/api/v1/procurement/generate", json=sample_request(), headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["generation_mode"], "deterministic_fallback")


if __name__ == "__main__":
    unittest.main()
