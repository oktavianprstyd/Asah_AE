# Peran pengguna dan rencana perluasan

Per 7 Desember 2026. Tiga peran ini berasal dari SRS/Project Plan. Layanan AE lokal **belum menerima identitas pengguna atau menerapkan RBAC**; kemampuan per peran di bawah adalah target produk, bukan fitur yang sudah selesai. Implementasi FE/Express pada branch tim perlu dicek.

| Peran | Pekerjaan utama | Layar/aksi yang diperlukan | Bantuan AI yang masuk akal |
| --- | --- | --- | --- |
| **Koki / tim dapur** | Menyusun kebutuhan bahan dan memeriksa draft | Katalog, input permintaan, edit draft, kirim permintaan normal/urgent, lihat status | Interpretasi pesan, hitung bahan dari resep, tanya bahan/resep; AI hanya membuat draft |
| **Staf logistik** | Menjalankan belanja yang sudah ditugaskan | Daftar tugas miliknya, checklist ponsel, foto/spesifikasi bahan, tautan toko/peta, catat hasil dan kendala | Tanya lokasi/spesifikasi dan alternatif supplier bersumber; tidak boleh menandai item selesai dari chat saja |
| **Manajer** | Memantau dan mengambil keputusan pengadaan | Dashboard status, stok, pengeluaran, permintaan urgent, riwayat dan persetujuan sesuai kebijakan | Ringkasan dan rekomendasi restock dengan sumber/tanggal; prediksi hanya jika model DS lolos evaluasi dan data memadai |

## Alur lintas peran yang dituju

1. Koki meminta draft → memeriksa/mengedit → mengirim permintaan.
2. Express menyimpan permintaan dan menerapkan aturan penugasan/persetujuan yang disepakati tim/mitra.
3. Staf logistik menerima tugas → mencentang item lewat UI → mencatat hasil. Status bersumber dari database.
4. Manajer melihat progres/biaya dan mengambil keputusan. Rekomendasi AI tampil sebagai saran dengan label data; keputusan manajer dicatat oleh backend.

Chat bisa menjadi **pintu tanya jawab untuk ketiga peran** pada tahap berikutnya, tetapi akses data dan aksi harus mengikuti peran. Staf tidak melihat data manajemen yang tidak diizinkan; koki tidak dapat mengesahkan pembelian sendiri hanya karena AI menyarankan. Telegram, jika dibuat, mengikuti identitas dan izin yang sama melalui Express.

## Urutan upgrade yang bisa diuji

- [ ] **FS** — definisikan user/role dan otorisasi Express untuk Koki, Staf, Manajer; login dan navigasi FE sesuai peran.
- [ ] **FS** — simpan `request_id` bisnis, item, penugasan, status, bukti perubahan, dan actor ID di DB. Jangan gunakan log diagnostik AE sebagai riwayat transaksi.
- [ ] **AE + FS** — tetapkan konteks yang boleh dikirim ke chat untuk setiap peran. Tambahkan identitas/peran pada kontrak **hanya setelah** backend punya autentikasi dan kebijakan akses; jangan percaya role yang dikirim browser.
- [ ] **DS + Manajer** — validasi data stok, harga, histori, dan definisi rekomendasi; tandai simulasi bila memakai data sintetis.
- [ ] **Tim/mitra** — sepakati siapa boleh menugaskan staf dan menyetujui pembelian. Uji satu alur end-to-end untuk tiap peran, termasuk akses yang harus ditolak.

Lihat [INTEGRATION.md](INTEGRATION.md) untuk alur sistem dan [API_CONTRACT.md](API_CONTRACT.md) untuk batas layanan AE–FS.
