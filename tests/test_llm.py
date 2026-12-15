"""Provider layer: DeepSeek first, Gemini second, rule fallback last."""

import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx

from ai_service import agent, llm


def deepseek_response(text: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": text}}]})


class ProviderSelectionTests(unittest.TestCase):
    def test_no_keys_means_no_provider(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "GEMINI_API_KEY": "", "LLM_PROVIDER": ""}):
            self.assertEqual(llm.provider(), "none")
            self.assertFalse(llm.available())

    def test_deepseek_wins_over_gemini(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "d", "GEMINI_API_KEY": "g", "LLM_PROVIDER": ""}):
            self.assertEqual(llm.provider(), "deepseek")

    def test_can_force_gemini(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "d", "GEMINI_API_KEY": "g", "LLM_PROVIDER": "gemini"}):
            self.assertEqual(llm.provider(), "gemini")

    def test_forcing_a_provider_without_a_key_falls_back_to_available_provider(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "GEMINI_API_KEY": "g", "LLM_PROVIDER": "deepseek"}):
            self.assertEqual(llm.provider(), "gemini")
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "GEMINI_API_KEY": "", "LLM_PROVIDER": "deepseek"}):
            self.assertEqual(llm.provider(), "none")


class BudgetTests(unittest.TestCase):
    def test_budget_defaults_and_override(self):
        from ai_service.limits import llm_budget

        with patch.dict(os.environ, {"GENAI_LLM_BUDGET_SECONDS": ""}):
            self.assertEqual(llm_budget(), 14.0)
        with patch.dict(os.environ, {"GENAI_LLM_BUDGET_SECONDS": "9"}):
            self.assertEqual(llm_budget(), 9.0)

    def test_slow_provider_stops_within_budget(self):
        import time

        def slow(_request: httpx.Request) -> httpx.Response:
            time.sleep(0.5)
            return httpx.Response(503, json={"error": "busy"})

        start = time.monotonic()
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "secret", "GEMINI_API_KEY": "",
                                     "GENAI_LLM_BUDGET_SECONDS": "0.4"}):
            text, name = asyncio.run(llm.generate("s", "u", transport=httpx.MockTransport(slow)))
        elapsed = time.monotonic() - start
        self.assertIsNone(text)
        self.assertEqual(name, "deepseek")
        self.assertLess(elapsed, 2.0, "budget NFR-05 tidak menahan retry")


class DeepSeekCallTests(unittest.TestCase):
    def test_request_preference_overrides_default_provider(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertTrue(request.url.path.endswith("/chat/completions"))
            return deepseek_response("ready")

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "d", "GEMINI_API_KEY": "g", "LLM_PROVIDER": "gemini"}):
            text, name = asyncio.run(llm.generate(
                "system", "user", preferred_provider="deepseek", transport=httpx.MockTransport(handler),
            ))
        self.assertEqual((text, name), ("ready", "deepseek"))

    def test_deepseek_request_shape_and_parse(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["url"] = str(request.url)
            seen["auth"] = request.headers.get("authorization")
            seen["body"] = json.loads(request.content)
            return deepseek_response("halo dari deepseek")

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "secret", "GEMINI_API_KEY": "",
                                     "DEEPSEEK_MODEL": "deepseek-chat"}):
            text, name = asyncio.run(llm.generate("sistem", "pertanyaan", transport=httpx.MockTransport(handler)))
        self.assertEqual(name, "deepseek")
        self.assertEqual(text, "halo dari deepseek")
        self.assertTrue(seen["url"].endswith("/chat/completions"))
        self.assertEqual(seen["auth"], "Bearer secret")
        self.assertEqual(seen["body"]["model"], "deepseek-chat")
        self.assertEqual(seen["body"]["messages"][0]["role"], "system")

    def test_json_mode_sets_response_format_and_parses(self):
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            self.assertEqual(body["response_format"], {"type": "json_object"})
            return deepseek_response("```json\n{\"ok\": true}\n```")

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "secret", "GEMINI_API_KEY": ""}):
            parsed, name = asyncio.run(llm.generate_json("s", "u", transport=httpx.MockTransport(handler)))
        self.assertEqual(name, "deepseek")
        self.assertEqual(parsed, {"ok": True})

    def test_transient_5xx_is_retried(self):
        calls = []

        def handler(_request: httpx.Request) -> httpx.Response:
            calls.append(1)
            if len(calls) < 2:
                return httpx.Response(503, json={"error": "overloaded"})
            return deepseek_response("akhirnya")

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "secret", "GEMINI_API_KEY": ""}):
            text, name = asyncio.run(llm.generate("s", "u", transport=httpx.MockTransport(handler)))
        self.assertEqual(len(calls), 2)
        self.assertEqual(text, "akhirnya")

    def test_failure_returns_none_with_provider_name(self):
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(400, json={"error": "bad request"})

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "secret", "GEMINI_API_KEY": ""}):
            text, name = asyncio.run(llm.generate("s", "u", transport=httpx.MockTransport(handler)))
        self.assertIsNone(text)
        self.assertEqual(name, "deepseek")


class AgentDeepSeekTests(unittest.TestCase):
    def test_llm_pick_runs_on_deepseek(self):
        options = agent.single_recommendation("B001", "rekomendasi supplier termurah")["options"]
        target = options[0]

        def handler(_request: httpx.Request) -> httpx.Response:
            body = {"id_toko": target["id_toko"], "reason": "Paling sesuai kebutuhan harga."}
            return deepseek_response(json.dumps(body))

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "secret", "GEMINI_API_KEY": ""}):
            picked = asyncio.run(agent.llm_pick(options, {"profile": "hemat"},
                                                transport=httpx.MockTransport(handler)))
        self.assertEqual(picked["mode"], "deepseek")
        self.assertEqual(picked["id_toko"], target["id_toko"])


if __name__ == "__main__":
    unittest.main()
