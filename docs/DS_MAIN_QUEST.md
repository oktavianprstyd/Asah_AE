# Data Science Main Quest · Sultaf Smart Procurement

Peta bukti untuk tujuh butir Data Science pada **Asah 2026 Checklist Tech Stack**, lembar **Tech Stack - 3 LP**. Nama notebook mengikuti **Tech Stack Master Plan A26-CS130**. Pekerjaan ini tersimpan di checkout `Asah_AE` sebagai bahan handoff ke repo DS.

| Main Quest | Bukti |
| --- | --- |
| 1. Pahami masalah UMKM | Koki perlu mengetahui bahan yang perlu dibeli dan logistik perlu membandingkan penawaran. Manajemen memerlukan hasil yang bisa diperiksa sebelum menentukan pembelian. Histori pemakaian, stok minimum, penawaran, dan nota mendukung keputusan tersebut. [Konteks aplikasi](../README.md#alur-aplikasi) |
| 2. Rumuskan pertanyaan bisnis | Berapa kebutuhan rempah per minggu, kapan harga melonjak, supplier mana yang lebih murah, dan berapa potensi penghematan? [Pertanyaan dan metode EDA](../notebooks/02_exploratory_data_analysis.ipynb) |
| 3. Lakukan data wrangling | Parsing tanggal, kunci unik, tipe dan ketersediaan, validasi referensi, satuan baku, serta audit saldo. [Notebook wrangling](../notebooks/01_data_wrangling.ipynb) |
| 4. Analisis dan jelaskan hasil | Profil pemakaian mingguan, perbandingan harga per kg, ilustrasi selisih biaya, serta identifikasi data yang perlu dikumpulkan untuk lonjakan harga. [Notebook EDA](../notebooks/02_exploratory_data_analysis.ipynb) |
| 5. Sajikan rekomendasi | Periksa median pemakaian sebelum menyusun kebutuhan, pakai p90 untuk meninjau skenario minggu sibuk, dan konfirmasi harga, ongkir serta minimum order sebelum menyetujui pembelian. [Rekomendasi di notebook EDA](../notebooks/02_exploratory_data_analysis.ipynb) |
| 6. Bagikan hasil yang bisa dipakai ulang | Petunjuk reproduksi dan skema artefak tersedia di bawah. Sumber harga, toko dan katalog didokumentasikan dalam [paket handoff](../data_science/handoff/paket_ai_engineer/README.md). |
| 7. Periksa data dan analisis | 7.320 observasi harian untuk 61 bahan, 247 ketidaksesuaian saldo dengan arus stok, dan 0 perbedaan terhadap snapshot terakhir. Dari 436 penawaran, 362 lolos filter harga valid dan tersedia. Persetujuan penggunaan operasional menunggu data riil yang direkonsiliasi. [Pemeriksaan di notebook wrangling](../notebooks/01_data_wrangling.ipynb) |

Dalam 17 minggu lengkap simulasi, median pemakaian kapulaga hijau adalah 2,28 kg per minggu dan p90 sebesar 2,69 kg. Tiga penawaran beras basmati pada 30 November 2026 berkisar Rp50.500–Rp60.500/kg. Selisih Rp10.000 untuk 1 kg mengasumsikan ongkir dan syarat minimum order setara. [Tabel dan grafik EDA](../notebooks/02_exploratory_data_analysis.ipynb).

## Menjalankan ulang

Dari root `Asah_AE`, pasang dependensi analisis pada lingkungan Python yang dipakai Jupyter.

```powershell
python -m pip install -r notebooks/requirements.txt
python -m jupyter lab
```

Jalankan notebook [01 · Data wrangling](../notebooks/01_data_wrangling.ipynb), [02 · EDA](../notebooks/02_exploratory_data_analysis.ipynb), lalu [04 · Forecasting](../notebooks/04_forecasting_model.ipynb). Notebook 04 dapat dijalankan mandiri dan mencakup rekayasa fitur lag, rata-rata tujuh hari dan indikator akhir pekan yang direncanakan untuk notebook 03.

| Artefak dalam `.local_data/ds/` | Isi dan pemakaian |
| --- | --- |
| `stock_history.csv` | Satu baris per bahan dan hari. `keluar` memuat pemakaian di `satuan` asli. `selisih_di_luar_toleransi` menandai mutu rekonsiliasi. |
| `valid_offers.csv` | Satu harga simulasi terbaru dan tersedia per pasangan `id_toko` dan `id_bahan`. `harga_per_satuan_baku` dinyatakan dalam rupiah per `satuan_baku`. |
| `quality.json` | Ringkasan cakupan, rekonsiliasi, dan `valid_for_operational_use` untuk membatasi penggunaan. |
| `weekly_spice_usage.csv` | Median dan p90 jumlah pemakaian rempah per minggu penuh, masing-masing dalam satuan bahan. |
| `price_comparison.csv` | Min/maks Rp/kg, tanggal penawaran, jumlah toko, dan contoh selisih untuk 1 kg bahan yang punya minimal dua penawaran valid. |
| `forecast_holdout.json` | Metrik per bahan dan satuan, hasil pembanding, dan contoh satu horizon. Versi yang dapat diperiksa langsung tersedia di [laporan benchmark](ds-forecast-holdout.json). |
| `restock_projection.json` | Contoh payload dari fungsi forecast AE. Dashboard dapat memakai `items`, `horizon_hari`, dan `data_label`. Tampilkan label simulasi di dekat proyeksi. [Kontrak endpoint](API_CONTRACT.md) |

## Model pemakaian dan proyeksi stok

Moving average 7 hari, regresi linear, dan Gradient Boosting dari scikit-learn diuji pada 30 hari terakhir dengan prediksi 7 hari per tanggal awal. MAE dan RMSE dikelompokkan per satuan. Macro WAPE memberi bobot sama pada setiap bahan dengan total pemakaian positif. Hasilnya 28,38% untuk moving average, 24,54% untuk regresi linear, dan 25,53% untuk Gradient Boosting. Regresi linear memiliki error persentase terendah dalam simulasi ini. [Notebook dan grafik](../notebooks/04_forecasting_model.ipynb) · [Hasil per bahan](ds-forecast-holdout.json).

Benchmark memakai Pandas, NumPy, dan scikit-learn. Gradient Boosting ditambahkan sebagai pembanding nonlinier dengan dependensi AE yang sudah tersedia. SARIMAX, Prophet dan XGBoost tercantum sebagai opsi di master plan dan belum dibandingkan. Notebook menghasilkan bukti tambahan. Model aktif AE masih dipilih oleh evaluasi bawaan layanan dan dashboard Streamlit/Plotly masih tercatat sebagai Side Quest.

## Data untuk validasi mitra

Histori pemakaian dan harga dalam analisis ini sintetis. Snapshot harga memberi perbandingan antar toko, sementara analisis tanggal lonjakan memerlukan rangkaian harga untuk toko dan bahan yang sama. Validasi penghematan memerlukan nota pembelian yang memuat tanggal, bahan, satuan, jumlah, toko, harga, dan biaya pengiriman. Sebelum memakai angka forecast untuk restock, periksa rekonsiliasi mutasi dan uji ulang holdout dengan data Sultaf.
