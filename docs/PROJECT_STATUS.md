# Status snapshot AE A26-CS130

Diperbarui 12 Desember 2026. Handoff deployment yang sudah aktif ada di [FULL_STACK_HANDOFF.md](FULL_STACK_HANDOFF.md). Repositori `Asah_AE` menyimpan layanan FastAPI dan bukti evaluasi Gen AI. Proyek lengkap dan alur transaksi dimiliki bersama tim Full Stack dan Data Science.

| Area | Sudah tersedia | Batas |
| --- | --- | --- |
| Procurement | Draft bahasa bebas, validasi ID bahan, kalkulasi jumlah, konversi satuan tertentu, dan klarifikasi | Resep serta penawaran aktif dari mitra belum lengkap. Backend menyimpan pesanan setelah konfirmasi. |
| Routing | Endpoint model intent lokal dan router LLM terstruktur untuk integrasi web | Hasil evaluasi baseline intent berlaku untuk data sintetis. Router LLM perlu set evaluasi terpisah. |
| RAG | Pencarian TF-IDF atau Multilingual E5-small dengan ChromaDB + BM25, filter metadata, dan jawaban bertanda sumber | Indeks pemasok publik terpisah. Corpus resep, spesifikasi, dan panduan masih sintetis/draft. Uji browser dan katalog mitra masih terbuka. |
| Supplier | PostgreSQL berisi 25 kandidat publik tambahan, 14 rating bersumber dan 59 anotasi parafrasa dengan prediksi NLP. Rekomendasi membaca DB dan memakai pemilihan bukti DeepSeek. | Rating berupa snapshot sumber. Prediksi NLP masih eksperimen. Penawaran aktual perlu konfirmasi. |
| Stok | Chat dapat membaca stok aktual melalui backend; AE menyajikan prediksi 7 hari | Forecast memakai histori dan stok sintetis. Minimum stok aktual tetap bersumber dari PostgreSQL. |
| Integrasi web | Backend web memanggil FastAPI pada VPS; Koki dan Manajemen dapat memakai chat | Alur produksi dikonfigurasi terpisah. Validasi resep/penawaran serta UAT bersama mitra masih diperlukan. |

## Deployment yang aktif

API dan AE berjalan dalam Docker di VPS. AE memakai container sultaf-ae-ae-1. Service systemd AE lama inactive dan disabled. Source adapter dan migrasi supplier sudah dipasang ke VPS serta disertakan dalam rilis Asah_API. Rilis API terbaru tetap memerlukan verifikasi terhadap perubahan tim setelah commit dasar VPS. [Operasi Docker](AE_DOCKER_VPS.md) · [Bukti supplier](SUPPLIER_DATABASE_INTEGRATION.md).

## Acuan

- **[Asah 2026] Checklist Tech Stack**, kolom Gen AI: tujuh butir Main Quest dan daftar Side Quest.
- **[Asah 2026] Project Plan - A26-CS130**, **SRS Asah Sultaf**, dan **A26-CS130 Interview dan Use Case UMKM**: ruang lingkup produk, kebutuhan fungsional, dan skenario validasi mitra.
- [Kontrak API](API_CONTRACT.md), [peta bukti rubrik](RUBRIK.md), dan [kebutuhan data](DATA_REQUIREMENTS.md) tersedia di repo.
