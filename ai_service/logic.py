"""Deterministic draft builder. No Sultaf data, LLM, or trained model is used."""

import re
import unicodedata
from decimal import Decimal

from ai_service.gemini import Interpretation
from ai_service.models import CatalogItem, DraftItem, GenerateRequest, GenerateResponse


UNIT_FACTORS = {
    "g": ("mass", Decimal("1")),
    "gram": ("mass", Decimal("1")),
    "kg": ("mass", Decimal("1000")),
    "kilo": ("mass", Decimal("1000")),
    "ons": ("mass", Decimal("100")),
    "ml": ("volume", Decimal("1")),
    "l": ("volume", Decimal("1000")),
    "liter": ("volume", Decimal("1000")),
    "pcs": ("pcs", Decimal("1")),
    "butir": ("butir", Decimal("1")),
    "ikat": ("ikat", Decimal("1")),
}
QUANTITY = r"(?<![-\d])(?P<quantity>\d+(?:[.,]\d+)?)\s*(?P<unit>kilo|kg|gram|ons|g|ml|liter|l|pcs|butir|ikat)"
PORTIONS = re.compile(r"\b(\d+)\s*(?:porsi|orang|pax)\b", re.IGNORECASE)


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def convert(value: float | Decimal, from_unit: str, to_unit: str) -> Decimal | None:
    source = UNIT_FACTORS.get(normalize(from_unit))
    target = UNIT_FACTORS.get(normalize(to_unit))
    if not source or not target or source[0] != target[0]:
        return None
    return Decimal(str(value)) * source[1] / target[1]


def quantity_near_name(message: str, name_start: int, name_end: int) -> tuple[float, str] | None:
    before = message[max(0, name_start - 35):name_start]
    after = message[name_end:name_end + 35]
    match = re.search(rf"{QUANTITY}\s*$", before, re.IGNORECASE)
    if not match:
        match = re.match(rf"^\s*{QUANTITY}\b", after, re.IGNORECASE)
    if not match:
        return None
    return float(match.group("quantity").replace(",", ".")), match.group("unit")


def unmatched_quantity_mentions(message: str, catalog: list[CatalogItem]) -> list[str]:
    """Extract explicit quantity + name fragments without inventing an item ID."""
    unmatched = []
    for match in re.finditer(rf"{QUANTITY}\s+(?P<name>[^\d,.;]+)", message, re.IGNORECASE):
        name = re.split(r"\b(?:dan|untuk|besok|hari ini)\b", match.group("name"), maxsplit=1)[0].strip()
        name = re.sub(r"\s+(?:ya|dong|tolong)$", "", name).strip()
        name = re.sub(r"^(?:sama|dan)\s+", "", name).strip()
        if name in {"ya", "dong", "tolong"}:
            continue
        if name and not any(normalize(alias) == normalize(name) for item in catalog for alias in [item.nama_bahan, *item.aliases]):
            unmatched.append(name)
    return list(dict.fromkeys(unmatched))


def best_offer(request: GenerateRequest, item: CatalogItem):
    choices = []
    for offer in request.supplier_offers:
        if offer.id_bahan != item.id_bahan or not offer.available:
            continue
        one_catalog_unit_in_offer_units = convert(1, item.satuan, offer.unit)
        if one_catalog_unit_in_offer_units is not None:
            price = one_catalog_unit_in_offer_units * Decimal(str(offer.price_per_unit_idr))
            choices.append((price, str(offer.id_toko), offer))
    return min(choices, default=None, key=lambda choice: (choice[0], choice[1]))


def make_item(request: GenerateRequest, catalog_item: CatalogItem, quantity: Decimal | None,
              source_recipe_id: str | None = None) -> DraftItem:
    offer = best_offer(request, catalog_item)
    cost = quantity * offer[0] if quantity is not None and offer else None
    return DraftItem(
        id_bahan=catalog_item.id_bahan,
        quantity=float(quantity) if quantity is not None else None,
        unit=catalog_item.satuan,
        id_toko=offer[2].id_toko if offer else None,
        estimated_cost_idr=float(cost) if cost is not None else None,
        source_recipe_id=source_recipe_id,
        note="",
    )


def portions_in(message: str) -> int | None:
    """Explicit portion count in the message, if any."""
    match = PORTIONS.search(normalize(message))
    return int(match.group(1)) if match else None


def purchase_clause(message: str) -> str:
    """Remove a trailing purpose only when item quantities precede it."""
    text = normalize(message)
    delimiter = re.search(r"[.!;](?:\s|$)|\s+\b(?:buat|untuk)\s+", text)
    if not delimiter:
        return text
    head, tail = text[:delimiter.start()], text[delimiter.end():]
    if re.search(rf"{QUANTITY}\b", head) and not re.search(rf"{QUANTITY}\b", tail):
        return head
    return text


