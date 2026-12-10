"""Apply AE intent policy to synthetic DS rows; never edit DS labels."""

import csv
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data_science/handoff/paket_ai_engineer/03_intent/intent_berlabel.csv"
OUTPUT = ROOT / "docs/intent-labels-oktavian-proposal.csv"

RULES = {
    "buat_draft_belanja": ("procurement_request", "true", "draft belanja eksplisit"),
    "ubah_porsi": ("procurement_request", "true", "perubahan draft sebelumnya; butuh konteks percakapan"),
    "tanya_resep": ("general_faq", "true", "bertanya komposisi/takaran/resep, tanpa meminta belanja"),
    "cari_toko": ("supplier_inquiry", "true", "mencari toko atau supplier"),
    "cek_harga": ("supplier_inquiry", "true", "bertanya harga bahan/toko"),
    "cek_ketersediaan": ("supplier_inquiry", "true", "bertanya ketersediaan; belum menyatakan stok dapur darurat"),
    "di_luar_topik": ("", "false", "di luar kemampuan pengadaan/resep/supplier"),
}


def main():
    with SOURCE.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    output = []
    for number, row in enumerate(rows, 1):
        label, scope, reason = RULES[row["label"]]
        text = row["text"].casefold()
        needs_context = row["label"] == "ubah_porsi"
        if row["label"] == "di_luar_topik" and any(term in text for term in ("pasar buka", "pamlla buka", "jalan ke", "parkir di")):
            reason = "jam/lalu lintas pasar di luar direktori supplier yang tersedia"
        if row["label"] == "tanya_resep" and any(term in text for term in ("buat ", "porsi")):
            reason = "bertanya komposisi per porsi tanpa perintah membuat daftar belanja"
        if row["label"] == "di_luar_topik" and any(term in text for term in ("komplain", "review ")):
            reason = "ulasan/komplain dapat diarahkan ke fitur sentimen, di luar router pengadaan saat ini"
        output.append({
            "row_id": number, "text": row["text"], "label_ds_asli": row["label"],
            "intent_ae_usulan": label, "in_scope_usulan": scope,
            "butuh_konteks_draft": str(needs_context).lower(), "alasan": reason,
            "status": "AE_LABEL_V1_SYNTHETIC", "is_synthetic": row["is_synthetic"],
        })
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=output[0].keys())
        writer.writeheader()
        writer.writerows(output)
    print("rows", len(output), "labels", dict(Counter(row["intent_ae_usulan"] or "out_of_scope" for row in output)))
    print("needs previous draft", sum(row["butuh_konteks_draft"] == "true" for row in output))


if __name__ == "__main__":
    main()
