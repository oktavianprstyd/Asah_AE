# Kontrak API AE ↔ Full-Stack

Diperbarui 13 Desember 2026. Kontrak di bawah mendokumentasikan endpoint internal AE. Versi adapter API yang terpasang di VPS tercatat di [handoff Full Stack](FULL_STACK_HANDOFF.md). Endpoint pratinjau Telegram tersedia pada perubahan lokal 13 Desember. OpenAPI runtime pada versi layanan yang diuji menjadi acuan validasi payload. Gunakan `python -m tools.export_openapi --check` untuk memeriksa salinan lokal.

## Batas layanan

- FE mengirim ke Express. Express menyimpan `GENAI_SERVICE_URL` dan `X-Service-Token`, memvalidasi pengguna/peran, mengambil snapshot data dari DB, lalu memanggil AE. Jangan memanggil FastAPI langsung dari browser.
- Semua `/api/v1/*` memerlukan `X-Service-Token`; token salah `401`, token server belum dikonfigurasi `503`. Body JSON yang salah `422` dengan `error.code=VALIDATION_ERROR`.
- Setiap endpoint punya anggaran `GENAI_RATE_LIMIT_PER_MINUTE` per caller; melebihinya menghasilkan `429` dengan header `Retry-After`. Panggilan Gemini diulang `GENAI_UPSTREAM_RETRIES` kali; pada `/procurement/generate`, timeout/kuota upstream menjadi `504`/`429` bila `GENAI_UPSTREAM_STRICT=1` (default: fallback deterministik). Chat RAG tetap memakai jawaban ekstraktif saat upstream gagal.
- Guardrail domain berjalan sebelum model intent: pertanyaan di luar pengadaan/restoran langsung `out_of_scope` tanpa sumber.
- Kontak supplier (telepon/WhatsApp/email) adalah data terstruktur: dokumen RAG memuatnya untuk pencarian lokal, tetapi nilai kontak disamarkan sebelum konteks dikirim ke Gemini. Jawaban kontak dilayani jalur `structured_data` tanpa LLM.
- Respons AI adalah **draft/saran**. Hanya Express yang boleh menyimpan permintaan, menugaskan staf, mengubah stok, dan menyetujui pembelian.
- FastAPI lokal belum memiliki `user_id` atau `role` pada request chat dan belum menerapkan RBAC. Express harus memeriksa peran Koki, Staf Logistik, dan Manajer sebelum mengambil data atau menjalankan aksi; rencana perluasan ada di [USER_ROLES.md](USER_ROLES.md).
- Data demo hanya berlaku saat `AE_USE_SYNTHETIC_DEMO=1`. `data_label=synthetic_demo` berarti angka dan toko simulasi; `caller_context` berarti snapshot yang dikirim caller.

## Endpoint internal

