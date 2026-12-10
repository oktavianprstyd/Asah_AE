# Catatan kerja AI–DS untuk Sprint 2

Status: keputusan kerja lokal Oktavian, 5 Desember 2026. Data yang tersedia
masih sintetis; dokumen ini belum menyatakan persetujuan tim atau mitra.

## Intent classifier

- Sumber awal: 578 kalimat pada paket handoff Kemal v0.1.0. Label kerja AE per
  baris ada di `docs/intent-labels-oktavian-proposal.csv`; label DS asli tidak
  diubah.
- Oktavian memegang definisi kelas, label final, split, training, dan evaluasi.
  Saat sementara merangkap DS, Oktavian juga memegang versi dataset, pemeriksaan
  duplikat/template, dan pencatatan asal sintetis.
- `urgent_stockout` masih nol baris. Buat data sintetis yang secara eksplisit
  menyebut stok dapur habis dan kebutuhan segera. Pertanyaan stok toko tetap
  `supplier_inquiry`. Tandai semua contoh baru sebagai sintetis buatan AE.
- Kelompokkan kalimat dari template yang sama sebelum train/test split agar
  variasi nama bahan, menu, angka, dan ejaan tidak bocor ke test set.
- Bandingkan dua baseline pada test set yang sama: TF-IDF + Logistic Regression
  dan TF-IDF + Linear SVM. Laporkan macro F1, metrik per kelas, confusion
  matrix, latency, ukuran model, serta keterbatasan data sintetis.

## Data procurement dan RAG

- Paket v0.1.0 menyediakan 61 bahan, 20 resep, 16 toko, dan context JSON untuk
  API. Gunakan ID mapping kode DS ke UUID AE yang sudah disediakan; jangan
  membuat mapping kedua tanpa alasan.
- Alias bahan (`samin`, `basmati`, `kapol ijo`) belum ada dalam payload API dan
  menyebabkan TC029/TC031 gagal. Putuskan field alias dalam kontrak sebelum
  mengandalkan parsing teks bebas.
- TC009/TC016/TC020 membutuhkan aturan `pcs` ke `lembar` untuk roti pita;
  TC027 membutuhkan aturan telur `kg` ke `butir`. Jangan menebak faktor.
- Harga kosong bukan nol; harga fallback historis bukan harga terkini.
- Untuk RAG, indeks hanya dokumen/katalog yang punya ID stabil, sumber, dan
  versi. Evaluasi retrieval terpisah dari kalkulasi jumlah dan biaya.

## Model prediktif stok

Project Plan menugaskan **training dan evaluasi model prediksi stok kepada
Fariz/Kemal (DS)**. Oktavian tercantum pada integrasi metrik stok ke dashboard
dan integrasi/QA alur akhir. Jadi ini deliverable tim, tetapi **bukan model
yang wajib dilatih Oktavian menurut pembagian peran semula**. Jika Oktavian
merangkap DS, pekerjaan tambahan berikut perlu dibuat eksplisit:

1. Tetapkan target: kebutuhan/pemakaian atau risiko stok habis per bahan per
   minggu. Tentukan horizon prediksi dan satuan.
2. Sediakan histori bertanggal: stok awal, pemakaian, restock, stok akhir,
   serta konteks pesanan bila ada. Paket handoff AE saat ini tidak memuat
   histori transaksi yang memadai untuk model prediksi nyata.
3. Latih baseline sederhana dan satu model pembanding dengan split berbasis
   waktu. Gunakan MAE/RMSE untuk jumlah; metrik klasifikasi bila targetnya
   risiko habis. Jangan mencampur MAE dan F1 sebagai metrik yang sama.
4. Simpan prediksi berversi sebagai JSON/API untuk Gurat dan UI. Jika hanya
   memakai histori sintetis, tampilkan sebagai **simulasi**, bukan ramalan
   operasional Sultaf.

## Keputusan sebelum mulai training

- [ ] Bekukan CSV label AE v1 dan catat revisi per `row_id`.
- [ ] Tambah contoh `urgent_stockout` sintetis dengan sumber/versi.
- [ ] Bekukan split berbasis grup template sebelum tuning.
- [ ] Tentukan apakah model prediktif stok dikerjakan Fariz/Kemal atau diambil
      alih Oktavian; tentukan juga siapa menyiapkan histori waktunya.
