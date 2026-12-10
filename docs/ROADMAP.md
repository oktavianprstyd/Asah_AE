# Roadmap penyelesaian capstone

Baseline 7 Desember 2026. Tanggal mengikuti spreadsheet timeline, bukan janji bahwa milestone sudah tercapai. Prioritas: alur wajib pengguna berjalan ujung ke ujung sebelum fitur bonus.

| Waktu target | Gate | Hasil yang harus bisa diperagakan | Penanggung jawab utama menurut dokumen |
| --- | --- | --- | --- |
| 7–8 Des | Gate MVP staging | Koki membuat permintaan → AI membuat draft → koki meninjau → staf menerima checklist → status dan dashboard berubah | FS + Oktavian, dukungan DS |
| 9–10 Des | Deploy dan persiapan UAT | Staging/production dapat diakses, akun/peran diuji, skenario UAT dan panduan satu halaman siap | FS, Fariz |
| 11–13 Des | UAT Sultaf | Catat tugas yang berhasil/gagal, waktu respons, klarifikasi AI, penggunaan checklist di ponsel, umpan balik staf | Fariz, Oktavian, FS |
| 13–14 Des | Perbaikan UAT | Bug kritis tertutup; uji ulang alur yang gagal | Semua sesuai area |
| 15–18 Des | Pembekuan fitur | Fokus bug kritis, dokumentasi, tabel model, video demo, tautan deploy; hindari fitur bonus baru | Semua |
| 18–20 Des | Finalisasi | Periksa bukti rubrik, tautan, akses demo, berkas dan pengumpulan paling lambat 20 Desember | PM/tim |

## Urutan kerja dari kondisi lokal

1. **Integrasi kontrak:** Gurat/FS menghubungkan Express ke FastAPI dengan token server; FE hanya berbicara ke Express. Cocokkan contoh request/response dan error. Lihat [INTEGRATION.md](INTEGRATION.md).
2. **Data dan alur belanja:** Pastikan katalog, resep, penawaran, alias, dan satuan konsisten dengan database. Draft bisa diedit; tombol konfirmasi harus milik backend, bukan otomatis dijalankan AI.
3. **Dashboard dan prediksi:** FS menampilkan status dari DB. DS menentukan apakah model prediksi stok layak berdasarkan histori; bila belum, tampilkan metrik deskriptif dan simulasi secara jujur.
4. **Kualitas AE:** Uji pertanyaan nyata yang ditulis di luar template, 10 pertanyaan di luar konteks, kualitas sitasi RAG, timeout, dan fallback. Bekukan hasil uji sebelum menulis klaim rubrik.
5. **UAT dan rilis:** Uji di ponsel dengan peran Koki/Staf/Manajemen, jalankan ulang tes kontrak, lalu dokumentasikan masalah yang tersisa.

## Gate per peran

- **Koki:** bisa membuat, meninjau, mengedit, dan mengirim permintaan tanpa AI menjalankan transaksi otomatis.
- **Staf logistik:** hanya melihat tugas yang diizinkan, memakai checklist ponsel, dan perubahan status tersimpan di DB.
- **Manajer:** melihat status, rekap pengeluaran, dan rekomendasi yang menyebut sumber/tanggal serta label simulasi bila datanya sintetis.

Urutan upgrade dan batas akses tiap peran ada di [USER_ROLES.md](USER_ROLES.md). Gate MVP perlu menguji alur Koki → Staf → Manajer, bukan hanya respons chatbot.

## Scope setelah gate MVP

Bot Telegram, model sentimen, local SLM, upload CSV, dan optimasi tambahan masuk setelah alur wajib stabil. Tidak satu pun boleh menghalangi checklist belanja manual saat AI gagal.