def build_draft(request: GenerateRequest) -> GenerateResponse:
    message = purchase_clause(request.message)
    catalog = {item.id_bahan: item for item in request.catalog}
    draft = []
    issues = []
    unmatched = []

    matching_recipes = [
        recipe for recipe in request.recipes
        if re.search(rf"(?<!\w){re.escape(normalize(recipe.menu_name))}(?!\w)", message)
    ]
    if matching_recipes:
        portions_match = PORTIONS.search(message)
        if len(matching_recipes) != 1 or not portions_match or int(portions_match.group(1)) == 0:
            issues.append("Menu atau jumlah porsi belum jelas.")
        else:
            recipe = matching_recipes[0]
            factor = Decimal(portions_match.group(1)) / Decimal(recipe.base_portions)
            for ingredient in recipe.ingredients:
                material = catalog[ingredient.id_bahan]
                quantity = convert(ingredient.quantity, ingredient.unit, material.satuan)
                if quantity is None:
                    issues.append(f"Satuan resep {material.nama_bahan} tidak dapat dikonversi.")
                draft.append(make_item(request, material, quantity * factor if quantity is not None else None, recipe.recipe_id))
    else:
        unmatched = unmatched_quantity_mentions(message, request.catalog)
        occupied = []
        positioned = []
        variants = sorted(((alias, material) for material in request.catalog for alias in [material.nama_bahan, *material.aliases]), key=lambda pair: len(pair[0]), reverse=True)
        for alias, material in variants:
            pattern = rf"(?<!\w){re.escape(normalize(alias))}(?!\w)"
            for match in re.finditer(pattern, message):
                if any(match.start() < end and match.end() > start for start, end in occupied):
                    continue
                alias_text = normalize(alias)
                if any(name.startswith(alias_text + " ") and re.match(
                    rf"\s+{re.escape(name[len(alias_text) + 1:])}\b", message[match.end():]
                ) for name in unmatched):
                    continue
                if any(other.id_bahan != material.id_bahan and normalize(other_alias).startswith(normalize(alias) + " ")
                       for other in request.catalog for other_alias in [other.nama_bahan, *other.aliases]):
                    issues.append(f"Nama {alias} ambigu; pilih spesifikasi bahan.")
                occupied.append((match.start(), match.end()))
                found = quantity_near_name(message, match.start(), match.end())
                if not found:
                    nearby = message[match.end():match.end() + 25]
                    half = re.match(r"\s+setengah\s+(kilo|kg)\b", nearby)
                    if half:
                        found = (0.5, "kg")
                quantity = convert(found[0], found[1], material.satuan) if found and found[0] > 0 else None
                if quantity is None:
                    if found and found[0] > 0:
                        issues.append(f"Satuan {found[1]} untuk {material.nama_bahan} tidak dapat dikonversi ke {material.satuan}; sebutkan jumlah dalam {material.satuan}.")
                    else:
                        issues.append(f"Jumlah atau satuan {material.nama_bahan} belum jelas.")
                positioned.append((match.start(), make_item(request, material, quantity)))
        draft = [item for _, item in sorted(positioned, key=lambda result: result[0])]
        if unmatched:
            issues.append("Ada bahan yang tidak ditemukan dalam katalog: " + ", ".join(unmatched) + ".")
        if not draft and not unmatched:
            issues.append("Bahan atau menu belum ditemukan dalam data yang diberikan.")

    # A draft with duplicate catalog IDs would be ambiguous for the buyer.
    if len({item.id_bahan for item in draft}) != len(draft):
        issues.append("Bahan yang sama disebut lebih dari sekali; periksa jumlahnya.")
    complete_cost = bool(draft) and all(item.estimated_cost_idr is not None for item in draft)
    total = sum((Decimal(str(item.estimated_cost_idr)) for item in draft), Decimal(0)) if complete_cost else None
    outcome = "needs_clarification" if issues else "draft_ready"
    assistant_message = (" ".join(dict.fromkeys(issues)) if issues else "Periksa bahan, jumlah, toko, dan biaya sebelum mengirim.")[:1000]
    source_ids = list(dict.fromkeys(item.id_bahan for item in draft))
    return GenerateResponse(
        outcome=outcome,
        generation_mode="deterministic_fallback",
        intent="procurement_request",
        assistant_message=assistant_message,
        draft_items=draft,
        unmatched_mentions=unmatched,
        source_catalog_ids=source_ids,
        total_estimated_cost_idr=float(total) if total is not None else None,
    )


