"""Minimal MCP server (stdio, JSON-RPC 2.0) exposing the Sultaf AI service as tools.

Design rules:
- The FastAPI app stays the source of truth; this is a thin adapter over the same
  functions, not a second implementation.
- Contacts are redacted in every tool result, because an MCP client is usually an
  LLM that would otherwise receive supplier phone numbers. Use the HTTP API when
  a local, non-LLM client needs the real (synthetic) contact values.
- Nothing here places orders, changes stock, or sends Telegram messages; those
  stay behind the confirmed HTTP action endpoint.

Run:  python -m ai_service.mcp_server
"""

import asyncio
import json
import os
import sys

from ai_service import aspects, inventory, redaction
from ai_service.chat import ChatRequest, chat
from ai_service.rag import retrieve


SERVER_NAME = "sultaf-ai"
SERVER_VERSION = "0.1.0"
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "sultaf_chat",
        "description": ("Tanya asisten pengadaan Sultaf. Menjawab resep/harga/kontak supplier dari data sintetis, "
                        "atau membuat draft belanja. Kontak supplier disamarkan di hasil tool ini."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "minLength": 1, "maxLength": 2000},
                "session_id": {"type": "string", "minLength": 8, "maxLength": 64,
                               "description": "Untuk melanjutkan edit draft pada sesi yang sama."},
            },
            "required": ["message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "sultaf_supplier_assess",
        "description": "Peringkat supplier berbasis aspek berbobot (harga, kualitas, pengiriman, pelayanan, kelengkapan) dari ulasan sintetis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "top": {"type": "integer", "minimum": 1, "maximum": 16, "default": 5},
                "weights": {"type": "object", "additionalProperties": {"type": "number"}},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "sultaf_supplier_recommend",
        "description": "Rekomendasi cepat supplier untuk satu bahan: harga penawaran valid digabung skor aspek.",
        "inputSchema": {
            "type": "object",
            "properties": {"id_bahan": {"type": "string", "minLength": 1, "maxLength": 20},
                           "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3}},
            "required": ["id_bahan"],
            "additionalProperties": False,
        },
    },
    {
        "name": "sultaf_knowledge_search",
        "description": "Cari dokumen katalog, resep, toko, penawaran, dan panduan draft (RAG lokal). Isi hasil disamarkan dari kontak.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 500},
                           "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "sultaf_stock_forecast",
        "description": "Proyeksi stok 7 hari, perkiraan hari sampai habis, dan rekomendasi beli dari histori sintetis.",
        "inputSchema": {"type": "object",
                        "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5}},
                        "additionalProperties": False},
    },
    {
        "name": "sultaf_low_stock",
        "description": "Bahan dapur yang berada di atau di bawah stok minimum, plus menu yang paling terdampak (data sintetis).",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8}},
            "additionalProperties": False,
        },
    },
]


def _tool_result(payload: object, is_error: bool = False) -> dict:
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, indent=2)
    return {"content": [{"type": "text", "text": redaction.redact(text)}], "isError": is_error}


def call_tool(name: str, arguments: dict) -> dict:
    try:
        if name == "sultaf_chat":
            message = str(arguments.get("message", "")).strip()
            if not message:
                return _tool_result("message wajib diisi.", is_error=True)
            request = ChatRequest(message=message, session_id=arguments.get("session_id"))
            result = asyncio.run(chat(request))
            return _tool_result({
                "outcome": result.outcome,
                "intent": result.intent,
                "answer": result.answer,
                "generation_mode": result.generation_mode,
                "data_label": result.data_label,
                "sources": [source.source_id for source in result.sources],
                "draft_items": [
                    {"name": item.name, "quantity": item.quantity, "unit": item.unit,
                     "supplier": item.supplier_name, "estimated_cost_idr": item.estimated_cost_idr}
                    for item in result.draft_display_items
                ],
                "total_estimated_cost_idr": (result.draft.total_estimated_cost_idr if result.draft else None),
            })
        if name == "sultaf_supplier_assess":
            top = int(arguments.get("top", 5))
            ranking = aspects.assess_suppliers(None, aspects.merge_weights(arguments.get("weights")))[:max(1, min(16, top))]
            return _tool_result({"data_label": aspects.LABEL, "ranking": ranking})
        if name == "sultaf_supplier_recommend":
            material = str(arguments.get("id_bahan", "")).strip()
            if not material:
                return _tool_result("id_bahan wajib diisi.", is_error=True)
            limit = int(arguments.get("limit", 3))
            return _tool_result(aspects.material_recommendations(material, aspects.weights(), max(1, min(10, limit))))
        if name == "sultaf_stock_forecast":
            from ai_service import forecast as stock_model

            limit = max(1, min(20, int(arguments.get("limit", 5))))
            return _tool_result(stock_model.forecast(limit=limit))
        if name == "sultaf_low_stock":
            limit = max(1, min(20, int(arguments.get("limit", 8))))
            payload = inventory.summary(limit=limit)
            return _tool_result({
                "answer": payload["answer"],
                "items": payload["items"],
                "menus": payload["menus"],
                "below_minimum": payload["below_minimum"],
                "data_label": payload["data_label"],
            })
        if name == "sultaf_knowledge_search":
            query = str(arguments.get("query", "")).strip()
            if not query:
                return _tool_result("query wajib diisi.", is_error=True)
            limit = max(1, min(10, int(arguments.get("limit", 5))))
            return _tool_result({"data_label": "synthetic_demo", "results": retrieve(query, limit=limit)})
        return _tool_result(f"Tool tidak dikenal: {name}", is_error=True)
    except Exception as error:  # a tool failure must not kill the session
        return _tool_result(f"Terjadi kesalahan: {type(error).__name__}: {error}", is_error=True)


def handle(request: dict) -> dict | None:
    """Handle one JSON-RPC message. Returns None for notifications."""
    method = request.get("method")
    request_id = request.get("id")
    params = request.get("params") or {}

    if method == "initialize":
        return {"jsonrpc": "2.0", "id": request_id, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        }}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        return {"jsonrpc": "2.0", "id": request_id, "result": call_tool(name, arguments)}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    return {"jsonrpc": "2.0", "id": request_id,
            "error": {"code": -32601, "message": f"Method tidak didukung: {method}"}}


def main() -> None:
    os.environ.setdefault("AE_USE_SYNTHETIC_DEMO", "1")
    print(f"[{SERVER_NAME}] MCP stdio siap; data demo sintetis, kontak disamarkan.", file=sys.stderr, flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32700, "message": "JSON tidak valid"}}
        else:
            response = handle(request)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
