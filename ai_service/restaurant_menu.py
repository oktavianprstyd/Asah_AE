"""Restaurant-scoped menu queries over a snapshot supplied by the trusted backend."""

from typing import Literal
from uuid import UUID

from pydantic import Field, HttpUrl, model_validator

from ai_service.logic import build_draft
from ai_service.models import CatalogItem, GenerateRequest, GenerateResponse, Recipe, RecipeIngredient, StrictModel, SupplierOffer


class RestaurantMenu(StrictModel):
    menu_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=150)
    basis: Literal["tenant_catalog", "public_reference"] = "tenant_catalog"
    menu_source: HttpUrl | None = None
    recipe_source: HttpUrl | None = None
    base_portions: int | None = Field(default=None, ge=1, le=10000)
    ingredients: list[RecipeIngredient] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validate_recipe(self):
        if bool(self.ingredients) != (self.base_portions is not None):
            raise ValueError("Takaran dasar dan komposisi resep harus diisi bersama.")
        if len({ingredient.id_bahan for ingredient in self.ingredients}) != len(self.ingredients):
            raise ValueError("Gabungkan takaran ID bahan yang sama dalam satu resep.")
        if self.basis == "public_reference" and (not self.menu_source or (self.ingredients and not self.recipe_source)):
            raise ValueError("Menu dan resep rujukan publik memerlukan URL sumber.")
        return self


class RestaurantMenuRequest(StrictModel):
    restaurant_id: UUID
    action: Literal["menu_list", "menu_impact", "recipe", "draft"]
    catalog: list[CatalogItem] = Field(default_factory=list, max_length=500)
    menus: list[RestaurantMenu] = Field(default_factory=list, max_length=200)
    supplier_offers: list[SupplierOffer] = Field(default_factory=list, max_length=1000)
    id_bahan: UUID | None = None
    menu_id: str | None = Field(default=None, min_length=1, max_length=100)
    portions: int | None = Field(default=None, ge=1, le=10000)

    @model_validator(mode="after")
    def validate_snapshot(self):
        ids = {item.id_bahan for item in self.catalog}
        if len(ids) != len(self.catalog) or len({item.menu_id for item in self.menus}) != len(self.menus):
            raise ValueError("ID bahan dan ID menu dalam snapshot harus unik.")
        if any(item.id_bahan not in ids for menu in self.menus for item in menu.ingredients):
            raise ValueError("Bahan resep tidak ada dalam katalog restoran.")
        if any(item.id_bahan not in ids for item in self.supplier_offers):
            raise ValueError("Bahan penawaran tidak ada dalam katalog restoran.")
        return self


class MenuEvidence(StrictModel):
    menu_id: str
    name: str
    basis: Literal["tenant_catalog", "public_reference"]
    menu_source: HttpUrl | None
    recipe_source: HttpUrl | None
    has_recipe: bool


class RestaurantMenuResponse(StrictModel):
    restaurant_id: UUID
    outcome: Literal["answered", "needs_clarification", "estimate_only", "draft_ready"]
    answer: str
    menus: list[MenuEvidence] = Field(default_factory=list)
    menus_without_recipe: int
    recipe: RestaurantMenu | None = None
    draft: GenerateResponse | None = None


def respond(request: RestaurantMenuRequest) -> RestaurantMenuResponse:
    menu_by_id = {menu.menu_id: menu for menu in request.menus}
    catalog = {item.id_bahan: item for item in request.catalog}
    incomplete = sum(not menu.ingredients for menu in request.menus)

    def result(outcome, answer, menus=(), *, recipe=None, draft=None):
        return RestaurantMenuResponse(
            restaurant_id=request.restaurant_id, outcome=outcome, answer=answer,
            menus=[MenuEvidence(menu_id=menu.menu_id, name=menu.name, basis=menu.basis,
                                menu_source=menu.menu_source, recipe_source=menu.recipe_source,
                                has_recipe=bool(menu.ingredients)) for menu in menus],
            menus_without_recipe=incomplete, recipe=recipe, draft=draft,
        )

    if request.action == "menu_list":
        names = ", ".join(menu.name for menu in request.menus)
        message = f"Menu pada katalog yang dikirim: {names}." if names else "Katalog menu belum tersedia."
        if any(menu.basis == "public_reference" for menu in request.menus):
            message += " Daftar publik adalah snapshot. Cek ketersediaan menu ke restoran."
        return result("answered" if names else "needs_clarification", message, request.menus)

    if request.action == "menu_impact":
        if request.id_bahan not in catalog:
            return result("needs_clarification", "Pilih ID bahan dari katalog restoran ini.")
        matched = [menu for menu in request.menus if any(
            item.id_bahan == request.id_bahan for item in menu.ingredients
        )]
        names = ", ".join(menu.name for menu in matched)
        message = (f"Menu yang tercatat memakai {catalog[request.id_bahan].nama_bahan}: {names}."
                   if names else "Belum ditemukan menu yang memakai bahan ini pada komposisi yang tersedia.")
        if incomplete:
            message += f" Ada {incomplete} menu tanpa komposisi, sehingga dampaknya belum bisa dinilai."
        if any(menu.basis == "public_reference" for menu in matched):
            message += " Kandidat dari resep rujukan perlu pengecekan koki."
        return result("answered" if matched or (request.menus and not incomplete) else "needs_clarification",
                      message, matched)

    menu = menu_by_id.get(request.menu_id)
    if not menu or not menu.ingredients:
        return result("needs_clarification", "Komposisi belum tersedia. Pilih menu dengan resep atau isi komposisinya.")
    label = "Resep rujukan publik. Periksa takaran dengan koki. " if menu.basis == "public_reference" else ""
    if request.action == "recipe":
        return result("answered", label + f"Komposisi {menu.name} untuk {menu.base_portions} porsi.",
                      [menu], recipe=menu)
    if request.portions is None:
        return result("needs_clarification", "Sebutkan jumlah porsi.", [menu])
    draft = build_draft(GenerateRequest(
        message=f"{menu.name} {request.portions} porsi",
        catalog=request.catalog,
        recipes=[Recipe(recipe_id=menu.menu_id, menu_name=menu.name,
                        ingredients=menu.ingredients, base_portions=menu.base_portions)],
        supplier_offers=request.supplier_offers,
    ))
    if draft.outcome != "draft_ready":
        return result("needs_clarification", label + draft.assistant_message, [menu], draft=draft)
    if menu.basis == "public_reference":
        return result("estimate_only", label + "Estimasi bahan tersedia untuk ditinjau sebelum dipakai.",
                      [menu], draft=draft)
    return result("draft_ready", draft.assistant_message, [menu], draft=draft)