| Metode dan path | Input inti | Respons inti | Status lokal |
| --- | --- | --- | --- |
| `POST /api/v1/procurement/generate` | `message`, `catalog` wajib, `recipes`, `supplier_offers`, opsional `confirmed_quantities_only` | `outcome`, `generation_mode`, `draft_items`, `total_estimated_cost_idr`, `unmatched_mentions`, `source_catalog_ids` | Jika `confirmed_quantities_only` aktif, AE membaca jumlah dari teks pengguna dan menghitung konversi dengan aturan satuan. |
| `POST /api/v1/intent/route` | `message` | `in_scope`, `intent`, `confidence` | Aktif; skor bukan probabilitas terkalibrasi |
| `POST /api/v1/knowledge/search` | `message`; opsional `source_type`, `source_kind`, `category`, `status`, `id_bahan`, `id_toko`, `region`, `available` | `results[]` berisi `source_id`, `source_type`, `content`, `score`, `category`, `status`; `data_label` | BM25 + Chroma. Filter digabungkan dengan AND. `available` membatasi ke penawaran simulasi. |
| `POST /api/v1/chat/respond` | `message`; opsional snapshot `catalog`, `recipes`, `supplier_offers`, `has_active_draft` | `outcome`, `intent`, `answer`, `sources`, `draft`, `draft_display_items`, `generation_mode`, `data_label`, `request_id` | Endpoint AE tersedia. Adapter API menyimpan konteks enam pesan pengguna secara persisten |
| `POST /api/v1/assistant/turn` | `message`, `session_id` wajib untuk state | `response` sama seperti chat + `state` (`menu_id`, `menu_name`, `portions`, `stage`) | Alur percakapan bernama: menu → porsi → rekomendasi |
| `POST /api/v1/assistant/interpret` | `message`; opsional `recent_requests`, `routing_mode`, `cart_enabled`, `public_supplier_directory`, dan `purchase_parts` (maksimal 10 fragmen asli untuk belanja kelompok) | `action`, `message`, `source_type`, `cart_item` atau `cart_items` bila relevan; `route` untuk klien lama; `routing_source` dan `routing_provider` opsional | Mode `actions` mengutamakan DeepSeek bila kredensial tersedia. Jika hasil LLM tidak dapat dipakai, classifier memberi rute informasi atau draft. Untuk belanja kelompok, Express mencocokkan tiap item dengan fragmen asal dan Master Bahan sebelum menyimpan batch. |
| `POST /api/v1/assistant/knowledge` | `message`, `source_type` (`catalog`, `recipe`, `knowledge`, atau `supplier`) | Jawaban, label data, dan sumber yang dipakai | Pencarian RAG sesuai tipe sumber; jawaban menyantumkan bukti RAG |
| `GET /api/v1/chat/logs?limit=20` | Header token; `limit` 1–100 | Metadata request terbaru tanpa prompt/jawaban/rahasia | Diagnostik lokal SQLite |
| `GET /api/v1/chat/misses?limit=20` | Header token | `misses[]` berisi alasan (`clarification`, `out_of_scope`, `fallback`, `no_source`), metadata; teks hanya bila diaktifkan | Pencatat miss lokal |
| `POST /api/v1/supplier/assess` | Opsional `supplier_ids`, `weights`, `top` | `ranking[]` dengan skor per aspek, `composite`, `label`, `recommendation`, `generation_mode` | Aktif lokal; angka dari model lokal, narasi Gemini/template |
| `POST /api/v1/supplier/grounded` | `message`, `candidates[]` dengan ID publik, bukti produk/aspek dan hasil NLP | `selected_ids`, `generation_mode`, `data_label=public_directory_snapshot` | Retrieval kandidat dari DB oleh API, pemilihan LLM dibatasi ke ID sumber. Rating ditampilkan API dari DB. |
| `POST /api/v1/supplier/recommend` | `id_bahan`, `limit` | `options[]` berisi harga, `composite`, `skor_akhir`, `alasan` | Rekomendasi cepat lokal |
| `POST /api/v1/stock/forecast` | `id_bahan?`, `material_names?`, `limit`, `horizon_hari` | `items[]` proyeksi, `hari_habis`, `rekomendasi_beli`; `model_terpilih`, `metrik` | Histori sintetis; filter nama bahan diterapkan sebelum ranking. |
| `POST /api/v1/actions/execute` | `action_id`, `confirmed` | Status `sent`/`mocked`/`failed`/`completed`, `preview`, `data` opsional | Aksi hanya jalan setelah konfirmasi |
| `POST /api/v1/actions/telegram/preview` | `text` 1–4.000 karakter | Tiket `id`, `kind=telegram_summary`, `requires_confirmation`, `expires_in_seconds` | Membuat tiket sekali pakai. API memegang tiket dan mengaitkannya ke pengguna serta percakapan. Endpoint ini menyiapkan pratinjau tanpa mengirim pesan. |
| `POST /api/v1/sentiment/analyze` | `message` | `label` (`positive`/`negative`), `confidence` | Aktif lokal; TF-IDF+LogReg dari ulasan sintetis; `503` bila artefak hilang |

## Bentuk snapshot procurement

Untuk konfirmasi rekomendasi toko dari chat, Express mengirim `has_supplier_offer=true` jika daftar pilihan masih tersimpan untuk percakapan. DeepSeek dapat mengembalikan `cart_apply_supplier_offer`. Express tetap menggunakan ID toko yang sebelumnya ditampilkan dan memeriksa versi keranjang sebelum menyimpan pilihan.

