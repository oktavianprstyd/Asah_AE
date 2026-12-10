"""Aspect-based supplier scoring over synthetic reviews.

Numbers are computed locally from a lexicon; an LLM may only turn the resulting
scores into prose. Aspect weights are explicit so a manager can see what the
final score rewards. Everything here is a prototype over synthetic reviews.
"""

import csv
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from ai_service.retrieval import rows


ROOT = Path(__file__).resolve().parents[1]
REVIEWS = ROOT / "data_science/ulasan_supplier/ulasan_supplier.csv"
LABEL = "synthetic_demo"

ASPECTS = ("harga", "kualitas", "pengiriman", "pelayanan", "kelengkapan")
DEFAULT_WEIGHTS = {
    "harga": 0.25,
    "kualitas": 0.30,
    "pengiriman": 0.20,
    "pelayanan": 0.15,
    "kelengkapan": 0.10,
}

ASPECT_KEYWORDS = {
    "harga": ("harga", "biaya", "ongkos", "tarif", "kisaran harga"),
    "kualitas": ("kualitas", "mutu", "kesegaran", "kondisi barang", "barang",
                 "bahan", "produk", "bawang", "cabai", "sayur", "daging", "beras",
                 "telur", "rempah", "bumbu"),
    "pengiriman": ("pengiriman", "kirim", "dikirim", "antar", "pasokan", "stok datang"),
    "pelayanan": ("pelayanan", "layanan", "respon", "komunikasi", "admin", "pelayan"),
    "kelengkapan": ("lengkap", "kelengkapan", "pilihan", "variasi", "persediaan", "stok"),
}

POSITIVE = {
    "harga": ("murah", "terjangkau", "kompetitif", "hemat", "wajar", "bersaing", "stabil"),
    "kualitas": ("segar", "bersih", "bagus", "berkualitas", "konsisten", "rapi", "premium",
                 "layak", "mulus", "wangi", "padat", "tidak cacat"),
    "pengiriman": ("cepat", "tepat waktu", "on time", "lancar", "terjadwal", "gesit"),
    "pelayanan": ("ramah", "responsif", "sopan", "kooperatif", "profesional", "membantu",
                  "sabar", "cepat tanggap"),
    "kelengkapan": ("lengkap", "tersedia", "variatif", "banyak pilihan", "selalu ada"),
}
NEGATIVE = {
    "harga": ("mahal", "naik", "tinggi", "boros", "fluktuatif", "mencekik", "tidak stabil"),
    "kualitas": ("busuk", "layu", "cacat", "kotor", "jelek", "tidak konsisten", "basi",
                 "bocor", "berbau", "keruh", "rusak", "berjamur"),
    "pengiriman": ("lambat", "telat", "terlambat", "molor", "tidak tepat waktu", "lama", "tertunda"),
    "pelayanan": ("kasar", "acuh", "tidak ramah", "cuek", "tidak responsif", "ketus",
                  "sulit dihubungi", "lambat merespon"),
    "kelengkapan": ("tidak lengkap", "kurang lengkap", "kosong", "habis", "tidak tersedia", "terbatas"),
}
GENERIC_POSITIVE = ("bagus", "baik", "memuaskan", "puas", "senang", "recommended", "mantap")
GENERIC_NEGATIVE = ("jelek", "buruk", "mengecewakan", "kecewa", "payah", "parah")
NEGATIONS = ("tidak", "bukan", "kurang", "belum", "nggak", "gak", "tanpa")


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def _phrase_pattern(phrase: str) -> re.Pattern:
    # Indonesian possessive suffixes are common in reviews ("harganya", "kualitasnya").
    return re.compile(rf"(?<!\w){re.escape(phrase)}(?:nya)?(?!\w)")


@lru_cache(maxsize=None)
def _patterns(words: tuple[str, ...]) -> tuple[tuple[str, re.Pattern], ...]:
    return tuple((word, _phrase_pattern(word)) for word in sorted(words, key=len, reverse=True))


def _negated(text: str, start: int) -> bool:
    prefix = text[max(0, start - 30):start]
    words = re.findall(r"\w+", prefix)
    return any(word in NEGATIONS for word in words[-2:])


