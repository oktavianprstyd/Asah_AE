"""Two-class sentiment over supplier reviews (synthetic training data).

The artifact is produced by `tools/train_sentiment.py`. When the artifact is
missing the endpoint reports 503 instead of inventing a label.
"""

from functools import lru_cache
from pathlib import Path

import joblib


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models/sentiment/sentiment.joblib"
LABEL = "synthetic_demo"


class SentimentUnavailable(RuntimeError):
    """The trained artifact is missing."""


@lru_cache(maxsize=1)
def load_model():
    if not MODEL.is_file():
        raise SentimentUnavailable(f"Artefak sentimen belum ada: {MODEL}")
    return joblib.load(MODEL)


def analyze(text: str) -> dict:
    model = load_model()
    probabilities = model.predict_proba([text])[0]
    raw = str(model.classes_[int(probabilities.argmax())])
    label = {"positif": "positive", "negatif": "negative"}.get(raw, raw)
    confidence = round(float(probabilities.max()), 4)
    return {"label": label, "confidence": confidence}
