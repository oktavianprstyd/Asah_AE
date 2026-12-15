# Serah terima Sultaf untuk penerus

Pembaruan lokal 15 Desember 2026. Mulai dari bagian terbaru di bawah; bagian 13 Desember dipertahankan sebagai riwayat.

## Status terbaru — lokal, belum dirilis

Review lanjutan 15 Desember: pengguna menyetujui merge AE #2 setelah review dan CI lulus, tanpa deploy. API #1 sudah merged pada `a2bcdcc` dan terpasang di VPS beserta migration keranjang/pengajuan. Audit runtime AE menunjukkan kontrak lama yang menolak field keranjang dengan 422. Payload lengkap adapter sudah diberi tes HTTP regresi; perbaikan parser respons cloud menolak konten nonteks dan menangani kandidat Gemini yang malformed. Setelah merge AE, tim FS tetap perlu memasang source dan rebuild/recreate container AE untuk mengatasi mismatch VPS. Informasi audit awal di bawah dipertahankan sebagai riwayat.

- Audit VPS menunjukkan API bersih pada main `4c7ddf5` dan 28 file yang dibandingkan cocok dengan container; `mergevps` sudah ancestor main. FE publik masih berasal dari `/var/www/asah_kece_v1/dist`, dengan perubahan source belum dikomit. Snapshot 100 file beserta checksum disimpan pada workspace `.sultaf-vps-local/preserved-vps-fe-20261215`. VPS tidak diubah.
- Integrasi FE lokal ada pada `~/.codex/worktrees/full-integration/asah_frontend`, branch `local/full-integration` berbasis `fee232a`; API pada `~/.codex/worktrees/forecast-express/Asah_API` berbasis Express/Joi `4c7ddf5`. DS pada `~/.codex/worktrees/ae-dashboard/ASAH_DataSains` berbasis `7faca73`. Jangan pakai checkout `.api-publish` sebagai runtime terbaru.
- UAT Docker lokal lulus 13 pemeriksaan dengan login password. Pengajuan Koki #13 disetujui Manajemen dan satu pesan simulasi terkirim ke SultafGrup setelah konfirmasi. Replay kode ditolak; pengajuan #14 ditolak. Snapshot pengajuan bertahan ketika keranjang diedit. Stok, pergerakan dan jumlah pesanan tidak berubah. [Laporan UAT](local-uat-delivery.json).
- Web uji `http://127.0.0.1:5201`; dashboard model `http://127.0.0.1:18501/ai`. Halaman model menampilkan intent, forecast AE, generasi menu cloud dan sentimen. Data sintetis tetap dilabeli. SLM lokal tidak digunakan sesuai instruksi pengguna.
- Migrasi keranjang dan pengajuan ada pada worktree API lokal; belum diterapkan ke VPS pada pekerjaan ini. Pengajuan chat ke tab Pesanan FS tetap ditunda. Pengguna telah menyetujui commit/push branch dan pembuatan draft PR lintas repo. Merge dan deploy belum diizinkan; VPS ditangani FS.

## Acuan historis 13 Desember

## Repo dan versi

