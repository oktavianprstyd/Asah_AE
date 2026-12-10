"""Generate labelled synthetic daily stock history for the forecasting pipeline.

The series is generated **backwards** from today's stock so the last row matches
`stok_dapur.csv`. Everything is synthetic and clearly labelled; it must never be
presented as Sultaf's real purchase history. Run from the repository root:

    python tools/generate_stock_history.py
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KATALOG = ROOT / "data_science/handoff/paket_ai_engineer/01_katalog_resep/katalog_bahan.csv"
STOCK = ROOT / "data_science/inventory/stok_dapur.csv"
OUT = ROOT / "data_science/inventory/histori_stok.csv"
SEED = 20261209
DAYS = 120
END = date(2026, 12, 7)


def daily_usage(minimum: float, rng: random.Random) -> float:
    base = max(1.0, minimum / 10)
    return round(base * rng.uniform(0.5, 1.4), 1)


def main() -> None:
    with STOCK.open(encoding="utf-8-sig", newline="") as file:
        stock_rows = {row["id_bahan"]: row for row in csv.DictReader(file)}
    with KATALOG.open(encoding="utf-8-sig", newline="") as file:
        materials = list(csv.DictReader(file))
    rows = []
    for material in materials:
        material_id = material["id_bahan"]
        held = stock_rows.get(material_id)
        if not held:
            continue
        rng = random.Random(f"{SEED}-{material_id}")
        current = float(held["stok_saat_ini"])
        minimum = float(held["stok_minimum"])
        unit = held["satuan"]
        records = []
        for offset in range(DAYS):
            day = END - timedelta(days=offset)
            weekend = day.weekday() >= 5
            usage = round(daily_usage(minimum, rng) * (1.5 if weekend else 1.0), 1)
            received = 0.0
            if rng.random() < 0.12:
                received = round(minimum * rng.uniform(0.6, 1.6), 1)
            opening = current + usage - received
            if opening < 0:
                received += -opening + round(minimum * 0.2, 1)
                opening = 0.0
            records.append({
                "tanggal": day.isoformat(),
                "id_bahan": material_id,
                "nama_bahan": material["nama_bahan"],
                "satuan": unit,
                "stok_awal": round(opening, 1),
                "masuk": round(received, 1),
                "keluar": usage,
                "stok_akhir": round(current, 1),
                "label_data": "synthetic_demo",
            })
            current = opening
        rows.extend(reversed(records))
    rows.sort(key=lambda row: (row["tanggal"], row["id_bahan"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows for {len(materials)} materials to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
