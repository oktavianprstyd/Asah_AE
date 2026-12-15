"""Request and response models matching docs/api-contract.json."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class TextRequest(StrictModel):
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("message")
    @classmethod
    def nonblank_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("message wajib diisi")
        return value


class KnowledgeSearchRequest(TextRequest):
    source_type: Literal["catalog", "recipe", "supplier", "knowledge"] | None = None
    source_kind: Literal["catalog", "recipe", "shop", "offer", "knowledge"] | None = None
    category: str | None = Field(default=None, max_length=50)
    region: str | None = Field(default=None, max_length=80)
    id_bahan: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,64}$")
    id_toko: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,64}$")
    available: bool | None = None
    status: Literal["draft", "approved", "synthetic", "public"] | None = None


class CatalogItem(StrictModel):
    id_bahan: UUID
    nama_bahan: str = Field(min_length=1, max_length=100)
    satuan: str = Field(min_length=1, max_length=20)
    spesifikasi: str = Field(default="", max_length=500)
    aliases: list[str] = Field(default_factory=list, max_length=20)


class RecipeIngredient(StrictModel):
    id_bahan: UUID
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=20)


class Recipe(StrictModel):
    recipe_id: str = Field(min_length=1, max_length=100)
    menu_name: str = Field(min_length=1, max_length=150)
    base_portions: int = Field(ge=1)
    ingredients: list[RecipeIngredient] = Field(min_length=1)


class SupplierOffer(StrictModel):
    id_toko: UUID
    id_bahan: UUID
    nama_toko: str = Field(min_length=1, max_length=150)
    unit: str = Field(min_length=1, max_length=20)
    price_per_unit_idr: float = Field(ge=0)
    available: bool


class GenerateRequest(TextRequest):
    catalog: list[CatalogItem] = Field(min_length=1, max_length=500)
    recipes: list[Recipe] = Field(default_factory=list, max_length=100)
    supplier_offers: list[SupplierOffer] = Field(default_factory=list, max_length=1000)
    confirmed_quantities_only: bool = False

    @model_validator(mode="after")
    def references_exist(self) -> "GenerateRequest":
        ids = [item.id_bahan for item in self.catalog]
        if len(ids) != len(set(ids)):
            raise ValueError("catalog.id_bahan harus unik")
        known = set(ids)
        recipe_ids = [recipe.recipe_id for recipe in self.recipes]
        if len(recipe_ids) != len(set(recipe_ids)):
            raise ValueError("recipe_id harus unik")
        for recipe in self.recipes:
            for ingredient in recipe.ingredients:
                if ingredient.id_bahan not in known:
                    raise ValueError("recipe ingredient tidak ada dalam catalog")
        for offer in self.supplier_offers:
            if offer.id_bahan not in known:
                raise ValueError("supplier offer tidak ada dalam catalog")
        return self


Intent = Literal[
    "procurement_request", "supplier_inquiry", "urgent_stockout", "general_faq", "inventory_status"
]
Outcome = Literal["draft_ready", "needs_clarification", "answered", "out_of_scope"]
GenerationMode = Literal["gemini", "deepseek", "deterministic_fallback"]


class DraftItem(StrictModel):
    id_bahan: UUID
    quantity: float | None = Field(gt=0)
    unit: str
    id_toko: UUID | None
    estimated_cost_idr: float | None
    source_recipe_id: str | None
    note: str = Field(max_length=500)


class GenerateResponse(StrictModel):
    outcome: Outcome
    generation_mode: GenerationMode
    intent: Intent | None
    assistant_message: str = Field(min_length=1, max_length=1000)
    draft_items: list[DraftItem]
    unmatched_mentions: list[str]
    source_catalog_ids: list[UUID]
    total_estimated_cost_idr: float | None


class IntentResponse(StrictModel):
    in_scope: bool
    intent: Intent | None
    confidence: float = Field(ge=0, le=1)


class SearchResult(StrictModel):
    source_id: str
    source_type: Literal["catalog", "recipe", "supplier", "knowledge"]
    content: str
    score: float = Field(ge=0, le=1)
    category: str = ""
    status: str = "synthetic"


class SearchResponse(StrictModel):
    results: list[SearchResult]
    data_label: str = "synthetic_demo"


class SentimentResponse(StrictModel):
    label: Literal["positive", "negative"]
    confidence: float = Field(ge=0, le=1)


class ErrorDetail(StrictModel):
    code: Literal[
        "UNAUTHORIZED", "VALIDATION_ERROR", "RATE_LIMITED", "SERVICE_UNAVAILABLE", "TIMEOUT"
    ]
    message: str = Field(min_length=1)


class ErrorResponse(StrictModel):
    error: ErrorDetail


class AspectBreakdown(StrictModel):
    mentions: int = Field(ge=0)
    score: float = Field(ge=-1, le=1)
    weight: float = Field(ge=0, le=1)
    weighted: float


class SupplierAssessment(StrictModel):
    id_toko: str = Field(min_length=1, max_length=20)
    nama_toko: str = Field(min_length=1, max_length=150)
    review_count: int = Field(ge=0)
    composite: float = Field(ge=0, le=100)
    label: str
    aspects: dict[str, AspectBreakdown]


class SupplierAssessRequest(StrictModel):
    supplier_ids: list[str] | None = Field(default=None, max_length=50)
    weights: dict[str, float] | None = None
    top: int = Field(default=10, ge=1, le=50)

    @field_validator("weights")
    @classmethod
    def known_aspects(cls, value: dict[str, float] | None) -> dict[str, float] | None:
        if value is None:
            return value
        from ai_service.aspects import ASPECTS

        unknown = set(value) - set(ASPECTS)
        if unknown:
            raise ValueError("aspek tidak dikenal: " + ", ".join(sorted(unknown)))
        return value


class SupplierAssessResponse(StrictModel):
    ranking: list[SupplierAssessment]
    recommendation: str
    generation_mode: Literal["gemini", "deepseek", "template"]
    data_label: str = "synthetic_demo"


class SupplierOption(StrictModel):
    id_toko: str
    nama_toko: str
    harga_per_satuan: float = Field(ge=0)
    satuan_harga: str
    harga_per_satuan_baku: float = Field(ge=0)
    composite: float = Field(ge=0, le=100)
    skor_akhir: float = Field(ge=0, le=100)
    alasan: list[str]


class SupplierRecommendRequest(StrictModel):
    id_bahan: str = Field(min_length=1, max_length=20)
    limit: int = Field(default=3, ge=1, le=10)


class SupplierRecommendResponse(StrictModel):
    id_bahan: str
    nama_bahan: str
    options: list[SupplierOption]
    data_label: str = "synthetic_demo"


class QuickAction(StrictModel):
    id: str = Field(min_length=8, max_length=64)
    kind: Literal["telegram_summary", "supplier_assess", "supplier_recommend"]
    label: str = Field(min_length=1, max_length=80)
    requires_confirmation: bool = True


class StockForecastRequest(StrictModel):
    id_bahan: str | None = Field(default=None, max_length=20)
    material_names: list[str] | None = Field(default=None, max_length=500)
    limit: int = Field(default=5, ge=1, le=20)
    horizon_hari: int = Field(default=7, ge=1, le=30)


class StockForecastItem(StrictModel):
    id_bahan: str
    nama_bahan: str
    satuan: str
    stok_sekarang: float = Field(ge=0)
    stok_minimum: float = Field(ge=0)
    proyeksi: list[float]
    proyeksi_akhir: float = Field(ge=0)
    hari_habis: int | None = None
    status: str
    rekomendasi_beli: float = Field(ge=0)
    rata_keluar_7: float = Field(ge=0)


class StockForecastResponse(StrictModel):
    items: list[StockForecastItem]
    model_terpilih: str
    metrik: dict[str, float]
    horizon_hari: int
    data_label: str = "synthetic_demo"
    jumlah_bahan: int = Field(ge=0)


class TelegramPreviewRequest(StrictModel):
    text: str = Field(min_length=1, max_length=4000)


class TelegramPreviewResponse(QuickAction):
    expires_in_seconds: int = Field(ge=30)


class ActionExecuteRequest(StrictModel):
    action_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9._:-]+$")
    confirmed: bool = False


class ActionResult(StrictModel):
    action_id: str
    kind: str
    status: Literal["sent", "mocked", "failed", "completed"]
    detail: str
    preview: str | None = None
    data: dict | None = None
