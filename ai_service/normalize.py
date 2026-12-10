"""Text normalisation and fuzzy matching shared by every routing decision.

The goal is robustness against real chat input: typos, repeated letters, slang,
and English or mixed Indonesian-English. Rules stay data-driven: word mappings
live in `data_science/nlp/kamus_normalisasi.csv`, so adding a synonym does not
require touching Python.
"""

import csv
import re
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KAMUS = ROOT / "data_science/nlp/kamus_normalisasi.csv"

# Applied before token mapping; order matters (longer phrases first).
PHRASES = [
    (r"\bout of stock\b", "habis"),
    (r"\blow stock\b", "menipis"),
    (r"\bout of bahan\b", "bahan habis"),
    (r"\bwhich menu\b", "menu apa"),
    (r"\bhow much\b", "berapa"),
    (r"\bhow many\b", "berapa"),
    (r"\bwhat ingredient\b", "bahan apa"),
    (r"\bapa aja\b", "apa saja"),
    (r"\bapa ajah\b", "apa saja"),
    (r"\bmenu makan\b", "menu"),
    (r"\bbahan baku\b", "bahan"),
    (r"\bbahan baku\b", "bahan"),
    (r"\bmenipis\b", "menipis"),
]

DEFAULT_MAP = {
    "stock": "stok", "stocks": "stok", "stocknya": "stok",
    "persediaan": "stok", "inventori": "stok", "inventory": "stok", "inventaris": "stok",
    "habisan": "habis", "kehabisan": "habis", "kehabis": "habis", "habisnya": "habis",
    "kurangan": "kurang", "kekurangan": "kurang", "kekurangaan": "kurang",
    "tipis": "menipis", "low": "menipis",
    "ingredient": "bahan", "ingredients": "bahan", "bahannya": "bahan",
    "menus": "menu", "menunya": "menu",
    "recipe": "resep", "recipes": "resep", "resepnya": "resep",
    "buy": "beli", "purchase": "beli", "membeli": "beli",
    "portion": "porsi", "portions": "porsi", "serving": "porsi", "servings": "porsi",
    "kitchen": "dapur", "vendor": "supplier", "pemasok": "supplier",
    "shop": "toko", "store": "toko",
    "contact": "kontak", "phone": "kontak", "telp": "kontak", "telepon": "kontak",
    "wa": "kontak", "whatsapp": "kontak",
    "need": "butuh", "needs": "butuh", "kebutuhan": "butuh",
    "remaining": "sisa", "left": "sisa", "safe": "aman", "all": "semua",
    "brp": "berapa", "berpa": "berapa", "yg": "yang", "yng": "yang",
    "gak": "tidak", "ga": "tidak", "nggak": "tidak", "engga": "tidak",
    "tdk": "tidak", "aja": "saja", "ajah": "saja",
    "menu2": "menu", "bahan2": "bahan", "stok2": "stok",
    "for": "untuk", "is": "", "are": "", "the": "", "of": "", "an": "", "a": "",
    "what": "apa", "which": "yang",
    "price": "harga", "cost": "harga", "prices": "harga",
    "recommendation": "rekomendasi", "recommend": "rekomendasi", "suggest": "sarankan",
    "apaan": "apa", "apasih": "apa", "dong": "",
}

REPEATS = re.compile(r"(.)\1{2,}")


def _strip_punctuation(text: str) -> str:
    cleaned = re.sub(r"[^0-9a-z\s]", " ", text)
    return re.sub(r"\s+", " ", cleaned).strip()


@lru_cache(maxsize=1)
def word_map() -> dict[str, str]:
    mapping = dict(DEFAULT_MAP)
    if KAMUS.exists():
        with KAMUS.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                kata = (row.get("kata") or "").strip().casefold()
                normalisasi = (row.get("normalisasi") or "").strip().casefold()
                if kata and normalisasi:
                    mapping[kata] = normalisasi
    return mapping


def normalize(text: str) -> str:
    """Casefold, strip punctuation, collapse long repeats, then map slang/English words."""
    body = unicodedata.normalize("NFKC", text).casefold()
    body = REPEATS.sub(r"\1", body)
    for pattern, replacement in PHRASES:
        body = re.sub(pattern, replacement, body)
    body = _strip_punctuation(body)
    mapping = word_map()
    words = (mapping.get(token, token) for token in body.split())
    return " ".join(word for word in words if word)


def tokens(text: str) -> list[str]:
    return normalize(text).split()


def ratio(left: str, right: str) -> float:
    return SequenceMatcher(None, left, right).ratio()


def contains_fuzzy(text: str, vocabulary, threshold: float = 0.8) -> bool:
    """True when any token is close enough to a vocabulary word (typo tolerance)."""
    words = tokens(text)
    for word in words:
        for target in vocabulary:
            if word == target or ratio(word, target) >= threshold:
                return True
    return False


def best_window_ratio(text: str, phrase: str) -> float:
    """Best similarity between `phrase` and any word window of the text."""
    words = tokens(text)
    target = phrase.split()
    if not words or not target:
        return 0.0
    size = len(target)
    best = 0.0
    for start in range(0, max(1, len(words) - size + 1)):
        window = " ".join(words[start:start + size])
        best = max(best, ratio(window, phrase))
    return best
