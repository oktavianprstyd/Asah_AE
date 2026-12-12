"""Local synthetic catalog retrieval with source IDs for later RAG generation."""

import csv
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

from ai_service.demo_data import PACKAGE


ROOT = Path(__file__).resolve().parents[1]
CONTACTS = ROOT / "data_science/supplier_contacts/kontak_supplier.csv"


def rows(path):
    with (PACKAGE / path).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


@lru_cache(maxsize=1)
def contacts() -> dict[str, dict]:
    """Synthetic supplier contact details keyed by shop ID (empty when the file is absent)."""
    if not CONTACTS.exists():
        return {}
    with CONTACTS.open(encoding="utf-8-sig", newline="") as file:
        return {row["id_toko"]: row for row in csv.DictReader(file)}


@lru_cache(maxsize=1)
def index():
    materials = rows("01_katalog_resep/katalog_bahan.csv")
    recipes = rows("01_katalog_resep/resep_standar.csv")
    composition = rows("01_katalog_resep/komposisi_resep.csv")
    shops = rows("02_toko_harga/toko.csv")
    offers = rows("02_toko_harga/penawaran_terkini.csv")
    by_material = {item["id_bahan"]: item for item in materials}
    by_shop = {item["id_toko"]: item for item in shops}
    documents = []
    for item in materials:
        content = f"Bahan {item['nama_bahan']}. Alias {item['alias_nama'].replace('|', ', ')}. Spesifikasi {item['spesifikasi']}. Satuan {item['satuan_baku']}. Kategori {item['kategori']}."
        documents.append({"source_id": f"bahan:{item['id_bahan']}", "source_type": "catalog",
                          "source_kind": "catalog", "id_bahan": item["id_bahan"],
                          "category": item["kategori"].casefold(), "content": content})
    for recipe in recipes:
        ingredients = [f"{by_material[row['id_bahan']]['nama_bahan']} {row['jumlah_untuk_porsi_dasar']} {row['satuan']}" for row in composition
                       if row["recipe_id"] == recipe["recipe_id"] and row["jumlah_untuk_porsi_dasar"]]
        content = f"Resep {recipe['nama_menu']} untuk {recipe['porsi_dasar']} porsi. Bahan: {', '.join(ingredients)}."
        documents.append({"source_id": f"resep:{recipe['recipe_id']}", "source_type": "recipe",
                          "source_kind": "recipe", "content": content})
    for shop in shops:
        contact = contacts().get(shop["id_toko"], {})
        details = ""
        if contact:
            details = (f" Kontak WhatsApp {contact['kontak_wa']}. Telepon {contact['telepon']}."
                       f" Email {contact['email']}. Jam operasional {contact['jam_operasional']}.")
        content = (f"Toko {shop['nama_toko']}. Jenis {shop['tipe_toko']}. Alamat {shop['alamat']}. "
                   f"Kecamatan {shop['kecamatan']}.{details} Peta {shop['link_maps']}.")
        documents.append({"source_id": f"toko:{shop['id_toko']}", "source_type": "supplier", "source_kind": "shop",
                          "id_toko": shop["id_toko"], "region": " ".join(shop["kecamatan"].casefold().split()),
                          "content": content})
    for offer in offers:
        if offer["status_harga"] != "TERBARU_VALID" or not offer["harga_per_satuan"]:
            continue
        content = (f"Penawaran sintetis {offer['nama_bahan']} di {offer['nama_toko']}. "
                   f"Harga {offer['harga_per_satuan']} rupiah per {offer['satuan_harga']} "
                   f"pada {offer['tanggal_harga']}. Status stok saat observasi "
                   f"{offer['tanggal_observasi_terakhir']}: {offer['ketersediaan_observasi_terakhir']}.")
        documents.append({"source_id": f"penawaran:{offer['id_toko']}:{offer['id_bahan']}",
                          "source_type": "supplier", "source_kind": "offer", "id_bahan": offer["id_bahan"],
                          "id_toko": offer["id_toko"], "category": by_material[offer["id_bahan"]]["kategori"].casefold(),
                          "region": " ".join(by_shop[offer["id_toko"]]["kecamatan"].casefold().split()),
                          "available": offer["ketersediaan_observasi_terakhir"] == "tersedia", "content": content})
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform([item["content"] for item in documents])
    return documents, vectorizer, matrix


def search(query: str, limit: int = 5):
    documents, vectorizer, matrix = index()
    scores = (matrix @ vectorizer.transform([query]).T).toarray().ravel()
    ranked = sorted(range(len(scores)), key=lambda i: (-scores[i], documents[i]["source_id"]))
    return [{**documents[i], "score": round(float(scores[i]), 4)} for i in ranked[:limit] if scores[i] > 0]
