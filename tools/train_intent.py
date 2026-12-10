"""Train reproducible synthetic intent baselines with template-group holdout."""

import csv
import json
import re
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC


ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "docs/intent-labels-oktavian-proposal.csv"
OUT = ROOT / "models/intent"
SEED = 42

URGENT_TEMPLATES = [
    "stok {item} di dapur habis, pesanan besok harus jalan; cari pengganti sekarang",
    "{item} tinggal nol di dapur, tolong prioritaskan belanja hari ini",
    "darurat, {item} untuk menu malam ini habis; segera carikan toko yang tersedia",
    "bahan {item} kosong di gudang dan pesanan masuk, perlu restock secepatnya",
    "kehabisan {item} di resto, masakan tertunda; bantu cari sumber alternatif sekarang",
    "stok internal {item} kritis, cuma cukup satu porsi; butuh pembelian mendesak",
    "chef lapor {item} habis di dapur, tandai urgent dan siapkan pembelian",
    "{item} tidak ada lagi untuk pesanan hari ini, cari supplier cadangan segera",
]
URGENT_ITEMS = [
    "beras basmati", "kapulaga hijau", "minyak samin", "daging kambing",
    "saffron", "bawang bombay", "ayam", "jintan", "tepung terigu", "telur",
]


def load_rows():
    with LABELS.open(encoding="utf-8-sig", newline="") as file:
        source = list(csv.DictReader(file))
    rows = [{"id": row["row_id"], "text": row["text"],
             "label": row["intent_ae_usulan"] or "out_of_scope", "origin": "ds_synthetic"}
            for row in source]
    for template_id, template in enumerate(URGENT_TEMPLATES, 1):
        for item_id, item in enumerate(URGENT_ITEMS, 1):
            rows.append({"id": f"U{template_id:02d}-{item_id:02d}",
                         "text": template.format(item=item), "label": "urgent_stockout",
                         "origin": "ae_generated_synthetic"})
    return rows


def template_group(text):
    """Mask variable slots, preserving wording so sister templates stay together."""
    value = text.casefold()
    value = re.sub(r"\d+(?:[.,]\d+)?", "<num>", value)
    value = re.sub(r"\b(?:beras basmati|kapulaga hijau|minyak samin|daging kambing|saffron|bawang bombay|ayam|jintan|tepung terigu|telur)\b", "<item>", value)
    value = re.sub(r"[^\w<>]+", " ", value)
    return " ".join(value.split())


def main():
    rows = load_rows()
    texts = [row["text"] for row in rows]
    labels = [row["label"] for row in rows]
    groups = [template_group(row["text"]) for row in rows]
    # Keep both sides populated for every class, especially the 8 urgent templates.
    train_idx = []
    test_idx = []
    for label in sorted(set(labels)):
        idx = np.array([i for i, item in enumerate(labels) if item == label])
        train_rel, test_rel = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(idx, groups=np.array(groups)[idx]))
        train_idx.extend(idx[train_rel].tolist())
        test_idx.extend(idx[test_rel].tolist())
    assert not set(np.array(groups)[train_idx]) & set(np.array(groups)[test_idx])
    X_train = [texts[i] for i in train_idx]
    y_train = [labels[i] for i in train_idx]
    X_test = [texts[i] for i in test_idx]
    y_test = [labels[i] for i in test_idx]
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "split.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["id", "text", "label", "origin", "group", "split"])
        writer.writeheader()
        for i, row in enumerate(rows):
            writer.writerow({**row, "group": groups[i], "split": "test" if i in set(test_idx) else "train"})
    results = {}
    predictions = {}
    for name, classifier in {
        "logistic_regression": LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED),
        "linear_svm": LinearSVC(class_weight="balanced", random_state=SEED),
    }.items():
        model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True), classifier)
        start = time.perf_counter()
        model.fit(X_train, y_train)
        fit_seconds = time.perf_counter() - start
        start = time.perf_counter()
        pred = model.predict(X_test)
        predict_ms_per_text = (time.perf_counter() - start) * 1000 / len(X_test)
        predictions[name] = pred.tolist()
        path = OUT / f"{name}.joblib"
        joblib.dump(model, path)
        classes = sorted(set(labels))
        results[name] = {
            "macro_f1": f1_score(y_test, pred, average="macro"),
            "classification_report": classification_report(y_test, pred, labels=classes, output_dict=True, zero_division=0),
            "confusion_matrix": confusion_matrix(y_test, pred, labels=classes).tolist(),
            "classes": classes, "fit_seconds": fit_seconds,
            "predict_ms_per_text": predict_ms_per_text, "model_bytes": path.stat().st_size,
        }
    winner = max(results, key=lambda key: results[key]["macro_f1"])
    report = {"dataset": "synthetic only", "seed": SEED, "split_strategy": "stratified per label, GroupShuffleSplit on normalized template",
              "train_count": len(train_idx), "test_count": len(test_idx),
              "train_labels": dict(Counter(y_train)), "test_labels": dict(Counter(y_test)),
              "group_overlap": 0, "models": results, "selected_model": winner,
              "limitations": ["Urgent examples are hand-written synthetic templates.",
                              "Other classes come from DS synthetic templates.",
                              "Group key masks numbers and selected ingredient names but may miss other shared templates.",
                              "No real Sultaf messages; scores do not estimate field performance."]}
    (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (OUT / "predictions.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "text", "true_label", "logistic_regression", "linear_svm"])
        for j, i in enumerate(test_idx):
            writer.writerow([rows[i]["id"], texts[i], labels[i], predictions["logistic_regression"][j], predictions["linear_svm"][j]])
    print(f"train={len(train_idx)} test={len(test_idx)} labels={dict(Counter(labels))}")
    for name, result in results.items():
        print(f"{name}: macro_f1={result['macro_f1']:.3f}, latency={result['predict_ms_per_text']:.3f}ms/text, size={result['model_bytes']}B")
    print("selected:", winner)


if __name__ == "__main__":
    main()
