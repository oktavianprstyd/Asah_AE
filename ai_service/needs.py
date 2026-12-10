"""Detect what the buyer needs right now and turn it into explicit aspect weights.

Weights are deterministic so a recommendation can be replayed and audited; the
LLM only chooses among candidates that these weights already scored.
"""

import re
import unicodedata


PROFILES = {
    "default": {"harga": 0.25, "kualitas": 0.30, "pengiriman": 0.20, "pelayanan": 0.15, "kelengkapan": 0.10},
    "mendesak": {"harga": 0.15, "kualitas": 0.20, "pengiriman": 0.35, "pelayanan": 0.05, "kelengkapan": 0.25},
    "cepat": {"harga": 0.10, "kualitas": 0.15, "pengiriman": 0.45, "pelayanan": 0.05, "kelengkapan": 0.25},
    "hemat": {"harga": 0.55, "kualitas": 0.20, "pengiriman": 0.10, "pelayanan": 0.05, "kelengkapan": 0.10},
    "kualitas": {"harga": 0.20, "kualitas": 0.50, "pengiriman": 0.15, "pelayanan": 0.05, "kelengkapan": 0.10},
    "lengkap": {"harga": 0.15, "kualitas": 0.20, "pengiriman": 0.20, "pelayanan": 0.05, "kelengkapan": 0.40},
    "layanan": {"harga": 0.10, "kualitas": 0.25, "pengiriman": 0.15, "pelayanan": 0.40, "kelengkapan": 0.10},
}

# Checked in this order; the first match wins so urgency dominates everything.
SIGNALS = [
    ("mendesak", r"\b(mendesak|segera|darurat|urgent|hari ini|besok|cepat sekali|secepatnya|"
                 r"menipis|habis|kosong|kurang|kritis)\b"),
    ("cepat", r"\b(cepat|tepat waktu|pengiriman|antar(?:an)?)\b"),
    ("hemat", r"\b(murah|termurah|hemat|budget|harga|anggaran|irit)\b"),
    ("kualitas", r"\b(kualitas|mutu|segar|bagus|terbaik|berkualitas)\b"),
    ("lengkap", r"\b(lengkap|tersedia|stok banyak|banyak pilihan)\b"),
    ("layanan", r"\b(pelayanan|layanan|ramah|responsif|komunikasi)\b"),
]


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def detect(message: str) -> dict:
    """Return {profile, weights, signals} for the current request."""
    text = normalize(message)
    signals = [name for name, pattern in SIGNALS if re.search(pattern, text, re.IGNORECASE)]
    profile = signals[0] if signals else "default"
    return {"profile": profile, "weights": dict(PROFILES[profile]), "signals": signals}


def label(profile: str) -> str:
    return {
        "default": "kebutuhan umum",
        "mendesak": "butuh cepat dan tersedia",
        "cepat": "prioritas pengiriman",
        "hemat": "prioritas harga",
        "kualitas": "prioritas kualitas",
        "lengkap": "prioritas kelengkapan",
        "layanan": "prioritas pelayanan",
    }.get(profile, profile)
