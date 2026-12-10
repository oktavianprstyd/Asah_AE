"""MCP stdio adapter: protocol shape, tools, and contact redaction."""

import json
import os
import unittest
from unittest.mock import patch

from ai_service.mcp_server import TOOLS, call_tool, handle


def text_of(result: dict) -> str:
    return result["content"][0]["text"]


class ProtocolTests(unittest.TestCase):
    def test_initialize_reports_tools_capability(self):
        response = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(response["result"]["protocolVersion"], "2024-11-05")
        self.assertIn("tools", response["result"]["capabilities"])
        self.assertEqual(response["result"]["serverInfo"]["name"], "sultaf-ai")

    def test_tools_list_has_all_tools_with_schemas(self):
        response = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = response["result"]["tools"]
        self.assertEqual(len(tools), 6)
        self.assertEqual({tool["name"] for tool in tools},
                         {tool["name"] for tool in TOOLS})
        for tool in tools:
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertTrue(tool["description"])

    def test_notifications_do_not_get_a_response(self):
        self.assertIsNone(handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_unknown_method_is_a_jsonrpc_error(self):
        response = handle({"jsonrpc": "2.0", "id": 3, "method": "resources/list"})
        self.assertEqual(response["error"]["code"], -32601)


class ToolTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {
            "AE_USE_SYNTHETIC_DEMO": "1",
            "GEMINI_API_KEY": "",
        })
        environment.start()
        self.addCleanup(environment.stop)

    def test_supplier_assessment_returns_ranking(self):
        result = call_tool("sultaf_supplier_assess", {"top": 2, "weights": {"harga": 0.5, "kualitas": 0.5}})
        self.assertFalse(result["isError"])
        payload = json.loads(text_of(result))
        self.assertEqual(len(payload["ranking"]), 2)
        self.assertEqual(payload["data_label"], "synthetic_demo")
        self.assertIn("composite", payload["ranking"][0])

    def test_recommendation_returns_priced_options(self):
        result = call_tool("sultaf_supplier_recommend", {"id_bahan": "B001", "limit": 2})
        payload = json.loads(text_of(result))
        self.assertTrue(payload["options"])
        self.assertIn("alasan", payload["options"][0])

    def test_chat_redacts_supplier_contacts(self):
        result = call_tool("sultaf_chat", {"message": "kontak Pasar Beringharjo"})
        body = text_of(result)
        self.assertNotIn("0812-0000-0001", body)
        self.assertIn("[kontak hanya lewat data terstruktur]", body)
        self.assertIn("toko:T01", body)

    def test_knowledge_search_redacts_and_returns_sources(self):
        result = call_tool("sultaf_knowledge_search", {"query": "alamat pasar beringharjo", "limit": 2})
        body = text_of(result)
        self.assertIn("toko:T01", body)
        self.assertNotIn("0812-0000-0001", body)

    def test_unknown_tool_is_an_error_result(self):
        result = call_tool("sultaf_tidak_ada", {})
        self.assertTrue(result["isError"])
        self.assertIn("tidak dikenal", text_of(result))

    def test_missing_arguments_are_rejected(self):
        self.assertTrue(call_tool("sultaf_chat", {"message": "  "})["isError"])
        self.assertTrue(call_tool("sultaf_supplier_recommend", {})["isError"])


if __name__ == "__main__":
    unittest.main()
