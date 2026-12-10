"""Menu answers that still work before the buyer names a portion count.

When a dish is recognized but no portions are given, the assistant should list
the base-recipe ingredients and say which ones are short — not stall on
"jumlah porsi belum jelas". A portion count switches to the normal draft.
"""

import re
import unicodedata
from functools import lru_cache

from ai_service import inventory
from ai_service import normalize as nlp
from ai_service.gemini import Interpretation
from ai_service.logic import build_draft_from_interpretation
from ai_service.retrieval import rows


@lru_cache(maxsize=1)
def recipes() -> tuple[dict, ...]:
    return tuple(rows("01_katalog_resep/resep_standar.csv"))


@lru_cache(maxsize=1)
def materials() -> dict[str, dict]:
    return {row["id_bahan"]: row for row in rows("01_katalog_resep/katalog_bahan.csv")}


def recipes_using_material(name: str) -> list[dict] | None:
    """Match the exact catalog name or an unambiguous alias, then join recipe composition."""
    name = nlp.normalize(name)
    ids = {key for key, value in materials().items() if nlp.normalize(value["nama_bahan"]) == name}
    if not ids and name:
        ids = {
            key for key, value in materials().items()
            if any(alias.strip() and nlp.normalize(alias) == name for alias in value["alias_nama"].split("|"))
        }
    if len(ids) != 1:
        return None
    material_id = next(iter(ids))
    recipe_ids = {row["recipe_id"] for row in rows("01_katalog_resep/komposisi_resep.csv")
                  if row["id_bahan"] == material_id}
    return sorted((recipe for recipe in recipes() if recipe["recipe_id"] in recipe_ids),
                  key=lambda recipe: recipe["nama_menu"].casefold())


@lru_cache(maxsize=1)
def stock_by_material() -> dict[str, dict]:
    return {row["id_bahan"]: row for row in inventory.stock_rows()}


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def find_recipe(message: str) -> dict | None:
    """Match a menu by full name, shared head words, or a typo-tolerant word match."""
    text = nlp.normalize(message)
    tokens = text.split()
    best = None
    for recipe in recipes():
        name = nlp.normalize(recipe["nama_menu"])
        if name in text:
            return recipe
        words = [word for word in name.split() if len(word) >= 3]
        if words and all(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) for word in words[:2]):
            if best is None:
                best = recipe
            else:
                # Two menus share the same head words ("nasi mandhi"); let chat clarify.
                return None
    if best is not None:
        return best
    # Typo tolerance: compare each distinctive menu word with every message token.
    scored = []
    for recipe in recipes():
        words = [word for word in nlp.normalize(recipe["nama_menu"]).split() if len(word) >= 4]
        if not words:
            continue
        matched = sum(1 for word in words
                      if any(nlp.ratio(word, token) >= 0.8 for token in tokens))
        head_ok = any(nlp.ratio(words[0], token) >= 0.8 for token in tokens)
        if head_ok and matched / len(words) >= 0.6:
            scored.append((matched / len(words), matched, recipe))
    scored.sort(key=lambda row: (-row[0], -row[1], row[2]["recipe_id"]))
    if scored and (len(scored) == 1 or scored[0][:2] != scored[1][:2]):
        return scored[0][2]
    return None


VARIANTS = {"ayam", "kambing", "sapi", "daging", "ikan", "udang"}


def variant_conflict(message: str, recipe: dict) -> list[str]:
    """Protein words in the message that the matched menu does not offer."""
    said = VARIANTS & set(nlp.normalize(message).split())
    offered = VARIANTS & set(nlp.normalize(recipe["nama_menu"]).split())
    return sorted(said - offered)


def alternatives(message: str, recipe: dict | None = None) -> list[str]:
    """Menu names that share the head words with the matched menu (e.g. Nasi Kebuli ...)."""
    source = nlp.normalize(recipe["nama_menu"]) if recipe else nlp.normalize(message)
    words = source.split()
    if len(words) < 2:
        return []
    head = " ".join(words[:2])
    return [item["nama_menu"] for item in recipes()
            if nlp.normalize(item["nama_menu"]).startswith(head)]


def _number(value: float) -> str:
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    whole, _, fraction = text.partition(".")
    whole = f"{int(whole):,}".replace(",", ".")
    return f"{whole},{fraction}" if fraction else whole


