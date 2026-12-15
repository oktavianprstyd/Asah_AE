"""FastAPI entry point for the local Gen AI service prototype."""

import asyncio
import os
import re
import secrets
import sqlite3
import time
import uuid
import logging
from pathlib import Path
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from dotenv import load_dotenv

from ai_service import actions, aspects, limits, llm, public_suppliers, restaurant_menu
from ai_service.gemini import (
    GeminiError,
    GeminiRateLimited,
    GeminiTimeout,
    interpret_with_gemini,
)
from ai_service import telegram
from ai_service.recommendation import supplier_narrative
from ai_service import context as session_ctx
from ai_service.chat import (
    AssistantTurnResponse, ChatRequest, ChatResponse, Source, chat, extractive_answer, finish, grounded_answer,
)
from ai_service.audit import ChatLogsResponse, ChatMissesResponse, recent, recent_misses, record, record_miss
from ai_service.embeddings import EmbeddingUnavailable
from ai_service.logic import build_draft, build_draft_from_interpretation
from ai_service.interpret import InterpretRequest, Interpretation, interpret
from ai_service.models import (
    ActionExecuteRequest,
    ActionResult,
    ErrorResponse,
    GenerateRequest,
    GenerateResponse,
    IntentResponse,
    KnowledgeSearchRequest,
    SearchResponse,
    SentimentResponse,
    SupplierAssessRequest,
    SupplierAssessResponse,
    StockForecastRequest,
    StockForecastResponse,
    SupplierRecommendRequest,
    SupplierRecommendResponse,
    TelegramPreviewRequest,
    TelegramPreviewResponse,
    TextRequest,
)
from ai_service.supplier_evidence import SupplierEvidenceRequest, select_evidence


load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

app = FastAPI(title="Sultaf Gen AI Service", version="0.12.0")
cors_origins = [origin.strip() for origin in os.getenv("AE_CORS_ORIGINS", "").split(",") if origin.strip()]
if cors_origins:
    app.add_middleware(
        CORSMiddleware, allow_origins=cors_origins, allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Service-Token", "X-Request-ID"], expose_headers=["X-Request-ID"],
    )
STARTED_AT = datetime.now(timezone.utc).isoformat(timespec="seconds")
logger = logging.getLogger(__name__)
service_token = APIKeyHeader(name="X-Service-Token", auto_error=False)
common_errors = {
    401: {"model": ErrorResponse, "description": "Token layanan tidak valid."},
    422: {"model": ErrorResponse, "description": "Request tidak valid."},
    503: {"model": ErrorResponse, "description": "Model atau layanan belum tersedia."},
    504: {"model": ErrorResponse, "description": "Layanan AI melewati batas waktu."},
}


async def require_service_token(value: str | None = Depends(service_token)) -> None:
    configured = os.getenv("GENAI_SERVICE_TOKEN")
    if not configured:
        raise HTTPException(status_code=503, detail={"code": "SERVICE_UNAVAILABLE", "message": "Token layanan belum dikonfigurasi."})
    if not value or not secrets.compare_digest(value, configured):
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "Akses layanan ditolak."})


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    first = error.errors()[0]
    location = ".".join(str(part) for part in first.get("loc", ()) if part != "body")
    message = f"{location}: {first['msg']}" if location else first["msg"]
    return JSONResponse(status_code=422, content={"error": {"code": "VALIDATION_ERROR", "message": message}})


@app.exception_handler(HTTPException)
async def http_error(_request: Request, error: HTTPException) -> JSONResponse:
    detail = error.detail
    headers = dict(error.headers) if error.headers else None
    if isinstance(detail, dict) and "code" in detail:
        return JSONResponse(status_code=error.status_code, content={"error": detail}, headers=headers)
    return JSONResponse(status_code=error.status_code,
                        content={"error": {"code": "SERVICE_UNAVAILABLE", "message": str(detail)}}, headers=headers)


@app.exception_handler(EmbeddingUnavailable)
async def embedding_unavailable(_request: Request, error: EmbeddingUnavailable) -> JSONResponse:
    logger.warning("RAG unavailable: %s", error)
    return JSONResponse(status_code=503, content={"error": {
        "code": "SERVICE_UNAVAILABLE", "message": "Model pencarian belum tersedia.",
    }})


async def rate_limit(request: Request) -> None:
    """Fixed-window request budget per caller; Express still owns the real quota."""
    key = request.client.host if request.client else "unknown"
    allowed, retry_after = limits.check(key)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail={"code": "RATE_LIMITED", "message": "Terlalu banyak permintaan; coba lagi setelah waktu tunggu."},
            headers={"Retry-After": str(retry_after)},
        )


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    from ai_service import llm

    return {"status": "ok", "mode": "prototype", "version": app.version,
            "started_at": STARTED_AT, "llm": llm.provider()}


