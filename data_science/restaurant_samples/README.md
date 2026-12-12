# Contoh katalog restoran

`sultaf_public.json` memuat 12 nama menu Sultaf Sleman berdasarkan [publikasi 29 April 2026](https://potretrealita.com/2026/04/29/sultaf-restaurant-yogyakarta/). Ketersediaan terkini perlu dikonfirmasi. Data tidak memuat harga, stok, resep internal, atau saus khusus restoran.

Ada 11 komposisi perkiraan. Setiap baris menautkan referensi kuliner. Jenis bahan diringkas dan angka dibuat sebagai **takaran awal proyek** dalam gram atau mililiter per batch. Komposisi utama belum mencakup seluruh pendamping, hiasan, susut masak, atau variasi pemasok. Raqeef memakai roti berlapis Yaman sebagai analog. Tufaiah Jubon hanya tercatat sebagai menu sampai ada komposisi yang cukup jelas.

Semua menu berstatus `public_reference`. Tinjau bersama koki sebelum mengadopsi formula ke katalog restoran. UUID bahan dan restoran berasal dari namespace fixture. Untuk pemakaian operasional, cocokkan bahan ke master restoran dan ganti ID fixture dengan ID yang dipakai backend. Gunakan [panduan API katalog](../../docs/RESTAURANT_CATALOG.md) untuk menguji snapshot.