def build_draft_from_interpretation(request: GenerateRequest, interpretation: Interpretation,
                                    generation_mode: str = "gemini") -> GenerateResponse:
    """Use Gemini only for extraction; validate IDs and calculate amounts locally."""
    if interpretation.out_of_scope:
        return GenerateResponse(
            outcome="out_of_scope",
            generation_mode=generation_mode,
            intent=None,
            assistant_message="Saya hanya membantu kebutuhan pengadaan bahan restoran.",
            draft_items=[],
            unmatched_mentions=[],
            source_catalog_ids=[],
            total_estimated_cost_idr=None,
        )

    catalog = {item.id_bahan: item for item in request.catalog}
    draft: list[DraftItem] = []
    issues: list[str] = []
    unmatched = [name.strip()[:100] for name in interpretation.unmatched_mentions[:20] if name.strip()]

    if interpretation.recipe_id:
        if interpretation.items:
            raise ValueError("Gemini mencampur resep dan item langsung")
        recipe = next((item for item in request.recipes if item.recipe_id == interpretation.recipe_id), None)
        if recipe is None:
            raise ValueError("Gemini memilih resep yang tidak diberikan")
        if interpretation.portions == 0:
            issues.append("Jumlah porsi belum jelas.")
        else:
            factor = Decimal(interpretation.portions) / Decimal(recipe.base_portions)
            for ingredient in recipe.ingredients:
                material = catalog[ingredient.id_bahan]
                quantity = convert(ingredient.quantity, ingredient.unit, material.satuan)
                if quantity is None:
                    issues.append(f"Satuan resep {material.nama_bahan} tidak dapat dikonversi.")
                draft.append(make_item(request, material, quantity * factor if quantity is not None else None, recipe.recipe_id))
    else:
        for interpreted in interpretation.items:
            material = catalog.get(interpreted.id_bahan)
            if material is None:
                raise ValueError("Gemini memilih ID bahan yang tidak diberikan")
            quantity = convert(interpreted.quantity, interpreted.unit, material.satuan) if interpreted.quantity > 0 else None
            if quantity is None:
                if interpreted.quantity > 0:
                    issues.append(f"Satuan {interpreted.unit} untuk {material.nama_bahan} tidak dapat dikonversi ke {material.satuan}; sebutkan jumlah dalam {material.satuan}.")
                else:
                    issues.append(f"Jumlah atau satuan {material.nama_bahan} belum jelas.")
            draft.append(make_item(request, material, quantity))

    if len({item.id_bahan for item in draft}) != len(draft):
        issues.append("Bahan yang sama disebut lebih dari sekali; periksa jumlahnya.")
    if unmatched:
        issues.append("Ada bahan yang tidak ditemukan dalam katalog: " + ", ".join(unmatched) + ".")
    if not draft and not issues:
        issues.append("Bahan atau menu belum ditemukan dalam data yang diberikan.")

    complete_cost = bool(draft) and all(item.estimated_cost_idr is not None for item in draft)
    total = sum((Decimal(str(item.estimated_cost_idr)) for item in draft), Decimal(0)) if complete_cost else None
    return GenerateResponse(
        outcome="needs_clarification" if issues else "draft_ready",
        generation_mode=generation_mode,
        intent="procurement_request",
        assistant_message=(" ".join(dict.fromkeys(issues)) if issues else "Periksa bahan, jumlah, toko, dan biaya sebelum mengirim.")[:1000],
        draft_items=draft,
        unmatched_mentions=unmatched,
        source_catalog_ids=list(dict.fromkeys(item.id_bahan for item in draft)),
        total_estimated_cost_idr=float(total) if total is not None else None,
    )


EDIT_WORDS = re.compile(
    r"\b(ubah|mengubah|ganti|gantikan|jadikan|jadi|tambah|tambahkan|tambahin|"
    r"kurang|kurangi|kurangin|mengurangi|hapus|buang|hilangkan|batalkan)\b",
    re.IGNORECASE,
)
DELETE_WORDS = re.compile(r"\b(hapus|buang|hilangkan|batalkan)\b", re.IGNORECASE)
ADD_WORDS = re.compile(r"\b(tambah|tambahkan|tambahin)\b", re.IGNORECASE)
SUBTRACT_WORDS = re.compile(r"\b(kurang|kurangi|kurangin|mengurangi)\b", re.IGNORECASE)


def is_edit_message(message: str) -> bool:
    """True when the message looks like a follow-up change to an existing draft."""
    return bool(EDIT_WORDS.search(normalize(message)))


def _alias_hit(text: str, catalog: list[CatalogItem]) -> CatalogItem | None:
    best: tuple[int, CatalogItem] | None = None
    for material in catalog:
        for alias in [material.nama_bahan, *material.aliases]:
            if re.search(rf"(?<!\w){re.escape(normalize(alias))}(?!\w)", text):
                if best is None or len(alias) > best[0]:
                    best = (len(alias), material)
    return best[1] if best else None


