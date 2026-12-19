"""Interactive AE model demonstrations with explicit data and evaluation provenance."""
import os

import pandas as pd
import streamlit as st

from dashboard.data import call_service
from dashboard.suppliers import candidates_for, rating_label, render_shop_summary


def tampilkan(bundle):
    st.warning('Prakiraan stok, resep, dan harga pada halaman ini memakai data simulasi. Periksa stok dan harga toko sebelum membeli.')
    forecast_tab, draft_tab, intent_tab = st.tabs(['Prioritas restock', 'Draft dari menu', 'Uji pemahaman AI'])
    enabled = os.getenv('AE_DASHBOARD_MODE', 'public') == 'local'

    with intent_tab:
        report = bundle['reports']['intent']
        st.write('Snapshot evaluasi baseline · TF-IDF + Linear SVM berbobot kelas. Data berasal dari 578 kalimat DS '
                 'ditambah 80 kalimat sintetis AE. Empat intent bisnis dan satu kelas di luar domain.')
        st.dataframe(pd.DataFrame({'Latih':report['train_distribution'], 'Uji':report['test_distribution']}))
        st.caption('Preprocessing aktif menggunakan tokenisasi, lowercase dan TF-IDF. '
                   'Eksperimen Sastrawi dan encoder DistilBERT dibandingkan pada split yang sama. '
                   'Kelompok pola latih dan uji dipisahkan untuk mengurangi kebocoran template.')
        if enabled:
            with st.form('ae_intent_form'):
                message = st.text_area('Pertanyaan untuk classifier intent', value='Supplier daging kambing terbaik di Jogja', max_chars=1000)
                run = st.form_submit_button('Jalankan classifier')
            if run:
                try:
                    if not message.strip():
                        raise ValueError('Isi pertanyaan terlebih dahulu.')
                    result = call_service('intent/route', {'message':message.strip()})
                    if result.get('in_scope'):
                        label = result.get('intent')
                        paths = {'procurement_request':'Draft pengadaan', 'supplier_inquiry':'Supplier dan bukti sumber',
                                 'urgent_stockout':'Pemeriksaan stok mendesak', 'general_faq':'Pencarian pengetahuan RAG',
                                 'inventory_status':'Stok dari database'}
                        st.success('Intent · ' + str(label))
                        st.write('Alur tujuan · ' + paths.get(label, 'Perlu klarifikasi'))
                    else:
                        st.info('Classifier memberi hasil di luar domain. Chatbot memakai guardrail tambahan.')
                    st.json(result)
                    st.caption('Skor classifier belum dikalibrasi menjadi probabilitas. '
                               'Alur chatbot web juga memakai DeepSeek dan validasi backend.')
                except ValueError as error:
                    st.warning(str(error))

    with forecast_tab:
        st.subheader('Bahan yang disarankan untuk dibeli')
        st.write('Prakiraan kebutuhan untuk 7 hari ke depan jika tidak ada barang masuk.')
        if enabled and st.button('Hitung prediksi stok 7 hari'):
            try:
                result = call_service('stock/forecast', {'horizon_hari':7, 'limit':20})
                if result.get('data_label') != 'synthetic_demo' or not isinstance(result.get('items'), list):
                    raise ValueError('Respons prediksi demo belum sesuai.')
                st.session_state['ae_forecast_result'] = result
            except ValueError as error:
                st.session_state.pop('ae_forecast_result', None)
                st.warning(str(error))
        result = (st.session_state.get('ae_forecast_result') if enabled else None) or bundle['forecast_snapshot']
        st.caption('Hasil layanan aktif' if enabled and st.session_state.get('ae_forecast_result') else 'Snapshot simulasi AE dari repo ini; bukan stok aktual database.')
        if result:
            rows = result['items']
            if not rows:
                st.info('Belum ada bahan yang dapat diprediksi.')
            else:
                priorities = [row for row in rows if row['rekomendasi_beli'] > 0]
                priorities.sort(key=lambda row: (row['hari_habis'] if row['hari_habis'] is not None else 8,
                                                 -row['rekomendasi_beli']))
                if priorities:
                    matches = {
                        row["nama_bahan"]: candidates_for(row["nama_bahan"], bundle["suppliers"])
                        for row in priorities
                    }
                    headline = next((row for row in priorities if row["hari_habis"] is not None), None)
                    if headline:
                        day = headline["hari_habis"]
                        timing = "stok awal kosong" if day == 0 else f"diperkirakan habis hari ke-{day}"
                        amount = f'{headline["rekomendasi_beli"]:,.3f}'.rstrip("0").rstrip(".")
                        amount = amount.translate(str.maketrans(",.", ".,"))
                        st.info(f'Prioritas pertama · {headline["nama_bahan"]} {timing}. '
                                f'Saran beli {amount} {headline["satuan"]}.')
                    st.dataframe(pd.DataFrame([
                        {'Bahan': row['nama_bahan'], 'Saran beli': row['rekomendasi_beli'],
                         'Satuan': row['satuan'], 'Perkiraan habis (hari ke-)': row['hari_habis'],
                         'Supplier pilihan': matches[row['nama_bahan']][0]['nama_toko']
                         if matches[row['nama_bahan']] else 'Belum ada bukti produk',
                         'Rating dan sumber': rating_label(matches[row['nama_bahan']][0])
                         if matches[row['nama_bahan']] else '—'} for row in priorities
                    ]), hide_index=True)
                    st.caption("Pilihan toko diambil dari direktori publik berdasarkan kecocokan produk, "
                               "lalu urutan rating dan jumlah penilaian. Cek harga dan stok langsung ke toko.")
                    detail_material = st.selectbox("Lihat alasan pilihan supplier", list(matches))
                    shops = matches[detail_material]
                    if shops:
                        st.subheader(shops[0]["nama_toko"])
                        render_shop_summary(shops[0], bundle["reviews"], material=detail_material)
                        if len(shops) > 1:
                            with st.expander("Supplier lain dengan produk yang cocok"):
                                for shop in shops[1:]:
                                    st.write(shop["nama_toko"] + " · " + rating_label(shop))
                    else:
                        st.info("Belum ada toko dengan bukti produk yang cocok untuk bahan ini.")
                else:
                    st.info('Belum ada bahan yang perlu dibeli pada skenario ini.')
                with st.expander('Lihat perkiraan stok per bahan'):
                    name = st.selectbox('Pilih bahan', [row['nama_bahan'] for row in rows])
                    item = next(row for row in rows if row['nama_bahan'] == name)
                    chart = pd.DataFrame({
                        'Hari': range(8), 'Sisa stok': [item['stok_sekarang'], *item['proyeksi']]
                    }).set_index('Hari')
                    st.line_chart(chart)
                    st.caption('Hari 0 menunjukkan stok awal simulasi. Satuan ' + item['satuan'] + '.')
        with st.expander('Cara membaca prakiraan'):
            evaluation = bundle['forecast_evaluation']
            st.write('Model yang dipakai · ' + evaluation['selected_model'])
            st.caption('Perbandingan memakai riwayat simulasi sampai ' + evaluation['history_end'] + '.')
            st.dataframe(pd.DataFrame(evaluation['metrics']).rename_axis('Model').reset_index(), hide_index=True)

    with draft_tab:
        context = bundle['procurement_context']
        st.subheader('Siapkan daftar belanja')
        st.write('Tulis menu dan jumlah porsi untuk melihat kebutuhan bahan dan perkiraan biaya.')
        if enabled:
            with st.form('ae_procurement_form'):
                message = st.text_area('Permintaan menu dan porsi', value='Buat draft belanja Nasi Kebuli Kambing 30 porsi', max_chars=1000)
                run = st.form_submit_button('Buat draft demo')
            if run:
                try:
                    if not message.strip():
                        raise ValueError('Isi menu dan jumlah porsi terlebih dahulu.')
                    result = call_service('procurement/generate', {**context, 'message':message.strip()}, timeout=30)
                    catalog = {row['id_bahan']:row['nama_bahan'] for row in context['catalog']}
                    shops = {row['id_toko']:row['nama_toko'] for row in context['supplier_offers']}
                    rows = [{'Bahan':catalog.get(item['id_bahan']), 'Jumlah':item['quantity'], 'Satuan':item['unit'],
                             'Supplier':shops.get(item['id_toko']), 'Biaya simulasi Rp':item['estimated_cost_idr'],
                             'Resep sumber':item['source_recipe_id']} for item in result.get('draft_items', [])]
                    st.write(result.get('assistant_message', ''))
                    if rows:
                        st.dataframe(pd.DataFrame(rows), hide_index=True)
                        st.download_button('Unduh draft demo', pd.DataFrame(rows).to_csv(index=False),
                                           'draft_menu_ae.csv', 'text/csv')
                    if result.get('total_estimated_cost_idr') is not None:
                        st.metric('Estimasi biaya simulasi', 'Rp' + format(result['total_estimated_cost_idr'], ',.0f'))
                    st.caption('Periksa bahan, satuan, dan supplier. Gunakan aplikasi Sultaf untuk mengajukan pembelian.')
                except (ValueError, KeyError, TypeError) as error:
                    st.warning('Draft belum bisa ditampilkan. ' + str(error))
        else:
            st.info('Demo panggilan layanan tersedia pada dashboard lokal.')
