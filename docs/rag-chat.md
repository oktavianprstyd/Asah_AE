# RAG dan chatbot lokal

Semua data indeks saat ini **sintetis** dari paket Kemal v0.1.0, ditambah
dokumen panduan berstatus **draft** di `knowledge_base/`. Mode demo
harus diaktifkan eksplisit dengan `AE_USE_SYNTHETIC_DEMO=1`; jangan gunakan
jawaban atau harga demo sebagai fakta operasional Sultaf.

## Alur

1. `POST /api/v1/chat/respond` menerima pesan dari Express dan memanggil
   classifier intent lokal.
2. `procurement_request` memakai katalog/resep/penawaran dalam request, atau
   context demo bila flag di atas aktif, lalu menghasilkan draft yang perlu
   ditinjau koki. Chat tidak membuat order atau mengubah stok.
3. `general_faq` dan pertanyaan `supplier_inquiry` tertentu mengambil sumber
   lewat retrieval gabungan ChromaDB dan BM25. `urgent_stockout` memakai
   penawaran terstruktur yang tersedia untuk bahan yang
   spesifik; nama seperti “kapulaga” yang punya beberapa varian meminta
   klarifikasi. Penugasan tetap perlu konfirmasi manusia. `out_of_scope`
   ditolak secara singkat.

Pembaruan respons: pertanyaan harga dan stok toko yang menyebut bahan spesifik
sekarang dijawab dari CSV penawaran terstruktur (`generation_mode=structured_data`),
termasuk perbandingan harga termurah. Gemini tetap dipakai untuk penafsiran
draft dan tanya jawab resep/direktori. Sapaan dijawab ramah; jumlah dengan
satuan yang tidak bisa dikonversi, nama bahan ambigu, dan menu ambigu meminta
klarifikasi. `data_label` pada respons bernilai `synthetic_demo` untuk paket
Kemal, `caller_context` untuk katalog yang dikirim Express, atau `none` bila
belum ada data yang dipakai.
4. Dokumen sumber dipecah sebelum diindeks: resep panjang menjadi kelompok
   maksimal enam bahan dengan satu bahan overlap; dokumen umum di atas 80 kata
   menjadi potongan 80 kata dengan overlap 16 kata. Catatan pendek tetap satu
   potongan. Setiap potongan mempertahankan `source_id` dokumen induk dan
   mendapat `chunk_id` internal. Mode default mengubah potongan menjadi vektor TF-IDF
   unigram/bigram. Mode semantik memakai Multilingual E5-small dan indeks tersendiri.
   Keduanya menyimpan vektor di ChromaDB persisten lokal
   (`.local_chroma/`, diabaikan Git). Retrieval juga memberi skor BM25 pada
   potongan yang sama, lalu menggabungkan peringkat BM25 dan Chroma dengan
   reciprocal rank fusion. Filter metadata dijalankan pada kedua jalur:
   pertanyaan alamat membatasi ke direktori toko; pertanyaan SOP, prosedur,
   panduan, alur, aturan, atau persetujuan membatasi ke dokumen knowledge.
   Endpoint `/api/v1/knowledge/search` menerima filter opsional
   `source_type`, `source_kind`, `category`, `status`, `id_bahan`, `id_toko`,
   `region`, dan `available`. `available` berlaku pada penawaran simulasi.
   Hasil pencarian digabung per dokumen
   induk; khusus resep, isi lengkap dikirim ke Gemini agar daftar bahan tidak
   terpotong. Manifest SHA-256 dan versi chunking memicu rebuild indeks saat
   corpus atau aturan potongan berubah. Corpus berisi bahan, resep, direktori
   toko, penawaran sintetis yang status harganya valid, serta panduan draft.
5. Gemini menghasilkan jawaban dari maksimal lima sumber terambil. Respons
   harus menyebut `source_id` yang benar. Prompt memiliki contoh jawaban bersumber
   dan contoh abstain saat sumber kurang. Jika Gemini tidak tersedia, gagal,
   atau mengutip ID di luar sumber, sistem mengembalikan kutipan sumber
   secara ekstraktif. Jawaban dari dokumen `status=draft` diberi penanda bahwa
   panduannya belum divalidasi mitra. Harga kosong dan fallback historis tidak diindeks
   sebagai harga terkini.

Skor retrieval dan `confidence` intent bukan probabilitas
terkalibrasi. Belum ada SOP resmi atau dokumen panjang untuk menguji kualitas
chunking generik secara independen. Panduan draft hanya menjelaskan prototipe
dan usulan alur; jangan diperlakukan sebagai kebijakan operasional Sultaf.

## Menjalankan

