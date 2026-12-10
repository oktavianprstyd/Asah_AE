"""Request budget, upstream retry, and the documented 429/504 error contract."""

import asyncio
import json
import os
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from ai_service import limits
from ai_service.gemini import GeminiRateLimited, GeminiTimeout, interpret_with_gemini
from ai_service.main import app
from ai_service.models import GenerateRequest


FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_request.json"
TOKEN = {"X-Service-Token": "test-only-token"}


def sample_request() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class RateLimiterUnitTests(unittest.TestCase):
    def setUp(self):
        limits.reset()
        self.addCleanup(limits.reset)

    def test_window_allows_limit_then_refuses_with_retry_after(self):
        with patch.dict(os.environ, {"GENAI_RATE_LIMIT_PER_MINUTE": "2"}):
            self.assertEqual(limits.check("caller")[0], True)
            self.assertEqual(limits.check("caller")[0], True)
            allowed, retry_after = limits.check("caller")
        self.assertFalse(allowed)
        self.assertGreaterEqual(retry_after, 1)

    def test_callers_have_separate_budgets(self):
        with patch.dict(os.environ, {"GENAI_RATE_LIMIT_PER_MINUTE": "1"}):
            self.assertTrue(limits.check("first")[0])
            self.assertFalse(limits.check("first")[0])
            self.assertTrue(limits.check("second")[0])


class EndpointBudgetTests(unittest.TestCase):
    def setUp(self):
        limits.reset()
        self.addCleanup(limits.reset)
        environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "",
            "GENAI_RATE_LIMIT_PER_MINUTE": "2",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.client = TestClient(app)

    def test_third_request_returns_429_and_retry_after(self):
        body = {"message": "alamat pasar beringharjo"}
        first = self.client.post("/api/v1/intent/route", json=body, headers=TOKEN)
        second = self.client.post("/api/v1/intent/route", json=body, headers=TOKEN)
        third = self.client.post("/api/v1/intent/route", json=body, headers=TOKEN)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(third.status_code, 429)
        self.assertIn("Retry-After", third.headers)
        self.assertEqual(third.json()["error"]["code"], "RATE_LIMITED")


class UpstreamPolicyTests(unittest.TestCase):
    def setUp(self):
        limits.reset()
        self.addCleanup(limits.reset)
        environment = patch.dict(os.environ, {
            "GENAI_SERVICE_TOKEN": TOKEN["X-Service-Token"],
            "GEMINI_API_KEY": "fake-key",
            "GENAI_UPSTREAM_STRICT": "1",
            "GENAI_UPSTREAM_RETRIES": "0",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.client = TestClient(app)

    def test_timeout_is_504_in_strict_mode(self):
        with patch("ai_service.main.interpret_with_gemini", new=AsyncMock(side_effect=GeminiTimeout("late"))):
            response = self.client.post("/api/v1/procurement/generate", json=sample_request(), headers=TOKEN)
        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.json()["error"]["code"], "TIMEOUT")

    def test_quota_is_429_in_strict_mode(self):
        with patch("ai_service.main.interpret_with_gemini", new=AsyncMock(side_effect=GeminiRateLimited("quota"))):
            response = self.client.post("/api/v1/procurement/generate", json=sample_request(), headers=TOKEN)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "RATE_LIMITED")

    def test_without_strict_mode_timeout_still_falls_back(self):
        with patch.dict(os.environ, {"GENAI_UPSTREAM_STRICT": "0"}), \
                patch("ai_service.main.interpret_with_gemini", new=AsyncMock(side_effect=GeminiTimeout("late"))):
            response = self.client.post("/api/v1/procurement/generate", json=sample_request(), headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["generation_mode"], "deterministic_fallback")


class GeminiRetryTests(unittest.TestCase):
    def setUp(self):
        self.request = GenerateRequest.model_validate(sample_request())

    def test_retries_quota_then_succeeds(self):
        calls = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(1)
            if len(calls) < 3:
                return httpx.Response(429, json={"error": {"status": "RESOURCE_EXHAUSTED"}})
            interpretation = {"out_of_scope": False, "recipe_id": "nasi-mandhi-sintetis",
                              "portions": 20, "items": [], "unmatched_mentions": []}
            return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(interpretation)}]}}]})

        with patch.dict(os.environ, {"GENAI_UPSTREAM_RETRIES": "2", "GENAI_UPSTREAM_TIMEOUT_SECONDS": "5"}):
            parsed = asyncio.run(interpret_with_gemini(self.request, api_key="fake-key",
                                                       transport=httpx.MockTransport(handler)))
        self.assertEqual(len(calls), 3)
        self.assertEqual(parsed.portions, 20)

    def test_exhausted_quota_raises_rate_limited(self):
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, json={"error": {"status": "RESOURCE_EXHAUSTED"}})

        with patch.dict(os.environ, {"GENAI_UPSTREAM_RETRIES": "1"}):
            with self.assertRaises(GeminiRateLimited):
                asyncio.run(interpret_with_gemini(self.request, api_key="fake-key",
                                                  transport=httpx.MockTransport(handler)))

    def test_timeout_raises_gemini_timeout(self):
        def handler(_request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectTimeout("too slow")

        with patch.dict(os.environ, {"GENAI_UPSTREAM_RETRIES": "0"}):
            with self.assertRaises(GeminiTimeout):
                asyncio.run(interpret_with_gemini(self.request, api_key="fake-key",
                                                  transport=httpx.MockTransport(handler)))


if __name__ == "__main__":
    unittest.main()
