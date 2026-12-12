# Katalog menu per restoran

`POST /api/v1/restaurant/menu` menerima snapshot menu, bahan, dan penawaran untuk satu restoran dari backend internal. AE memproses snapshot tersebut dalam satu request. Rute ini tidak menyimpan katalog atau percakapan. Backend menyimpan versi resep dan memilih snapshot berdasarkan keanggotaan pengguna di restoran yang aktif. `restaurant_id` dipakai untuk korelasi, dan pemeriksaan hak akses tetap di backend. Gunakan `X-Service-Token` antar layanan.

## Aksi

| Aksi | Field tambahan | Hasil |
| --- | --- | --- |
| `menu_list` | `menus` | Semua menu dalam snapshot, status kelengkapan komposisi, dan sumber jika ada. |
| `menu_impact` | `id_bahan`, `catalog`, `menus` | Menu yang mencantumkan bahan itu. `menus_without_recipe` menunjukkan bagian yang belum bisa dinilai. |
| `recipe` | `menu_id`, `catalog`, `menus` | Takaran dasar, komposisi, dan sumber resep jika tersedia. |
| `draft` | `menu_id`, `portions`, `catalog`, `menus`, opsional `supplier_offers` | Bahan dikalikan sesuai porsi. Harga tetap kosong jika penawaran valid belum tersedia. |

Backend bisa memakai `assistant/interpret` untuk menentukan aksi. Backend lalu memetakan nama atau rujukan dari percakapan ke ID pada snapshot. Untuk menu yang baru dilihat, pakai ID dari respons yang terkait dengan restoran dan percakapan yang sama. Validasi ulang isi draft dan izin pengguna pada jalur konfirmasi pesanan.

### Sumber menu dan resep

- `tenant_catalog` adalah komposisi yang dikelola restoran melalui backend.
- `public_reference` menautkan sumber publik. Untuk aksi draft, status utama `estimate_only` harus tampil sebagai estimasi yang masih perlu diperiksa koki. API bisnis hanya boleh menyediakan alur konfirmasi transaksi berdasarkan draft yang sudah diperiksa dan memakai data operasional. Status draft terstruktur di dalam respons menggambarkan kelengkapan hitungan.
- Jika komposisi belum tersedia, menu tetap muncul di daftar. AE meminta komposisi ketika diperlukan untuk draft.

[Snapshot Sultaf](../data_science/restaurant_samples/sultaf_public.json) adalah contoh yang dapat dikirim langsung sebagai body dengan `action=menu_list`. Untuk mencoba estimasi, ubah ke `action=draft`, tambahkan `menu_id=zurbiyan` dan `portions=12`. UUID di contoh berasal dari namespace fixture. Hubungkan bahan, menu, dan toko ke ID operasional saat restoran mengimpor dan menyetujui data.

Untuk menambah restoran, backend mengirim snapshot restoran itu dengan ID dan komposisi yang sesuai. Kode AE sama untuk semua restoran. Rute ini belum mencakup onboarding, billing, RBAC per restoran, atau penyimpanan PostgreSQL dan percakapan per restoran. Layanan chat demo dan forecast simulasi tetap memiliki alur tersendiri. Lihat [kontrak OpenAPI](api-contract.json) dan [handoff Full Stack](FULL_STACK_HANDOFF.md).
