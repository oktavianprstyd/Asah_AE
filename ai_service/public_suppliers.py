"""Public supplier directory, with explicit product evidence and rating provenance."""

import csv
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit


DATASET = Path(__file__).resolve().parents[1] / "data_science/supplier_jogja/suppliers.csv"
PUBLIC_STATUS = "public"
PUBLIC_LABEL = "public_directory"

# Categories match published product descriptions. Live animals do not count as meat.
PRODUCTS = {
    "goat_meat": ("daging kambing", "karkas kambing", "goat meat"),
    "goat_live": ("kambing hidup",),
    "beef": ("daging sapi", "beef"),
    "chicken": ("daging ayam", "ayam potong"),
    "basmati": ("beras basmati", "basmati"),
    "rice": ("beras",),
    "spices": ("bumbu", "rempah", "rempah rempah"),
}


def normalize(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def has_phrase(text: str, phrase: str) -> bool:
    return f" {phrase} " in f" {text} "


def product_keys(text: str) -> set[str]:
    text = normalize(text)
    found = {key for key, aliases in PRODUCTS.items() if any(has_phrase(text, alias) for alias in aliases)}
    if "basmati" in found:
        found.discard("rice")
    return found


def valid_url(value: str) -> bool:
    uri = urlsplit(value)
    return uri.scheme == "https" and bool(uri.hostname) and not uri.username and not uri.password


@lru_cache(maxsize=1)
def directory():
    with DATASET.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    records = {row["id_toko"]: row for row in rows}
    if len(records) != len(rows) or not records:
        raise ValueError("ID direktori publik kosong atau duplikat.")
    for row in rows:
        if not re.fullmatch(r"JOG-\d+", row["id_toko"]) or not valid_url(row["url_profil"]):
            raise ValueError("ID atau URL profil direktori publik tidak valid.")
        if row["rating_5"] and (
            not valid_url(row["url_rating"]) or not 1 <= float(row["rating_5"]) <= 5
            or int(row["jumlah_entri_sumber"]) < 1
        ):
            raise ValueError("Rating direktori publik tidak valid.")
    return records


def documents():
    for row in directory().values():
        products = row["produk_bukti"].split("|")
        categories = set().union(*(product_keys(product) for product in products))
        if "basmati" in categories:
            categories.add("rice")
        yield {
            "source_id": f"supplier-public:{row['id_toko']}", "source_type": "supplier",
            "source_kind": "shop", "status": PUBLIC_STATUS, "id_toko": row["id_toko"],
            "region": " ".join(row["kecamatan"].casefold().split()),
            "municipality": normalize(row["kabupaten_kota"]),
            "content": (
                f"{row['nama_toko']}. Wilayah {row['kecamatan']}, {row['kabupaten_kota']}. "
                f"Produk tercantum: {', '.join(products)}. {row['catatan_verifikasi']}"
            ),
            **{f"product_{key}": key in categories for key in PRODUCTS},
        }


def query_filters(question: str, *, store_id: str | None = None, strict: bool = False) -> dict | None:
    keys = product_keys(question)
    if len(keys) > 1:
        return None
    filters = {f"product_{next(iter(keys))}": True} if keys else {}
    query = normalize(question)
    areas = {normalize(row["kabupaten_kota"]) for row in directory().values()}
    mentioned = {area for area in areas if has_phrase(query, area)}
    if len(mentioned) == 1:
        filters["municipality"] = next(iter(mentioned))
    for key, row in directory().items():
        name = normalize(row["nama_toko"])
        if has_phrase(query, name) or has_phrase(query, normalize(key)):
            if store_id and store_id.upper() != key:
                return None
            return {**filters, "id_toko": key}
    return None if strict and not (keys or store_id) else filters


def render(hits: list[dict]) -> str:
    lines = ["Kandidat dari direktori publik. Konfirmasi harga, stok, jumlah, dan pengiriman langsung dengan toko. Cek juga varian atau potongan yang dibutuhkan."]
    for hit in hits:
        key = hit["source_id"].partition(":")[2]
        row = directory()[key]
        products = ", ".join(row["produk_bukti"].split("|"))
        line = f"• {row['nama_toko']} ({row['kecamatan']}, {row['kabupaten_kota']}) — {products}."
        if row["rating_5"]:
            stars = row["rating_5"].replace(".", ",")
            snapshot = " (snapshot direktori)" if row["status_rating"] == "snapshot_direktori" else ""
            line += (f" Rating {stars}/5 dari {row['jumlah_entri_sumber']} penilaian di "
                     f"{row['sumber_rating']}{snapshot}, akses {row['tanggal_akses']}.")
        else:
            line += " Rating belum terverifikasi."
        lines.append(f"{line} [{hit['source_id']}]")
    return "\n".join(lines)
