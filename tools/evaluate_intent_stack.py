"""Compare intent models on the same frozen, grouped synthetic holdout."""

import argparse
import csv
import hashlib
import json
import pickle
import re
import statistics
import time
from collections import Counter
from pathlib import Path

import numpy as np
import psutil
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from ai_service.demo_data import PACKAGE
from ai_service.normalize import normalize


ROOT = Path(__file__).resolve().parents[1]
SPLIT = ROOT / "models/intent/split.csv"
CHECKPOINT = "distilbert/distilbert-base-multilingual-cased"
REVISION = "45c032ab32cc946ad88a166f7cb282f58c753c2e"
TOKENS = re.compile(r"[\w]+(?:[.,]\d+)?", re.UNICODE)
FILLER = {"tolong", "dong", "ya", "nih", "deh", "sih", "mohon"}
PROTECTED = {"tidak", "jangan", "belum", "habis", "stok", "beli", "porsi", "kg", "g", "ml", "l", "ons"}
PROCESS = psutil.Process()


class IndonesianPreprocessor:
    def __init__(self):
        from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

        self.stemmer = StemmerFactory().create_stemmer()
        self.cache = {}
        self.protected = set(PROTECTED)
        with (PACKAGE / "01_katalog_resep/katalog_bahan.csv").open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                terms = row["nama_bahan"] + " " + row["alias_nama"]
                self.protected.update(TOKENS.findall(terms.casefold()))

    def __call__(self, text):
        words = []
        for word in TOKENS.findall(normalize(text)):
            if word in FILLER:
                continue
            if word in self.protected or not word.isalpha():
                words.append(word)
            else:
                if word not in self.cache:
                    self.cache[word] = self.stemmer.stem(word)
                words.append(self.cache[word])
        return " ".join(words)


def encoder():
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(4)
    params = {"revision": REVISION, "local_files_only": True}
    tokenizer = AutoTokenizer.from_pretrained(CHECKPOINT, **params)
    model = AutoModel.from_pretrained(CHECKPOINT, use_safetensors=True, **params).eval()

    def encode(texts):
        batches = []
        with torch.inference_mode():
            for start in range(0, len(texts), 24):
                batch = tokenizer(texts[start:start + 24], max_length=72, truncation=True,
                                  padding=True, return_tensors="pt")
                hidden = model(**batch).last_hidden_state
                mask = batch["attention_mask"].unsqueeze(-1)
                pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
                batches.append(torch.nn.functional.normalize(pooled, p=2, dim=1).numpy())
        return np.concatenate(batches)

    size = sum(param.numel() * param.element_size() for param in model.parameters())
    return encode, size


def evaluate(include_transformer=True):
    with SPLIT.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    train = [row for row in rows if row["split"] == "train"]
    test = [row for row in rows if row["split"] == "test"]
    assert not {row["group"] for row in train} & {row["group"] for row in test}
    train_text, train_y = [row["text"] for row in train], [row["label"] for row in train]
    test_text, test_y = [row["text"] for row in test], [row["label"] for row in test]
    labels = sorted(set(train_y))
    results = {}

    def record(predict, predictions, size, started):
        predict(test_text[:1])
        latencies = []
        for text in test_text[::5]:
            before = time.perf_counter()
            predict([text])
            latencies.append((time.perf_counter() - before) * 1000)
        return {
            "macro_f1": f1_score(test_y, predictions, average="macro"),
            "metrics": classification_report(test_y, predictions, labels=labels, output_dict=True, zero_division=0),
            "confusion_matrix": confusion_matrix(test_y, predictions, labels=labels).tolist(),
            "warm_median_ms_per_request": statistics.median(latencies),
            "stored_weights_bytes": size,
            "process_rss_bytes_after_warmup": PROCESS.memory_info().rss,
            "elapsed_seconds": time.perf_counter() - started,
        }

    for name, preprocessor, weight in [
        ("tfidf_svm", None, None),
        ("tfidf_svm_balanced", None, "balanced"),
        ("tfidf_svm_sastrawi_balanced", IndonesianPreprocessor(), "balanced"),
    ]:
        started = time.perf_counter()
        model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True,
                                             preprocessor=preprocessor),
                              LinearSVC(class_weight=weight, random_state=26))
        model.fit(train_text, train_y)
        size = len(pickle.dumps(model))
        results[name] = record(model.predict, model.predict(test_text), size, started)
        print(name, round(results[name]["macro_f1"], 4), flush=True)

    if include_transformer:
        started = time.perf_counter()
        encode, size = encoder()
        head = LogisticRegression(max_iter=2000, class_weight="balanced", random_state=26)
        head.fit(encode(train_text), train_y)
        name = "frozen_distilbert_multilingual_logistic_regression"
        results[name] = record(lambda texts: head.predict(encode(texts)), head.predict(encode(test_text)),
                               size + len(pickle.dumps(head)), started)
        print(name, round(results[name]["macro_f1"], 4), flush=True)

    return {
        "data_label": "synthetic_demo", "split_sha256": hashlib.sha256(SPLIT.read_bytes()).hexdigest(),
        "train_distribution": dict(Counter(train_y)), "test_distribution": dict(Counter(test_y)),
        "labels": labels, "checkpoint": CHECKPOINT if include_transformer else None,
        "checkpoint_revision": REVISION if include_transformer else None,
        "notes": "CPU only; RSS is an in-process snapshot including Python and loaded libraries. "
                 "DistilBERT weights are frozen. Only the classifier head was trained.",
        "models": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "docs/intent-stack-evaluation.json")
    parser.add_argument("--skip-transformer", action="store_true")
    args = parser.parse_args()
    result = evaluate(not args.skip_transformer)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