def ingredients(recipe_id: str) -> list[dict]:
    stock = stock_by_material()
    result = []
    for row in rows("01_katalog_resep/komposisi_resep.csv"):
        if row["recipe_id"] != recipe_id or not row.get("jumlah_untuk_porsi_dasar"):
            continue
        material = materials().get(row["id_bahan"], {})
        held = stock.get(row["id_bahan"], {})
        current = float(held.get("stok_saat_ini") or 0)
        minimum = float(held.get("stok_minimum") or 0)
        if not held:
            status = "tidak tercatat"
        elif current <= 0:
            status = "habis"
        elif minimum and current < minimum * 0.25:
            status = "kritis"
        elif minimum and current <= minimum:
            status = "menipis"
        else:
            status = "aman"
        result.append({
            "id_bahan": row["id_bahan"],
            "nama_bahan": material.get("nama_bahan", row["id_bahan"]),
            "jumlah": float(row["jumlah_untuk_porsi_dasar"]),
            "satuan": row.get("satuan") or material.get("satuan_baku", ""),
            "stok_saat_ini": current if held else None,
            "stok_minimum": minimum if held else None,
            "status": status,
        })
    return result


SHORTAGE = re.compile(r"\b(kurang|habis|menipis|kritis|kosong|sisa|stok|persediaan)\b", re.IGNORECASE)


def asks_shortage(message: str) -> bool:
    """True for "what is short for menu X" style questions."""
    return bool(SHORTAGE.search(nlp.normalize(message)))


def shortage_info(recipe: dict) -> dict:
    """Only the ingredients that are actually short for this menu, computed from stock."""
    items = ingredients(recipe["recipe_id"])
    short = [item for item in items if item["status"] in {"habis", "kritis", "menipis"}]
    unknown = [item for item in items if item["status"] == "tidak tercatat"]
    safe = [item for item in items if item["status"] == "aman"]
    lines = [f"Bahan {recipe['nama_menu']} yang perlu dibeli "
             f"(resep dasar {recipe['porsi_dasar']} porsi):"]
    if not short:
        lines.append("Tidak ada bahan yang di bawah stok minimum — semua aman.")
    for item in short:
        held = (f"stok {_number(item['stok_saat_ini'])} {item['satuan']}, "
                f"minimum {_number(item['stok_minimum'])} {item['satuan']}")
        lines.append(f"• {item['nama_bahan']} — {item['status']} ({held}); "
                     f"kebutuhan resep {_number(item['jumlah'])} {item['satuan']}")
    if unknown:
        lines.append("Belum ada catatan stok: " + ", ".join(item["nama_bahan"] for item in unknown) + ".")
    lines.append(f"{len(safe)} bahan lain stoknya aman.")
    lines.append("Sebutkan jumlah porsi untuk draft yang sudah dikalikan. Angka stok ini sintetis; "
                 "verifikasi ke gudang sebelum membeli.")
    return {
        "answer": "\n".join(lines),
        "recipe": recipe,
        "items": items,
        "shortfalls": short,
        "sources": [f"resep:{recipe['recipe_id']}"] + [f"stok:{item['id_bahan']}" for item in short],
    }


def menus_out(limit: int = 6) -> dict:
    """Menus whose ingredients are empty (or, failing that, critical) in the kitchen."""
    results = []
    for recipe in recipes():
        items = ingredients(recipe["recipe_id"])
        empty = [item for item in items if item["status"] == "habis"]
        critical = [item for item in items if item["status"] == "kritis"]
        thinning = [item for item in items if item["status"] == "menipis"]
        if not (empty or critical or thinning):
            continue
        worst = empty or critical or thinning
        results.append({
            "recipe": recipe,
            "habis": empty,
            "kritis": critical,
            "menipis": thinning,
            "worst": worst,
            "score": (len(empty) * 3 + len(critical) * 2 + len(thinning)),
        })
    results.sort(key=lambda item: (-item["score"], item["recipe"]["recipe_id"]))
    if not results:
        return {"answer": "Tidak ada menu yang kehabisan bahan pada data simulasi.", "menus": [],
                "sources": []}
    lines = ["Menu yang kehabisan bahan (data simulasi):"]
    for entry in results[:limit]:
        recipe = entry["recipe"]
        parts = []
        if entry["habis"]:
            parts.append("habis: " + ", ".join(item["nama_bahan"] for item in entry["habis"]))
        if entry["kritis"]:
            parts.append("kritis: " + ", ".join(item["nama_bahan"] for item in entry["kritis"]))
        if entry["menipis"]:
            parts.append("menipis: " + ", ".join(item["nama_bahan"] for item in entry["menipis"]))
        lines.append(f"• {recipe['nama_menu']} — " + "; ".join(parts))
    if len(results) > limit:
        lines.append(f"…dan {len(results) - limit} menu lain terdampak.")
    lines.append("Bahan habis di satu menu bisa dipakai menu lain, jadi cek daftar stok sebelum "
                 "menyusun belanja. Angka ini sintetis.")
    sources = []
    for entry in results[:limit]:
        sources.append(f"resep:{entry['recipe']['recipe_id']}")
        sources.extend(f"stok:{item['id_bahan']}" for item in entry["worst"])
    return {"answer": "\n".join(lines), "menus": results[:limit], "sources": sources[:12]}


