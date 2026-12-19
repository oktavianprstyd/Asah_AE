"""Compare intent candidates on training folds; evaluate once on unchanged test sets."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.svm import LinearSVC

from tools.train_intent import ROOT, SEED, template_group

MODELS = ROOT / "models/intent"
DS = ROOT / "data_science/handoff/paket_ai_engineer/03_intent/usulan_urgent_stockout_v2"
REGRESSION = ROOT / "data_science/nlp/intent_supplier_regression.csv"
LABELS = ["general_faq", "inventory_status", "out_of_scope", "procurement_request", "supplier_inquiry", "urgent_stockout"]
ITEMS = ("garam", "bawang putih", "cabai merah", "daging sapi", "beras putih", "susu")
CONTRAST = {
    "supplier_inquiry": (
        "boleh minta daftar supplier {item}",
        "di mana saya bisa membeli {item} dari grosir",
        "rekomendasikan pemasok {item} yang punya layanan antar",
        "penjual {item} di jogja ada yang bisa kirim hari ini",
        "toko langganan tidak jual {item}, ada pemasok lain",
        "supplier {item} mana yang stoknya belum kosong",
        "saya butuh nomor kontak toko yang menjual {item}",
        "coba temukan toko untuk {item}, sekalian bandingkan penawarannya",
        "alternate supplier for {item} with stock available",
        "where can the kitchen source {item} locally",
    ),
    "inventory_status": (
        "semua persediaan {item} yang masih tercatat berapa",
        "tolong tampilkan saldo stok internal {item}",
        "ada berapa unit {item} yang tersisa di gudang",
        "remaining quantity of {item} in our kitchen inventory",
        "tampilkan barang di bawah batas minimum stok",
    ),
    "procurement_request": (
        "buatkan draft pemesanan {item} sebanyak 6 kg",
        "catat {item} 250 gram untuk daftar belanja selanjutnya",
        "tolong susun draft pembelian {item} 3 kg buat pekan depan",
        "add 2 kg of {item} to the draft shopping list",
    ),
    "general_faq": (
        "boleh jelaskan cara menakar {item} untuk masak",
        "apakah {item} harus digiling dulu menurut resep",
        "bagaimana aturan rotasi penyimpanan untuk {item}",
        "apa alternatif {item} dalam resep kalau beda varian",
    ),
}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def augmentation():
    urgent = [
        (row["text"], row["intent_ae_usulan"])
        for row in read(DS / "urgent_stockout_tambahan_v2.csv")
        # A bare stockout without urgency, impact, or a requested intervention is ambiguous.
        if not row["keluarga"].startswith("K15")
    ]
    contrast = [(pattern.format(item=item), label) for label, patterns in CONTRAST.items()
                for pattern in patterns for item in ITEMS]
    return urgent + contrast


def pipeline(config):
    word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    if config == "word_char":
        word = FeatureUnion([
            ("word", word),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=2)),
        ], transformer_weights={"word": 1.0, "char": 0.65})
    return make_pipeline(word, LinearSVC(class_weight="balanced", random_state=SEED))


def score(model, examples):
    texts, truth = map(list, zip(*examples))
    predicted = model.predict(texts)
    present = [label for label in LABELS if label in set(truth)]
    return {
        "accuracy": accuracy_score(truth, predicted),
        "macro_f1": f1_score(truth, predicted, labels=present, average="macro", zero_division=0),
        "classes_absent": sorted(set(LABELS) - set(present)),
        "per_class": classification_report(truth, predicted, labels=LABELS, output_dict=True, zero_division=0),
        "confusion": confusion_matrix(truth, predicted, labels=LABELS).tolist(),
        "supplier_as_urgent": sum(a == "supplier_inquiry" and b == "urgent_stockout" for a, b in zip(truth, predicted)),
        "cases": [dict(text=text, expected=expected, predicted=label)
                  for text, expected, label in zip(texts, truth, predicted)],
    }


def evaluate(output, report_path):
    split = read(MODELS / "split.csv")
    train = [(row["text"], row["label"]) for row in split if row["split"] == "train"]
    holdout = [(row["text"], row["label"]) for row in split if row["split"] == "test"]
    challenge_rows = read(DS / "urgent_stockout_tantangan_beku.csv")
    regression = [(row["text"], row["label"]) for row in read(REGRESSION)]
    extra = augmentation()
    training_keys = {template_group(text) for text, _ in train + extra}
    excluded_challenge = [row["row_id"] for row in challenge_rows if template_group(row["text"]) in training_keys]
    challenge = [(row["text"], row["intent_ae_usulan"]) for row in challenge_rows
                 if row["row_id"] not in excluded_challenge]
    for name, split_examples in (("holdout", holdout), ("ds_challenge", challenge), ("regression", regression)):
        overlap = training_keys & {template_group(text) for text, _ in split_examples}
        if overlap:
            raise ValueError(f"{name}: training/evaluation template overlap ({len(overlap)})")
    groups = [template_group(text) for text, _ in train]
    labels = [label for _, label in train]
    folds = list(StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=SEED).split(train, labels, groups))
    validation = {}
    for config in ("word", "word_char"):
        scores = []
        for fit, check in folds:
            held_groups = {groups[index] for index in check}
            training = [train[i] for i in fit] + [(text, label) for text, label in extra if template_group(text) not in held_groups]
            model = pipeline(config).fit(*map(list, zip(*training)))
            scores.append(score(model, [train[i] for i in check])["macro_f1"])
        validation[config] = {"fold_macro_f1": scores, "mean_macro_f1": float(np.mean(scores))}
    selected = max(validation, key=lambda config: validation[config]["mean_macro_f1"])
    after = pipeline(selected).fit(*map(list, zip(*(train + extra))))
    before_file = MODELS / "linear_svm.joblib"
    before = joblib.load(before_file)
    joblib.dump(after, output, compress=3)
    datasets = {"holdout": holdout, "ds_challenge": challenge, "regression": regression}
    report = {
        "selection": "3 grouped validation folds inside the archived training split; no test-set tuning",
        "training_count": len(train), "added_count": len(extra), "added_by_label": dict(Counter(label for _, label in extra)),
        "validation": validation, "selected": selected, "labels": LABELS,
        "ds_challenge_excluded_training_template_overlap": excluded_challenge,
        "before_sha256": hashlib.sha256(before_file.read_bytes()).hexdigest(),
        "after_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "test_sets": {name: {"before": score(before,data), "after": score(after,data)} for name,data in datasets.items()},
        "caveat": "All examples are synthetic or authored regression probes; DS urgent train and challenge share an author.",
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("selected:", selected, "training:", len(train), "+", len(extra))
    for name, results in report["test_sets"].items():
        print(name, {version: (round(r["macro_f1"], 3),r["supplier_as_urgent"]) for version,r in results.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=MODELS / "linear_svm_routing_v2.joblib")
    parser.add_argument("--report", type=Path, default=ROOT / "docs/intent-repair-evaluation.json")
    args = parser.parse_args()
    evaluate(args.model, args.report)
