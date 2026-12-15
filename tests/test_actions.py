"""Quick actions: proposal, mandatory confirmation, single use, Telegram mock."""

import asyncio
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from ai_service import actions, limits, telegram
from ai_service.main import app


TOKEN = {"X-Service-Token": "test-only-token"}


class PurchaseMessageTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {
            "AE_USE_SYNTHETIC_DEMO": "1",
            "GEMINI_API_KEY": "",
            "DEEPSEEK_API_KEY": "",
            "LLM_PROVIDER": "",
        })
        environment.start()
        self.addCleanup(environment.stop)

    def test_purchase_message_names_item_shop_and_quantity(self):
        from ai_service.chat import ChatRequest, chat  # local import keeps module load light

        body = asyncio.run(chat(ChatRequest(message="beli 2 kg beras basmati dan 1 kg kapulaga hijau",
                                            session_id=None)))
        self.assertEqual(body.outcome, "draft_ready")
        from ai_service.chat import purchase_message
        from ai_service.models import GenerateRequest
        # Rebuild the same request the chat used, then format the purchase text.
        from ai_service.demo_data import load_demo_context

        request = GenerateRequest.model_validate(
            {"message": "beli 2 kg beras basmati dan 1 kg kapulaga hijau", **load_demo_context()})
        text = purchase_message(request, body.draft)
        self.assertIn("Tolong belikan", text)
        self.assertIn("Beras basmati 2000 g di", text)
        self.assertIn("Kapulaga hijau 1000 g di", text)


class ActionStoreTests(unittest.TestCase):
    def setUp(self):
        actions.clear()
        self.addCleanup(actions.clear)

    def test_action_is_single_use(self):
        proposed = actions.propose(actions.KIND_TELEGRAM_SUMMARY, "Kirim", {"text": "halo"})
        actions.take(proposed["id"])
        with self.assertRaises(KeyError):
            actions.take(proposed["id"])

    def test_unknown_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            actions.propose("bukan_aksi", "x", {})


class TelegramMockTests(unittest.TestCase):
    def test_without_credentials_it_only_previews(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
            result = asyncio.run(telegram.send_message("Draft belanja siap"))
        self.assertEqual(result["status"], "mocked")
        self.assertIn("Draft belanja siap", result["preview"])

    def test_with_credentials_it_posts_and_hides_the_token(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["url"] = str(request.url)
            return httpx.Response(200, json={"ok": True})

        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "secret-token", "TELEGRAM_CHAT_ID": "123"}):
            result = asyncio.run(telegram.send_message("halo", transport=httpx.MockTransport(handler)))
        self.assertEqual(result["status"], "sent")
        self.assertIn("/botsecret-token/sendMessage", seen["url"])
        self.assertNotIn("secret-token", str(result))


class ActionEndpointTests(unittest.TestCase):
    def setUp(self):
        actions.clear()
        limits.reset()
        self.addCleanup(actions.clear)
        self.addCleanup(limits.reset)
        environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "",
            "AE_USE_SYNTHETIC_DEMO": "1",
            "TELEGRAM_BOT_TOKEN": "",
            "TELEGRAM_CHAT_ID": "",
            "GENAI_RATE_LIMIT_PER_MINUTE": "1000",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.client = TestClient(app)

    def draft_action(self) -> str:
        response = self.client.post("/api/v1/chat/respond",
                                    json={"message": "beli 2 kg beras basmati dan 1 kg kapulaga hijau"},
                                    headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["outcome"], "draft_ready")
        self.assertTrue(body["quick_actions"])
        self.assertTrue(body["quick_actions"][0]["requires_confirmation"])
        return body["quick_actions"][0]["id"]

    def test_draft_proposes_a_confirmed_telegram_action(self):
        action_id = self.draft_action()
        executed = self.client.post("/api/v1/actions/execute",
                                    json={"action_id": action_id, "confirmed": True}, headers=TOKEN)
        self.assertEqual(executed.status_code, 200)
        body = executed.json()
        self.assertEqual(body["status"], "mocked")
        self.assertIn("Beras basmati", body["preview"])
        self.assertIn("simulasi", body["preview"].lower())

    def test_unconfirmed_action_is_rejected(self):
        action_id = self.draft_action()
        response = self.client.post("/api/v1/actions/execute",
                                    json={"action_id": action_id, "confirmed": False}, headers=TOKEN)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "VALIDATION_ERROR")

    def test_explicit_message_waits_for_authenticated_confirmation_and_is_single_use(self):
        path = "/api/v1/actions/telegram/preview"
        for text in ("  ", "a" * 4001):
            self.assertEqual(self.client.post(path, json={"text": text}, headers=TOKEN).status_code, 422)
        self.assertEqual(self.client.post(path, json={"text": "Cek ayam"}).status_code, 401)
        with patch.object(telegram, "send_message", wraps=telegram.send_message) as send:
            message = "Cek ayam\n" * 60
            response = self.client.post(path, json={"text": message}, headers=TOKEN)
            self.assertEqual(response.status_code, 200)
            ticket = response.json()
            self.assertTrue(ticket["requires_confirmation"])
            self.assertEqual(ticket["kind"], "telegram_summary")
            send.assert_not_called()
            payload = {"action_id": ticket["id"], "confirmed": True}
            endpoint = "/api/v1/actions/execute"
            executed = self.client.post(endpoint, json=payload, headers=TOKEN)
            self.assertEqual(executed.status_code, 200)
            self.assertEqual(executed.json()["status"], "mocked")
            self.assertEqual(executed.json()["preview"], message.strip())
            self.assertEqual(self.client.post(endpoint, json=payload, headers=TOKEN).status_code, 422)
            send.assert_awaited_once_with(message.strip())

    def test_action_cannot_be_replayed(self):
        action_id = self.draft_action()
        first = self.client.post("/api/v1/actions/execute",
                                 json={"action_id": action_id, "confirmed": True}, headers=TOKEN)
        second = self.client.post("/api/v1/actions/execute",
                                  json={"action_id": action_id, "confirmed": True}, headers=TOKEN)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 422)

    def test_unknown_action_is_rejected(self):
        response = self.client.post("/api/v1/actions/execute",
                                    json={"action_id": "act_doesnotexist", "confirmed": True}, headers=TOKEN)
        self.assertEqual(response.status_code, 422)

    def test_supplier_question_proposes_quick_recommendation(self):
        response = self.client.post("/api/v1/chat/respond",
                                    json={"message": "stok kapulaga hijau di dapur habis, cari supplier segera"},
                                    headers=TOKEN)
        body = response.json()
        self.assertEqual(body["quick_actions"][0]["kind"], "supplier_recommend")
        executed = self.client.post("/api/v1/actions/execute",
                                    json={"action_id": body["quick_actions"][0]["id"], "confirmed": True},
                                    headers=TOKEN)
        self.assertEqual(executed.status_code, 200)
        self.assertEqual(executed.json()["status"], "completed")
        self.assertTrue(executed.json()["data"]["options"])


if __name__ == "__main__":
    unittest.main()
