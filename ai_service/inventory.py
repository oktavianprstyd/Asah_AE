"""Kitchen stock summary computed from structured data, without the LLM.

Answers questions like "bahan menu apa yang kurang" by listing materials at or
below their reorder point, then showing which menus use those materials. The
numbers come from the synthetic inventory file; nothing is guessed.
"""

import csv
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from ai_service import normalize as nlp
from ai_service.retrieval import rows


ROOT = Path(__file__).resolve().parents[1]
STOCK = ROOT / "data_science/inventory/stok_dapur.csv"
LABEL = "synthetic_demo"

SHORTAGE = re.compile(
    r"\b(kurang\w*|kekurang\w*|menipis|habis|kehabisan|kehabisaan|habisnya|kritis|rendah|sedikit|"
    r"tipis|kosong|tinggal|di bawah|perlu (?:dibeli|restock|tambah))\b",
    re.IGNORECASE,
)
INVENTORY = re.compile(
    r"\b(stok|stock|persediaan|inventaris|bahan|dapur|gudang|menu|beli|dibeli)(?:nya)?\b",
    re.IGNORECASE,
)
# Questions that ask for a shopping list without naming "stok" or "bahan".
NEEDS = re.compile(
    r"\bapa(?: saja| aja)? yang (?:perlu|harus|mesti) (?:dibeli|beli|ditambah|ditambahkan|di-?restock)\b"
    r"|\b(?:perlu|harus|mesti) (?:dibeli|beli|di ?-?restock)\b"
    r"|\b(?:di-?restock|restock) apa(?: saja| aja)?\b"
    r"|\bapa(?: saja| aja)? yang (?:kurang|menipis|habis|kosong)\b"
    r"|\byang (?:perlu|harus) dibeli\b",
    re.IGNORECASE,
)
STATUS = re.compile(
    r"\b(?:cek|lihat|sisa)\s+(?:stok|stock|persediaan)\b"
    r"|\bstatus\s+(?:stok|stock|persediaan)\b"
    r"|\b(?:stok|stock)\s+(?:dapur|gudang|sekarang|saat ini)\b"
    r"|\bopname\b"
    r"|\bdaftar belanja\b",
    re.IGNORECASE,
)
QUANTITY = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:porsi|pax|orang|kg|kilo|gram|g|ons|liter|l|ml|pcs|butir|ikat)\b",
    re.IGNORECASE,
)


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


SHORTAGE_WORDS = ("kurang", "habis", "menipis", "kritis", "kosong", "sedikit", "tipis")


def matches(message: str) -> bool:
    """True for a generic stock question; a named material stays on the supplier path."""
    text = normalize(message)
    # A concrete quantity means the user wants a draft or a price, not a stock list.
    if QUANTITY.search(text):
        return False
    if STATUS.search(text):
        return True
    if NEEDS.search(text):
        return True
    return bool(SHORTAGE.search(text) and INVENTORY.search(text))


def _number(value: float) -> str:
    """Indonesian formatting: dot for thousands, comma for decimals."""
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    whole, _, fraction = text.partition(".")
    whole = f"{int(whole):,}".replace(",", ".")
    return f"{whole},{fraction}" if fraction else whole


@lru_cache(maxsize=1)
def stock_rows() -> tuple[dict, ...]:
    if not STOCK.exists():
        raise FileNotFoundError(f"Data stok dapur belum ada: {STOCK}")
    with STOCK.open(encoding="utf-8-sig", newline="") as file:
        return tuple(csv.DictReader(file))


def low_stock(limit: int | None = None) -> list[dict]:
    items = []
    for row in stock_rows():
        stock = float(row["stok_saat_ini"])
        minimum = float(row["stok_minimum"])
        if minimum <= 0 or stock > minimum:
            continue
        ratio = stock / minimum
        if stock <= 0:
            status = "habis"
        elif ratio < 0.25:
            status = "kritis"
        else:
            status = "menipis"
        items.append({
            "id_bahan": row["id_bahan"],
            "nama_bahan": row["nama_bahan"],
            "kategori": row["kategori"],
            "satuan": row["satuan"],
            "stok_saat_ini": stock,
            "stok_minimum": minimum,
            "rasio": round(ratio, 3),
            "status": status,
            "tanggal_update": row["tanggal_update"],
        })
    items.sort(key=lambda item: (item["rasio"], item["id_bahan"]))
    return items[:limit] if limit else items


