"""Local synthetic intent model with conservative stockout override."""

import re
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from ai_service.models import IntentResponse


MODEL_PATH = Path(__file__).resolve().parents[1] / "models/intent/linear_svm_routing_v2.joblib"


@lru_cache(maxsize=1)
def load_model():
    # Only load the artifact produced by this repository's training script.
    return joblib.load(MODEL_PATH)


def route(message: str) -> IntentResponse:
    lower = message.casefold()
    # Supplier stock questions alone never trigger an urgent kitchen alert.
    kitchen = re.search(r"\b(dapur|gudang|resto|stok internal)\b", lower)
    depleted = re.search(r"\b(habis|kosong|tinggal nol|kehabisan|kritis)\b", lower)
    immediate = re.search(r"\b(segera|darurat|urgent|mendesak|hari ini|besok|tertunda|prioritaskan)\b", lower)
    if kitchen and depleted and immediate:
        return IntentResponse(in_scope=True, intent="urgent_stockout", confidence=0.9)

    model = load_model()
    scores = np.asarray(model.decision_function([message])[0], dtype=float)
    weights = np.exp(scores - scores.max())
    relative_score = float(weights.max() / weights.sum())
    label = str(model.classes_[int(scores.argmax())])
    return IntentResponse(in_scope=label != "out_of_scope",
                          intent=None if label == "out_of_scope" else label,
                          confidence=relative_score)
