# Rencana penutupan Tech Stack Data Science · A26-CS130

Audit repo pada 13 Desember 2026 terhadap `main` commit `cdddcab`. Repo DS sudah memiliki pipeline, analisis, dashboard, dan eksperimen prakiraan. Matriks tim mencatat **7/7 Main Quest** dan **11/14 Side Quest** dengan bukti, serta **3 Side Quest parsial**. Bukti analisis kuantitatif masih memakai data simulasi. Rencana ini memakai nomor kriteria dari lembar resmi Asah. [Repo ASAH_DataSains](https://github.com/keymalz/ASAH_DataSains) · [Matriks checklist DS](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/docs/asah_checklist.md).

## P0 · Tutup tiga poin parsial

| Kriteria | Bukti saat ini | Pekerjaan dan hasil yang dibutuhkan |
| --- | --- | --- |
| **SQ-05 / F16 · Dashboard terhubung ke web** | Streamlit Community Cloud tercatat sebagai demo publik berlabel simulasi. Tautan Analitik dibuat di PR FE #5 dan sudah punya bukti browser lokal. | **FS + DS** meninjau dan menggabungkan perubahan dengan cabang frontend yang akan dirilis, lalu menguji di domain staging. Pastikan menu muncul sesuai role dan tautan membuka dashboard dengan label data yang benar. Simpan URL, commit, dan rekaman uji role. [PR #5](https://github.com/Morxidia/asah_frontend/pull/5) |
| **SQ-06 / F18 · Sepakati kebutuhan dan format data Gen AI** | Paket DS ke AE sudah lengkap dengan manifest, pemetaan ID, dan contoh payload. Eksperimen intent urgent stockout diajukan terpisah. Kesepakatan tertulis lintas tim belum tercatat. | **DS + AE + API** sepakati kontrak berversi dan simpan persetujuan di PR atau dokumen kontrak. Cantumkan ID, mapping integer/UUID/kode bahan dan toko, satuan, status penawaran, arti harga kosong, sumber, waktu observasi, serta label sintetis/publik/aktual. Verifikasi contoh payload lintas repo dengan satu input valid dan satu contoh ditolak. Keputusan memakai atau menahan model intent dicatat tersendiri. [Handoff Gen AI DS](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/handoff/GENAI_OKTAVIAN_HANDOFF.md) · [PR AE #1](https://github.com/oktavianprstyd/Asah_AE/pull/1) |
| **SQ-14 / F27 · Prakiraan dipakai di web** | PR FE #6 bertumpuk di atas #5. Ada tab Manajemen dan ekspor `estimasi_permintaan_mingguan.json`. Metode yang dipilih adalah rata-rata empat minggu. | **DS + FS** rebase setelah #5 siap, sepakati cara update JSON atau adapter baca-saja yang sudah dirancang tim, lalu uji endpoint atau artefak dari staging. Cocokkan 2–3 bahan dengan ekspor DS, uji “histori belum cukup”, dan tampilkan minggu target, satuan, metode serta asal data. Lampirkan bukti browser Manajemen plus pemeriksaan Koki dan Logistik. [PR #6](https://github.com/Morxidia/asah_frontend/pull/6) · [Contoh keluaran](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/outputs/integration/estimasi_permintaan_mingguan.json) |

Status PR di atas mengikuti catatan repo DS tentang pengerjaan dan uji lokal. Cocokkan keputusan review dengan tim FS sebelum menyatakan rilis terintegrasi. Untuk semantik estimasi, **FR-09 DS** memperkirakan kuantitas permintaan belanja mingguan. **Forecast AE** memperkirakan pemakaian harian lalu memproyeksikan stok 7 hari. Metrik dan hasilnya perlu diberi nama sesuai target. [Evaluasi FR-09](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/reports/forecast/pemilihan_metode.json) · [Benchmark forecast AE](DS_MAIN_QUEST.md).

Audit Git berhasil menemukan referensi PR FE #5, #6 dan AE #1. Status persetujuan dan merge belum diverifikasi. Health demo Streamlit mengembalikan redirect HTTP 303, dan permintaan lanjutan dari lingkungan audit tidak selesai dalam 18 detik. Lakukan pengecekan dari browser staging sebelum memakai URL sebagai bukti rilis terbaru.

## Pemeriksaan lokal repo DS

Suite upstream menjalankan 186 tes pada Python 3.12 dengan Streamlit 1.55.0, sedangkan CI repo mengunci Streamlit 1.68.0. Hasil awal 182 lulus dan 4 tes dashboard gagal mencari metrik atau tombol setelah interaksi. Di versi lokal, `AppTest` kembali ke halaman default saat rerun setelah `SULTAF_HALAMAN_AWAL` dilepas. Pengujian diagnostik ulang atas seluruh suite menghasilkan **186/186 lulus** saat pembungkus sementara mempertahankan halaman per instance pada setiap rerun. Checkout DS tetap bersih.

Untuk bukti rilis, jalankan suite bawaan di CI dengan dependensi repo. Jika kegagalan muncul di sana, perbaiki fixture `AppTest` agar halaman yang diuji tetap sama pada setiap rerun, lalu ulangi suite tanpa pembungkus diagnostik. [Tes dashboard](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/tests/test_dashboard_app.py) · [Workflow CI](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/.github/workflows/ci.yml).

## P1 · Rapikan bukti Main Quest di repo DS

| Kriteria | Bukti yang sudah ada dan target rilis |
| --- | --- |
| **MQ-01 · Masalah dan peran data** | README bagian masalah, sumber wawancara 22 Oktober, SRS dan project plan. Simpan rujukan yang dapat diakses asesor dan konfirmasi rumusan masalah dari tim. |
| **MQ-02 · Pertanyaan bisnis** | README dan `insight.py` menjawab lima pertanyaan yang bisa dihitung. Tambahkan tautan langsung dari setiap pertanyaan ke panel atau tabel jawabannya. |
| **MQ-03 · Wrangling** | `run_pipeline.py`, `cleaning.py`, notebook audit/EDA, log cleaning, dan lineage. Simpan perintah reproduksi dan versi input dari manifest. |
| **MQ-04 · Analisis dan penjelasan** | Notebook `01_audit_cleaning_eda.ipynb`, KPI dan insight dashboard. Pada demo, bedakan asumsi, proses, hasil simulasi, dan data yang dibutuhkan untuk menilai kondisi riil. |
| **MQ-05 · Rekomendasi** | Blok rekomendasi dashboard. Pilih 2–3 tindakan untuk dipresentasikan bersama ukuran dan batasnya, misalnya bahan yang perlu dicek ulang atau alternatif toko yang perlu dikonfirmasi. |
| **MQ-06 · Hasil bisa dipakai tim** | `outputs/integration`, `outputs/fr09`, kamus data dan paket handoff. Minta satu konsumsi nyata dari AE atau FE, lalu cantumkan input, output, dan cara re-run. |
| **MQ-07 · Pemeriksaan kualitas** | QA, audit leakage, uji KPI hitung manual, dan rekonsiliasi. Cantumkan contoh baris ditolak, alasan, dan berapa baris yang akhirnya bisa dipakai. |

Gunakan notebook dan pipeline yang sudah dimiliki DS. Jika notebook dari AE diperlukan sebagai referensi, tautkan hasil dan jelaskan perbedaan sumber atau target sebelum menggabungkannya. Pertahankan `Pandas`, `NumPy`, `OpenPyXL` dan notebook untuk Main Quest. Gunakan `Streamlit` serta visualisasi dashboard yang sudah diterapkan untuk Side Quest. [Notebook DS](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/notebooks/01_audit_cleaning_eda.ipynb) · [Bukti Main Quest](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/reports/main_quest_bukti.md).

## P2 · Tingkatkan kualitas data dan evaluasi jika data siap

- **API dan DS** sepakati sampel ekspor anonim dari pesanan atau penerimaan yang sudah tercatat. Minimal ada waktu, ID bahan dan toko, kuantitas, satuan, status per item, dan harga dibayar bila tersedia. Draft keranjang belum masuk pengeluaran. Gunakan skema dan policy akses yang disepakati dengan pemilik data. [Kontrak analitik DS](https://github.com/keymalz/ASAH_DataSains/blob/cdddcab/contracts/KONTRAK_DATA_ANALITIK.md).
- **DS** rekonsiliasi jumlah, satuan, duplikasi, periode, harga kosong, serta selisih terhadap rekap yang diotorisasi. Keluarkan laporan cakupan sebelum memasukkan data aktual ke tampilan. Dashboard demo publik tetap memakai simulasi.
- **DS + Fariz** pertahankan rata-rata empat minggu sebagai baseline yang menang validasi repo saat ini. Jika ingin membandingkan SARIMAX, Prophet, atau XGBoost dari master plan, pakai target dan horizon mingguan yang sama, validasi bergulir di data latih, holdout terakhir yang dikunci, dan MAE/RMSE per satuan. Laporkan model tambahan sebagai eksperimen sampai terbukti bermanfaat pada data dan protokol yang sama. [Laporan forecasting DS](https://github.com/keymalz/ASAH_DataSains/tree/cdddcab/reports/forecast).
- **DS + FE** catat jalur update data dashboard dari produksi yang sudah disetujui, pemilik sumber, periode data, dan tanggal pembaruan. Untuk demo, pastikan status simulasi tetap terbaca di halaman dan ekspor.

## Paket bukti untuk pengumpulan

Tautkan satu matriks 21 poin, perintah CI untuk pipeline dan tes, notebook yang dieksekusi, hasil audit data, skema handoff DS ke AE, bukti integrasi dashboard dan prakiraan, serta evaluasi forecast. Simpan commit dan bukti smoke test yang cocok dengan URL yang dibuka asesor.
