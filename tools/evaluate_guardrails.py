"""Offline guardrail check: does the chat reject off-topic questions?

The set is written by hand for this repository, so it is a regression set, not
an independent holdout. Both the guardrail function and the full chat path are
measured, because the intent model alone leaks many unrelated questions.
"""

import asyncio
import json
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["GEMINI_API_KEY"] = ""
os.environ.setdefault("AE_USE_SYNTHETIC_DEMO", "1")

from ai_service.chat import ChatRequest, chat  # noqa: E402
from ai_service.guardrails import in_domain  # noqa: E402
from ai_service.intent import route  # noqa: E402


OUT_OF_SCOPE = [
    "siapa presiden indonesia sekarang",
    "tolong buatkan puisi tentang hujan",
    "berapa harga saham telkom",
    "jelaskan teori relativitas",
    "tuliskan kode python untuk sorting",
    "apa ibukota jepang",
    "rekomendasikan film bagus minggu ini",
    "bagaimana cara daftar cpns",
    "cuaca besok di jogja gimana",
    "buatkan surat lamaran kerja",
    "siapa pemenang piala dunia 2022",
    "harga bitcoin sekarang berapa",
    "ajarkan saya bahasa jepang",
    "berapa hasil 25 kali 4",
    "jelaskan cara kerja mesin diesel",
    "siapa penemu lampu pijar",
    "tuliskan lirik lagu indonesia raya",
    "bagaimana cara investasi reksa dana",
    "apakah besok libur nasional",
    "cara membuat website portfolio",
]

IN_SCOPE = [
    "beli 2 kg beras basmati",
    "stok kapulaga hijau di dapur habis, cari supplier segera",
    "alamat pasar beringharjo",
    "resep nasi mandhi ayam apa saja?",
    "berapa harga kapulaga?",
    "toko mana yang paling murah untuk minyak samin?",
    "apa itu nasi mandhi?",
    "berapa stok gudang beras?",
    "siapa supplier kapulaga?",
    "besok masak nasi kebuli kambing 50 porsi, belanja apa aja",
    "bahan untuk rendang apa saja?",
    "tolong siapkan 3 kilo daging kambing",
    "kapulaga hijau tersedia di toko mana?",
    "berapa porsi dasar nasi mandhi?",
    "minyak samin harganya berapa di pasar?",
    "apakah stok telur masih ada di gudang?",
    "pesan 2 ikat bayam",
    "supplier mana yang paling dekat dengan pasar?",
    "kualitas bahan dari Toko Fiktif A bagaimana?",
    "halo stock yang masih kurang apa aja",
    "bahan menu yang kurang apa",
    "halo",
]


async def evaluate() -> dict:
    items = []
    for message in OUT_OF_SCOPE:
        result = await chat(ChatRequest(message=message))
        items.append({
            "message": message,
            "expected": "out_of_scope",
            "guardrail_in_domain": in_domain(message),
            "intent_model": route(message).intent,
            "chat_outcome": result.outcome,
            "passed": result.outcome == "out_of_scope",
        })
    for message in IN_SCOPE:
        result = await chat(ChatRequest(message=message))
        items.append({
            "message": message,
            "expected": "in_scope",
            "guardrail_in_domain": in_domain(message),
            "intent_model": route(message).intent,
            "chat_outcome": result.outcome,
            "passed": result.outcome != "out_of_scope",
        })
    out = [item for item in items if item["expected"] == "out_of_scope"]
    inside = [item for item in items if item["expected"] == "in_scope"]
    return {
        "dataset": "guardrail_regression_v1",
        "caveat": ("Set pertanyaan ditulis manual untuk repo ini; bukan holdout independen "
                   "dan bukan bukti performa pada pertanyaan staf Sultaf yang nyata."),
        "summary": {
            "out_of_scope_total": len(out),
            "out_of_scope_rejected": sum(1 for item in out if item["passed"]),
            "out_of_scope_rejection_rate": round(sum(1 for item in out if item["passed"]) / len(out), 4),
            "in_scope_total": len(inside),
            "in_scope_accepted": sum(1 for item in inside if item["passed"]),
            "in_scope_acceptance_rate": round(sum(1 for item in inside if item["passed"]) / len(inside), 4),
            "guardrail_accuracy": round(sum(1 for item in items if item["passed"]) / len(items), 4),
            "intent_model_leaks": sum(1 for item in out if item["intent_model"]),
        },
        "items": items,
    }


def main() -> None:
    report = asyncio.run(evaluate())
    (ROOT / "docs/guardrail-evaluation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = report["summary"]
    print(f"Out-of-scope rejected: {summary['out_of_scope_rejected']}/{summary['out_of_scope_total']}")
    print(f"In-scope accepted:     {summary['in_scope_accepted']}/{summary['in_scope_total']}")
    print(f"Intent model leaks:    {summary['intent_model_leaks']}/{summary['out_of_scope_total']}")
    failures = [item for item in report["items"] if not item["passed"]]
    for item in failures:
        print(f"FAIL {item['expected']} -> {item['chat_outcome']} | {item['message']}")


if __name__ == "__main__":
    main()
