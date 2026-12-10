# Status snapshot AE A26-CS130

Snapshot 10 Desember 2026. Repositori `Asah_AE` menyimpan layanan FastAPI dan bukti evaluasi Gen AI. Proyek lengkap dan alur transaksi dimiliki bersama tim Full Stack dan Data Science.

| Area | Sudah tersedia | Batas |
| --- | --- | --- |
| Procurement | Draft bahasa bebas, validasi ID bahan, kalkulasi jumlah, konversi satuan tertentu, dan klarifikasi | Resep serta penawaran aktif dari mitra belum lengkap. Backend menyimpan pesanan setelah konfirmasi. |
| Routing | Endpoint model intent lokal dan router LLM terstruktur untuk integrasi web | Hasil evaluasi baseline intent berlaku untuk data sintetis. Router LLM perlu set evaluasi terpisah. |
| RAG | Pencarian TF-IDF/ChromaDB + BM25, filter metadata, dan jawaban bertanda sumber | Corpus masih sintetis/draft. Embedding semantik dan uji jawaban akhir dari katalog nyata masih terbuka. |
| Supplier | Direktori/relasi bahan operasional dibaca dari backend web. AE punya prototipe penilaian aspek. | Penawaran aktif dan ulasan asli belum cukup untuk pemeringkatan operasional. Kontak demo adalah sintetis. |
| Stok | Chat dapat membaca stok aktual melalui backend; AE menyajikan prediksi 7 hari | Forecast memakai histori dan stok sintetis. Minimum stok aktual tetap bersumber dari PostgreSQL. |
| Integrasi web | Backend web memanggil FastAPI pada VPS; Koki dan Manajemen dapat memakai chat | Alur produksi dikonfigurasi terpisah. Validasi resep/penawaran serta UAT bersama mitra masih diperlukan. |

## Acuan

- **[Asah 2026] Checklist Tech Stack**, kolom Gen AI: tujuh butir Main Quest dan daftar Side Quest.
- **[Asah 2026] Project Plan - A26-CS130**, **SRS Asah Sultaf**, dan **A26-CS130 Interview dan Use Case UMKM**: ruang lingkup produk, kebutuhan fungsional, dan skenario validasi mitra.
- [Kontrak API](API_CONTRACT.md), [peta bukti rubrik](RUBRIK.md), dan [kebutuhan data](DATA_REQUIREMENTS.md) tersedia di repo.