@app.post(
    "/api/v1/procurement/generate",
    response_model=GenerateResponse,
    responses={**common_errors, 429: {"model": ErrorResponse, "description": "Kuota AI dibatasi."}},
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def generate(request: GenerateRequest) -> GenerateResponse:
    if request.confirmed_quantities_only or not os.getenv("GEMINI_API_KEY"):
        return build_draft(request)
    try:
        interpretation = await interpret_with_gemini(request)
        mode = llm.provider() if llm.provider() != "none" else "gemini"
        return build_draft_from_interpretation(request, interpretation, generation_mode=mode)
    except GeminiTimeout as error:
        if limits.upstream_strict():
            raise HTTPException(status_code=504, detail={
                "code": "TIMEOUT",
                "message": "Layanan AI melewati batas waktu; gunakan input manual.",
            }) from error
        return build_draft(request)
    except GeminiRateLimited as error:
        if limits.upstream_strict():
            raise HTTPException(status_code=429, detail={
                "code": "RATE_LIMITED",
                "message": "Kuota AI dibatasi; gunakan input manual.",
            }) from error
        return build_draft(request)
    except (GeminiError, ValueError):
        # The backup uses only supplied data; no guessed ID, recipe, or price.
        return build_draft(request)


@app.post(
    "/api/v1/intent/route",
    response_model=IntentResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def route_intent(request: TextRequest) -> IntentResponse:
    from ai_service.intent import MODEL_PATH, route

    if not MODEL_PATH.is_file():
        raise HTTPException(status_code=503, detail={"code": "SERVICE_UNAVAILABLE", "message": "Artefak model intent belum tersedia."})
    return route(request.message)


@app.post(
    "/api/v1/knowledge/search",
    response_model=SearchResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def search_knowledge(request: KnowledgeSearchRequest) -> SearchResponse:
    from ai_service.rag import retrieve

    filters = request.model_dump(exclude={"message"}, exclude_none=True)
    hits = await run_in_threadpool(retrieve, request.message, metadata_filter=filters)
    return SearchResponse(results=hits, data_label=public_suppliers.PUBLIC_LABEL if request.status == "public" else "synthetic_demo")


@app.post(
    "/api/v1/assistant/interpret",
    response_model=Interpretation,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def interpret_assistant_message(request: InterpretRequest) -> Interpretation:
    return await interpret(request)


@app.post(
    "/api/v1/assistant/knowledge",
    response_model=ChatResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def answer_assistant_knowledge(request: KnowledgeSearchRequest) -> ChatResponse:
    from ai_service.rag import retrieve

    if request.source_type not in {"catalog", "recipe", "knowledge", "supplier"}:
        raise HTTPException(422, detail={"code": "VALIDATION_ERROR", "message": "Jenis sumber tidak didukung."})
    filters = request.model_dump(exclude={"message"}, exclude_none=True)
    public = request.source_type == "supplier"
    if public and request.status not in {None, public_suppliers.PUBLIC_STATUS}:
        raise HTTPException(422, detail={"code": "VALIDATION_ERROR", "message": "Status sumber supplier tidak didukung."})
    if public:
        filters["status"] = public_suppliers.PUBLIC_STATUS
    hits = await run_in_threadpool(retrieve, request.message, limit=3, metadata_filter=filters, strict_public=public)
    if public and hits:
        records = public_suppliers.directory()
        sources = []
        for hit in hits:
            record = records[hit["source_id"].partition(":")[2]]
            sources.append(Source(source_id=hit["source_id"], score=hit["score"],
                                  url=record["url_profil"], rating_url=record["url_rating"] or None))
        return ChatResponse(outcome="answered", intent="supplier_inquiry", sources=sources,
                            answer=public_suppliers.render(hits), generation_mode="public_directory",
                            data_label=public_suppliers.PUBLIC_LABEL)
    hits = [hit for hit in hits if hit["score"] >= 0.30]
    if not hits:
        return ChatResponse(outcome="needs_clarification", intent="supplier_inquiry" if public else "general_faq",
                            answer=("Belum ketemu pemasok publik yang cocok. Sebutkan bahan atau nama tokonya."
                                    if public else "Informasi itu belum ditemukan di sumber yang tersedia."),
                            sources=[], generation_mode="no_source")
    try:
        async with asyncio.timeout(5):
            answer, mode = await grounded_answer(request.message, hits)
    except (TimeoutError, ValueError):
        answer, mode = extractive_answer(hits), "extractive_fallback"
    cited = set(re.findall(r"\[([^\]]+)\]", answer))
    sources = [Source(source_id=hit["source_id"], score=hit["score"])
               for hit in hits if hit["source_id"] in cited]
    return ChatResponse(outcome="needs_clarification" if mode == "no_source" else "answered",
                        intent="general_faq", answer=answer, sources=sources, generation_mode=mode,
                        data_label="none" if mode == "no_source" else "synthetic_demo")


@app.post(
    "/api/v1/restaurant/menu",
    response_model=restaurant_menu.RestaurantMenuResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
def answer_restaurant_menu(request: restaurant_menu.RestaurantMenuRequest):
    return restaurant_menu.respond(request)


@app.post(
    "/api/v1/stock/forecast",
    response_model=StockForecastResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def stock_forecast(request: StockForecastRequest) -> StockForecastResponse:
    """Proyeksi stok dari histori sintetis: outflow model, days-to-empty, rekomendasi beli."""
    from ai_service import forecast as stock_model

    try:
        payload = stock_model.forecast(
            limit=request.limit,
            material_ids=[request.id_bahan] if request.id_bahan else None,
            horizon=request.horizon_hari,
            material_names=request.material_names,
        )
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail={
            "code": "SERVICE_UNAVAILABLE", "message": "Histori stok belum tersedia.",
        }) from error
    return StockForecastResponse(**payload)


@app.post(
    "/api/v1/actions/telegram/preview",
    response_model=TelegramPreviewResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
def propose_telegram(request: TelegramPreviewRequest):
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail={
            "code": "VALIDATION_ERROR", "message": "Isi pesan Telegram wajib diisi.",
        })
    return {
        **actions.propose(actions.KIND_TELEGRAM_SUMMARY, "Kirim ke Telegram", {"text": text}),
        "expires_in_seconds": actions.ttl_seconds(),
    }


@app.post(
    "/api/v1/actions/execute",
    response_model=ActionResult,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def execute_action(request: ActionExecuteRequest) -> ActionResult:
    """Run a proposed quick action. A human confirmation is mandatory."""
    return await perform_action(request)


async def perform_action(request: ActionExecuteRequest) -> ActionResult:
    if not request.confirmed:
        raise HTTPException(status_code=422, detail={
            "code": "VALIDATION_ERROR",
            "message": "Aksi butuh konfirmasi pengguna (confirmed=true).",
        })
    try:
        action = actions.take(request.action_id)
    except KeyError as error:
        raise HTTPException(status_code=422, detail={
            "code": "VALIDATION_ERROR",
            "message": error.args[0] if error.args else "Aksi tidak dapat dijalankan.",
        }) from error
    if action.kind == actions.KIND_TELEGRAM_SUMMARY:
        result = await telegram.send_message(action.payload.get("text", ""))
        return ActionResult(action_id=action.id, kind=action.kind, status=result["status"],
                            detail=result["detail"], preview=result.get("preview"))
    if action.kind == actions.KIND_SUPPLIER_RECOMMEND:
        data = aspects.material_recommendations(action.payload.get("id_bahan", ""), aspects.weights(), 3)
        return ActionResult(action_id=action.id, kind=action.kind, status="completed",
                            detail="Rekomendasi cepat dihitung lokal dari data simulasi.", data=data)
    if action.kind == actions.KIND_SUPPLIER_ASSESS:
        ranking = aspects.assess_suppliers(action.payload.get("supplier_ids"), aspects.merge_weights(None))[:5]
        narrative, mode = await supplier_narrative(ranking)
        return ActionResult(action_id=action.id, kind=action.kind, status="completed",
                            detail=f"Penilaian supplier dibuat dengan mode {mode}.",
                            data={"ranking": ranking, "recommendation": narrative})
    raise HTTPException(status_code=422, detail={
        "code": "VALIDATION_ERROR", "message": "Jenis aksi tidak didukung.",
    })


@app.post(
    "/api/v1/supplier/assess",
    response_model=SupplierAssessResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def supplier_assess(request: SupplierAssessRequest) -> SupplierAssessResponse:
    """Weighted aspect scores per supplier; numbers local, prose from Gemini or template."""
    try:
        ranking = aspects.assess_suppliers(request.supplier_ids, aspects.merge_weights(request.weights))
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail={
            "code": "SERVICE_UNAVAILABLE", "message": "Data ulasan supplier belum tersedia.",
        }) from error
    top = ranking[:request.top]
    narrative, mode = await supplier_narrative(top)
    return SupplierAssessResponse(ranking=top, recommendation=narrative, generation_mode=mode)


@app.post(
    "/api/v1/supplier/recommend",
    response_model=SupplierRecommendResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def supplier_recommend(request: SupplierRecommendRequest) -> SupplierRecommendResponse:
    """Quick recommendation: price plus supplier aspect score for one material."""
    result = aspects.material_recommendations(request.id_bahan, aspects.weights(), request.limit)
    return SupplierRecommendResponse(**result)


@app.post(
    "/api/v1/chat/respond",
    response_model=ChatResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def handle_chat(request: ChatRequest, http_response: Response) -> ChatResponse:
    request_id = str(uuid.uuid4())
    http_response.headers["X-Request-ID"] = request_id
    http_response.headers["Cache-Control"] = "no-store"
    started = time.perf_counter()
    try:
        result = await chat(request)
        result.answer = finish(result.answer, request.session_id)
        result.request_id = request_id
        status = 200
        return result
    except EmbeddingUnavailable:
        result = None
        status = 503
        raise
    except Exception:
        result = None
        status = 500
        raise
    finally:
        try:
            record(request_id, result, round((time.perf_counter() - started) * 1000), status)
            record_miss(request_id, result, request.message)
        except sqlite3.Error:
            logger.warning("Chat audit write failed; request_id=%s", request_id)


async def respond(request: ChatRequest, response: Response) -> ChatResponse:
    return await handle_chat(request, response)


@app.post(
    "/api/v1/assistant/turn",
    response_model=AssistantTurnResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def assistant_turn(request: ChatRequest, http_response: Response) -> AssistantTurnResponse:
    """One conversation turn that also returns the assistant state (menu, porsi, tahap)."""
    result = await handle_chat(request, http_response)
    return AssistantTurnResponse(response=result, state=session_ctx.state(request.session_id) or {})


@app.get(
    "/api/v1/chat/logs",
    response_model=ChatLogsResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def chat_logs(response: Response, limit: int = Query(default=20, ge=1, le=100)) -> ChatLogsResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return recent(limit)
    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail={"code": "SERVICE_UNAVAILABLE", "message": "Riwayat chat belum tersedia."}) from error


@app.get(
    "/api/v1/chat/misses",
    response_model=ChatMissesResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def chat_misses(response: Response, limit: int = Query(default=20, ge=1, le=100)) -> ChatMissesResponse:
    """Answers worth reviewing: clarification, out-of-scope, or fallback."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return recent_misses(limit)
    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail={"code": "SERVICE_UNAVAILABLE", "message": "Riwayat miss belum tersedia."}) from error


def require_local_demo(request: Request) -> None:
    host = request.client.host if request.client else ""
    if os.getenv("AE_USE_SYNTHETIC_DEMO") != "1" or host not in {"127.0.0.1", "::1"}:
        raise HTTPException(status_code=404, detail="Halaman demo tidak tersedia.")


@app.get("/demo/chat", include_in_schema=False)
async def demo_chat_page(request: Request) -> FileResponse:
    require_local_demo(request)
    return FileResponse(Path(__file__).parent / "static/chat.html")


@app.post("/demo/chat/respond", response_model=ChatResponse, include_in_schema=False)
async def demo_chat_respond(request: Request, body: ChatRequest, response: Response) -> ChatResponse:
    require_local_demo(request)
    return await handle_chat(body, response)


@app.post("/demo/actions/execute", response_model=ActionResult, include_in_schema=False)
async def demo_action_execute(request: Request, body: ActionExecuteRequest) -> ActionResult:
    """Local demo only: same confirmation rule, no service token."""
    require_local_demo(request)
    return await perform_action(body)


@app.post(
    "/api/v1/sentiment/analyze",
    response_model=SentimentResponse,
    responses=common_errors,
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def analyze_sentiment(request: TextRequest) -> SentimentResponse:
    from ai_service import sentiment

    try:
        return SentimentResponse(**sentiment.analyze(request.message))
    except sentiment.SentimentUnavailable as error:
        raise HTTPException(status_code=503, detail={
            "code": "SERVICE_UNAVAILABLE",
            "message": "Model sentimen belum tersedia.",
        }) from error


@app.post(
    "/api/v1/supplier/grounded",
    dependencies=[Depends(require_service_token), Depends(rate_limit)],
)
async def grounded_supplier_recommendation(request: SupplierEvidenceRequest):
    return await select_evidence(request)
