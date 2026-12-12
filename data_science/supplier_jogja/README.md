# Dataset pemasok Jogja

Dikurasi pada 10 Desember 2026 dari halaman publik Blibli, direktori usaha,
direktori Pemkab Sleman, dan katalog usaha. Berisi 25 profil pemasok di Kota
Yogyakarta, Sleman, dan Bantul. Status formal UMKM dan hubungan pemasok dengan
Sultaf belum dikonfirmasi.

## suppliers.csv

Satu baris per usaha atau lokasi. `id_toko` adalah ID dataset. `produk_bukti`
berisi produk yang disebut oleh sumber, dipisahkan dengan `|`. `url_profil`
menunjuk bukti usaha dan produk. `catatan_verifikasi` mencatat detail yang
masih perlu diperiksa. Data tidak memuat stok atau harga aktual.

- `rating_5` dan `jumlah_entri_sumber` mengikuti angka yang ditampilkan sumber.
  Untuk WorldOrgs, jumlah entri adalah angka yang disebut **Catatan**.
- `halaman_platform` berasal dari halaman merchant Blibli. `rating_toko`
  merujuk rating merchant secara keseluruhan. Rating produk tidak digunakan
  sebagai rating merchant.
- `snapshot_direktori` berasal dari WorldOrgs, UlasTempat, Local Indonesia, SemuaBis, atau SmartScrapers dan perlu cek
  ulang sebelum ditampilkan sebagai angka terkini. `tanggal_akses` adalah
  tanggal kurasi, bukan tanggal sumber menghitung rating.
- `belum_terverifikasi` menyisakan rating, jumlah, dan URL rating sebagai
  nilai kosong. Nilai kosong berarti angka belum ditemukan atau belum cocok
  dengan profil usaha. Jangan imputasi dengan 0.
- Pertahankan sumber dan cakupan saat membandingkan rating. Rating di
  satu platform bisa mencakup transaksi dan penilai yang berbeda.

## review_aspects.csv

Ada 59 anotasi aspek dari 52 ulasan publik untuk tujuh pemasok. Satu ulasan
dapat menyebut beberapa aspek, atau memiliki sentimen positif dan negatif
pada aspek yang sama. `ref_ulasan` adalah penunjuk lokal pada halaman sumber.
Tanggal ulasan hanya diisi jika sumber mencantumkan tanggal kalender.

- `teks_anotasi` adalah parafrasa manual, dengan URL sumber per baris. Nama
  akun dan salinan teks lengkap tidak disertakan.
- `aspek_utama` memakai label AE `harga`, `kualitas`, `pengiriman`,
  `pelayanan`, dan `kelengkapan`. `sentimen_utama` berisi `positif` atau
  `negatif`, ditentukan dari isi ulasan terkait aspek. Pengemasan dicatat
  sebagai bagian dari aspek kualitas.
- Gunakan untuk eksplorasi atau uji awal NLP. Distribusinya 55 positif dan 4
  negatif. Parafrasa dapat menyederhanakan bahasa pelanggan dan kumpulan ini
  terlalu kecil untuk menilai model produksi.
- Untuk pengujian antarpemasok kelak, kelompokkan split dengan `id_toko`.
  Semua anotasi dari `(url_sumber, id_toko, ref_ulasan)` harus tetap di sisi
  split yang sama.

## review_coverage.csv

Ketiga CSV memakai UTF-8 dengan BOM. Laporan cakupan memisahkan jumlah entri
rating saat sumber diakses dan jumlah teks dengan anotasi yang bisa ditelusuri.
Empat toko tercatat punya minimal 50 entri rating. Jumlah tersebut dapat
mencakup penilaian tanpa komentar dan beberapa direktori menampilkan cuplikan
saja. Belum ada toko dengan 50 ulasan beranotasi. Cakupan tertinggi adalah
Pupa Meat Shop dengan 22 ulasan. Untuk menutup kekurangan per toko, gunakan
ekspor yang izinnya mencakup pemakaian data atau ulasan pembelian langsung.
Korpus RAG operasional dapat menggunakan
profil bersumber yang telah divalidasi. Untuk pemakaian berkelanjutan pada
model, kumpulkan ulasan transaksi Sultaf dengan persetujuan dan catat izin
penggunaan sumber. Penilaian di dataset ini berasal dari pengguna platform
atau direktori dan belum menilai kualitas pemasok untuk Sultaf.
