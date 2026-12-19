"""Conservative domain gate for the procurement assistant.

The intent model was trained on templated sentences and lets many unrelated
questions through (for example "berapa harga saham telkom"). This gate runs
before routing: an unrelated marker without any restaurant/procurement signal
is rejected, and a message with no domain signal at all is rejected too. It
favours rejecting an ambiguous off-topic question over answering it.
"""

import re
import unicodedata

from ai_service import normalize as nlp
from functools import lru_cache


STRONG_TERMS = {
    "bahan", "baku", "resep", "menu", "katalog", "dapur", "gudang", "koki",
    "supplier", "pemasok", "toko", "pasar", "pengadaan", "belanja", "stok",
    "sultaf", "restoran", "resto", "porsi", "satuan", "alamat", "lokasi",
    "penawaran", "ketersediaan",
}

DOMAIN_TERMS = STRONG_TERMS | {
    "masak", "masakan", "memasak", "beli", "membeli", "dibeli", "harga",
    "murah", "termurah", "mahal", "kualitas", "pelayanan", "pengiriman",
    "ketepatan", "responsif", "kemasan", "kadaluarsa", "expired", "habis",
    "kontak", "telepon", "whatsapp", "hubungi",
    "stock", "kurang", "menipis", "persediaan", "inventaris", "restock", "kehabisan",
    "kosong", "darurat", "urgent", "mendesak", "rempah", "bumbu", "sayur",
    "daging", "ayam", "kambing", "sapi", "ikan", "beras", "telur", "minyak",
    "gula", "garam", "tepung", "susu", "mentega", "bawang", "cabai", "jahe",
    "kunyit", "ketumbar", "jintan", "kapulaga", "cengkeh", "pala", "lada",
    "kemiri", "santan", "roti", "kurma", "kismis", "almond", "kacang", "nasi",
    "mandhi", "kebuli", "biryani", "briyani", "rendang", "sate", "sambal",
    "acar", "sup", "kari", "hidangan", "makanan", "minuman", "serai", "sereh", "daun salam",
}

UNRELATED_TERMS = {
    "presiden", "saham", "bitcoin", "crypto", "kripto", "puisi", "pantun",
    "film", "piala", "cuaca", "ramalan", "relativitas", "fisika", "matematika",
    "sejarah", "cpns", "pns", "lamaran", "python", "javascript", "coding",
    "algoritma", "ibukota", "politik", "pemilu", "agama", "doa", "offside", "sepak bola",
}

AFFIRMATION = re.compile(
    r"^(?:(?:ya|iya|yoi|ok|oke|boleh|lanjut|sudah|belum|tidak|nggak|gak|baik|siap|"
    r"terima kasih|makasih|halo|hai|hi|selamat pagi|selamat siang|selamat sore|selamat malam)"
    r"[,.!\s]*)+$"
)
QUANTITY = re.compile(
    r"(?<!\d)\d+(?:[.,]\d+)?\s*(?:kg|kilo|kilogram|gram|g|ons|liter|l|ml|pcs|butir|ikat)\b",
    re.IGNORECASE,
)


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def _has_any(text: str, terms) -> bool:
    # Indonesian possessive/definite suffixes are common ("stoknya", "bahannya").
    return any(re.search(rf"(?<!\w){re.escape(term)}(?:nya|ku|mu)?(?!\w)", text) for term in terms)


@lru_cache(maxsize=1)
def data_terms() -> tuple[str, ...]:
    """Material, menu, and shop names from the synthetic handoff used in local demo."""
    try:
        from ai_service.retrieval import rows
    except Exception:  # pragma: no cover - dependency only missing in a stripped install
        return ()
    terms: set[str] = set()
    try:
        for row in rows("01_katalog_resep/katalog_bahan.csv"):
            terms.add(row["nama_bahan"])
            terms.update(part.strip() for part in row["alias_nama"].split("|") if part.strip())
        for row in rows("01_katalog_resep/resep_standar.csv"):
            terms.add(row["nama_menu"])
        for row in rows("02_toko_harga/toko.csv"):
            terms.add(row["nama_toko"])
    except (OSError, KeyError, ValueError):
        return ()
    return tuple(sorted((term.casefold() for term in terms if term), key=len, reverse=True))


def in_domain(message: str, extra_terms=()) -> bool:
    text = nlp.normalize(message)
    if not text:
        return False
    if AFFIRMATION.match(text):
        return True
    terms = tuple(term.casefold() for term in extra_terms if term)
    if terms and _has_any(text, terms):
        return True
    if _has_any(text, data_terms()) or _has_any(text, STRONG_TERMS):
        return True
    if _has_any(text, UNRELATED_TERMS):
        return False
    if _has_any(text, DOMAIN_TERMS) or QUANTITY.search(text):
        return True
    # Typo tolerance: "supllier", "menuu", "bahanm" still count as domain words.
    return nlp.contains_fuzzy(text, DOMAIN_TERMS, threshold=0.82)
