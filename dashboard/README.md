# Dashboard mandiri AE

Dashboard hasil model berada sepenuhnya di repo Asah_AE. UI hasil model diadaptasi dari usulan integrasi lokal DS; aplikasi ini tidak mengimpor modul DS atau membutuhkan checkout/PR DS. Analitik transaksi belanja dan estimasi mingguan DS tetap terpisah.

## Isi

- Intent: distribusi kelas dan perbandingan SVM tanpa/dengan bobot, Sastrawi, serta encoder DistilBERT beku + head Logistic Regression. DistilBERT tidak di-fine-tune seluruh encodernya.
- Sentimen/aspek: 25 profil supplier, 59 anotasi parafrasa dari 52 referensi ulasan unik, filter, sumber dan unduhan CSV. Confidence belum dikalibrasi. Model sentimen aktif sintetis dan eksperimen F&B dibedakan.
- RAG: laporan retrieval tersimpan TF-IDF vs E5, dengan metadata filter; exporter tidak menjalankan ulang benchmark.
- Forecast: snapshot proyeksi harian tujuh hari, asumsi tanpa restock, 84 hari histori sintetis untuk 14 bahan. Model dipilih pada holdout yang juga dipakai melaporkan metrik; hasil eksploratif.
- Demo server: intent, sentimen, forecast dan draft generatif via FastAPI AE, tanpa transaksi/pengiriman Telegram.
- Cari supplier: cari nama toko atau produk di profil database lokal dan cek rating, sumber, serta ringkasan ulasan. Endpoint `/api/ai/toko` memakai key server khusus.
- Checklist pengembangan tersedia di [catatan pekerjaan AE](../docs/AE_GAPS_AND_DASHBOARD.md).

## Menjalankan lokal

```bash
python -m pip install -r dashboard/requirements.txt
python -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 18502
```

Snapshot di `dashboard/data/ae_models.json` tersedia di repo. Mode default public menampilkan bukti tanpa membutuhkan FastAPI, database, key LLM atau dataset di repo DS. Mode public menolak panggilan model pada client server meskipun fungsi dipanggil langsung.

## Docker

```bash
docker compose -p sultaf-ae-dashboard -f deploy/compose.dashboard.yml up --build -d --wait
```

Buka http://127.0.0.1:18502. Image dashboard hanya berisi Streamlit/Pandas dan snapshot, bukan generator SLM atau salinan service model. Container non-root dan port hanya di loopback. Pilihan runtime cloud akan memerlukan pengaturan akses yang disepakati sebelum mode local dibuka untuk pengguna internet.

Untuk demo live, salin `dashboard/.env.example` menjadi `.env.dashboard` di root repo. Isi `AE_DASHBOARD_MODE=local` dan alamat/token server. Jalankan Compose dengan `--env-file .env.dashboard`. `AE_DASHBOARD_SERVICE_URL` menunjuk FastAPI; `AE_DASHBOARD_API_URL` menunjuk Express yang menyediakan `/api/ai/toko`. Key `AE_DASHBOARD_AI_KEY` cocok dengan `AI_SUPPLIER_API_KEY` di API. Pada jaringan Docker bersama, gunakan nama container yang dapat di-resolve; host.docker.internal adalah contoh konfigurasi host, bukan alamat produksi yang diasumsikan.

Token hanya berada pada server Streamlit; browser tidak memanggil FastAPI atau endpoint static-key langsung. Jangan memasukkan token ke URL, Vite, localStorage, form input, atau file snapshot.

## Ekspor ulang bukti

```bash
python -m pip install -r ai_service/requirements.txt
python -m tools.export_dashboard
```

Exporter membaca artefak model, data dan laporan dari repo AE. Semua sumber dicatat dengan SHA-256. Ia menghitung inferensi sentimen/aspek dan forecast snapshot; tabel benchmark intent/RAG/F&B dibaca dari laporan yang telah tersimpan. `docs/rag-semantic-local-evaluation.json` mempertahankan laporan lokal terdahulu yang memuat kedua mode embedding, tanpa mengklaim telah dijalankan ulang. Layanan model aktif dapat memakai versi/histori berbeda; hasil live diberi label tersendiri.

Setelah ekspor, rebuild image dashboard. Data rating adalah snapshot sumber dengan tanggal akses; nilai yang belum tersedia tetap kosong. Teks parafrasa tidak disebut kutipan pelanggan asli. Lisensi/izin redistribusi direktori tetap menjadi pekerjaan yang perlu ditutup.

## Tes

```bash
python -m unittest tests.test_dashboard -q
python -m unittest discover -q
```

Delapan tes khusus memeriksa skema/provenance, filter/hasil kosong, mode public, kegagalan layanan, tidak merender secret, kontrak key server, dan pemblokiran endpoint Telegram. Tests UI dilewati bila Streamlit tidak dipasang pada CI service-only; tests client tetap berjalan.

Uji lokal awal: 230 tes repo lulus, termasuk delapan tes dashboard. Satu probe classifier aktif untuk `Cari supplier daging kambing` memberi urgent_stockout; ini temuan kualitas routing, bukan keberhasilan model. Tampilkan hasil classifier apa adanya dan uji versi artefak sebelum perbaikan model. Hasil makro F1 sintetis tidak menjamin klasifikasi kalimat lapangan.
