"""Train the two-class sentiment model on the synthetic supplier reviews.

Split is grouped by shop (`id_toko`) so the test set never shares a shop with
training, which avoids template leakage. Data is synthetic; report it as a
pipeline check, not as sentiment accuracy on real Sultaf reviews.

    python tools/train_sentiment.py
"""

import csv
import json
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.pipeline import Pipeline


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data_science/ulasan_supplier/ulasan_supplier.csv"
MODEL = ROOT / "models/sentiment/sentiment.joblib"
REPORT = ROOT / "docs/sentiment-report.json"
SEED = 20261209


def main() -> None:
    with DATA.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    shops = sorted({row["id_toko"] for row in rows})
    test_shops = {shop for index, shop in enumerate(shops) if index % 5 == 0}
    train = [row for row in rows if row["id_toko"] not in test_shops]
    test = [row for row in rows if row["id_toko"] in test_shops]
    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
        ("model", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED)),
    ])
    pipeline.fit([row["teks"] for row in train], [row["sentimen_utama"] for row in train])
    predictions = pipeline.predict([row["teks"] for row in test])
    labels = [row["sentimen_utama"] for row in test]
    metrics = classification_report(labels, predictions, output_dict=True, zero_division=0)
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODEL)
    report = {
        "dataset": "ulasan_supplier_synthetic_v1",
        "label_data": "synthetic_demo",
        "caveat": ("Ulasan sintetis; split dikelompokkan per toko agar tidak bocor template. "
                   "Bukan bukti performa pada ulasan pelanggan Sultaf yang nyata."),
        "split": {"train_rows": len(train), "test_rows": len(test),
                  "test_shops": sorted(test_shops), "train_shops": sorted(set(shops) - test_shops)},
        "model": "tfidf_word_1_2 + logistic_regression",
        "accuracy": round(accuracy_score(labels, predictions), 4),
        "classification": {label: {key: round(value, 4) for key, value in stats.items()}
                           for label, stats in metrics.items() if isinstance(stats, dict)},
        "confusion_matrix": confusion_matrix(labels, predictions, labels=sorted(set(labels))).tolist(),
        "labels": sorted(set(labels)),
    }
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved model to {MODEL.relative_to(ROOT)}")
    print(f"Accuracy {report['accuracy']:.3f} on {len(test)} test rows ({sorted(test_shops)})")
    for label in ("negative", "positive"):
        stats = report["classification"].get(label, {})
        print(f"  {label}: P={stats.get('precision')} R={stats.get('recall')} F1={stats.get('f1-score')}")


if __name__ == "__main__":
    main()
