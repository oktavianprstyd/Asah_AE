"""Generate synthetic supplier contact details (clearly fake, demo only).

The handoff package from Data Science has shop names and addresses but no phone
numbers. These numbers are invented and must never be dialled or treated as
Sultaf's real supplier contacts. Run from the repository root:

    python tools/generate_supplier_contacts.py
"""

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOKO = ROOT / "data_science/handoff/paket_ai_engineer/02_toko_harga/toko.csv"
OUT = ROOT / "data_science/supplier_contacts/kontak_supplier.csv"

HOURS = ["06.00-17.00", "05.30-16.00", "07.00-18.00", "06.00-15.00"]


def main() -> None:
    with TOKO.open(encoding="utf-8-sig", newline="") as file:
        shops = list(csv.DictReader(file))
    rows = []
    for index, shop in enumerate(shops, start=1):
        shop_id = shop["id_toko"]
        rows.append({
            "id_toko": shop_id,
            "nama_toko": shop["nama_toko"],
            # 0812-0000-xxxx: obviously reserved for this demo, never a real number.
            "kontak_wa": f"0812-0000-{index:04d}",
            "telepon": f"(0274) 0000{index:03d}",
            "email": f"{shop_id.lower()}@contoh-sintetis.id",
            "jam_operasional": HOURS[index % len(HOURS)],
            "catatan": "Kontak fiktif untuk demo RAG; bukan kontak supplier Sultaf.",
            "label_data": "synthetic_demo",
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic supplier contacts to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
