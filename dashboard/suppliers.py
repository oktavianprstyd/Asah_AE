"""Match offer evidence and present supplier review summaries from the local snapshot."""

import re
from collections import Counter

import streamlit as st


def _words(text):
    return re.findall(r"\w+", text.casefold())


def _rating(shop):
    return float(shop["rating_5"]) if shop.get("rating_5") else None


def _review_count(shop):
    return int(shop.get("jumlah_entri_sumber") or 0)


def candidates_for(material, suppliers):
    query = _words(material)
    if not query:
        return []

    def matches(shop):
        for evidence in shop["produk_bukti"].split("|"):
            words = _words(evidence)
            if any(words[i:i + len(query)] == query for i in range(len(words))):
                return True
        return False

    return sorted(
        (shop for shop in suppliers if matches(shop)),
        key=lambda shop: (-(_rating(shop) or 0), -_review_count(shop), shop["nama_toko"]),
    )


def rating_label(shop):
    rating = _rating(shop)
    if rating is None:
        return "Rating belum tersedia"
    label = f"{rating:g}/5".replace(".", ",")
    count = _review_count(shop)
    source = shop.get("sumber_rating")
    return " · ".join(part for part in (label, f"{count:,} penilaian".replace(",", ".") if count else "", source) if part)


def review_summary(reviews):
    counts = {}
    for tone in ("positif", "negatif"):
        aspects = Counter(
            aspect for _, aspect in {
                (row["ref_ulasan"], row["aspek_utama"])
                for row in reviews if row["sentimen_utama"] == tone and row["aspek_utama"]
            }
        )
        counts[tone] = ", ".join(name for name, _ in sorted(aspects.items(), key=lambda entry: (-entry[1], entry[0]))[:3])
    return counts


def render_shop_summary(shop, reviews, *, material=None):
    st.write(rating_label(shop))
    region = " · ".join(filter(None, (shop.get("kecamatan"), shop.get("kabupaten_kota"))))
    if region:
        st.write(region)
    st.write("Produk tercatat · " + shop["produk_bukti"].replace("|", ", "))
    if shop.get("catatan_verifikasi"):
        st.caption(shop["catatan_verifikasi"])
    shop_reviews = [row for row in reviews if row["id_toko"] == shop["id_toko"]]
    relevant = [row for row in shop_reviews if _words(row.get("produk", "")) == _words(material)] if material else shop_reviews
    if relevant:
        counts = review_summary(relevant)
        total = len({row["ref_ulasan"] for row in relevant})
        st.caption(f"Ringkasan berdasarkan {total} ulasan sumber yang diparafrasakan.")
        st.write("Yang dipuji · " + (counts["positif"] or "Belum tercatat"))
        st.write("Yang dikeluhkan · " + (counts["negatif"] or "Belum tercatat"))
    elif material and shop_reviews:
        st.caption("Ada ulasan untuk toko ini. Belum ada ulasan beranotasi khusus untuk bahan ini.")
    else:
        st.caption("Belum ada ulasan beranotasi untuk toko ini.")
    if shop.get("tanggal_akses"):
        st.caption("Sumber diakses pada " + shop["tanggal_akses"] + ".")
    for field, label in (("url_profil", "Buka profil toko"), ("url_rating", "Buka sumber rating")):
        link = shop.get(field)
        if link and link.startswith(("https://", "http://")):
            st.link_button(f"{label} untuk {material.lower()}" if material else label, link)
