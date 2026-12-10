"""Compute ROC-AUC (one-vs-rest) for the two intent baselines on the frozen split.

    python tools/evaluate_intent_roc.py

Reads the existing split (`models/intent/split.csv`) so the numbers stay
comparable with `docs/sprint2-intent-report.md`. Data is synthetic.
"""

import csv
import json
import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.calibration import CalibratedClassifierCV
from sklearn.svm import LinearSVC


ROOT = Path(__file__).resolve().parents[1]
SPLIT = ROOT / "models/intent/split.csv"
OUT = ROOT / "docs/intent-roc.json"


def main() -> None:
    with SPLIT.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    train = [row for row in rows if row["split"] == "train"]
    test = [row for row in rows if row["split"] == "test"]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    x_train = vectorizer.fit_transform([row["text"] for row in train])
    x_test = vectorizer.transform([row["text"] for row in test])
    y_train = [row["label"] for row in train]
    y_test = [row["label"] for row in test]
    classes = sorted(set(y_train))

    report = {"dataset": "intent_split_frozen_v1", "label_data": "synthetic_demo",
              "test_rows": len(test), "classes": classes,
              "caveat": ("Split sintetis yang sudah dipakai pengembangan; ROC-AUC ini "
                         "melengkapi metrik di sprint2-intent-report, bukan holdout baru.")}
    models = {}
    logistic = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=2026)
    logistic.fit(x_train, y_train)
    models["logistic_regression"] = round(float(roc_auc_score(
        y_test, logistic.predict_proba(x_test), multi_class="ovr", average="macro", labels=classes)), 4)

    svm = CalibratedClassifierCV(LinearSVC(class_weight="balanced", random_state=2026), cv=3)
    svm.fit(x_train, y_train)
    models["linear_svm"] = round(float(roc_auc_score(
        y_test, svm.predict_proba(x_test), multi_class="ovr", average="macro", labels=classes)), 4)

    report["roc_auc_ovr_macro"] = models
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Test rows: {len(test)} | classes: {classes}")
    for name, value in models.items():
        print(f"  ROC-AUC OvR macro {name}: {value}")
    print(f"Written to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
