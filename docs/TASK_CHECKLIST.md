# Checklist tugas capstone

Status per 7 Desember 2026: `[x]` terbukti di checkout lokal, `[ ]` belum terbukti/masih dikerjakan. Item FS/DS bertanda **cek branch tim** agar tidak disalahartikan sebagai belum dibuat. Rubrik Main Quest/Sisi Quest mengikuti master tech stack; FR mengikuti SRS.

## Sekarang: gate MVP

- [ ] **FS** — login dan otorisasi tiga peran: Koki, Staf Logistik, Manajer; uji akses yang diizinkan dan ditolak. **Cek branch tim.**
- [ ] **FS** — hubungkan React → Express → FastAPI dengan autentikasi, `X-Service-Token` hanya di server, timeout dan pesan gagal yang jelas. **Cek branch tim.**
- [ ] **FS** — permintaan Koki, katalog, direktori minimal 10 supplier, checklist tugas Staf, status Pending → Belanja → Selesai, dashboard Manajer. **Cek branch tim.**
- [ ] **AE + FS** — uji draft belanja dapat diedit dan disimpan sebagai permintaan hanya setelah konfirmasi pengguna; cek ID, satuan, harga, serta tidak ada transaksi dari respons AI.
- [ ] **DS** — serahkan data dictionary, aturan satuan, histori bertanggal, hasil evaluasi dua model prediksi atau keputusan bahwa prediksi hanya simulasi. **Cek branch tim.**
- [ ] **Semua** — jalankan satu skenario end-to-end di staging dan simpan bukti hasil.
- [ ] **Semua** — uji alur dan batas akses masing-masing peran sesuai [USER_ROLES.md](USER_ROLES.md).

## AI Engineer: Main Quest

- [x] **GA-MQ-01** — masalah AI dan alur draft dijelaskan di README.
- [x] **GA-MQ-02** — paket DS sintetis dipetakan ke konteks AE, termasuk alias bahan.
- [x] **GA-MQ-03** — normalisasi teks/alias dan chunking dokumen resep tersedia. Dokumentasi preprocessing rinci masih perlu dirapikan untuk bukti rubrik.
- [ ] **GA-MQ-04** — daftar sumber data, izin, lisensi, dan batas data sintetis/primer perlu disahkan di README/data card. Belum ada bukti data primer Sultaf.
- [x] **GA-MQ-05** — Gemini dapat dipakai untuk interpretasi permintaan dan jawaban bersumber; kalkulasi draft tetap lokal.
- [x] **GA-MQ-06** — dua model intent dibandingkan pada split sintetis yang sama; laporan macro F1 tersedia. Tambahkan tabel ringkas ke README final.
- [ ] **GA-MQ-07** — FastAPI berjalan lokal dan Swagger tersedia; akses dari Express dan deployment perlu diuji sebelum dianggap selesai end-to-end.

## AI Engineer: tambahan dan kualitas

- [x] Intent empat kategori, override stok mendesak, RAG ChromaDB/TF-IDF + BM25, metadata filter, chunking, sitasi, dan fallback ekstraktif tersedia lokal.
- [x] Kontrak OpenAPI usulan dan contoh payload tersedia; **belum berarti FS menyetujuinya**.
- [x] Guardrail domain sebelum model intent: 20/20 pertanyaan luar konteks ditolak pada set regresi `tools/evaluate_guardrails.py` (model intent saja bocor 15/20). Set ini ditulis manual, bukan holdout independen.
- [x] Edit draft multi-turn via `session_id` (ubah/tambah/kurangi/hapus) dengan perhitungan ulang biaya lokal.
- [x] Pencatat miss otomatis (`chat_misses`, `GET /api/v1/chat/misses`); teks pesan hanya disimpan bila diaktifkan.
- [x] Penilaian supplier lima aspek berbobot + rekomendasi cepat + narasi yang menolak angka di luar payload; 25/25 pada set tulis tangan.
- [x] Quick action dengan konfirmasi wajib dan pengiriman Telegram bermock (tanpa token tidak ada pesan keluar).
- [x] Ketahanan input: normalizer terpusat + kamus slang/Inggris + fuzzy nama menu; 36/36 pada set badai (typo, Inggris, campuran) di `docs/routing-evaluation.json`.
- [x] Batas permintaan 429/`Retry-After` serta retry/504 Gemini, diuji lewat transport mock; panggilan provider nyata belum diuji.
- [ ] Uji independen intent pada kalimat staf yang tidak berasal dari template training; perbaiki recall `urgent_stockout`.
- [x] Uji ≥10 pertanyaan out-of-scope, catat rasio penolakan dan contoh salah (20 pertanyaan, 20 ditolak pada `docs/guardrail-evaluation.json`).
- [ ] Uji jawaban RAG terhadap sumber terverifikasi mitra, bukan hanya 10 retrieval sintetis. Minta validasi `knowledge_base/`.
- [x] Uji kegagalan Gemini: timeout, kuota, kesalahan format, dan fallback (transport mock + mode strict); uji provider nyata masih terbuka.
- [x] Model sentimen dua kelas (TF-IDF + LogReg) aktif di `/sentiment/analyze`; split per toko, akurasi 0,95 pada ulasan sintetis. Catatan: SRS mencoret sentimen — keputusan akhir tim.
- [ ] Local SLM dan bot Telegram hanya setelah gate MVP dan pemilik data/akses jelas.
- [ ] Swagger publik, log/audit produksi, dan metrik latensi setelah deployment.

## DS, FS, dan rilis

- [ ] **DS** — wrangling/EDA, pertanyaan bisnis, rekomendasi, kualitas data, perbandingan model stok dengan split berbasis waktu, prediksi berlabel simulasi bila hanya data sintetis. **Cek branch tim.**
- [ ] **FS** — Joi/schema input, database persisten, kontrol peran, audit keputusan pengguna, tampilan loading/error dan input manual. **Cek branch tim.**
- [ ] **Tim** — UAT dengan staf Sultaf, perbaikan bug kritis, panduan operasional, video demo, link deploy, dan pengumpulan.

## Bukti yang harus disimpan

Hasil `python -m unittest discover -q`, `tools/evaluate_procurement.py`, `tools/evaluate_rag.py`, `tools/evaluate_guardrails.py`, `tools/evaluate_aspects.py`, laporan intent, contoh request/response tanpa rahasia, daftar keputusan data, dan catatan UAT. Jangan memakai angka sintetis sebagai bukti performa operasional.
