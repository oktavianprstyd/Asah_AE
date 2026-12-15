# Permintaan ke tim FS · widget chat dan keranjang belanja Sultaf

Tolong siapkan perubahan widget di branch fitur `asah_frontend` untuk direview tim. Targetnya, Koki dan Manajemen bisa mengetik pesan panjang dengan nyaman, meninjau isi keranjang, menghapus item yang batal, dan mengirim ringkasan ke Telegram setelah konfirmasi. [Repo frontend](https://github.com/Morxidia/asah_frontend)

## 1. Kolom ketik dan tampilan pesan

- Ganti input satu baris di `src/components/ChatBot/ChatBox.tsx` dengan kolom yang membungkus teks sesuai lebar panel dan otomatis bertambah tinggi. Setelah mencapai batas yang nyaman di HP, kolom bisa digulir dan tombol **Kirim** tetap terlihat.
- Pertahankan pindah baris pada bubble pesan. Kata panjang dan tautan sumber harus membungkus tanpa membuat panel bergeser atau bergulir horizontal.
- Di desktop, Enter mengirim dan Shift+Enter membuat baris baru. Tombol **Kirim** tetap tersedia. Saat keyboard sedang menyusun karakter, Enter menyelesaikan penyusunan. Sesudah kirim, tinggi kolom kembali ke satu baris.
- Periksa `ChatBot.css` dan `ChatService.ts` saat menyambungkan perubahan. Checkout yang diperiksa sudah punya aturan pembungkus pada bubble. Input masih satu baris.

## 2. Isi keranjang di dalam chat

- Tampilkan area **Keranjang** dengan jumlah item. Saat dibuka, tampilkan nama bahan, jumlah dan satuan, serta supplier tiap item jika tersedia. Angka desimal tampil dalam format Indonesia, misalnya **4,5 kg**. Untuk data yang belum tersedia, tampilkan statusnya secara eksplisit.
- Gunakan isi keranjang terbaru dari API. Tambahan lewat chat muncul di daftar, termasuk item dengan nama mirip dari supplier berbeda. Tombol **Hapus** bekerja pada ID item yang dipilih.
- Selama penghapusan berlangsung, cegah klik ganda pada item yang sama. Setelah berhasil, tampilkan daftar terbaru. Jika gagal, tampilkan pesan singkat dan sediakan cara mencoba lagi. Hasil akhir harus tetap sesuai respons API.
- Pertahankan `conversationId` untuk percakapan yang sama, termasuk setelah refresh. Percakapan baru memakai ID baru. Saat logout atau berganti akun, bersihkan keranjang dan riwayat yang sedang tampil, lalu muat data sesuai akun aktif.

## 3. Ringkasan Telegram

1. Tombol **Kirim ke Telegram** tersedia saat keranjang berisi item. Klik pertama meminta pratinjau berisi seluruh item, jumlah, satuan dan supplier yang masih tercatat.
2. Tampilkan pratinjau dengan tombol **Konfirmasi kirim** dan **Kembali**. Klik konfirmasi memanggil API dengan referensi pratinjau yang sedang ditampilkan. Jika isi keranjang sudah berubah, minta pratinjau baru.
3. Tampilkan **Terkirim** setelah API mengonfirmasi pengiriman. Bedakan hasil berhasil, mode uji, dan hasil yang belum bisa dipastikan. Saat status belum pasti, arahkan pengguna mengecek grup sebelum mengulang.

## 4. Koordinasi kontrak FE dan API

API chat yang tersedia menerima `POST /api/chat` dengan JWT pengguna, `pesan`, dan `conversationId` opsional. Keranjang sudah diimplementasikan di checkout API lokal. FE dapat mulai mengerjakan kolom ketik dan menguji panel dengan respons tiruan atau API pengembangan.

Sebelum menghubungkan tombol, tolong sepakati dan dokumentasikan hal berikut di PR bersama tim API dan AE.

| Bagian | Yang perlu disepakati |
| --- | --- |
| Baca keranjang | Cara memuat isi saat chat dibuka atau halaman di-refresh. Respons memuat versi keranjang, ID item, bahan, jumlah, satuan, dan supplier. |
| Perubahan keranjang | Cara UI menerima data terbaru setelah aksi chat dan cara tombol menghapus item berdasarkan ID. Aksi yang masih diproses atau ditolak perlu status yang bisa ditampilkan. |
| Telegram | Cara meminta pratinjau dan mengonfirmasi pengiriman, referensi pratinjau beserta versi keranjangnya, serta respons untuk versi yang sudah berubah atau konfirmasi ulang. |
| Akses | Koki dan Manajemen memakai JWT melalui API bisnis. Status izin dan error diterjemahkan menjadi pesan yang bisa ditindaklanjuti di widget. |

Penyimpanan keranjang, validasi item, dan pengiriman Telegram dikelola API dan AE. Gunakan `GET /api/chat/cart?conversationId=<id>` untuk muat ulang isi. Tombol **Hapus** memakai `DELETE /api/chat/cart/items/:id?conversationId=<id>`. Untuk pratinjau dan konfirmasi, gunakan `POST /api/chat` dengan pesan `Kirim keranjang ke Telegram` atau `Konfirmasi Telegram <kode>` dan `conversationId` yang sama. Respons pratinjau menyediakan `telegram.code`, `telegram.preview`, `telegram.version`, dan `telegram.expiresAt`. Setelah mutasi, ambil snapshot `cart` dari respons. Kontrak detail ada di `docs/AE_INTEGRATION.md` pada checkout Asah_API lokal. [Pembagian tugas](FULL_STACK_HANDOFF.md).

## 5. Kriteria penerimaan

| Uji | Hasil yang diharapkan |
| --- | --- |
| Ketik pesan panjang di HP dan desktop | Kolom ketik bertambah tinggi, bubble dan URL membungkus, tombol kirim tetap bisa dipakai. |
| Ketik “Beli ayam 4,5 kg dari Daging Ayam Jogja”, lalu tambahkan “250 g kapulaga” | Dua item tampil. Ayam tetap **4,5 kg** dan supplier pilihannya masih tercatat. |
| Ketik “ayam nggak jadi” atau klik **Hapus** pada ayam | Ayam hilang, kapulaga tetap ada. Jika perintah chat merujuk ke dua item ayam, asisten meminta pengguna memilih item. |
| Refresh, buka percakapan baru, lalu ganti akun | Refresh memuat keranjang yang sama. Percakapan baru dan akun lain menampilkan keranjang masing-masing. |
| Buat pratinjau Telegram, ubah isi keranjang, lalu coba konfirmasi pratinjau lama | Pratinjau lama ditolak. Pratinjau baru menampilkan hanya item yang masih ada. |
| Konfirmasi dua kali pada grup Telegram uji | Paling banyak satu pesan diterima dan status di widget sesuai hasil API. |

**Uji tambahan untuk laporan halaman putih.** Jika masalah muncul lagi saat uji widget, catat perangkat, browser, langkah sebelum halaman putih, pesan Console pertama, dan request yang gagal. Pemeriksaan sebelumnya menunjukkan halaman, JavaScript, dan CSS merespons HTTP 200. Penyebab di browser belum dikonfirmasi.

**Yang dikirim balik ke tim.** Link branch atau PR, contoh respons keranjang dan Telegram yang sudah disepakati dengan API, bukti tampilan di HP dan desktop, serta hasil uji di atas. Sertakan langkah reproduksi untuk uji yang gagal.
