# Tech stack dan status implementasi

Per 7 Desember 2026. Kolom “rencana” berasal dari master plan XLSX; kolom “terlihat lokal” berasal dari checkout `AE_deployment`. Versi paket pada `requirements.txt` adalah rentang dependensi, bukan bukti versi deploy. Jangan menganggap layanan yang disebut dalam master plan sudah dipilih atau diaktifkan.

| Lapisan | Rencana di master plan | Terlihat lokal / keputusan kerja |
| --- | --- | --- |
| Frontend | Vite + React, Tailwind CSS, Axios, UI responsif/PWA | Belum ada source FE di checkout AE; cek branch FS |
| Backend bisnis | Node.js + Express, Joi, REST `/api/v1`, proxy AI | Belum ada source Express di checkout AE; cek branch FS |
| Database bisnis | PostgreSQL/Supabase | Belum terhubung ke AE lokal; skema dan hosting perlu tim FS |
| Microservice AE | Python, FastAPI, Uvicorn, Pydantic | Ada di `ai_service/`; berjalan lokal |
| LLM cloud | Gemini API (master plan juga menyebut Groq sebagai opsi) | Integrasi REST Gemini tersedia; model dipilih lewat `GEMINI_MODEL` |
| Intent | scikit-learn, TF-IDF, Logistic Regression vs Linear SVM | Kedua baseline dilatih; Linear SVM aktif; artefak `models/intent/` |
| RAG | ChromaDB, embedding, generator LLM, chunking | ChromaDB + vektor TF-IDF dan BM25/RRF tersedia; tiga panduan draft di `knowledge_base/`. Belum memakai sentence-transformers multibahasa |
| Data DS | Pandas/NumPy, Streamlit/Plotly, model stok SARIMAX/Prophet/XGBoost sebagai opsi | Paket CSV/JSON sintetis sudah ada; implementasi dashboard/model DS perlu cek branch tim |
| Audit AE | Log generasi AI | SQLite metadata lokal + tabel `chat_misses`; teks pesan hanya jika diaktifkan. Audit transaksi pengguna perlu DB Express |
| Penilaian supplier | Tidak ada di master plan; inisiatif AE berbasis kebutuhan rantai pasok | Leksikon aspek + bobot eksplisit, 160 ulasan sintetis, narasi Gemini divalidasi angka; bukan model ML terlatih |
| Perlindungan layanan | Belum dirinci | Rate limit per menit (429 + `Retry-After`), retry Gemini, timeout 504 opsional lewat mode strict |
| Kanal tambahan | Telegram/WhatsApp, local SLM via Ollama/vLLM | Belum diimplementasikan; setelah MVP |
| Deploy | FE dan backend publik, FastAPI terpisah, Swagger live | Belum dibuktikan di checkout ini |

## Alur data yang dituju

`React (pengguna) → Express (auth, validasi, DB, keputusan bisnis) → FastAPI (intent, draft, RAG) → Express (cek hasil) → React`.

DS mengirim katalog, resep, harga/penawaran, serta data prediksi yang berversi. FastAPI menerima snapshot bisnis dari Express untuk draft; indeks RAG lokal saat ini membaca paket sintetis dan dokumen draft. Harga aktual harus datang dari sumber operasional terverifikasi, bukan indeks demo.

## Konfigurasi dan pengganti

- `GENAI_SERVICE_TOKEN`: autentikasi server-ke-server; wajib untuk endpoint `/api/v1/*`.
- `GEMINI_API_KEY`: bila kosong/gagal, draft memakai parser deterministik dan RAG memakai jawaban ekstraktif.
- `AE_USE_SYNTHETIC_DEMO=1`: hanya untuk demo lokal; jangan aktifkan tanpa label data demo di lingkungan operasional.
- `GENAI_AUDIT_DB_PATH`: lokasi SQLite diagnostik lokal. Multi-instance membutuhkan penyimpanan terpusat.
- Data prediksi tidak layak bila histori bertanggal tidak cukup. Tampilkan analitik deskriptif dan label simulasi sampai model dievaluasi pada split waktu.

Lihat [DATA_REQUIREMENTS.md](DATA_REQUIREMENTS.md) untuk kebutuhan data dan [INTEGRATION.md](INTEGRATION.md) untuk handoff FS–AE.
