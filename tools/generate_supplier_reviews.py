"""Generate a small synthetic supplier-review corpus for the aspect prototype.

The corpus is invented for development and demo only. It is not a sample of
real Sultaf procurement feedback and must never be presented as one. Run from
the repository root:

    python tools/generate_supplier_reviews.py

The handwritten gold set (`gold_ulasan.csv`) is separate and is used only to
check that the lexicon behaves sensibly; it is not an independent benchmark.
"""

import csv
import random
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOKO = ROOT / "data_science/handoff/paket_ai_engineer/02_toko_harga/toko.csv"
OUT = ROOT / "data_science/ulasan_supplier/ulasan_supplier.csv"
SEED = 20261207

BAHAN = ["cabai", "bawang merah", "kapulaga", "beras basmati", "minyak samin",
         "daging kambing", "telur", "santan", "kunyit", "ketumbar"]

TEMPLATES = {
    ("harga", 1): [
        "Harga {bahan} di {toko} murah dan wajar dibanding toko lain.",
        "Biaya belanja di {toko} masih terjangkau untuk dapur kami.",
        "Harga di {toko} hemat, cocok untuk belanja mingguan.",
    ],
    ("harga", -1): [
        "Harga di {toko} terasa mahal dan sering naik tanpa pemberitahuan.",
        "Ongkos belanja di {toko} mencekik saat akhir bulan.",
        "Harga {bahan} di {toko} fluktuatif dan cenderung tinggi.",
    ],
    ("kualitas", 1): [
        "Kualitas {bahan} dari {toko} segar dan bersih.",
        "Mutu bahan di {toko} konsisten, jarang ada yang cacat.",
        "Barang yang dikirim {toko} bagus dan layak dipakai.",
    ],
    ("kualitas", -1): [
        "Kualitas bahan di {toko} kurang konsisten, kadang ada yang busuk.",
        "Bawang dari {toko} sering layu dan berbau.",
        "Kondisi barang dari {toko} jelek, beberapa rusak saat diterima.",
    ],
    ("pengiriman", 1): [
        "Pengiriman dari {toko} cepat dan tepat waktu.",
        "Pesanan dikirim pagi, pasokan datang sesuai jadwal.",
        "Antar pesanan dari {toko} lancar dan tidak pernah molor.",
    ],
    ("pengiriman", -1): [
        "Pengiriman sering terlambat dan molor dari jadwal.",
        "Pasokan dari {toko} telat dua hari, dapur sempat kosong.",
        "Antar pesanan lambat saat jam sibuk.",
    ],
    ("pelayanan", 1): [
        "Pelayanan admin {toko} ramah dan responsif.",
        "Respon dari {toko} cepat tanggap saat kami tanya stok.",
        "Komunikasi dengan {toko} sopan dan membantu.",
    ],
    ("pelayanan", -1): [
        "Pelayanan di {toko} lambat dan kurang ramah.",
        "Admin {toko} sulit dihubungi dan tidak responsif.",
        "Komunikasi dengan {toko} kasar saat kami komplain.",
    ],
    ("kelengkapan", 1): [
        "Pilihan bahan di {toko} lengkap dan selalu tersedia.",
        "Stok di {toko} lengkap, hampir semua kebutuhan ada.",
        "Variasi barang di {toko} banyak pilihan.",
    ],
    ("kelengkapan", -1): [
        "Stok di {toko} sering kosong dan tidak lengkap.",
        "Persediaan di {toko} terbatas, beberapa bahan tidak tersedia.",
        "Pilihan bahan di {toko} kurang lengkap.",
    ],
}

FILLER_PREFIX = ["", "Sudah langganan setahun. ", "Menurut staf dapur kami, ", "Catatan dari koki: "]
FILLER_SUFFIX = ["", " Semoga makin baik.", " Perlu ditinjau ulang.", " Itu catatan kami."]


def main() -> None:
    with TOKO.open(encoding="utf-8-sig", newline="") as file:
        shops = list(csv.DictReader(file))
    rng = random.Random(SEED)
    rows = []
    counter = 0
    for shop in shops:
        shop_id = shop["id_toko"]
        name = shop["nama_toko"]
        # Give every shop a deterministic profile so rankings differ.
        profile = {aspect: (1 if rng.random() > 0.45 else -1) for aspect, _ in TEMPLATES}
        for _ in range(10):
            aspect = rng.choice(sorted(profile))
            polarity = profile[aspect]
            template = rng.choice(TEMPLATES[(aspect, polarity)])
            text = (rng.choice(FILLER_PREFIX)
                    + template.format(bahan=rng.choice(BAHAN), toko=name)
                    + rng.choice(FILLER_SUFFIX))
            counter += 1
            rows.append({
                "id_ulasan": f"U{counter:04d}",
                "id_toko": shop_id,
                "nama_toko": name,
                "teks": text,
                "aspek_utama": aspect,
                "sentimen_utama": "positif" if polarity > 0 else "negatif",
                "label_data": "synthetic_demo",
            })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic reviews for {len(shops)} suppliers to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
