# Hasil uji skenario keranjang chat · 13 Desember 2026

API diuji pada PostgreSQL 16 sementara di localhost, termasuk jalur HTTP dengan autentikasi JWT. Keenam migrasi diterapkan berurutan pada database kosong. Respons interpretasi LLM dan pengiriman Telegram diganti fixture. Uji ini memeriksa hasil setelah input dipetakan ke aksi, validasi API, perubahan database, dan status pengiriman.

| Skenario | Hasil |
| --- | --- |
| K01 · Tambah ayam 4,5 kg dari Daging Ayam Jogja | Lulus. Jumlah tersimpan `4.5`, supplier dipertahankan dan berlabel kandidat publik. Bahan tanpa Master Bahan ditandai untuk ditinjau. |
| K02 · Tambah kapulaga 250 g dan muat ulang | Lulus. Kedua item muncul. Respons chat dan GET keranjang konsisten. |
| K03 · Buka percakapan baru, ganti pengguna, dan baca ulang dari direktori konteks baru | Lulus. Keranjang terisolasi per percakapan dan pengguna. Keranjang lama tetap terbaca dari PostgreSQL. |
| K04 · Buat pratinjau saat dua item masih ada | Lulus. Ringkasan berisi ayam dan kapulaga. Jumlah panggilan pengiriman masih nol. |
| K05 · “Ayam nggak jadi” setelah pratinjau | Lulus. Ayam terhapus, kapulaga tersisa dan kode lama tidak dapat digunakan. |
| K06 · Ubah kapulaga ke 300 g | Lulus. Jumlah diperbarui pada item yang sama. |
| K07 · AE mengekstrak 7 kg ketika pengguna menulis 2 kg | Lulus. Klarifikasi dikembalikan dan kunyit tidak masuk keranjang. |
| K08 · Konfirmasi ringkasan baru dari akun atau percakapan berbeda | Lulus. Kedua percobaan tidak mengeksekusi tiket. |
| K09 · Konfirmasi kode sah dua kali bersamaan | Lulus. Stub Telegram menerima satu eksekusi dan ringkasan hanya berisi item yang tersisa. |
| K10 · Ada dua item ayam dari dua toko, lalu pengguna membatalkan “ayam” | Lulus. Chat meminta pilihan. Hapus berdasarkan ID item hanya menghapus baris yang ditunjuk. |
| K11 · Tambah bahan yang sama secara paralel | Lulus. Dua kali 250 g menghasilkan satu item 500 g dan dua revisi. |
| K12 · Hapus item ketika AE sedang menyiapkan tiket | Lulus. Tiket tidak diikat ke versi keranjang baru dan keranjang kosong tidak bisa dipratinjau. |
| K13 · Konfirmasi setelah kode kedaluwarsa | Lulus. Telegram tidak dipanggil. |
| K14 · Koneksi terputus setelah konfirmasi | Lulus. API memberi `delivery_unknown`. Pengulangan kode tidak melakukan pengiriman kedua. |
| K15 · Akses HTTP dengan JWT, tanpa JWT, Logistik, dan ID percakapan invalid | Lulus. Manajemen dan Koki dapat mengakses sesuai rute, tanpa JWT mendapat 401, Logistik 403, ID percakapan invalid 400. Respons `POST /api/chat` juga membawa request ID. |
| K16 · Hapus item milik akun lain dan item sendiri lewat HTTP | Lulus. Akun lain mendapat 404. Pemilik dapat menghapus item dan menerima snapshot terbaru. |

## Reproduksi

Gunakan checkout Asah_API dan alamat PostgreSQL lokal khusus pengujian. Setelah migrasi dan Prisma Client siap, isi `CART_TEST_DATABASE_URL` dengan URL database uji dan jalankan `node test-chat-cart.mjs`. Skrip membuat akun serta toko fixture dan menghapus fixture miliknya saat selesai. Script API yang sama juga memulai proses HTTP loopback dengan JWT uji.

Pengujian ini belum mencakup ketepatan DeepSeek/Gemini mengenali kalimat bebas, rendering widget khususnya pada HP, atau pengiriman ke grup Telegram sungguhan. Ketiganya menjadi kriteria uji bersama FS. [Permintaan perubahan FE](REQUEST_FS_WIDGET_KERANJANG.md).
