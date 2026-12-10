"""Ground supplier replies in structured synthetic offers, not LLM arithmetic."""

import re

from ai_service.retrieval import contacts, rows


def contact_line(shop_id: str) -> str | None:
    contact = contacts().get(shop_id)
    if not contact:
        return None
    return (f"Kontak WA {contact['kontak_wa']} · Telepon {contact['telepon']} · "
            f"Jam {contact['jam_operasional']} · {contact['email']}")


def supplier_reply(message: str, material_id: str) -> tuple[str, list[str]]:
    materials = {row["id_bahan"]: row for row in rows("01_katalog_resep/katalog_bahan.csv")}
    shops = rows("02_toko_harga/toko.csv")
    offers = rows("02_toko_harga/penawaran_terkini.csv")
    material = materials[material_id]
    text = message.casefold()
    named_shops = [shop for shop in shops if re.search(rf"(?<!\w){re.escape(shop['nama_toko'].casefold())}(?!\w)", text)]
    shop_ids = {shop["id_toko"] for shop in named_shops}
    candidates = [row for row in offers if row["id_bahan"] == material_id and
                  row["ketersediaan_observasi_terakhir"] == "tersedia" and
                  row["status_harga"] == "TERBARU_VALID" and row["harga_per_satuan_baku"] and row["harga_per_satuan"] and
                  (not shop_ids or row["id_toko"] in shop_ids)]
    candidates.sort(key=lambda row: (float(row["harga_per_satuan_baku"]), row["id_toko"]))
    if not candidates:
        place = f" di {', '.join(shop['nama_toko'] for shop in named_shops)}" if named_shops else ""
        return f"Saya belum punya penawaran dengan harga dan stok valid untuk {material['nama_bahan']}{place} pada data demo.", []
    count = 1 if shop_ids or "paling murah" in text or "termurah" in text else 2
    chosen = candidates[:count]
    lines = [f"Data simulasi {material['nama_bahan']} yang tercatat tersedia:"]
    source_ids = []
    for row in chosen:
        price = f"{float(row['harga_per_satuan']):,.0f}".replace(",", ".")
        source_id = f"penawaran:{row['id_toko']}:{row['id_bahan']}"
        source_ids.append(source_id)
        lines.append(f"• {row['nama_toko']}: Rp{price}/{row['satuan_harga']} (harga {row['tanggal_harga']}, stok diamati {row['tanggal_observasi_terakhir']}) [{source_id}]")
        contact = contact_line(row["id_toko"])
        if contact:
            lines.append(f"  {contact}")
            source_ids.append(f"toko:{row['id_toko']}")
    lines.append("Konfirmasi harga dan stok ke toko sebelum membeli. Kontak di atas sintetis/demo.")
    return "\n".join(lines), source_ids


def shop_contact_reply(message: str) -> tuple[str, list[str]]:
    """Structured answer for questions about a named shop's contact details."""
    shops = rows("02_toko_harga/toko.csv")
    text = message.casefold()
    named = [shop for shop in shops
             if re.search(rf"(?<!\w){re.escape(shop['nama_toko'].casefold())}(?!\w)", text)]
    if not named:
        return "", []
    lines = ["Data kontak supplier (simulasi):"]
    source_ids: list[str] = []
    for shop in named:
        contact = contacts().get(shop["id_toko"])
        if not contact:
            continue
        source_id = f"toko:{shop['id_toko']}"
        source_ids.append(source_id)
        lines.append(f"• {shop['nama_toko']} — WA {contact['kontak_wa']}, telepon {contact['telepon']}, "
                     f"email {contact['email']}, jam {contact['jam_operasional']}. "
                     f"Alamat: {shop['alamat']} ({shop['kecamatan']}). [{source_id}]")
    if not source_ids:
        return "", []
    lines.append("Kontak ini fiktif untuk demo; verifikasi ke mitra sebelum dipakai.")
    return "\n".join(lines), source_ids
