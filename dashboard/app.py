"""Standalone AE evidence dashboard. Run from the AE repository root."""
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from dashboard.data import load_live_suppliers
from dashboard.views import tampilkan

mode = "lokal" if os.getenv("AE_DASHBOARD_MODE", "public") == "local" else "publik"
st.set_page_config(page_title="Rekomendasi AI | Sultaf", layout="wide")


def supplier_page():
    st.title("Cari supplier")
    st.write("Cari toko berdasarkan nama atau bahan, lalu periksa produk dan sumber penilaiannya.")
    if mode != "lokal":
        st.info("Untuk melihat direktori publik, buka tab Direktori supplier di halaman Rekomendasi AI.")
        return

    if st.button("Muat data supplier", type="primary"):
        try:
            st.session_state["live_stores"] = load_live_suppliers()
        except ValueError:
            st.session_state.pop("live_stores", None)
            st.warning("Daftar supplier belum bisa dimuat. Coba lagi sebentar.")
    rows = st.session_state.get("live_stores")
    if rows is None:
        return

    query = st.text_input("Nama toko atau bahan", placeholder="Contoh: daging kambing").strip().casefold()
    filtered = [
        row for row in rows
        if all(term in " ".join([row["nama"], *row.get("produkBukti", [])]).casefold()
               for term in query.split())
    ]
    if not filtered:
        st.info("Belum ada toko yang cocok. Coba nama bahan lain atau kata kunci yang lebih pendek.")
        return

    st.caption(f"{len(filtered)} toko ditemukan.")
    by_id = {row["tokoId"]: row for row in filtered}
    chosen = st.selectbox("Pilih toko", by_id, format_func=lambda key: by_id[key]["nama"])
    row = by_id[chosen]
    st.subheader(row["nama"])
    if row.get("alamat"):
        st.write(row["alamat"])
    if row.get("produkBukti"):
        st.write("Produk tercatat · " + ", ".join(row["produkBukti"]))

    rating = row.get("ratingPublik")
    if rating is not None:
        count = row.get("jumlahPenilaian")
        detail = f" dari {count} penilaian" if count is not None else ""
        st.write(f"Rating publik · {rating:g}/5{detail}")
    else:
        st.caption("Rating publik belum tersedia.")
    if row.get("tanggalAkses"):
        st.caption("Sumber diakses pada " + row["tanggalAkses"][:10] + ".")
    for link_key, label in (("linkToko", "Lihat profil toko"), ("urlRating", "Lihat sumber rating")):
        link = row.get(link_key)
        if isinstance(link, str) and link.startswith(("https://", "http://")):
            st.link_button(label, link)

    summary = row.get("llmRingkasan") or {}
    for key, label in (("strengths", "Kelebihan yang tercatat"), ("cautions", "Hal yang perlu dicek")):
        notes = summary.get(key)
        if isinstance(notes, list) and notes:
            st.write(label)
            for note in notes:
                st.write("• " + str(note))
    if row.get("ulasan"):
        with st.expander("Lihat catatan ulasan"):
            st.caption("Ringkasan ulasan dapat berupa parafrasa. Cek kembali sumber sebelum memilih toko.")
            table = pd.DataFrame([
                {"Catatan": review.get("teks"), "Aspek": review.get("annotatedAspect"),
                 "Sumber": review.get("sourceUrl")} for review in row["ulasan"]
            ])
            st.dataframe(table, hide_index=True, column_config={"Sumber": st.column_config.LinkColumn()})


page = st.navigation([
    st.Page(tampilkan, title="Rekomendasi AI", default=True),
    st.Page(supplier_page, title="Cari supplier", url_path="toko"),
])
page.run()