def shortage_for_portions(recipe: dict, portions: int) -> dict:
    """Pure arithmetic: need = recipe qty x portions / base, then compare with stock."""
    base = int(recipe["porsi_dasar"])
    factor = portions / base if base else 1
    rows = []
    for item in ingredients(recipe["recipe_id"]):
        need = round(item["jumlah"] * factor, 1)
        available = item["stok_saat_ini"] or 0
        deficit = round(max(0.0, need - available), 1)
        rows.append({**item, "butuh": need, "tersedia": available,
                     "kurang": deficit, "cukup": deficit <= 0})
    short = [row for row in rows if not row["cukup"]]
    short.sort(key=lambda row: -row["kurang"])
    lines = [f"Kebutuhan {recipe['nama_menu']} untuk {portions} porsi "
             f"(resep dasar {base} porsi):"]
    if not short:
        lines.append("Semua bahan cukup dengan stok dapur saat ini.")
    for row in short:
        lines.append(f"• {row['nama_bahan']}: butuh {_number(row['butuh'])} {row['satuan']}, "
                     f"stok {_number(row['tersedia'])} {row['satuan']} — "
                     f"kurang {_number(row['kurang'])} {row['satuan']} ({row['status']})")
    if short:
        lines.append(f"{len(rows) - len(short)} bahan lain cukup.")
    lines.append("Hitungan ini dari resep dan stok sintetis; verifikasi ke gudang sebelum membeli.")
    return {
        "answer": "\n".join(lines),
        "recipe": recipe,
        "portions": portions,
        "items": rows,
        "shortfalls": short,
        "sources": [f"resep:{recipe['recipe_id']}"] + [f"stok:{row['id_bahan']}" for row in short],
    }


def purchase_plan_for_recipe(recipe: dict, portions: int | None = None) -> dict:
    """Recommended purchase amounts for one menu: safe target minus current stock."""
    base = int(recipe["porsi_dasar"])
    factor = (portions / base) if portions else 1.0
    targets = {item["id_bahan"]: round(item["jumlah"] * factor, 1)
               for item in ingredients(recipe["recipe_id"])}
    plan = inventory.purchase_plan(limit=99, targets=targets, material_ids=set(targets))
    lines = [f"Untuk {recipe['nama_menu']}"
             + (f" {portions} porsi" if portions else f" (resep dasar {base} porsi)")
             + ", aman-nya beli:"]
    if not plan:
        lines.append("Semua bahan sudah di atas stok minimum.")
    for item in plan:
        lines.append(f"• {item['nama_bahan']}: {_number(item['beli'])} {item['satuan']} "
                     f"(stok {_number(item['stok_saat_ini'])} {item['satuan']}, "
                     f"minimum {_number(item['stok_minimum'])} {item['satuan']})")
    lines.append("Angka dari resep + stok sintetis; verifikasi ke gudang sebelum membeli.")
    return {
        "answer": "\n".join(lines),
        "recipe": recipe,
        "portions": portions,
        "items": plan,
        "sources": [f"resep:{recipe['recipe_id']}"] + [f"stok:{item['id_bahan']}" for item in plan],
    }


def priority_plan_for_recipe(recipe: dict, portions: int | None = None) -> dict:
    """Purchase list ordered by urgency: empty first, then critical, then thinning."""
    plan = purchase_plan_for_recipe(recipe, portions)["items"]
    rank = {"habis": 0, "kritis": 1, "menipis": 2}
    ordered = sorted(plan, key=lambda item: (rank.get(item["status"], 3), -item["beli"]))
    lines = [f"Prioritas beli untuk {recipe['nama_menu']}"
             + (f" {portions} porsi" if portions else f" (resep dasar {recipe['porsi_dasar']} porsi)")
             + ":"]
    if not ordered:
        lines.append("Semua bahan masih di atas stok minimum.")
    for index, item in enumerate(ordered, start=1):
        lines.append(f"{index}. {item['nama_bahan']} — {item['status']}, "
                     f"beli {_number(item['beli'])} {item['satuan']}")
    if ordered:
        lines.append("Mulai dari yang habis; angka stok sintetis, konfirmasi ke gudang.")
    return {"answer": "\n".join(lines), "recipe": recipe, "items": ordered,
            "sources": [f"resep:{recipe['recipe_id']}"] + [f"stok:{item['id_bahan']}" for item in ordered]}


def _rupiah(value: float) -> str:
    text = f"{value:,.0f}".replace(",", ".")
    return text


