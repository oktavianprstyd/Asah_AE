import json
import unittest
from unittest.mock import AsyncMock, patch

from ai_service.interpret import InterpretRequest, interpret


class AssistantInterpretTests(unittest.IsolatedAsyncioTestCase):
    async def test_opening_a_draft_accepts_empty_details(self):
        for message in ("", None):
            model = AsyncMock(return_value=({"action": "draft", "message": message}, "test"))
            with self.subTest(message=message):
                with patch("ai_service.interpret.llm.generate_json", model):
                    result = await interpret(InterpretRequest(
                        message="aku mau buat draft belanja", routing_mode="actions",
                    ))
                self.assertEqual(result.action, "draft")
                self.assertEqual(result.message, "")

    async def test_actions_mode_selects_list_without_a_material(self):
        model = AsyncMock(return_value=({"action": "available", "message": "", "source_type": None}, "test"))
        with patch("ai_service.interpret.llm.generate_json", model):
            result = await interpret(InterpretRequest(
                message="bahan apa saja yang ada", recent_requests=["stok daging kambing"], routing_mode="actions",
            ))
        self.assertEqual(result.action, "available")
        self.assertEqual(result.route, "database")

    async def test_actions_mode_requires_allowed_action_and_grounded_search_type(self):
        for candidate, action in [
            ({"action": "delete_stock"}, "unavailable"),
            ({"action": "knowledge", "message": "resep mandhi"}, "clarify"),
            ({"action": "knowledge", "message": "resep mandhi", "source_type": "recipe"}, "knowledge"),
        ]:
            with self.subTest(candidate=candidate):
                with patch("ai_service.interpret.llm.generate_json", return_value=(candidate, "test")):
                    result = await interpret(InterpretRequest(message="tes", routing_mode="actions"))
                self.assertEqual(result.action, action)

    async def test_public_supplier_route_is_opt_in(self):
        model = AsyncMock(return_value=({
            "action": "knowledge", "message": "rating Toko Hamidah", "source_type": "supplier",
        }, "test"))
        with patch("ai_service.interpret.llm.generate_json", model):
            request = InterpretRequest(message="rating Toko Hamidah", routing_mode="actions")
            self.assertEqual((await interpret(request)).action, "clarify")
            enabled = request.model_copy(update={"public_supplier_directory": True})
            self.assertEqual((await interpret(enabled)).source_type, "supplier")
            self.assertIn("kandidat toko atau supplier publik", model.await_args.args[0])

    async def test_follow_up_passes_recent_requests_without_contact(self):
        model = AsyncMock(return_value=({"route": "database", "message": "stok daging kambing"}, "test"))
        request = InterpretRequest(message="Yang tadi tersisa berapa?", recent_requests=[
            "Cek stok Daging Kambing, hubungi user@example.com",
        ])
        with patch("ai_service.interpret.llm.generate_json", model):
            result = await interpret(request)

        self.assertEqual(result.message, "stok daging kambing")
        payload = json.loads(model.await_args.args[1])
        self.assertIn("Daging Kambing", payload["recent_requests"][0])
        self.assertNotIn("user@example.com", payload["recent_requests"][0])

    async def test_rejects_unrecognized_route_and_separates_no_provider_from_scope_rejection(self):
        for reply, expected in [
            ({"route": "execute_sql", "message": "select * from User"}, "unavailable"),
            ({"route": "database", "message": " "}, "unavailable"),
            (None, "unavailable"),
            ({"route": "out_of_scope"}, "out_of_scope"),
        ]:
            with self.subTest(reply=reply):
                with patch("ai_service.interpret.llm.generate_json", return_value=(reply, "test")):
                    result = await interpret(InterpretRequest(message="tes"))
                self.assertEqual(result.route, expected)
