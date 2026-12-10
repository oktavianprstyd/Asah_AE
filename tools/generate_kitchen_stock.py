"""Generate synthetic kitchen stock levels so "bahan apa yang menipis" is answerable.

The handoff package has catalog and supplier offers, but no kitchen inventory.
These numbers are invented for the demo and must never be used for real
purchasing decisions. Run from the repository root:

    python tools/generate_kitchen_stock.py
"""

import csv
import random
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KATALOG = ROOT / "data_science/handoff/paket_ai_engineer/01_katalog_resep/katalog_bahan.csv"
COMPOSITION = ROOT / "data_science/handoff/paket_ai_engineer/01_katalog_resep/komposisi_resep.csv"
OUT = ROOT / "data_science/inventory/stok_dapur.csv"
SEED = 4242
UPDATED = "2026-12-07"

# Distribution of the demo inventory: 2 empty, 4 critical, 5 thinning.


def base_minimum(dimension: str) -> float:
    dimension = (dimension or "").lower()
    if "massa" in dimension or dimension in {"mass", "g"}:
        return 3000.0
    if "volume" in dimension or dimension in {"ml", "l"}:
        return 2000.0
    if "butir" in dimension:
        return 30.0
    if "ikat" in dimension:
        return 6.0
    return 24.0


def main() -> None:
    with KATALOG.open(encoding="utf-8-sig", newline="") as file:
        materials = list(csv.DictReader(file))
    rng = random.Random(SEED)
    indices = list(range(len(materials)))
    rng.shuffle(indices)
    # Make the demo useful: the three main menus each have some ingredients short.
    def ingredients_of(recipe_id: str) -> list[str]:
        with COMPOSITION.open(encoding="utf-8-sig", newline="") as file:
            return [row["id_bahan"] for row in csv.DictReader(file)
                    if row["recipe_id"] == recipe_id and row.get("jumlah_untuk_porsi_dasar")]
    by_id = {item["id_bahan"]: index for index, item in enumerate(materials)}
    used: set[int] = set()

    def take(pool, count: int) -> set[int]:
        chosen: set[int] = set()
        for material_id in pool:
            index = by_id.get(material_id)
            if index is None or index in used:
                continue
            used.add(index)
            chosen.add(index)
            if len(chosen) == count:
                break
        return chosen

    def fill(target: set[int], count: int) -> None:
        for index in indices:
            if len(target) >= count:
                return
            if index in used:
                continue
            used.add(index)
            target.add(index)

    empty = take(ingredients_of("R001"), 2)
    critical = take(ingredients_of("R002"), 2)
    thinning = take(ingredients_of("R003"), 2)
    fill(critical, 4)
    fill(thinning, 5)
    rows = []
    for index, item in enumerate(materials):
        minimum = round(base_minimum(item.get("dimensi_satuan", "")) * rng.uniform(0.8, 1.6), 1)
        # Round the reorder point so the demo reads like a warehouse sheet.
        step = 250 if minimum >= 1000 else (50 if minimum >= 100 else 5)
        minimum = round(minimum / step) * step
        if index in empty:
            stock = 0.0
        elif index in critical:
            stock = round(minimum * rng.uniform(0.03, 0.2), 1)
        elif index in thinning:
            stock = round(minimum * rng.uniform(0.3, 0.9), 1)
        else:
            stock = round(minimum * rng.uniform(1.2, 3.5), 1)
        rows.append({
            "id_bahan": item["id_bahan"],
            "nama_bahan": item["nama_bahan"],
            "kategori": item.get("kategori", ""),
            "satuan": item["satuan_baku"],
            "stok_saat_ini": stock,
            "stok_minimum": minimum,
            "tanggal_update": UPDATED,
            "label_data": "synthetic_demo",
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    below = len(empty) + len(critical) + len(thinning)
    print(f"Wrote {len(rows)} stock rows ({below} below minimum) to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
