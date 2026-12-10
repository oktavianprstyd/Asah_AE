"""Ten synthetic retrieval checks; tests sources, not LLM answer quality."""

import json
from pathlib import Path

from ai_service.rag import retrieve


ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("spesifikasi beras basmati", "bahan:B001"),
    ("alias kapulaga hijau", "bahan:B006"),
    ("bahan minyak samin", "bahan:B022"),
    ("resep nasi kebuli kambing", "resep:R001"),
    ("komposisi nasi mandhi ayam", "resep:R002"),
    ("resep roti maryam", "resep:R011"),
    ("resep falafel", "resep:R008"),
    ("alamat Pasar Beringharjo", "toko:T01"),
    ("alamat Pasar Kranggan", "toko:T02"),
    ("harga beras basmati di Pasar Beringharjo", "penawaran:T01:B001"),
]


def main():
    rows = []
    for question, expected in CASES:
        hits = retrieve(question, limit=5)
        ids = [hit["source_id"] for hit in hits]
        rows.append({"question": question, "expected_source_id": expected,
                     "top1": ids[0] if ids else None, "top5": ids,
                     "hit_at_5": expected in ids})
    output = ROOT / "docs/rag-retrieval-evaluation.json"
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Recall@5: {sum(row['hit_at_5'] for row in rows)}/{len(rows)}")
    print("Misses:", [row["question"] for row in rows if not row["hit_at_5"]])


if __name__ == "__main__":
    main()
