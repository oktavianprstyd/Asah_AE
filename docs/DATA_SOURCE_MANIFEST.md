# Manifest sumber AE

Diperiksa 15 Desember 2026. File ini melengkapi atribusi di README dan mencatat batas bukti sumber yang tersedia.

| Komponen | Sumber dan versi | Penggunaan dan status |
| --- | --- | --- |
| Katalog, resep, penawaran dan intent | Tim DS A26-CS130, paket v0.1.0 tanggal 4 Desember 2026. [Paket dan manifest checksum](../data_science/handoff/paket_ai_engineer/README.md) | Data sintetis untuk pelatihan, RAG dan draft. ID kode DS dipetakan ke UUID AE melalui CSV mapping. Resep dan penawaran mengacu ke ID katalog yang sama dan divalidasi Pydantic. Status handoff tertulis PROPOSED. Konfirmasi tim tercatat sebagai task integrasi. |
| Intent tambahan AE | [Pembuat dataset dan split](../tools/train_intent.py), seed 42. [Split beku](../models/intent/split.csv) | 578 baris DS ditambah 80 baris AE. Setiap baris punya origin dan group. File split yang digunakan benchmark ditandai SHA-256 dalam laporan evaluasi. |
| Histori stok repo AE | [Generator](../tools/generate_stock_history.py), seed 20261209, 120 hari berakhir 7 Desember 2026 | Histori sintetis per bahan dengan gram, ml atau satuan katalog. Digunakan eksperimen forecast AE. |
| Histori Docker lokal | Generator workspace `.sultaf-vps-local/generate_forecast_demo.py`, seed 20261214, 84 hari berakhir 13 Desember 2026 | 14 profil bahan menghasilkan 1.176 baris, satuan gram dan label synthetic_demo. Stok masuk/keluar seimbang per hari. Seeder Docker mengonversi unit ke Master Bahan dan hanya membuat bahan baru. Generator ini masih berada dalam workspace integrasi lokal. |
| Ulasan sentimen sintetis dan kontak | [Generator AE](../tools/), [laporan sentimen](sentiment-report.json) | Buatan tim untuk pengujian. Model sentimen endpoint memakai artefak hasil data sintetis. |
| Profil dan rating Jogja | [Direktori serta sumber per baris](../data_science/supplier_jogja/README.md) | Snapshot 25 pemasok publik, 14 rating bersumber dan 59 anotasi parafrasa. URL sumber tersedia per baris. Izin redistribusi masing-masing platform belum diverifikasi menyeluruh. Catat tanggal akses saat menampilkan rating. |
| Dataset sentimen F&B | Harris dan Hadi, versi v1. [Zenodo](https://zenodo.org/records/19238471) | Halaman penerbit menyatakan CC BY 4.0, diverifikasi pada audit ini. Eksperimen memakai file Reviews_all_outlets_200.csv. Jumlah hasil preprocessing dicatat berdasarkan file yang diunduh, karena deskripsi halaman menyebut jumlah berbeda. |
| Dataset aspek restoran | Romadhony, 2022, versi 1.0. [Dataverse](https://dataverse.telkomuniversity.ac.id/dataset.xhtml?persistentId=doi%3A10.34820%2FFK2%2FUVHF0F&version=1.0) | Terms of Use menyatakan CC0, diverifikasi pada audit ini. Tag BIO dipetakan ke tiga aspek yang didukung. [Metode dan checksum](FNB_NLP_EXPERIMENT.md) |
| Embedding E5 | [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), revisi 614241f622f53c4eeff9890bdc4f31cfecc418b3 | Model card menyatakan MIT. Checkpoint tetap digunakan oleh encoder, tokenizer dan pembentukan indeks. |
| Encoder benchmark | [DistilBERT multilingual](https://huggingface.co/distilbert/distilbert-base-multilingual-cased), revisi 45c032ab32cc946ad88a166f7cb282f58c753c2e | Model card menyatakan Apache 2.0. Encoder beku dengan head Logistic Regression terlatih. Dipakai sebagai pembanding pada split yang sama. |
| SOP dan panduan | [Knowledge base tim](../knowledge_base/README.md) | Dokumen draft, perlu validasi mitra sebelum menjadi acuan operasional. |
| API model generatif | [DeepSeek](https://platform.deepseek.com/) dan [Gemini](https://ai.google.dev/) | Diakses menggunakan konfigurasi server. Penggunaan mengikuti akun serta ketentuan provider. Secret dikelola lewat environment. |
| Library | [Dependensi runtime](../ai_service/requirements.txt), [semantik](../ai_service/requirements-semantic.txt), [benchmark](../ai_service/requirements-intent-benchmark.txt), [notebook](../notebooks/requirements.txt) | README menautkan situs proyek library yang dipakai. Versi FastAPI dan Pydantic dikunci untuk reproduksi kontrak OpenAPI. |

## Pemeriksaan dataset

Asal data dan izin penggunaan ditinjau per sumber. Izin redistribusi direktori supplier masih terbuka. Konfirmasi paket DS dan akses data mitra menjadi tanggung jawab bersama tim. Bukti source publik di atas diperiksa melalui halaman penerbit pada 15 Desember 2026.