def _count(text: str, terms: tuple[str, ...]) -> tuple[int, int]:
    """Count polarity, flipping a negated term instead of silently dropping it."""
    positive = negative = 0
    for term, pattern in _patterns(terms):
        for match in pattern.finditer(text):
            is_negative_term = term in NEGATIVE_LOOKUP
            if _negated(text, match.start()):
                if is_negative_term:
                    positive += 1
                else:
                    negative += 1
            elif is_negative_term:
                negative += 1
            else:
                positive += 1
    return positive, negative


NEGATIVE_LOOKUP = {term for terms in NEGATIVE.values() for term in terms}
NEGATIVE_LOOKUP.update(GENERIC_NEGATIVE)


def analyze(text: str) -> dict[str, dict[str, float | int]]:
    """Per-aspect mention counts and a score in [-1, 1]."""
    body = normalize(text)
    mentioned = [aspect for aspect in ASPECTS
                 if any(pattern.search(body) for _, pattern in _patterns(ASPECT_KEYWORDS[aspect]))]
    result: dict[str, dict[str, float | int]] = {}
    for aspect in mentioned:
        positive, negative = _count(body, POSITIVE[aspect] + NEGATIVE[aspect])
        generic_pos, generic_neg = _count(body, GENERIC_POSITIVE)
        positive += generic_pos
        negative += generic_neg
        mentions = positive + negative
        if mentions == 0:
            mentions = 1
        result[aspect] = {
            "positive": positive,
            "negative": negative,
            "mentions": mentions,
            "score": round((positive - negative) / mentions, 4),
        }
    return result


