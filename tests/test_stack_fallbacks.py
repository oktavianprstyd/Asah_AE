import os
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, patch

import httpx

from ai_service import llm
from ai_service.circuit import Admission, CircuitBreaker
from ai_service.interpret import InterpretRequest, interpret


class CircuitTests(TestCase):
    def test_cooldown_allows_one_recovery_probe(self):
        now = [0]
        breaker = CircuitBreaker(failures=2, cooldown=10, clock=lambda: now[0])
        for _ in range(2):
            breaker.finish(breaker.admit(), transient_failure=True)
        self.assertIsNone(breaker.admit())
        now[0] = 10
        probe = breaker.admit()
        self.assertEqual(probe, Admission.PROBE)
        self.assertIsNone(breaker.admit())
        breaker.finish(probe, transient_failure=False)
        self.assertEqual(breaker.admit(), Admission.NORMAL)


class ProviderFallbackTests(IsolatedAsyncioTestCase):
    async def test_nontext_deepseek_content_uses_fallback(self):
        for content in (None, 123, {"text": "unexpected"}):
            with self.subTest(content=content):
                transport = httpx.MockTransport(lambda _: httpx.Response(
                    200, json={"choices": [{"message": {"content": content}}]},
                ))
                with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test", "LLM_PROVIDER": "deepseek"}), \
                        patch.dict(llm._BREAKERS, {"deepseek": CircuitBreaker()}), \
                        patch("ai_service.llm.asyncio.sleep", new_callable=AsyncMock):
                    self.assertEqual(await llm.generate("test", "test", transport=transport), (None, "deepseek"))

    async def test_malformed_gemini_candidates_use_fallback(self):
        for candidate in (None, {"content": {"parts": [None]}}, {"content": {"parts": [{"text": 42}]}}):
            with self.subTest(candidate=candidate):
                transport = httpx.MockTransport(lambda _: httpx.Response(200, json={"candidates": [candidate]}))
                with patch.dict(os.environ, {"GEMINI_API_KEY": "test", "LLM_PROVIDER": "gemini"}), \
                        patch.dict(llm._BREAKERS, {"gemini": CircuitBreaker()}), \
                        patch("ai_service.llm.asyncio.sleep", new_callable=AsyncMock):
                    self.assertEqual(await llm.generate("test", "test", transport=transport), (None, "gemini"))

    async def test_open_circuit_skips_provider_after_repeated_429(self):
        breaker = CircuitBreaker(failures=1)
        transport = httpx.MockTransport(lambda _: httpx.Response(429))
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test", "LLM_PROVIDER": "deepseek"}), \
                patch.dict(llm._BREAKERS, {"deepseek": breaker}), patch("ai_service.llm.asyncio.sleep", new_callable=AsyncMock):
            result = await llm.generate("test", "test", transport=transport)
            self.assertEqual(result, (None, "deepseek"))
            unexpected = httpx.MockTransport(lambda _: self.fail("Circuit open should skip upstream"))
            self.assertEqual(await llm.generate("test", "test", transport=unexpected), (None, "deepseek"))

    async def test_model_routing_when_provider_has_no_action(self):
        cases = (
            ("tolong buatkan daftar belanja nasi kebuli kambing 30 porsi", "draft"),
            ("supplier daging kambing terbaik di jogja", "supplier"),
            ("stok dapur daging kambing sudah habis dan perlu segera diprioritaskan hari ini", "low"),
            ("apa isi sop penyimpanan bumbu dapur", "knowledge"),
            ("bagaimana prosedur penyimpanan serai yang sudah dibuka", "knowledge"),
            ("siapa presiden indonesia sekarang", "out_of_scope"),
        )
        with patch("ai_service.interpret.llm.generate_json", new_callable=AsyncMock, return_value=(None, "none")):
            for message, action in cases:
                with self.subTest(message=message):
                    answer = await interpret(InterpretRequest(message=message, routing_mode="actions"))
                    self.assertEqual(answer.action, action)
                    self.assertEqual(answer.routing_source, "intent_classifier")
