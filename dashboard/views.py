"""AE model outputs with review provenance and explicit training-data labels."""
import os

import pandas as pd
import streamlit as st

from dashboard.data import load_bundle, predict_review
from dashboard.demos import tampilkan as model_demo
from dashboard.suppliers import render_shop_summary


def tampilkan():
    st.title("Rekomendasi AI")
    st.write("Lihat bahan yang perlu diprioritaskan, siapkan daftar belanja dari menu, atau cek ulasan supplier.")
    try:
        bundle = load_bundle()
    except (OSError, ValueError, KeyError):
        st.warning("Paket hasil model AE belum tersedia atau formatnya belum sesuai.")
        return

    suppliers = pd.DataFrame(bundle["suppliers"])
    reviews = pd.DataFrame(bundle["reviews"])
    labels = {"positive": "Positif", "negative": "Negatif"}
    reviews["Prediksi sentimen"] = reviews["prediction"].map(lambda x: labels[x["label"]])
    reviews["Skor model"] = reviews["prediction"].map(lambda x: x["confidence"])
    reviews["Anotasi sentimen"] = reviews["sentimen_utama"].str.capitalize()
    names = dict(zip(suppliers["id_toko"], suppliers["nama_toko"]))
    reviews["Supplier"] = reviews["id_toko"].map(names)
    reviews["Tanggal"] = pd.to_datetime(reviews["tanggal_ulasan"], errors="coerce")
    with st.sidebar:
        st.header("Filter ulasan")
        pilih = st.selectbox("Supplier ulasan", ["Semua supplier"] + sorted(reviews["Supplier"].unique()), key="ae_supplier")
        polarity = st.multiselect("Prediksi sentimen", ["Positif", "Negatif"], default=["Positif", "Negatif"], key="ae_sentiment")
        st.caption("Filter berlaku pada ringkasan ulasan dan pilihan supplier.")
    selected = reviews[reviews["Prediksi sentimen"].isin(polarity)]
    if pilih != "Semua supplier":
        selected = selected[selected["Supplier"] == pilih]
    tabs = st.tabs(["Saran belanja", "Ulasan supplier", "Direktori supplier", "Detail model", "Analisis ulasan"])

    with tabs[0]:
        model_demo(bundle)

    with tabs[1]:
        st.subheader("Ringkasan per supplier")
        review_shops = sorted(reviews["Supplier"].unique())
        if review_shops:
            chosen = st.selectbox("Pilih supplier untuk melihat ringkasan", review_shops,
                                  index=review_shops.index(pilih) if pilih in review_shops else 0)
            shop = next(row for row in bundle["suppliers"] if row["nama_toko"] == chosen)
            render_shop_summary(shop, bundle["reviews"])
            with st.expander("Baca catatan ulasan toko"):
                for row in bundle["reviews"]:
                    if row["id_toko"] == shop["id_toko"]:
                        st.write(row["teks_anotasi"])
                        st.caption(f'{row["aspek_utama"].capitalize()} · {row["sentimen_utama"]} · {row["tanggal_ulasan"]}')
        st.subheader("Hasil analisis sentimen")
        st.caption("Filter di sidebar berlaku pada hasil analisis di bawah. Model dilatih dengan data simulasi.")
        counts = selected["Prediksi sentimen"].value_counts()
        unique_reviews = selected[["id_toko", "ref_ulasan"]].drop_duplicates()
        columns = st.columns(4)
        for col, title, value in zip(columns, ["Anotasi terpilih", "Ulasan sumber unik", "Prediksi positif", "Prediksi negatif"],
                                    [len(selected), len(unique_reviews), counts.get("Positif", 0), counts.get("Negatif", 0)]):
            col.metric(title, int(value))
        st.caption("Satu ulasan sumber bisa menghasilkan beberapa anotasi aspek. Hitungan sentimen di atas memakai unit anotasi.")
        if selected.empty:
            st.info("Tidak ada anotasi untuk filter ini.")
        else:
            a, b = st.columns(2)
            with a:
                st.subheader("Distribusi prediksi sentimen")
                st.bar_chart(selected["Prediksi sentimen"].value_counts().rename("Jumlah anotasi"))
            with b:
                st.subheader("Aspek hasil analisis AE")
                aspect_rows = [name for item in selected["aspect_prediction"] for name in item]
                if aspect_rows:
                    st.bar_chart(pd.Series(aspect_rows).value_counts().rename("Anotasi yang menyebut aspek"))
                else:
                    st.info("Belum ada aspek terdeteksi.")
                st.caption("Deteksi aspek memakai aturan leksikon dan negasi AE. Satu anotasi dapat menyebut lebih dari satu aspek.")
            st.subheader("Tren prediksi pada tanggal ulasan")
            trend = selected.groupby([selected["Tanggal"].dt.date, "Prediksi sentimen"]).size().unstack(fill_value=0)
            st.line_chart(trend)
            st.subheader("Rincian anotasi dan prediksi")
            display = selected.rename(columns={"teks_anotasi":"Parafrasa ulasan", "aspek_utama":"Aspek anotasi",
                                                "url_sumber":"Sumber", "tanggal_akses":"Diakses"})
            st.dataframe(display[["Supplier","Parafrasa ulasan","Anotasi sentimen","Prediksi sentimen","Skor model","Aspek anotasi","Sumber","Diakses"]],
                         hide_index=True, column_config={"Sumber":st.column_config.LinkColumn("Sumber")}, width="stretch")
            st.download_button("Unduh hasil terfilter", display[["Supplier","Parafrasa ulasan","Anotasi sentimen","Prediksi sentimen","Skor model","Aspek anotasi","Sumber","Diakses"]].to_csv(index=False),
                               file_name="hasil_ae_terfilter.csv", mime="text/csv")

    with tabs[2]:
        st.subheader("Cakupan data supplier")
        st.caption("Direktori memuat 25 supplier. Jumlah entri rating sumber dapat mencakup transaksi lain dan berbeda dari ulasan beranotasi yang tersedia.")
        available = suppliers if pilih == "Semua supplier" else suppliers[suppliers["nama_toko"] == pilih]
        coverage = reviews.groupby("id_toko").agg(Anotasi=("id_anotasi","size"), Ulasan_unik=("ref_ulasan","nunique"))
        table = available.set_index("id_toko").join(coverage).reset_index()
        table[["Anotasi","Ulasan_unik"]] = table[["Anotasi","Ulasan_unik"]].fillna(0).astype(int)
        sentiment_counts = reviews.groupby(["id_toko", "Prediksi sentimen"]).size().unstack(fill_value=0)
        for label, column in [("Positif", "Prediksi positif"), ("Negatif", "Prediksi negatif")]:
            table[column] = table["id_toko"].map(sentiment_counts.get(label, pd.Series(dtype=int))).fillna(0).astype(int)
        table["Rating sumber"] = pd.to_numeric(table["rating_5"], errors="coerce")
        table["Entri rating sumber"] = pd.to_numeric(table["jumlah_entri_sumber"], errors="coerce")
        st.dataframe(table[["nama_toko","kabupaten_kota","Rating sumber","Entri rating sumber","Anotasi","Ulasan_unik","Prediksi positif","Prediksi negatif","tanggal_akses","url_profil","url_rating"]],
                     hide_index=True, width="stretch",
                     column_config={"url_profil":st.column_config.LinkColumn("Profil"),"url_rating":st.column_config.LinkColumn("Rating")})
        st.caption("Rating yang belum tersedia dibiarkan kosong. Konfirmasi harga, produk dan ketersediaan langsung ke toko.")

    with tabs[3]:
        st.subheader("Model dan batas evaluasi")
        st.write("Sentimen aktif memakai TF-IDF + Logistic Regression, dua kelas positif/negatif, dengan pelatihan ulasan sintetis.")
        report = bundle["reports"]["sentiment"]
        st.metric("Akurasi holdout sentimen sintetis", f"{report['accuracy']:.1%}")
        st.write("Data latih", report["split"]["train_rows"], "· data uji", report["split"]["test_rows"])
        st.dataframe(pd.DataFrame(report["confusion_matrix"], index=report["labels"], columns=report["labels"]))
        st.caption("Confusion matrix memakai baris label aktual dan kolom label prediksi.")
        models = bundle["reports"]["intent"]["models"]
        st.subheader("Komparasi intent")
        st.dataframe(pd.DataFrame([{"Model":name,"Macro F1":value["macro_f1"],
                                   "Median latensi ms":value["warm_median_ms_per_request"],
                                   "Ukuran bobot MiB":value["stored_weights_bytes"]/1048576} for name,value in models.items()]), hide_index=True)
        st.subheader("RAG")
        st.dataframe(pd.DataFrame([{k:r[k] for k in ["mode","positive_cases","recall_at_1","recall_at_5","mrr_at_5","no_source_correct"]}
                                  for r in bundle["reports"]["rag"]["results"]]), hide_index=True)
        st.warning("Eksperimen transfer sentimen F&B pada anotasi Jogja mencapai macro F1 0,473 dan mengenali 0 dari 4 negatif. "
                   "Model eksperimen F&B belum dipakai endpoint sentimen aktif.")
        with st.expander("Laporan eksperimen F&B lengkap"):
            st.json(bundle["reports"]["fnb"])
        with st.expander("Versi dan provenance paket"):
            st.json({key:bundle[key] for key in ["schema_version","generated_at","review_data_label","prediction_model_training_data",
                                               "sentiment_model_sha256","source_sha256"]})
        st.caption("Angka evaluasi berasal dari laporan tersimpan. Filter ulasan tidak mengubah set evaluasi model.")

    with tabs[4]:
        if os.getenv("AE_DASHBOARD_MODE","public") != "local":
            st.info("Analisis langsung tersedia pada dashboard lokal.")
        else:
            st.caption("Teks dikirim oleh server dashboard ke endpoint sentimen AE. Model ini menjalankan inferensi lokal.")
            with st.form("ae_sentiment_form"):
                text = st.text_area("Tulis ulasan untuk dianalisis", max_chars=2000)
                submit = st.form_submit_button("Analisis ulasan")
            if submit:
                if not text.strip():
                    st.warning("Isi teks ulasan terlebih dahulu.")
                else:
                    try:
                        result = predict_review(text.strip())
                        st.success("Prediksi sentimen · " + labels[result["label"]])
                        st.caption(f"Skor model {result['confidence']:.3f}. Skor ini belum dikalibrasi sebagai probabilitas kebenaran.")
                    except ValueError as error:
                        st.warning(str(error))
