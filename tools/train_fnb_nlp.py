"""Train separate F&B review sentiment and aspect-presence baselines."""

import argparse
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

import joblib
import numpy as np
from sklearn import __version__ as sklearn_version
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold, LeaveOneGroupOut
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import MultiLabelBinarizer
from sklearn.svm import LinearSVC

from ai_service import redaction, sentiment as current_sentiment


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".local_data/fnb-reviews"
REPORT = ROOT / "docs/fnb-nlp-evaluation.json"
SENTIMENT_LABELS = ("negative", "positive")
ASPECTS = {"FOOD": "kualitas", "PRICE": "harga", "SERVICE": "pelayanan"}
SOURCES = {
    "sentiment": {
        "catalog": "https://zenodo.org/records/19238471",
        "url": "https://zenodo.org/records/19238471/files/Reviews_all_outlets_200.csv?download=1",
        "file": "Reviews_all_outlets_200.csv",
        "sha256": "334b55bd60b3e55c7a5609ff3479717fdf770080e7fe017b1ea7150cd9bf83b7",
        "license": "CC BY 4.0 as listed by Zenodo",
    },
    "aspects": {
        "catalog": "https://doi.org/10.34820/FK2/UVHF0F",
        "url": "https://dataverse.telkomuniversity.ac.id/api/access/datafile/4189",
        "file": "restaurant_absa_telkom.tab",
        "sha256": "32177dca0d844f8d8a76f5013fa78229b13c3da6e855a4a19211d6d1160a9d2f",
        "license": "CC0 as listed by Dataverse",
    },
}


def source_file(kind, download):
    info = SOURCES[kind]
    path = CACHE / info["file"]
    if not path.exists() and download:
        request = Request(info["url"], headers={"User-Agent": "Asah-AE/1.0"})
        with urlopen(request, timeout=30) as response:
            source = response.read(3_000_000)
        verify_source(kind, source)
        path.write_bytes(source)
    if not path.exists():
        raise SystemExit(f"{path.name} belum tersedia. Tambahkan --download untuk mengambil sumber.")
    verify_source(kind, path.read_bytes())
    return path


def verify_source(kind, source):
    if hashlib.sha256(source).hexdigest() != SOURCES[kind]["sha256"]:
        raise ValueError(f"Checksum sumber {kind} tidak cocok.")


def normalized_review(text):
    value = redaction.redact(unicodedata.normalize("NFKC", text).casefold())
    value = re.sub(r"https?://\S+|\[kontak hanya lewat data terstruktur\]", " ", value)
    return " ".join(value.split())


def records(path, delimiter=","):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file, delimiter=delimiter))


def load_sentiment(path):
    """Use stars as weak labels and remove duplicate texts before outlet holdout."""
    rows = records(path)
    counts = Counter(row["review_rating"] for row in rows)
    by_text = defaultdict(set)
    for row in rows:
        stars = int(row["review_rating"])
        text = normalized_review(row["review_text"])
        if stars != 3 and sum(character.isalpha() for character in text) >= 3:
            by_text[text].add((row["name"], "positive" if stars >= 4 else "negative"))
    samples = [(text, *next(iter(values))) for text, values in sorted(by_text.items()) if len(values) == 1]
    totals = Counter(label for _, _, label in samples)
    return samples, {"raw_rows": len(rows), "raw_ratings": dict(sorted(counts.items())),
                     "usable_rows": len(samples), "label_distribution": dict(totals)}


def load_aspects(path):
    """Reconstruct each Dataverse text, then project BIO tags to three aspect labels."""
    grouped = defaultdict(list)
    for item in records(path, delimiter="\t"):
        grouped[item["Kalimat #"]].append(item)
    by_text = defaultdict(set)
    for values in grouped.values():
        text = normalized_review(" ".join(row["Word"] for row in values))
        categories = {row["Tag"].partition("-")[2] for row in values}
        if text:
            by_text[text].add(tuple(sorted(ASPECTS[k] for k in categories & ASPECTS.keys())))
    samples = [(text, next(iter(labels))) for text, labels in sorted(by_text.items()) if len(labels) == 1]
    counts = Counter(label for _, labels in samples for label in labels)
    return samples, {"source_text_ids": len(grouped), "usable_rows": len(samples),
                     "per_aspect": dict(counts)}


def candidates(multilabel=False):
    balanced = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42)
    svm = LinearSVC(class_weight="balanced", random_state=42)
    if multilabel:
        balanced, svm = OneVsRestClassifier(balanced), OneVsRestClassifier(svm)
    return {
        "word_tfidf_logreg": make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True), balanced),
        "char_tfidf_svm": make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True), svm),
    }


