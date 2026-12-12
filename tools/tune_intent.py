"""Tune the optional local intent baseline using only the frozen training split."""

import csv
import json
from pathlib import Path

from sklearn.base import clone
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC


ROOT = Path(__file__).resolve().parents[1]


def main():
    with (ROOT / "models/intent/split.csv").open(encoding="utf-8-sig", newline="") as file:
        records = list(csv.DictReader(file))
    train = [row for row in records if row["split"] == "train"]
    test = [row for row in records if row["split"] == "test"]
    groups = [row["group"] for row in train]
    if set(groups) & {row["group"] for row in test}:
        raise ValueError("Split tidak valid: kelompok template muncul di train dan test.")
    X, y = [row["text"] for row in train], [row["label"] for row in train]
    X_test, y_test = [row["text"] for row in test], [row["label"] for row in test]
    labels = sorted(set(y))
    baseline = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
                             LinearSVC(class_weight="balanced", random_state=42))
    def macro_f1(model, texts, expected):
        return f1_score(expected, model.predict(texts), average="macro", labels=labels, zero_division=0)

    grid = GridSearchCV(
        clone(baseline),
        {"tfidfvectorizer__ngram_range": [(1, 1), (1, 2)], "linearsvc__C": [0.25, 1.0, 4.0]},
        scoring=macro_f1,
        cv=StratifiedGroupKFold(3, shuffle=True, random_state=42),
        error_score="raise",
    )
    grid.fit(X, y, groups=groups)
    baseline.fit(X, y)
    holdout = {}
    for label, model in (("baseline", baseline), ("tuned", grid.best_estimator_)):
        guesses = model.predict(X_test)
        holdout[label] = {
            "accuracy": round(accuracy_score(y_test, guesses), 4),
            "macro_f1": round(f1_score(y_test, guesses, average="macro", labels=labels, zero_division=0), 4),
            "urgent_stockout_recall": round(recall_score(
                y_test, guesses, labels=["urgent_stockout"], average="macro", zero_division=0,
            ), 4),
        }
    report = {
        "dataset": "synthetic_demo", "train_rows": len(train), "holdout_rows": len(test),
        "selection": "Training-only 3-fold StratifiedGroupKFold by template, scored with macro F1",
        "best_params": grid.best_params_,
        "training_cv": [
            {"params": params, "macro_f1": round(float(score), 4)}
            for params, score in zip(grid.cv_results_["params"], grid.cv_results_["mean_test_score"])
        ],
        "holdout": holdout,
        "runtime_model_changed": False,
    }
    (ROOT / "docs/intent-tuning-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    print(json.dumps({"best_params": report["best_params"], "holdout": holdout}))


if __name__ == "__main__":
    main()