Adapter Express juga dapat mengirim `has_recipe_draft`, `previous_assistant_reply`, `previous_action`, dan `forecast_materials`. Seluruh field konteks bersifat opsional untuk klien lama. Contoh payload minimum adapter keranjang:

```json
{
  "message": "cek stok daging kambing",
  "recent_requests": [],
  "routing_mode": "actions",
  "cart_enabled": true,
  "public_supplier_directory": true,
  "has_recipe_draft": false,
  "has_supplier_offer": false
}
```

Runtime lama yang hanya menerima `message`, `recent_requests`, dan `routing_mode` akan menolak contoh ini dengan 422. Pasang source/image AE dari rilis yang sesuai dengan adapter; merge atau Compose repo API saja tidak memperbarui runtime AE. Regresi payload lengkap tersedia pada `tests/test_backend_contract.py`.

`catalog[]`: `id_bahan` UUID unik, `nama_bahan`, `satuan`; opsional `spesifikasi`, `aliases[]`.
`recipes[]`: `recipe_id` unik, `menu_name`, `base_portions`, `ingredients[]` dengan `id_bahan`, `quantity`, `unit`.
`supplier_offers[]`: `id_toko`, `id_bahan`, `nama_toko`, `unit`, `price_per_unit_idr`, `available`.
Referensi bahan pada resep/penawaran harus ada di katalog. Item draft hanya boleh memakai ID dari request. Harga tidak tersedia menghasilkan `null`, bukan angka rekaan.

```json
{
  "message": "Beli 2 kg beras basmati",
  "catalog": [{"id_bahan": "<uuid-bahan-dari-DB>", "nama_bahan": "Beras basmati", "satuan": "g", "aliases": ["basmati"]}],
  "recipes": [],
  "supplier_offers": []
}
```

Contoh di atas menunjukkan **bentuk field**, bukan payload valid karena penanda `<uuid-bahan-dari-DB>` harus diganti UUID asli. Contoh request yang dapat dieksekusi ada di `../tests/fixtures/synthetic_request.json` dan paket handoff DS.

## Direktori pemasok publik

Untuk mengaktifkan rute ini pada caller web, kirim
`routing_mode=actions` dan `public_supplier_directory=true` ke
`POST /api/v1/assistant/interpret`. Jika hasilnya
`action=knowledge, source_type=supplier`, panggil
`POST /api/v1/assistant/knowledge` dengan kedua field berikut.

```json
{"message":"Cari daging kambing di Bantul untuk 4,5 kg","source_type":"supplier"}
```

Jawaban memakai `data_label=public_directory` dan memuat URL profil serta
opsional URL rating di `sources[]`. AE hanya mengembalikan kandidat dalam
direktori. Backend tetap memegang penawaran, stok, dan pesanan. Pencarian bisa
dibatasi dengan `id_toko=JOG-xx` dan `region` untuk kecamatan.
`/api/v1/knowledge/search` memilih indeks publik bila `status=public`.
Indeks publik terpisah per mode embedding, dan jumlah penilaian sumber
tidak dianggap bukti ketersediaan atau layanan pengiriman.

Jalankan uji lokal dengan
`python -m tools.evaluate_public_suppliers --mode both --out docs/public-supplier-evaluation.json`.
Pengujian endpoint ini menjalankan FastAPI serta indeks asli, sementara uji
kontrak interpretasi memakai respons provider yang dikendalikan. Uji browser
dan provider aktif dilakukan setelah caller Full Stack mengaktifkan fitur.

## Sesi edit, quick action, dan penilaian supplier