def purchase_recommendation(recipe: dict | None, portions: int | None, message: str,
                            global_plan: list[dict] | None = None) -> dict:
    """Recommended purchases with the best supplier per item and a cost estimate."""
    from ai_service import aspects, needs

    profile = needs.detect(message)
    if recipe is not None:
        plan = purchase_plan_for_recipe(recipe, portions)["items"]
        title = (f"Rekomendasi beli untuk {recipe['nama_menu']}"
                 + (f" {portions} porsi" if portions else f" (resep dasar {recipe['porsi_dasar']} porsi)")
                 + f" — kebutuhan: {needs.label(profile['profile'])}:")
    else:
        plan = global_plan or inventory.purchase_plan(limit=6)
        title = f"Rekomendasi beli berdasarkan stok saat ini — kebutuhan: {needs.label(profile['profile'])}:"
    rows = []
    total = 0.0
    for item in plan:
        result = aspects.material_recommendations(item["id_bahan"], profile["weights"], 1)
        option = result["options"][0] if result["options"] else None
        cost = round(item["beli"] * option["harga_per_satuan_baku"]) if option else None
        if cost:
            total += cost
        rows.append({**item, "id_toko": option["id_toko"] if option else None,
                     "toko": option["nama_toko"] if option else None,
                     "harga_satuan": option["harga_per_satuan"] if option else None,
                     "satuan_harga": option["satuan_harga"] if option else None,
                     "estimasi": cost})
    lines = [title]
    if not rows:
        lines.append("Tidak ada bahan yang perlu dibeli; semua di atas stok minimum.")
    for index, row in enumerate(rows, start=1):
        shop = row["toko"] or "toko belum tersedia"
        estimate = f", ±Rp{_rupiah(row['estimasi'])}" if row["estimasi"] else ""
        lines.append(f"{index}. {row['nama_bahan']} — {_number(row['beli'])} {row['satuan']} "
                     f"dari {shop}{estimate}")
    if total:
        lines.append(f"Estimasi total ±Rp{_rupiah(total)} memakai penawaran termurah yang tersedia.")
    lines.append("Harga dan stok sintetis; konfirmasi ke supplier sebelum membeli.")
    return {"answer": "\n".join(lines), "rows": rows, "recipe": recipe, "portions": portions,
            "total": total,
            "sources": ([f"resep:{recipe['recipe_id']}"] if recipe else [])
                       + [f"penawaran:{row['id_toko']}:{row['id_bahan']}" for row in rows if row["id_toko"]]}


def purchase_text(rows: list[dict]) -> str:
    lines = ["Tolong belikan:"]
    for row in rows:
        shop = row["toko"] or "toko yang tersedia"
        lines.append(f"- {row['nama_bahan']} {_number(row['beli'])} {row['satuan']} di {shop}")
    lines.append("(Permintaan dari rekomendasi AI; konfirmasi harga dan stok di toko.)")
    return "\n".join(lines)


def menu_info(recipe: dict) -> dict:
    """Base-portion ingredient list with stock flags, for a no-portion request."""
    items = ingredients(recipe["recipe_id"])
    lines = [f"Bahan untuk {recipe['nama_menu']} (takaran resep dasar {recipe['porsi_dasar']} porsi):"]
    for item in items:
        detail = f"• {item['nama_bahan']}: {_number(item['jumlah'])} {item['satuan']}"
        if item["stok_saat_ini"] is None:
            detail += " — stok dapur belum tercatat"
        else:
            held = (f" — stok {_number(item['stok_saat_ini'])} {item['satuan']}"
                    f" (minimum {_number(item['stok_minimum'])} {item['satuan']})")
            detail += held + ("" if item["status"] == "aman" else f" — {item['status']}")
        lines.append(detail)
    short = [item for item in items if item["status"] in {"habis", "kritis", "menipis"}]
    if short:
        lines.append("Bahan yang perlu diperhatikan: " + ", ".join(
            f"{item['nama_bahan']} ({item['status']})" for item in short) + ".")
    else:
        lines.append("Semua bahan di resep ini stoknya masih aman.")
    lines.append(f"Jumlah porsi belum disebut, jadi ini takaran resep dasar {recipe['porsi_dasar']} porsi. "
                 "Sebutkan porsi, misalnya 'nasi kebuli 30 porsi', untuk draft yang sudah dikalikan.")
    return {
        "answer": "\n".join(lines),
        "recipe": recipe,
        "items": items,
        "shortfalls": short,
        "sources": [f"resep:{recipe['recipe_id']}"] + [f"stok:{item['id_bahan']}" for item in short],
    }


def draft_for_recipe(request, recipe: dict, portions: int, generation_mode: str = "deterministic_fallback"):
    """Reuse the existing recipe scaling and cost calculation for a named portion count."""
    interpretation = Interpretation(
        out_of_scope=False, recipe_id=recipe["recipe_id"], portions=portions,
        items=[], unmatched_mentions=[])
    return build_draft_from_interpretation(request, interpretation, generation_mode=generation_mode)
