# Supplier publik di database produksi

Integrasi dipasang 12 Desember 2026 di Asah_API dan container AE. PostgreSQL sekarang memuat 28 toko, termasuk 25 kandidat publik dari dataset Jogja. Empat belas kandidat memiliki rating bersumber dan sebelas memiliki rating kosong.

## Data dan provenance

Rating berasal dari platform dan snapshot direktori dalam [dataset pemasok](../data_science/supplier_jogja/README.md). Rating empat toko beras dicocokkan ulang dengan halaman UlasTempat saat implementasi. Halaman direktori itu diterbitkan pada 2023. Profil dan rating lain tetap memakai snapshot kurasi sebelumnya pada 10 Desember 2026. Rating tersebut belum diverifikasi sebagai rating terkini langsung di Google Maps.

Data teks memuat 59 anotasi parafrasa manual dari 52 ulasan untuk tujuh pemasok. Tanggal ulasan, sumber, referensi lokal dan jenis teks dipertahankan. Rating publik tidak dihitung ulang dari 59 anotasi ini. Anotasi manusia dan prediksi NLP disimpan pada field berbeda.

| Database | Isi |
| --- | --- |
| `Toko.publicId` | Kunci unik direktori JOG-01 sampai JOG-25 untuk impor berulang |
| `Toko.profilPublik` | Metadata asli dataset, bukti produk, sumber, status rating, catatan verifikasi |
| `Toko.ratingPublik`, `jumlahPenilaian`, `urlRating`, `tanggalAkses` | Nilai sumber, jumlah entri yang dilaporkan sumber, tautan dan tanggal akses |
| `Toko.statusVerifikasi` | Kandidat baru memakai PUBLIC_CANDIDATE. Relasi bahan operasional menunggu konfirmasi |
| `Toko.nlpRingkasan` | Distribusi prediksi sentimen dan aspek, cakupan anotasi, status eksperimen |
| `Toko.llmRingkasan` | Produk/aspek yang dipilih DeepSeek dari daftar bukti yang sudah tersedia |
| `SupplierReview` | 59 anotasi beserta URL, referensi, label manual, dan prediksi model |

Migrasi Prisma `20261212160000_public_suppliers` menambah kolom dan tabel dalam transaksi. Impor memakai upsert dalam transaksi. Impor dijalankan ulang dan jumlahnya tetap 25 profil publik, 14 rating dan 59 anotasi. Source API dan database dicadangkan ke `/var/backups/sultaf-suppliers`.

## NLP dan LLM

NLP memakai model eksperimen F&B yang sudah dilatih. Sentimen memakai TF-IDF kata dan Logistic Regression. Deteksi aspek memakai TF-IDF karakter dan Linear SVM. Normalisasi sama dengan proses pelatihan. Semua 59 anotasi sudah memperoleh prediksi.

Hasil transfer sentimen memiliki macro F1 0,473 dan mengenali 0 dari 4 negatif pada set kecil Jogja. Prediksi tersebut diberi status eksperimen. Catatan negatif dalam jawaban diambil dari anotasi sumber agar hasil model tidak menghilangkan keluhan. Model aspek memiliki macro F1 0,755 pada 38 anotasi yang labelnya didukung. [Evaluasi model](FNB_NLP_EXPERIMENT.md).

Enrichment DeepSeek berhasil untuk 25 profil. Produk dan aspek yang dipilih wajib berasal dari daftar bukti. Semua aspek negatif yang teranotasi dipertahankan. [Skrip enrichment](../tools/enrich_supplier_evidence.py).

Saat chat meminta supplier, API mengambil kandidat relevan dari PostgreSQL berdasarkan bukti produk. Endpoint AE `POST /api/v1/supplier/grounded` menerima kandidat tersebut sebagai konteks, termasuk aspek NLP. DeepSeek memilih ID yang relevan. Pilihan divalidasi terhadap ID kandidat. API menampilkan nama, produk, rating, sumber serta catatan dari data tersimpan. Jalur ini memakai retrieval terstruktur dari DB. Indeks Chroma untuk resep masih memakai korpus resep yang sudah ada.

Rating dari platform berbeda tetap ditampilkan dengan asalnya. Perbandingan ini memberi kandidat untuk ditinjau. Harga, ketersediaan dan kemampuan pengiriman memerlukan penawaran yang dikonfirmasi.

## Verifikasi

Typecheck API dan tes adapter lulus. Tes adapter mencakup sumber rating, catatan negatif dan pengabaian ID toko yang tidak berasal dari kandidat. Seluruh 211 tes AE lulus, termasuk kasus ID fiktif, duplikat, nilai bertipe salah dan provider tidak tersedia.

| Pemeriksaan produksi | Hasil |
| --- | --- |
| `GET /api/toko` | HTTP 200, 28 toko, 25 publicId, 14 rating publik |
| Supplier kambing dan rating | HTTP 200, profil publik, rating snapshot, URL sumber, catatan negatif. Request ID 5c5a2e22-1a80-4988-a877-4a6d5519d8dd |
| Supplier ayam dan rating | HTTP 200, kandidat termasuk Daging Ayam Jogja dan supplier lain. Request ID d530576e-8ef7-4721-b19e-a4b53cc9d69b |
| Stok kambing | HTTP 200, tetap 6 kg dan minimum 2 kg |
| Endpoint grounding langsung | HTTP 200, generation_mode=deepseek, selected_ids=[JOG-18] |
| Log AE | Kedua request ID supplier mencapai endpoint supplier/grounded dengan HTTP 200 |

Pengujian dilakukan lewat API publik. Tampilan UI khusus rating masih bergantung pengembangan FE, sementara teks chat sudah menampilkan rating dan sumber. Login browser belum diuji dalam pekerjaan ini.

## Source dan reproduksi

Perubahan API tersimpan di [patch integrasi](../deploy/asah-api-adapter.patch). Terapkan pada source API dasar yang tercatat dalam laporan integrasi sebelumnya, tinjau migrasi, lalu jalankan Prisma migrate deploy sebelum menjalankan API dengan client baru.

Payload enriched produksi tersimpan di `/var/www/asah/asah_api/data_science/supplier_jogja/import_payload.json`. Payload lokal berisi metadata dan prediksi NLP. Jalankan [enrichment](../tools/enrich_supplier_evidence.py) memakai environment provider sebelum impor jika ingin menghasilkan pilihan LLM baru. Impor ulang dapat memakai perintah berikut dari VPS.

```bash
sudo docker compose --project-directory /var/www/asah/asah_api -f /var/www/asah/asah_api/docker-compose.yml run --rm --no-deps -v /var/www/asah/asah_api/data_science/supplier_jogja/import_payload.json:/supplier_import.json:ro api node src/importPublicSuppliers.mjs /supplier_import.json
```

Perubahan schema, migrasi, importer, dataset bersumber dan adapter disertakan dalam rilis Asah_API. Rilis AE menyertakan endpoint grounding, skrip enrichment, tes dan dokumentasinya.