- `ChatRequest.session_id` (opsional) menyimpan draft terakhir di memori selama `GENAI_SESSION_TTL_SECONDS`. Pesan lanjutan seperti "ubah beras jadi 5 kg" hanya berlaku bila sesi itu masih ada; Express tetap pemilik riwayat permanen. Tanpa sesi, layanan meminta permintaan lengkap.
- `ChatResponse.quick_actions[]` berisi tombol yang **wajib dikonfirmasi**. `POST /api/v1/actions/execute` menolak `confirmed=false`, tiket sekali pakai, dan kedaluwarsa. Tanpa `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID`, status pengiriman `mocked` dan hanya `preview` yang dikembalikan — tidak ada pesan keluar.
- `POST /api/v1/supplier/assess` menghitung skor per aspek (`harga`, `kualitas`, `pengiriman`, `pelayanan`, `kelengkapan`) secara lokal dari ulasan sintetis. Gemini hanya menulis narasi; angka yang tidak ada di payload ditolak dan diganti template. `weights` yang dikirim caller menggantikan bobot default seluruhnya (aspek yang tidak disebut bernilai nol).
- Chat memakai alur rekomendasi supplier: kebutuhan dideteksi dari pesan (profil bobot deterministik), kandidat diberi skor lokal, lalu LLM hanya memilih satu kandidat dan menulis alasan — pilihan dan angkanya divalidasi. Bila Gemini tidak tersedia, aturan lokal yang memilih.
- `POST /api/v1/supplier/recommend` menggabungkan harga penawaran valid dengan skor aspek supplier. Semua endpoint supplier memakai ID demo (`B001`, `T01`) dan `data_label=synthetic_demo`.

## Semantik chat dan error

- Intent: `procurement_request`, `supplier_inquiry`, `urgent_stockout`, `general_faq`, `inventory_status` (aturan, bukan model); pertanyaan di luar konteks mengembalikan `out_of_scope`.
- Outcome: `draft_ready`, `needs_clarification`, `answered`, `out_of_scope`. FE harus menawarkan edit/input manual pada `needs_clarification` atau kegagalan AI.
- `generation_mode` chat dapat berupa `gemini`, `deepseek`, `gemini_rag`, `deepseek_rag`, `structured_data`, `rule`, `deterministic_fallback`, `extractive_fallback`, `no_source`. Nilai ini untuk diagnostik, bukan izin membuat aksi bisnis.
- `request_id` ada pada body dan header `X-Request-ID`; teruskan ke log backend. `sources[]` berisi `source_id` dan skor retrieval, bukan bukti bahwa setiap kalimat LLM telah diverifikasi.
- HTTP `401`/`422`/`503` mengikuti `{"error":{"code":"...","message":"..."}}`. Timeout/kuota dan respons upstream harus dipetakan Express menjadi pesan ramah serta fallback manual; uji integrasi masih diperlukan.

## Yang perlu dibekukan bersama FS

1. URL publik Express, identitas/peran di tiap aksi, dan siapa menyimpan riwayat percakapan.
2. Kontrak DB untuk alias, resep, harga, stok, serta versi/tanggal data; jangan mengirim seluruh katalog besar tanpa batas kebutuhan.
3. Aturan persetujuan draft, penugasan staf, dan perubahan status pengadaan.
4. Timeout, retry, error mapping, dan batas payload saat Gemini atau AE tidak tersedia.

Lihat [INTEGRATION.md](INTEGRATION.md) untuk skenario uji end-to-end.

## Katalog per restoran

`POST /api/v1/restaurant/menu` menerima snapshot dari backend yang sudah
memvalidasi akses pengguna ke restoran. Aksi `menu_list`, `menu_impact`,
`recipe`, dan `draft` diproses dari katalog yang dikirim. Resep publik
menghasilkan `estimate_only` untuk draft. Lihat [panduan katalog](RESTAURANT_CATALOG.md).

### Percakapan web bilingual

Contoh POST /api/v1/assistant/interpret untuk tindak lanjut belanja:

```json
{"routing_mode":"actions","cart_enabled":true,"message":"remove ayam please","reply_language":"en","conversation_turns":[{"user":"beli daging ayam 2 kg","assistant":"Sudah masuk keranjang."}],"cart_context":[{"material":"Daging Ayam","quantity":"2","unit":"kg","supplier":null}],"pending_materials":[]}
```

Keempat field konteks bersifat opsional. Express mengirim hingga enam pasang pesan,
100 baris keranjang, enam calon bahan dan bahasa id/en. Respons dapat memuat
clarification saat detail kurang. available berarti stok positif, safe berarti
di atas minimum. Express memeriksa jumlah, hak akses, dan konfirmasi Telegram.
Pasang AE sebelum adapter Express karena versi lama menolak field baru.
