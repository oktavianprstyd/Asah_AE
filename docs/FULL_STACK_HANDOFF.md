# Handoff Full Stack · perubahan VPS 12 Desember 2026

Untuk perubahan lokal 13 Desember dan uji penerimaan Telegram, mulai dari [serah terima penerus](SUCCESSOR.md).

Mulai dari dokumen ini untuk mengambil alih API dan AE yang sudah berjalan. Adapter chat, Docker AE, dan supplier publik telah dipasang ke VPS. Source adapter dan migrasi disertakan dalam rilis GitHub Asah_API. [Patch lengkap API](../deploy/asah-api-adapter.patch) tersedia untuk review.

## Kondisi yang sudah aktif

| Area | Aktif di VPS | Bukti |
| --- | --- | --- |
| API bisnis | Node HTTP, TypeScript, Prisma, PostgreSQL. Source di /var/www/asah/asah_api. Container asah_api-api-1. | [Verifikasi API](STAGING_API_VERIFICATION.md) |
| AE | FastAPI dalam container sultaf-ae-ae-1, port host 127.0.0.1:8000. Source image di /var/www/asah/asah_ae. | [Docker dan rollback](AE_DOCKER_VPS.md) |
| Chat | POST /api/chat memanggil AE untuk menentukan aksi. API mengambil angka operasional dari DB. | [Hasil chat dan request ID](STAGING_API_VERIFICATION.md) |
| Role | KOKI dan MANAJEMEN mendapat HTTP 200. LOGISTIK mendapat 403. Tanpa autentikasi mendapat 401. | [Uji API](STAGING_API_VERIFICATION.md) |
| Konteks | Enam pesan pengguna terakhir per userId dan conversationId, disimpan dalam file persisten pada API. | Bagian kontrak chat di bawah |
| Supplier | 28 toko, termasuk 25 kandidat publik, 14 rating bersumber, dan 59 anotasi parafrasa dengan prediksi NLP. | [Skema dan hasil impor](SUPPLIER_DATABASE_INTEGRATION.md) |
| Rekomendasi | API mengambil kandidat dari DB, AE/DeepSeek memilih ID yang relevan, API menyusun jawaban dari fakta dan sumber tersimpan. | [Alur supplier](SUPPLIER_DATABASE_INTEGRATION.md) |

Alur aktif adalah FE → Asah_API → AE. PostgreSQL dan validasi role dikelola Asah_API. Source aktif API sebelum perubahan berasal dari commit e865e6ea1bd126a97e82f9686c4455a124428e1b. Master plan menyebut Express/Joi, sedangkan API aktif menggunakan Node HTTP dan validasi helper TypeScript.

## File yang berubah

| Repo tujuan | File | Fungsi |
| --- | --- | --- |
| Asah_API | src/index.ts | Meneruskan userId terautentikasi ke handler chat |
| Asah_API | src/routes/chat.ts | Interpretasi aksi AE, query DB, draft, forecast, supplier, error 503 dan request ID |
| Asah_API | src/routes/chatAe.ts | Client AE, timeout, mapping UUID bahan dan persistensi konteks per pengguna |
| Asah_API | src/routes/supplierDirectory.ts | Retrieval kandidat berdasarkan produk, pemanggilan grounding AE, rating dan sumber dalam jawaban |
| Asah_API | prisma/schema.prisma | Kolom supplier publik dan model SupplierReview |
| Asah_API | prisma/migrations/20261212160000_public_suppliers/migration.sql | Migrasi tambahan yang sudah diterapkan di database produksi |
| Asah_API | src/importPublicSuppliers.mjs | Validasi dan impor upsert dalam transaksi |
| Asah_API | test-adapter.mjs | Tes adapter dengan DB dan provider tiruan |
| Asah_API | docker-compose.yml | Bind mount konteks chat persisten |
| Asah_AE | ai_service/supplier_evidence.py dan main.py | Endpoint POST /api/v1/supplier/grounded |
| Asah_AE | tools/enrich_supplier_evidence.py | Pemilihan bukti produk dan aspek dari dataset memakai LLM |
| Asah_AE | docs/API_CONTRACT.md dan api-contract.json | Dokumentasi endpoint baru |

Patch API mencakup source, schema, migrasi, importer dan tes. Tambahkan juga volume konteks pada file Compose yang dimiliki tim. Potongan berikut berada di dalam service API.

```yaml
volumes:
  - ./.local_data/chat-context:/app/.local_data/chat-context
```

## Kontrak FE yang berlaku

POST /api/chat menerima Authorization Bearer JWT dan JSON berikut.

```json
{
  "pesan": "Rekomendasi supplier daging ayam di Jogja beserta ratingnya",
  "conversationId": "chat-ayam-001"
}
```

conversationId bersifat opsional. Jika kosong, API memakai default yang dipisahkan berdasarkan userId. Gunakan ID baru saat pengguna memilih percakapan baru. Maksimum 80 karakter berupa huruf, angka, underscore atau tanda hubung. Pesan maksimum 1.000 karakter.

