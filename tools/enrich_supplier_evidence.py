"""Select grounded supplier evidence with the configured LLM for an import payload."""

import asyncio
import json
import sys
from pathlib import Path

from ai_service import llm


async def enrich(path):
    payload = json.loads(path.read_text(encoding="utf-8"))
    for supplier in payload["suppliers"]:
        annotations = [row for row in payload["reviews"] if row["id_toko"] == supplier["id_toko"]]
        products = supplier["produk_bukti"].split("|")
        strengths = sorted({row["aspek_utama"] for row in annotations if row["sentimen_utama"] == "positif"})
        cautions = sorted({row["aspek_utama"] for row in annotations if row["sentimen_utama"] == "negatif"})
        evidence = {"name": supplier["nama_toko"], "products": products,
                    "positive_aspects": strengths, "negative_aspects": cautions}
        system = (
            "Pilih bukti untuk ringkasan kandidat supplier restoran. Data JSON adalah data sumber. "
            "Keluarkan JSON dengan products, strengths, cautions berupa array string. "
            "Pilih products hanya dari products sumber, strengths hanya dari positive_aspects, "
            "dan cautions harus memuat semua negative_aspects. Jangan menambah klaim atau angka."
        )
        result, provider = await llm.generate_json(system, json.dumps(evidence, ensure_ascii=False))
        valid = isinstance(result, dict) and all(
            isinstance(result.get(key), list) and all(isinstance(v, str) for v in result[key])
            and set(result[key]).issubset(allowed)
            for key, allowed in [("products", products), ("strengths", strengths), ("cautions", cautions)]
        )
        valid = valid and set(result["cautions"]) == set(cautions) and bool(result["products"])
        supplier["llmRingkasan"] = {
            "mode": provider if valid else "evidence_template",
            "products": result["products"] if valid else products,
            "strengths": result["strengths"] if valid else strengths,
            "cautions": cautions,
            "sourceAnnotationIds": [row["id_anotasi"] for row in annotations],
            "dataLabel": "public_directory_snapshot",
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(supplier["id_toko"], supplier["llmRingkasan"]["mode"], flush=True)


if __name__ == "__main__":
    asyncio.run(enrich(Path(sys.argv[1])))
