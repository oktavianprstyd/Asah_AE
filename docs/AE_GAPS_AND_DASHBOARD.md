# Kekurangan AE dan dashboard mandiri

Penyesuaian mengikuti keputusan pengguna: PR integrasi DS dibatalkan; dashboard hasil model dipindahkan ke repo AE. SLM lokal tidak dikerjakan. Workbook project plan akan diperbarui pengguna; tersedia draft DOCX terpisah untuk diedit.

## Prioritas yang belum selesai

1. Kualitas routing pada data percakapan: probe layanan lokal `Cari supplier daging kambing` memberi urgent_stockout. Recall urgent pada laporan SVM berbobot juga hanya 0,50 walaupun macro F1 0,8797. Periksa versi model/runtime, perluas evaluasi per kelas dan contoh follow-up, kemudian putuskan perubahan data/model. Jangan memakai test set beku untuk tuning.
2. Sumber dan izin: daftar sumber/library tersedia, tetapi izin redistribusi direktori supplier dan penerimaan paket DS masih perlu disepakati. Data transaksi mitra belum tersedia; proyeksi/gramasi demo harus tetap berlabel sintetis.
3. Verifikasi rilis: jalankan empat alur intent/RAG di pasangan API–FE terbaru, catat versi image/commit/request ID, dan buktikan mode E5/ChromaDB aktif serta sumber jawaban. Laporan benchmark lokal tersedia; itu berbeda dari pembuktian versi online terbaru.
4. Sign-off kontrak dan skema: PR API #3 dan FE #15 masih membutuhkan review tim; jangan menganggap skema yang diuji lokal sudah berlaku di VPS. Static key toko AI tetap terpisah dari JWT FE.
5. Bukti akhir: ulangi approval Koki/Manajemen dan konfirmasi Telegram pada rilis final, serta uji URL Swagger yang dapat digunakan asesor. UAT lokal terdahulu sudah mencatat pesan uji, bukan bukti rilis baru.

## Yang ditutup oleh pekerjaan dashboard

- Hasil model sekarang memiliki Streamlit mandiri di `dashboard/app.py`, tanpa runtime dependency ke DS.
- Bukti sentimen/aspek, komparasi intent, forecast simulasi dan RAG ditampilkan dengan label/provenance dan sumber. Ekspor ulang memakai `tools/export_dashboard.py` dari repo AE.
- Inferensi/model dan pembacaan TokoAI melalui HTTP hanya dijalankan server dengan token/key environment. Tidak menambahkan aksi pembelian/Telegram ke dashboard.
- Dockerfile.dashboard dan deploy/compose.dashboard.yml tersedia. Port lokal 18502 terpisah dari dashboard DS 18501.
- Tes snapshot/UI/client sebanyak 8 lulus; keseluruhan repo 230 tes lulus dalam pemeriksaan lokal awal.

## Catatan perbandingan terhadap Excel

Syarat inti dan banyak Side Quest mempunyai implementasi/bukti lokal. Jangan mengklaim semua butir telah diterima sebelum validasi rilis dan kesepakatan tim. Sastrawi melakukan stemming, bukan lemmatisasi. Template prompt memakai Python/Pydantic, bukan LangChain. Transfer learning memakai encoder DistilBERT beku dengan head terlatih. Perbedaan terhadap pilihan library Excel harus dijelaskan sebagai keputusan implementasi, bukan disembunyikan.

Sumber audit: sheet `1. Gen AI (Oktavian)` pada workbook master plan, docs/AUDIT_TECH_STACK_2026-12-15.md, docs/DATA_SOURCE_MANIFEST.md dan laporan dalam dashboard/data/ae_models.json. Proyeksi stok menggunakan holdout yang sama untuk memilih dan melaporkan model; ini masih eksploratif.