Respons tetap mempunyai jawaban berupa string. Field tambahan mengikuti aksi dan data yang tersedia.

```json
{
  "jawaban": "Teks jawaban yang ditampilkan widget",
  "action": "supplier",
  "conversationId": "chat-ayam-001",
  "requestId": "<uuid>",
  "dataLabel": "caller_context_and_public_directory_snapshot"
}
```

Request ID juga tersedia pada header X-Request-ID. Draft menyertakan outcome dan draft. Supplier menampilkan sumber di teks jawaban. Harga dan toko pada draft bisa kosong jika penawaran belum tersedia. API mengembalikan 503 beserta jawaban fallback jika layanan asisten gagal.

FE menampilkan jawaban dan menyediakan penanganan 401, 403, 400, dan 503. Field publicId, ratingPublik, jumlahPenilaian, urlRating, tanggalAkses, statusVerifikasi, nlpRingkasan dan llmRingkasan tersedia pada GET /api/toko untuk pengembangan kartu supplier.

## Data yang perlu ditampilkan dengan label

- caller_context memuat stok dan data dari DB caller.
- public_directory_snapshot menandai bukti publik beserta tanggal akses.
- caller_context_and_public_directory_snapshot menandai jawaban yang menggabungkan relasi supplier operasional dan kandidat publik.
- synthetic_demo masih berlaku pada forecast dan korpus resep demo.
- PUBLIC_CANDIDATE pada toko baru berarti kandidat berdasarkan sumber publik. Relasi bahan, kemampuan pasok, harga dan ketersediaan perlu dikonfirmasi.
- Ulasan yang dimasukkan merupakan parafrasa manual dengan sumber. Prediksi NLP berstatus eksperimen dan terpisah dari anotasi manusia.

## Tugas tim sebelum rilis berikutnya

- [x] Source adapter digabungkan ke main Asah_API terbaru. Patch tetap tersedia sebagai bukti perubahan terhadap commit dasar.
- [x] Schema, migrasi, importer, dataset bersumber dan seluruh modul adapter disertakan dalam rilis Asah_API.
- [ ] Pertahankan volume konteks dan environment server yang aktif. GENAI_SERVICE_URL untuk konfigurasi VPS saat ini adalah http://127.0.0.1:8000 karena container API memakai host networking.
- [ ] Jalankan prisma generate dan typecheck pada build. Pada environment baru, terapkan prisma migrate deploy sebelum API memakai client baru.
- [ ] Untuk database baru, impor payload supplier yang disimpan di VPS. Impor upsert dapat diulang. Produksi sudah dimigrasikan dan diisi.
- [ ] FE menguji login password dan widget sebagai Koki serta Manajemen, lalu memeriksa penolakan Logistik.
- [ ] FE menguji percakapan baru, follow-up, tampilan sumber rating dan status 503.
- [ ] Tim mencatat commit/image versi baru beserta hasil tes dalam PR, agar source repository sesuai dengan VPS.

## Pekerjaan yang masih terbuka

| Kebutuhan | Kondisi sekarang | Pemilik berikutnya |
| --- | --- | --- |
| Mencatat pembelian lewat chat | Aksi incoming membaca catatan barang masuk. Permintaan pencatatan memerlukan alur baru dengan supplier, rincian dan konfirmasi. | API + AE |
| Menyimpan pesanan dari draft | Chat menghasilkan draft. Penyimpanan perlu alur konfirmasi, validasi ulang dan idempotensi di API. | API + FE |
| Telegram dari widget | Pesan chat mengarahkan pengguna ke alur Pesanan. Pengiriman dari widget perlu integrasi konfirmasi. | API + FE + AE |
| UI khusus supplier/rating | Data JSON dan jawaban chat sudah ada. Kartu/filter rating perlu dikerjakan FE. | FE |
| Histori percakapan lengkap | File menyimpan enam pesan pengguna per percakapan. Riwayat penuh dan multi-instance memerlukan DB atau penyimpanan bersama. | API |
| Forecast operasional | Model masih memakai histori sintetis. Perlu histori aktual yang direkonsiliasi dan evaluasi ulang. | DS + API + AE |
| Penawaran aktual | Data harga dan ketersediaan pemasok belum cukup. | Tim operasional + API |

## Bukti tes yang tersedia

Typecheck API, tes adapter dan 211 tes AE lulus. Uji API publik untuk supplier kambing, supplier ayam, stok dan draft berhasil. Endpoint grounding langsung mengembalikan generation_mode=deepseek. Tes RBAC memakai JWT sementara untuk akun aktif, sementara tes HTTPS lain memakai API key server. Login password dari koleksi Postman sebelumnya mendapat 401.

[Verifikasi API](STAGING_API_VERIFICATION.md), [migrasi Docker](AE_DOCKER_VPS.md), dan [integrasi supplier](SUPPLIER_DATABASE_INTEGRATION.md) memuat bukti rinci, lokasi backup dan langkah rollback. Uji widget browser masih perlu dilakukan.