```powershell
python -m pip install -r ai_service/requirements.txt
$env:AE_USE_SYNTHETIC_DEMO = "1"
python -m uvicorn ai_service.main:app --reload
```

Untuk melihat **bentuk chatbot**, buka `http://127.0.0.1:8000/demo/chat`.
Halaman demo hanya dibuka dari loopback saat `AE_USE_SYNTHETIC_DEMO=1`.
Browser tidak menerima `GENAI_SERVICE_TOKEN`; halaman memanggil route demo
lokal di server yang sama. Pilih contoh pertanyaan atau ketik pesan. Draft
belanja ditampilkan sebagai daftar bahan, jumlah, toko, dan estimasi biaya.
Riwayat chat di halaman ini hanya tersimpan selama tab terbuka; penugasan
staf, simpan percakapan, dan autentikasi pengguna menunggu backend Express.

### Menjalankan mode semantik

Dari akar repo, gunakan Python dari environment layanan.

```powershell
python -m pip install -r ai_service/requirements-semantic.txt
python -m tools.prepare_rag_model
python -c "from ai_service.rag import build_index; build_index('e5')"
$env:AE_RAG_EMBEDDING_MODE = "e5"
python -m uvicorn ai_service.main:app --host 127.0.0.1 --port 8000
```

Persiapan model membutuhkan akses Hugging Face. Embedding saat serving dihitung
di CPU dari cache lokal. Model dan indeks berada di `.local_chroma/`.
Jika model belum terpasang, endpoint pencarian mengembalikan HTTP 503.
Siapkan indeks sebelum menerima trafik agar permintaan pertama tidak menunggu
pembuatan indeks. Uji kedua mode pada set yang sama dengan
`python -m tools.benchmark_rag --mode both` saat layanan lokal sedang berhenti,
karena benchmark membangun ulang indeks. Hasilnya ditulis ke
[laporan retrieval](rag-semantic-evaluation.json).

## Log mode respons dan integrasi FE

Setiap request chat berikutnya mendapat `request_id` pada body dan header
`X-Request-ID`. AE menyimpan metadata di SQLite lokal
(`.local_data/chat_audit.sqlite3`, diabaikan Git): waktu UTC, intent,
outcome, `generation_mode`, `source_ids`, jumlah item draft, durasi, dan status
HTTP. **Pesan, jawaban, token, dan API key tidak disimpan.** Request sebelum
fitur audit ini dibuat tidak dapat dipulihkan.

Backend Express dapat membaca `GET /api/v1/chat/logs?limit=20` dengan
`X-Service-Token`. Endpoint itu tidak dipanggil dari browser FE. Saat
integrasi, FE mengirim pesan ke Express; Express menyimpan token layanan,
memanggil AE, lalu meneruskan `request_id` serta hasil chat ke FE. Jika tim
ingin menyimpan isi percakapan, lakukan di database Express dengan aturan
akses dan retensi yang disepakati, bukan pada log diagnostik AE.

Path SQLite dapat diatur lewat `GENAI_AUDIT_DB_PATH`. Jangan menyimpan file
database di Git. Audit lokal ini sesuai untuk demo/satu instance; deployment
multi-instance memerlukan storage terpusat agar log tidak terpecah.

Isi `GENAI_SERVICE_TOKEN` di `.env`, lalu kirim header `X-Service-Token` ke
`/api/v1/chat/respond` dengan body seperti
`{"message":"resep nasi mandhi ayam apa saja?"}`. Tanpa `GEMINI_API_KEY`,
jawaban memakai fallback ekstraktif. Rebuild indeks manual:

```powershell
python -c "from ai_service.rag import build_index; print(build_index())"
```

## Evaluasi

`python tools/evaluate_rag.py` menguji sepuluh pertanyaan sintetis terhadap
`source_id` yang diharapkan. Hasil lokal saat ini **10/10 Recall@5** pada
`docs/rag-retrieval-evaluation.json`. Filter direktori ditambah setelah dua
pertanyaan alamat awal gagal, sehingga angka ini adalah **diagnostik pada set
yang sudah dipakai untuk perbaikan**, bukan holdout independen. Tes HTTP
lokal, routing draft, sitasi Gemini yang valid, dan fallback sitasi palsu ada
di `tests/`.

## Telegram nanti

Bot Telegram cukup menjadi adapter kanal: menerima pesan dan identitas
pengguna, memanggil Express, lalu Express memanggil endpoint chat ini.
Penugasan belanja, hak akses, dan penyimpanan percakapan tetap milik backend.
Belum ada bot atau webhook Telegram yang dibuat pada tahap ini.