def score(truth, predicted, *, multilabel=False):
    labels = tuple(sorted(ASPECTS.values())) if multilabel else SENTIMENT_LABELS
    options = {"target_names": labels, "output_dict": True, "zero_division": 0}
    if not multilabel:
        if (set(truth) | set(predicted)) - set(SENTIMENT_LABELS):
            raise ValueError("Unexpected sentiment label during scoring.")
        options["labels"] = SENTIMENT_LABELS
    report = classification_report(truth, predicted, **options)
    result = {
        "macro_f1": round(f1_score(truth, predicted, average="macro", zero_division=0,
                                   labels=None if multilabel else SENTIMENT_LABELS), 4),
        "per_class": {name: {key: round(value, 4) for key, value in report[name].items()} for name in labels},
    }
    if not multilabel:
        result["confusion_matrix_labels"] = list(labels)
        result["confusion_matrix"] = confusion_matrix(truth, predicted, labels=labels).tolist()
    return result


def compare(texts, labels, groups, splitter, *, multilabel=False):
    models = candidates(multilabel)
    if not multilabel:
        models["majority"] = DummyClassifier(strategy="most_frequent")
    measurements = {}
    splits = list(splitter.split(texts, labels, groups))
    for name, model in models.items():
        predictions = np.empty_like(labels)
        covered = set()
        for train, test in splits:
            assert not set(groups[train]) & set(groups[test])
            assert not covered.intersection(test)
            covered.update(test)
            model.fit(texts[train], labels[train])
            predictions[test] = model.predict(texts[test])
        assert len(covered) == len(labels)
        measurements[name] = score(labels, predictions, multilabel=multilabel)
    best = max((name for name in models if name != "majority"), key=lambda name: measurements[name]["macro_f1"])
    return best, models[best].fit(texts, labels), measurements


def jogja_checks(local_rows, sentiment, aspect, binarizer):
    label_map = {"negatif": "negative", "positif": "positive"}
    texts = [normalized_review(row["teks_anotasi"]) for row in local_rows]
    labels = [label_map[row["sentimen_utama"]] for row in local_rows]
    demo_predictions = [current_sentiment.analyze(text)["label"] for text in texts]
    supported = [(text, row["aspek_utama"]) for text, row in zip(texts, local_rows)
                 if row["aspek_utama"] in binarizer.classes_]
    aspect_texts, expected = zip(*supported)
    return {
        "annotation_rows": len(local_rows),
        "reviews": len({(row["id_toko"], row["url_sumber"], row["ref_ulasan"]) for row in local_rows}),
        "suppliers": len({row["id_toko"] for row in local_rows}),
        "sentiment_distribution": dict(Counter(labels)),
        "note": "Evaluation only on paraphrased supplier annotations. Whole-review sentiment is compared to aspect-clause polarity.",
        "sentiment_fnb": score(labels, sentiment.predict(texts)),
        "sentiment_synthetic_baseline": score(labels, demo_predictions),
        "aspect_rows_supported": len(supported),
        "aspect_distribution": dict(Counter(row["aspek_utama"] for row in local_rows)),
        "aspects_fnb": score(binarizer.transform([(label,) for label in expected]),
                             aspect.predict(aspect_texts), multilabel=True),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    sentiment, sentiment_details = load_sentiment(source_file("sentiment", args.download))
    texts, outlets, labels = map(np.array, zip(*sentiment))
    sentiment_name, sentiment_model, sentiment_results = compare(texts, labels, outlets, LeaveOneGroupOut())

    aspects, aspect_details = load_aspects(source_file("aspects", args.download))
    texts, labels = zip(*aspects)
    texts = np.array(texts)
    binarizer = MultiLabelBinarizer(classes=tuple(sorted(ASPECTS.values())))
    target = binarizer.fit_transform(labels)
    groups = np.array(["".join(character for character in text if character.isalnum()) for text in texts])
    aspect_name, aspect_model, aspect_results = compare(texts, target, groups, GroupKFold(5), multilabel=True)

    report = {
        "sources": SOURCES, "scikit_learn_version": sklearn_version,
        "fnb_sentiment": {**sentiment_details, "holdout": "leave-one-outlet-out", "outlets": len(set(outlets)),
                          "selected": sentiment_name, "models": sentiment_results},
        "fnb_aspects": {**aspect_details, "holdout": "five folds grouped by normalized text",
                        "selected": aspect_name, "models": aspect_results},
        "jogja_transfer": jogja_checks(records(ROOT / "data_science/supplier_jogja/review_aspects.csv"),
                                       sentiment_model, aspect_model, binarizer),
    }
    joblib.dump(sentiment_model, CACHE / "fnb_sentiment.joblib")
    joblib.dump({"model": aspect_model, "labels": list(binarizer.classes_)}, CACHE / "fnb_aspects.joblib")
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for key in ("fnb_sentiment", "fnb_aspects"):
        group = report[key]
        print(key, group["usable_rows"], {name: entry["macro_f1"] for name, entry in group["models"].items()})
    transfer = report["jogja_transfer"]
    print("Jogja Macro F1:", {key: transfer[key]["macro_f1"] for key in
                              ("sentiment_fnb", "sentiment_synthetic_baseline", "aspects_fnb")})


if __name__ == "__main__":
    main()