def affected_menus(low_ids: set[str], limit: int = 3) -> list[dict]:
    """Menus that use the most low-stock materials, most affected first."""
    recipes = rows("01_katalog_resep/resep_standar.csv")
    composition = rows("01_katalog_resep/komposisi_resep.csv")
    by_recipe: dict[str, set[str]] = {}
    for row in composition:
        if row.get("jumlah_untuk_porsi_dasar") in (None, "", "0"):
            continue
        by_recipe.setdefault(row["recipe_id"], set()).add(row["id_bahan"])
    results = []
    for recipe in recipes:
        hits = by_recipe.get(recipe["recipe_id"], set()) & low_ids
        if hits:
            results.append({"recipe_id": recipe["recipe_id"], "nama_menu": recipe["nama_menu"],
                            "bahan_kurang": len(hits)})
    results.sort(key=lambda item: (-item["bahan_kurang"], item["recipe_id"]))
    return results[:limit]


def _round_up(value: float, unit: str) -> float:
    text = (unit or "").casefold()
    step = 1.0 if any(word in text for word in ("pcs", "butir", "ikat", "biji")) else 100.0
    return float(int((value + step - 1e-9) // step) * step) if value > 0 else 0.0


def purchase_plan(limit: int = 8, targets: dict[str, float] | None = None,
                  material_ids: set[str] | None = None) -> list[dict]:
    """How much to buy to reach a safe level: target - stock, rounded up per unit."""
    plan = []
    for row in stock_rows():
        if material_ids is not None and row["id_bahan"] not in material_ids:
            continue
        stock = float(row["stok_saat_ini"])
        minimum = float(row["stok_minimum"])
        target = max(minimum, (targets or {}).get(row["id_bahan"], 0.0))
        missing = target - stock
        if missing <= 0:
            continue
        plan.append({
            "id_bahan": row["id_bahan"],
            "nama_bahan": row["nama_bahan"],
            "satuan": row["satuan"],
            "stok_saat_ini": stock,
            "stok_minimum": minimum,
            "target": target,
            "beli": _round_up(missing, row["satuan"]),
            "status": "habis" if stock <= 0 else ("kritis" if minimum and stock < minimum * 0.25 else "menipis"),
        })
    plan.sort(key=lambda item: (-item["beli"], item["id_bahan"]))
    return plan[:limit] if limit else plan


def summary(limit: int = 3) -> dict:
    """Structured payload shared by chat and the MCP tool.

    Items are grouped by severity so a mostly-safe pantry does not read like a
    full emergency, and the number of safe materials is always stated.
    """
    items = low_stock()
    empty = [item for item in items if item["status"] == "habis"]
    critical = [item for item in items if item["status"] == "kritis"]
    thinning = [item for item in items if item["status"] == "menipis"]
    safe = len(stock_rows()) - len(items)
    updated = items[0]["tanggal_update"] if items else "-"
    lines = [f"Stok dapur pada data simulasi (update {updated}):"]

    def section(title: str, group: list[dict]) -> None:
        if not group:
            return
        lines.append(title)
        for item in group[:limit]:
            unit = item["satuan"]
            minimum = f"minimum {_number(item['stok_minimum'])} {unit}"
            if item["status"] == "habis":
                lines.append(f"• {item['nama_bahan']}: habis (0 {unit}) — {minimum}")
            else:
                percent = round(item["rasio"] * 100)
                lines.append(f"• {item['nama_bahan']}: sisa {_number(item['stok_saat_ini'])} {unit} "
                             f"({percent}% dari {minimum}) — {item['status']}")
        if len(group) > limit:
            lines.append(f"  …dan {len(group) - limit} bahan lain di kategori ini.")

    section("Habis:", empty)
    section("Kritis (di bawah 25% minimum):", critical)
    section("Menipis (25–100% minimum):", thinning)
    if not items:
        lines.append("Semua bahan di atas stok minimum.")
    lines.append(f"Total {len(items)} bahan di bawah stok minimum: "
                 f"{len(empty)} habis, {len(critical)} kritis, {len(thinning)} menipis. "
                 f"{safe} bahan lain aman (di atas minimum).")
    menus = affected_menus({item["id_bahan"] for item in items})
    if menus:
        lines.append("Menu paling terdampak: " + "; ".join(
            f"{menu['nama_menu']} ({menu['bahan_kurang']} bahan kurang)" for menu in menus) + ".")
    lines.append("Angka ini sintetis; verifikasi ke gudang sebelum membeli.")
    shown = (empty[:limit] + critical[:limit] + thinning[:limit])
    return {
        "answer": "\n".join(lines),
        "items": items,
        "shown": shown,
        "menus": menus,
        "below_minimum": len(items),
        "counts": {"habis": len(empty), "kritis": len(critical), "menipis": len(thinning), "aman": safe},
        "safe": safe,
        "data_label": LABEL,
    }


def source_ids(payload: dict) -> list[str]:
    return [f"stok:{item['id_bahan']}" for item in payload["shown"]]
