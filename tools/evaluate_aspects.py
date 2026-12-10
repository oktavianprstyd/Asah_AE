"""Evaluate the supplier aspect model against a small handwritten set.

The gold file was written by hand for this repository but the lexicon was tuned
against it, so the score is a sanity check, not an independent benchmark. The
synthetic review corpus is invented; never report these numbers as Sultaf
supplier quality.
"""

import csv
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai_service.aspects import ASPECTS, assess_suppliers, analyze  # noqa: E402


GOLD = ROOT / "data_science/ulasan_supplier/gold_ulasan.csv"
OUT = ROOT / "docs/supplier-aspect-evaluation.json"


def predict(text: str, aspect: str) -> str:
    result = analyze(text).get(aspect)
    if not result:
        return "netral"
    if result["score"] > 0:
        return "positif"
    if result["score"] < 0:
        return "negatif"
    return "netral"


def f1(pairs: list[tuple[str, str]], target: str) -> float:
    tp = sum(1 for gold, pred in pairs if gold == target and pred == target)
    fp = sum(1 for gold, pred in pairs if gold != target and pred == target)
    fn = sum(1 for gold, pred in pairs if gold == target and pred != target)
    if tp == 0:
        return 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return round(2 * precision * recall / (precision + recall), 4)


def main() -> None:
    with GOLD.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    items, per_aspect = [], {aspect: {"total": 0, "correct": 0} for aspect in ASPECTS}
    pairs = []
    for row in rows:
        prediction = predict(row["teks"], row["aspek"])
        passed = prediction == row["sentimen"]
        pairs.append((row["sentimen"], prediction))
        per_aspect[row["aspek"]]["total"] += 1
        per_aspect[row["aspek"]]["correct"] += int(passed)
        items.append({
            "id": row["id_ulasan"], "teks": row["teks"], "aspek": row["aspek"],
            "harapan": row["sentimen"], "prediksi": prediction, "passed": passed,
        })
    correct = sum(1 for item in items if item["passed"])
    suppliers = assess_suppliers()
    report = {
        "dataset": "gold_ulasan_v1",
        "caveat": ("25 kalimat tulis tangan; lexicon disesuaikan dengan set ini, jadi ini uji "
                   "kewajaran, bukan benchmark independen. Korpus ulasan 160 baris sepenuhnya sintetis."),
        "summary": {
            "total": len(items),
            "correct": correct,
            "accuracy": round(correct / len(items), 4),
            "macro_f1": round((f1(pairs, "positif") + f1(pairs, "negatif")) / 2, 4),
            "per_aspect_accuracy": {
                aspect: round(value["correct"] / value["total"], 4) if value["total"] else None
                for aspect, value in per_aspect.items()
            },
        },
        "supplier_ranking": [
            {"id_toko": item["id_toko"], "nama_toko": item["nama_toko"],
             "composite": item["composite"], "label": item["label"],
             "review_count": item["review_count"]}
            for item in suppliers[:5]
        ],
        "items": items,
    }
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = report["summary"]
    print(f"Gold accuracy:   {summary['correct']}/{summary['total']} ({summary['accuracy']:.2%})")
    print(f"Macro F1:        {summary['macro_f1']}")
    print("Per aspect:      " + ", ".join(f"{k}={v}" for k, v in summary["per_aspect_accuracy"].items()))
    print("Top suppliers:   " + ", ".join(f"{item['nama_toko']} ({item['composite']})" for item in report["supplier_ranking"][:3]))
    misses = [item for item in items if not item["passed"]]
    for item in misses:
        print(f"MISS {item['id']} {item['aspek']} {item['harapan']} -> {item['prediksi']}")


if __name__ == "__main__":
    main()
