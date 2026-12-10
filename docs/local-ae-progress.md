# Progres layanan AE lokal

Tanggal 5 Desember 2026. Perubahan ini lokal, belum terhubung dengan Express.

Pembaruan: RAG dan chatbot v0.5 kini tersedia; lihat [rag-chat.md](rag-chat.md).
Catatan di bawah merekam kondisi fondasi awal sebelum v0.5.

## Sudah berjalan

- Parser procurement menerima alias bahan dari katalog DS melalui
  `ai_service.demo_data.load_demo_context()`, termasuk `samin`, `basmati`,
  dan `kapol ijo`. Evaluasi deterministik: **41/41 kasus yang dapat dinilai**.
  TC009, TC016, TC020, TC027 tetap dikecualikan karena konversi belum
  bersumber. Data demo tidak dimuat otomatis untuk request produksi.
- `/api/v1/intent/route` membaca artefak Linear SVM lokal. Pesan stok dapur
  habis dan mendesak mendapat override aturan eksplisit. Pertanyaan stok toko
  tidak memicu override. `confidence` adalah skor relatif SVM/heuristik,
  **bukan probabilitas terkalibrasi**. Recall model murni untuk
  `urgent_stockout` masih 0,50 pada holdout sintetis. Aturan ditambahkan
  sesudah analisis kegagalan, jadi hasil gabungannya belum punya evaluasi
  independen.
- `/api/v1/knowledge/search` mengindeks 61 bahan, 20 resep, dan 16 toko
  sintetis lalu mengembalikan teks serta `source_id`. Tujuh kueri smoke test
  menemukan sumber yang diharapkan sebagai hasil pertama. Ini **retrieval
  TF-IDF lokal**, belum embedding, ChromaDB, atau jawaban generatif RAG.

## Cara mencoba lokal

```powershell
python -m pip install -r ai_service/requirements.txt
$env:PYTHONPATH = "."
python tools/evaluate_procurement.py
python -m uvicorn ai_service.main:app --reload
```

Gunakan `X-Service-Token` dari `.env` untuk `/api/v1/intent/route` dan
`/api/v1/knowledge/search`. Contoh body: `{"message":"alamat Pasar
Beringharjo"}`. Untuk procurement dengan alias, caller perlu menyertakan
field `aliases` pada item katalog. `load_demo_context()` menambahkannya dari
CSV Kemal tanpa mengubah file handoff.

## Masih perlu

1. Uji HTTP end-to-end di lingkungan yang bisa menjalankan FastAPI TestClient.
   Pada sesi ini request via TestClient/ASGITransport macet; fungsi inti dan
   skema berhasil diuji langsung. Jangan mengklaim endpoint sudah lolos uji HTTP.
2. Bangun embedding + ChromaDB dan uji retrieval pada set pertanyaan tetap.
   Setelah itu baru hubungkan sumber terambil ke generator dengan sitasi.
3. Sepakati kontrak alias dengan Gurat dan sumber stok aktual untuk dashboard.