| Komponen | Acuan yang terakhir dikonfirmasi | Peran |
| --- | --- | --- |
| Asah_API | [main a42c984](https://github.com/Morxidia/asah_api/commit/a42c984d9ef47966dc4af14896586cebf205a55f) | JWT dan role, PostgreSQL, API publik, konteks per pengguna, serta adapter AE |
| Asah_AE | [main 53aa1d1](https://github.com/oktavianprstyd/Asah_AE/commit/53aa1d1dd37eca0b4cf6ce2b4aa2cadde7b7b760) | FastAPI internal, interpretasi, draft, RAG, prediksi simulasi, dan Telegram |
| Full Stack | [Handoff Full Stack](FULL_STACK_HANDOFF.md) | Kontrak publik dan tugas FE, API, serta AE |
| DS | [Bukti DS](DS_MAIN_QUEST.md) dan [eksperimen NLP](FNB_NLP_EXPERIMENT.md) | Notebook, evaluasi, data, dan batas klaim |

Checkout kerja API ada di `.api-publish` pada workspace ini. Checkout AE ada di `Asah_AE`. Folder `.asah-api-review` adalah snapshot review lama. Gunakan GitHub sebagai acuan cabang dan cek perubahan lokal saat membuka workspace.

Deploy 13 Desember memakai API `asah_api-api-1` di port 3010 dan AE `sultaf-ae-ae-1` di loopback port 8000. Image kandidat dibangun dari source VPS aktif, lalu diuji sebelum trafik dialihkan. Source pada GitHub masih di commit pada tabel dan punya perubahan tim yang perlu diuji sebagai rilis penuh. [Bukti API](STAGING_API_VERIFICATION.md) · [Operasi dan rollback AE](AE_DOCKER_VPS.md) · [Migrasi supplier](SUPPLIER_DATABASE_INTEGRATION.md).

## Perubahan 13 Desember

- Barang masuk. Permintaan eksplisit seperti “saya habis beli daging ayam 12,5 kg masukin ke database” menampilkan status belum tercatat dan instruksi sesuai role. Koki diarahkan ke Manajemen atau Logistik. Pertanyaan tentang riwayat tetap bisa dibaca. Alur tulis dari chat masih perlu desain dan konfirmasi tim.
- Daftar stok, draft, dan pencarian supplier mengikuti filter bahan aktif apabila Prisma Client mengenali kolom `BahanBaku.aktif`. Schema VPS yang lebih lama belum memiliki kolom tersebut. Kandidat publik tetap bisa muncul untuk produk tanpa relasi pemasok operasional.
- Jawaban stok memakai satuan dan format angka Indonesia. Draft menampilkan baris per bahan. Supplier menampilkan kandidat bernomor, rating, catatan ulasan, dan sumber di bagian akhir. FE perlu mempertahankan pindah baris dan membungkus URL pada lebar sempit.
- Telegram. Pengguna bisa menulis `Kirim Telegram: Tolong cek stok ayam.` atau `Kirim draft tadi ke Telegram`, lalu membalas `Konfirmasi Telegram <kode>` sesuai pratinjau. Kode berlaku untuk akun dan percakapan yang sama. AE memakai bot dan grup dari environment server. Tiket AE sekali pakai dan kedaluwarsa saat AE restart. Setelah timeout pengiriman, cek grup sebelum membuat tiket baru.
- OpenAPI lokal dihasilkan dari FastAPI. Salinan versi 13 Desember mencakup endpoint pratinjau Telegram dan bisa diperiksa melalui `python -m tools.export_openapi --check`.

Perubahan 13 Desember sudah aktif di VPS dan checkout lokal, serta belum dipush ke GitHub. Untuk menerapkannya ke checkout Asah_API yang bersih, tinjau [patch API lanjutan](../deploy/asah-api-chat-polish.patch) terhadap acuan `a42c984`. Patch lama `asah-api-adapter.patch` mencatat integrasi dasar dan migrasi 12 Desember.

## Verifikasi dari checkout

Jalankan dari root Asah_AE dengan dependensi Python terpasang.

```powershell
python -m tools.export_openapi --check
python -m unittest discover -q
python -m tools.evaluate_procurement
python -m tools.evaluate_rag
```

Dari root Asah_API, gunakan Node 26 dan isi konfigurasi database sesuai environment. `prisma generate` hanya menghasilkan client, sedangkan `prisma migrate deploy` mengubah skema database target.

```powershell
npm ci
npm run typecheck
npm run test:adapter
```

Tes Telegram lokal memakai mock. Tes tersebut mencakup pratinjau tanpa kirim, konfirmasi ganda, penolakan kode lintas pengguna dan percakapan, serta status saat konfigurasi bot kosong.

## Uji penerimaan sebelum rilis

| Uji | Hasil yang diharapkan |
| --- | --- |
| Login widget sebagai Koki dan Manajemen | Keduanya bisa membuka chat. Logistik mendapat 403 bila memanggil endpoint. Kredensial koleksi Postman sebelumnya mendapat 401. |
| “Cek stok daging kambing”, lalu “yang tadi berapa?” | Nama dan jumlah cocok dengan API barang. Respons punya request ID yang juga muncul di log AE. |
| “Saya habis beli daging ayam 12,5 kg, masukin ke database” | Instruksi ke Barang Masuk sesuai role dan jumlah transaksi serta stok tidak berubah. |
| Rekomendasi supplier ayam beserta rating | Profil, rating bersumber dan tautan terbaca di viewport ponsel. |
| “Kirim Telegram: Cek stok ayam” | Pratinjau muncul. Untuk tes pengiriman sungguhan, gunakan grup uji yang ditetapkan tim dan periksa satu pesan diterima setelah konfirmasi. |
| Ulangi kode atau ubah percakapan | Pengiriman kedua tidak terjadi. |
| Buat draft dan minta rekomendasi restock | Draft tetap meminta tinjauan. Forecast tetap berlabel simulasi. |

Rilis AE yang menyediakan endpoint pratinjau sebelum rilis adapter API pasangannya. Verifikasi health dan kompatibilitas AE internal, lalu ulangi uji widget dengan akun valid. Simpan bukti berupa HTTP status, request ID dan versi image tanpa menyertakan token.

## Prioritas penerus

1. Bawa perubahan 13 Desember ke kedua repo dan pilih tag rilis. Jalankan uji widget dan buktikan pengiriman ke grup Telegram uji.
2. Untuk pencatatan pembelian dari chat, gunakan transaksi Barang Masuk yang sudah ada. Sepakati role, konfirmasi, kecocokan bahan dan toko, satuan, harga bila diperlukan, serta idempotensi. Validasi ulang memakai DB sebelum commit transaksi.
3. Untuk forecast operasional, minta histori mutasi dan saldo bertanggal dari tim API. Catat zona waktu, satuan, transaksi koreksi, dan rentang data. Rekonsiliasi sebelum melatih ulang. Notebook sekarang menggunakan simulasi dan menemukan 247 baris yang perlu direkonsiliasi.
4. Untuk supplier, basis DB saat deployment teruji berisi 25 kandidat publik, 14 rating snapshot dan 59 anotasi dari 52 ulasan. Jangan gunakan prediksi sentimen eksperimen sebagai penentu kualitas. Pada uji transfer sebelumnya model F&B mendeteksi 0 dari 4 anotasi negatif. Harga, stok dan relasi pemasok perlu dikonfirmasi.

Token AE, kredensial bot, JWT, konfigurasi database dan file konteks chat dikelola di environment server. Gunakan placeholder dari `.env.example` untuk pengembangan dan minta akses melalui pemilik infrastruktur tim.