def _edit_quantity(text: str) -> tuple[float, str] | None:
    match = re.search(QUANTITY, text, re.IGNORECASE)
    if not match:
        return None
    return float(match.group("quantity").replace(",", ".")), match.group("unit")


def apply_edit(
    request: GenerateRequest, response: GenerateResponse, message: str
) -> tuple[GenerateRequest, GenerateResponse]:
    """Apply a follow-up change to the stored draft and recompute costs locally."""
    if not response.draft_items:
        raise ValueError("Belum ada draft yang bisa diubah; sebutkan menu atau bahan beserta jumlahnya.")
    catalog = {item.id_bahan: item for item in request.catalog}
    text = normalize(message)
    items = list(response.draft_items)
    material = _alias_hit(text, request.catalog)
    amount = _edit_quantity(text)

    if DELETE_WORDS.search(text):
        if material is None and len(items) == 1:
            material = catalog[items[0].id_bahan]
        if material is None:
            raise ValueError("Sebutkan bahan yang ingin dihapus.")
        remaining = [item for item in items if item.id_bahan != material.id_bahan]
        if len(remaining) == len(items):
            raise ValueError(f"{material.nama_bahan} tidak ada dalam draft terakhir.")
        items = remaining
        change = f"{material.nama_bahan} dihapus dari draft"
    else:
        if material is None and len(items) == 1:
            material = catalog[items[0].id_bahan]
        if material is None:
            raise ValueError("Sebutkan bahan yang ingin diubah.")
        if amount is None:
            raise ValueError("Sebutkan jumlah dan satuannya, misalnya 'jadi 3 kg'.")
        quantity = convert(amount[0], amount[1], material.satuan)
        if quantity is None:
            raise ValueError(
                f"Satuan {amount[1]} untuk {material.nama_bahan} tidak dapat dikonversi ke {material.satuan}."
            )
        position = next((index for index, item in enumerate(items) if item.id_bahan == material.id_bahan), None)
        previous = items[position] if position is not None else None
        if SUBTRACT_WORDS.search(text):
            if previous is None or previous.quantity is None:
                raise ValueError(f"{material.nama_bahan} belum ada di draft dengan jumlah yang jelas.")
            new_quantity = Decimal(str(previous.quantity)) - quantity
            if new_quantity <= 0:
                items = [item for item in items if item.id_bahan != material.id_bahan]
                change = f"{material.nama_bahan} dihapus karena jumlahnya menjadi nol"
            else:
                items[position] = make_item(request, material, new_quantity,
                                            previous.source_recipe_id if previous else None)
                change = f"{material.nama_bahan} dikurangi menjadi {float(new_quantity):g} {material.satuan}"
        elif ADD_WORDS.search(text):
            if previous is None:
                items.append(make_item(request, material, quantity))
                change = f"{material.nama_bahan} ditambahkan {float(quantity):g} {material.satuan}"
            elif previous.quantity is None:
                raise ValueError(f"Jumlah {material.nama_bahan} di draft belum jelas; sebutkan jumlah baru.")
            else:
                new_quantity = Decimal(str(previous.quantity)) + quantity
                items[position] = make_item(request, material, new_quantity, previous.source_recipe_id)
                change = f"{material.nama_bahan} menjadi {float(new_quantity):g} {material.satuan}"
        else:
            new_item = make_item(request, material, quantity, previous.source_recipe_id if previous else None)
            if position is None:
                items.append(new_item)
            else:
                items[position] = new_item
            change = f"{material.nama_bahan} diubah menjadi {float(quantity):g} {material.satuan}"

    if len({item.id_bahan for item in items}) != len(items):
        raise ValueError("Perubahan membuat bahan yang sama muncul dua kali; periksa jumlahnya.")
    complete_cost = bool(items) and all(item.estimated_cost_idr is not None for item in items)
    total = sum((Decimal(str(item.estimated_cost_idr)) for item in items), Decimal(0)) if complete_cost else None
    message_out = f"Draft diperbarui: {change}. Periksa jumlah, toko, dan biaya sebelum mengirim."
    if not items:
        message_out = f"Draft diperbarui: {change}. Draft sekarang kosong; sebutkan bahan dan jumlah yang masih dibutuhkan."
    return request, GenerateResponse(
        outcome="draft_ready" if items else "needs_clarification",
        generation_mode="deterministic_fallback",
        intent="procurement_request",
        assistant_message=message_out[:1000],
        draft_items=items,
        unmatched_mentions=[],
        source_catalog_ids=list(dict.fromkeys(item.id_bahan for item in items)),
        total_estimated_cost_idr=float(total) if total is not None else None,
    )