def weights() -> dict[str, float]:
    raw = os.getenv("GENAI_ASPECT_WEIGHTS")
    chosen = dict(DEFAULT_WEIGHTS)
    if raw:
        for part in raw.split(","):
            if ":" in part:
                key, value = part.split(":", 1)
                try:
                    chosen[key.strip()] = max(0.0, float(value))
                except ValueError:
                    continue
    total = sum(chosen.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {key: value / total for key, value in chosen.items()}


def merge_weights(overrides: dict[str, float] | None = None) -> dict[str, float]:
    """Normalized aspect weights.

    With overrides the caller defines the whole weighting (unlisted aspects get
    zero); without them the defaults (or GENAI_ASPECT_WEIGHTS) apply.
    """
    if overrides:
        base = {aspect: max(0.0, float(overrides.get(aspect, 0.0))) for aspect in ASPECTS}
    else:
        base = dict(DEFAULT_WEIGHTS)
    total = sum(base.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {key: value / total for key, value in base.items()}


def label_for(composite: float) -> str:
    if composite >= 75:
        return "sangat baik"
    if composite >= 60:
        return "baik"
    if composite >= 45:
        return "cukup"
    return "perlu perbaikan"


def _score_to_100(score: float) -> float:
    return round((score + 1) * 50, 2)


def aggregate(reviews: list[str], aspect_weights: dict[str, float] | None = None) -> dict:
    """Combine review-level counts into weighted per-aspect and composite scores."""
    aspect_weights = aspect_weights or weights()
    tally = {aspect: {"positive": 0, "negative": 0, "mentions": 0} for aspect in ASPECTS}
    for text in reviews:
        for aspect, counts in analyze(text).items():
            tally[aspect]["positive"] += int(counts["positive"])
            tally[aspect]["negative"] += int(counts["negative"])
    aspects = {}
    weighted_total = 0.0
    used_weight = 0.0
    for aspect in ASPECTS:
        counts = tally[aspect]
        observed = counts["positive"] + counts["negative"]
        score = (counts["positive"] - counts["negative"]) / observed if observed else 0.0
        weight = aspect_weights.get(aspect, 0.0)
        entry = {
            "mentions": observed,
            "score": round(score, 4),
            "weight": round(weight, 4),
            "weighted": round(_score_to_100(score) * weight, 2),
        }
        aspects[aspect] = entry
        if observed:
            used_weight += weight
            weighted_total += _score_to_100(score) * weight
    composite = round(weighted_total / used_weight, 2) if used_weight else 0.0
    return {"aspects": aspects, "composite": composite, "label": label_for(composite)}


@lru_cache(maxsize=1)
def review_rows() -> tuple[dict, ...]:
    if not REVIEWS.exists():
        raise FileNotFoundError(f"Data ulasan supplier belum ada: {REVIEWS}")
    with REVIEWS.open(encoding="utf-8-sig", newline="") as file:
        return tuple(csv.DictReader(file))


def assess_suppliers(supplier_ids: list[str] | None = None,
                     aspect_weights: dict[str, float] | None = None) -> list[dict]:
    shops = {row["id_toko"]: row["nama_toko"] for row in rows("02_toko_harga/toko.csv")}
    grouped: dict[str, list[str]] = {}
    for row in review_rows():
        grouped.setdefault(row["id_toko"], []).append(row["teks"])
    results = []
    for shop_id, texts in grouped.items():
        if supplier_ids and shop_id not in supplier_ids:
            continue
        summary = aggregate(texts, aspect_weights)
        results.append({
            "id_toko": shop_id,
            "nama_toko": shops.get(shop_id, shop_id),
            "review_count": len(texts),
            **summary,
        })
    results.sort(key=lambda item: (-item["composite"], item["id_toko"]))
    return results


def material_recommendations(id_bahan: str, aspect_weights: dict[str, float] | None = None,
                             limit: int = 3) -> dict:
    """Rank available offers for one material using the current need weights.

    The price dimension uses the `harga` weight; every other aspect uses the
    supplier's review score. Strengths and weaknesses are written per candidate
    so the choice is explainable without asking the LLM.
    """
    entries = []
    for row in rows("02_toko_harga/penawaran_terkini.csv"):
        if row["id_bahan"] != id_bahan:
            continue
        if row["status_harga"] != "TERBARU_VALID" or row["ketersediaan_observasi_terakhir"] != "tersedia":
            continue
        if not row["harga_per_satuan_baku"]:
            continue
        entries.append(row)
    if not entries:
        return {"id_bahan": id_bahan, "nama_bahan": "", "options": [], "data_label": LABEL}
    applied = aspect_weights or weights()
    total_weight = sum(applied.values()) or 1.0
    applied = {key: value / total_weight for key, value in applied.items()}
    scores = {item["id_toko"]: item for item in assess_suppliers(aspect_weights=applied)}
    cheapest = min(float(row["harga_per_satuan_baku"]) for row in entries)
    options = []
    for row in entries:
        assessment = scores.get(row["id_toko"])
        aspect_map = assessment["aspects"] if assessment else {}
        price = float(row["harga_per_satuan_baku"])
        # Cheapest offer scores 100; others scale down with the price gap.
        price_index = round(cheapest / price * 100, 2) if price else 0.0
        final = applied.get("harga", 0.0) * price_index
        for aspect in ASPECTS:
            if aspect == "harga":
                continue
            entry = aspect_map.get(aspect) or {"mentions": 0, "score": 0.0}
            value = (entry["score"] + 1) * 50 if entry["mentions"] else 50.0
            final += applied.get(aspect, 0.0) * value
        observed = {aspect: aspect_map[aspect] for aspect in ASPECTS
                    if aspect in aspect_map and aspect_map[aspect]["mentions"]}
        strengths = [aspect for aspect, entry in sorted(observed.items(), key=lambda kv: -kv[1]["score"])
                     if entry["score"] >= 0.2 and aspect != "harga"][:2]
        weaknesses = [aspect for aspect, entry in sorted(observed.items(), key=lambda kv: kv[1]["score"])
                      if entry["score"] <= -0.2 and aspect != "harga"][:2]
        reasons = []
        if price == cheapest:
            reasons.append("harga termurah pada data simulasi")
        else:
            gap = (price - cheapest) / cheapest * 100 if cheapest else 0.0
            reasons.append(f"harga {gap:.0f}% di atas yang termurah")
        reasons.append(f"penilaian supplier {assessment['label']} ({assessment['composite']:.1f}/100)"
                       if assessment else "supplier belum punya ulasan")
        if strengths:
            reasons.append("andal di " + ", ".join(strengths))
        if weaknesses:
            reasons.append("kurang di " + ", ".join(weaknesses))
        options.append({
            "id_toko": row["id_toko"],
            "nama_toko": row["nama_toko"],
            "harga_per_satuan": float(row["harga_per_satuan"]),
            "satuan_harga": row["satuan_harga"],
            "harga_per_satuan_baku": price,
            "composite": assessment["composite"] if assessment else 0.0,
            "skor_akhir": round(final, 2),
            "alasan": reasons,
        })
    options.sort(key=lambda item: (-item["skor_akhir"], item["id_toko"]))
    return {
        "id_bahan": id_bahan,
        "nama_bahan": entries[0]["nama_bahan"],
        "options": options[:limit],
        "data_label": LABEL,
    }
