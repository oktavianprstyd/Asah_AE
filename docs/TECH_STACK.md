# Tech stack dan status implementasi

Lihat [audit 20 butir master plan, 15 Desember 2026](AUDIT_TECH_STACK_2026-12-15.md) untuk pemeriksaan Express/Joi lokal, provider dan mode RAG aktif, serta gap terbaru.

Audit 12 Desember 2026 pada checkout lokal `Asah_AE`, termasuk perubahan yang belum dikomit. Acuan **[Asah 2026] Checklist Tech Stack**, lembar **Tech Stack - 3 LP**, kolom **Gen AI**, dan master plan A26-CS130, lembar **1. Gen AI (Oktavian)**. ✅ berarti bukti lokal tersedia, 🟡 berarti baru sebagian atau masih perlu konfirmasi integrasi, dan ⬜ berarti belum dikerjakan.

| Lapisan | Rencana di master plan | Terlihat lokal / keputusan kerja |
| --- | --- | --- |
| 1. Frontend | Vite + React, Tailwind CSS, Axios, UI responsif/PWA | 🟡 FE terpisah. Bukti pemanggilan widget produksi dan paket FE perlu checkout FE. [Kontrak widget](FULL_STACK_HANDOFF.md#2-kontrak-browser--asah_api) |
| 2. Backend bisnis | Node.js + Express, Joi, REST `/api/v1`, proxy AI | 🟡 API aktif berbasis Node HTTP/TypeScript/Prisma. Adapter AE sudah dipasang di VPS. Express/Joi masih deviasi dari master plan. [Bukti staging](STAGING_API_VERIFICATION.md) |
| 3. Database bisnis | PostgreSQL/Supabase | ✅ Adapter mengambil stok, supplier dan transaksi dari Prisma. Jawaban stok berhasil dicocokkan ke API barang pada deploy aktif. [Bukti](STAGING_API_VERIFICATION.md) |
| 4. Microservice AE | Python, FastAPI, Uvicorn, Pydantic | ✅ Aplikasi AE versi 0.12.0. `/health`, `/docs`, dan `/openapi.json` semuanya HTTP 200 lewat TestClient. [Aplikasi](../ai_service/main.py) · [Dependensi](../ai_service/requirements.txt) · [Model request/response](../ai_service/models.py) |
| 5. LLM cloud | Gemini API, Groq sebagai opsi | ✅ Adapter DeepSeek dan Gemini tersedia. Pemilihan provider dan respons diuji dengan mock lokal. Groq belum diimplementasikan. [Adapter](../ai_service/llm.py) · [Tes](../tests/test_llm.py) |
| 6. Intent | scikit-learn, TF-IDF, Logistic Regression vs Linear SVM | ✅ Linear SVM unggul pada baseline intent, macro F1 0,880 vs 0,839. Chat punya jalur router LLM terpisah. [Artefak model](../models/intent/report.json) · [Interpreter](../ai_service/interpret.py) |
| 7. RAG | ChromaDB, embedding, generator LLM, chunking | ✅ ChromaDB + BM25/RRF, TF-IDF default dan E5-small opsional, dengan filter metadata. Recall@5 pada target sintetis 13/14 dan 14/14. [Indeks dan retrieval](../ai_service/rag.py) · [Embedding](../ai_service/embeddings.py) · [Benchmark](rag-semantic-evaluation.json) |
| 8. Data DS | Pandas/NumPy, Streamlit/Plotly, opsi SARIMAX/Prophet/XGBoost | 🟡 Notebook wrangling dan EDA tersedia. Forecast scikit-learn membandingkan tiga model pada holdout 30 hari, macro WAPE terbaik 24,54%. Dashboard dan opsi model master plan belum tersedia. [Bukti DS](DS_MAIN_QUEST.md) · [Benchmark](ds-forecast-holdout.json) |
| 9. Audit AE | Log generasi AI | ✅ SQLite menyimpan metadata dan `chat_misses`. Penyimpanan teks perlu diaktifkan. Riwayat transaksi dan percakapan bisnis di DB API masih perlu bukti. [Penyimpanan](../ai_service/audit.py) · [Tes](../tests/test_miss_log.py) |
| 10. Penilaian supplier | Tambahan AE | ✅ Skor aspek dan bobot, sentimen sintetis, serta direktori publik Jogja. Direktori mencatat 25 profil dan 14 rating bersumber. Harga dan rating operasional perlu validasi. [Penilaian](supplier-assessment.md) · [Direktori](../data_science/supplier_jogja/README.md) · [Tes](../tests/test_aspects.py) |
| 11. Perlindungan layanan | Penanganan kegagalan dan kuota | ✅ Rate limit 429 dengan `Retry-After`, retry upstream, fallback, dan 504 dalam mode strict yang diuji. [Tes rate limit dan timeout](../tests/test_limits.py) · [Tes provider](../tests/test_llm.py) |
| 12. Kanal tambahan | Telegram/WhatsApp, Ollama/vLLM | 🟡 Telegram punya tiket konfirmasi dan jalur kirim. Uji audit memakai mock. Pengiriman grup dari web belum diverifikasi. WhatsApp dan local SLM belum tersedia. [Telegram](../ai_service/telegram.py) · [Tes aksi](../tests/test_actions.py) |
| 13. Deploy | FE dan API online, FastAPI terpisah, Swagger | 🟡 API dan AE aktif dalam container Docker di VPS. Panggilan API ke AE berhasil. Pengujian widget dan URL Swagger publik masih perlu dilakukan. [Bukti migrasi](AE_DOCKER_VPS.md) |

## Main Quest Gen AI

| Kode | Checklist | Status dan bukti |
| --- | --- | --- |
| GA-MQ-01 | Masalah model dijelaskan di README | ✅ Menjelaskan pencatatan manual, kebutuhan koki dan logistik, serta alur draft pengadaan. [README](../README.md) |
| GA-MQ-02 | Model sesuai data tim DS | ✅ Handoff katalog, resep, penawaran, dan intent dipakai untuk parser, retrieval dan perhitungan draft. Data handoff berlabel simulasi. [Paket handoff](../data_science/handoff/paket_ai_engineer/README.md) · [Pemetaan evidence](RUBRIK.md) |
| GA-MQ-03 | Preprocessing sebelum pemodelan | ✅ NFKC, kamus slang dan alias, TF-IDF, serta chunking dokumen. Master plan menyebut NLTK/Sastrawi dan Hugging Face Tokenizers. Lemmatisasi belum ada. [Normalisasi](../ai_service/normalize.py) · [Notebook NLP](../notebooks/fnb_supplier_nlp.ipynb) · [Chunking](../ai_service/rag.py) |
| GA-MQ-04 | Sumber data dan library dicantumkan di README | ✅ README menautkan dataset DS, sumber F&B, profil publik, library, embedding, dan provider. [Atribusi](../README.md#data-dan-atribusi) · [Sumber F&B](FNB_NLP_EXPERIMENT.md) |
| GA-MQ-05 | Fitur generatif dengan API model proprietary | ✅ Jalur generatif DeepSeek/Gemini dan fallback ada. Bukti audit dari pengujian lokal dengan mock, status provider di VPS belum diverifikasi. [LLM](../ai_service/llm.py) · [Tes](../tests/test_llm.py) |
| GA-MQ-06 | Bandingkan minimal dua model dengan metrik yang sama dan tulis alasan pemilihan | ✅ LR vs Linear SVM pada split 528/130 yang sama. README mencatat akurasi, macro F1, dan alasan pemilihan. Latensi/memori untuk kedua model disebut di master plan dan belum ada di tabel intent. [README evaluasi](../README.md#evaluasi-model) · [Laporan](../models/intent/report.json) |
| GA-MQ-07 | Serving REST dapat diakses backend secara online | ✅ API publik berhasil memanggil AE di VPS. Stok, follow-up dan draft berhasil. Request ID cocok dengan log AE. Uji role JWT memberi 200 untuk Koki/Manajemen dan 403 untuk Logistik. [Bukti pemasangan](STAGING_API_VERIFICATION.md) |

## Side Quest Gen AI

| Kode | Checklist | Status dan bukti |
| --- | --- | --- |
| GA-SQ-01 | Cek ketimpangan kelas DS, tangani dan jelaskan di README | 🟡 Distribusi kelas intent dan `class_weight=balanced` terdokumentasi di rubrik. README menjelaskan bobot kelas untuk ulasan F&B. Rincian distribusi intent DS masih perlu ditautkan langsung dari README. [Rubrik](RUBRIK.md#class-imbalance) · [Pelatihan](../tools/train_intent.py) |
| GA-SQ-02 | Tuning model dan laporkan dampaknya | ✅ GridSearch pada data latih. Macro F1 holdout turun dari 0,880 ke 0,781 pada konfigurasi hasil tuning, sehingga baseline dipertahankan. [Laporan](intent-tuning-report.json) · [README](../README.md#evaluasi-retrieval-rag) |
| GA-SQ-03 | Evaluasi dengan data uji terpisah | ✅ Ada holdout intent, serta uji transfer NLP ke anotasi pemasok Jogja. [Laporan intent](../models/intent/report.json) · [Laporan F&B](fnb-nlp-evaluation.json) |
| GA-SQ-04 | Latih model tambahan | ✅ Model sentimen positif/negatif tersedia sebagai endpoint dan eksperimen F&B. Akurasi 0,95 pada ulasan sintetis, sedangkan uji transfer sentimen F&B mencapai macro F1 0,473. Integrasi dashboard belum dibuktikan. [Sentimen sintetis](sentiment-report.json) · [Eksperimen F&B](FNB_NLP_EXPERIMENT.md) |
| GA-SQ-05 | RAG dengan generator, embedding, dan database vektor | ✅ Generator proprietary, E5-small opsional, ChromaDB dan BM25. Benchmark mengukur retrieval, dan grounding jawaban dengan katalog mitra masih perlu dinilai. [Implementasi](../ai_service/rag.py) · [Benchmark](rag-semantic-evaluation.json) |
| GA-SQ-06 | Klasifikasi minimal empat intent untuk memilih alur | 🟡 Baseline mencakup empat intent bisnis dan `out_of_scope`. Endpoint intent tersedia, sementara rancangan widget memilih aksi lewat LLM. Bukti model intent mengarahkan alur widget belum ada. [Rute](../ai_service/main.py) · [Laporan intent](../models/intent/report.json) |
| GA-SQ-07 | Prompt terstruktur dan few-shot | ✅ Ada system prompt, contoh jawaban bersumber, payload JSON, dan validasi Pydantic. Implementasinya memakai template Python. [Prompt chat](../ai_service/chat.py) · [Interpreter](../ai_service/interpret.py) |
| GA-SQ-08 | Uji minimal 10 pertanyaan di luar domain | ✅ 20 dari 20 kasus ditolak pada set guardrail lokal, ditulis di README. Perilaku router LLM di staging masih perlu uji terpisah. [Laporan](guardrail-evaluation.json) · [README](../README.md#evaluasi-model) |
| GA-SQ-09 | SLM/LLM di-host lokal | ⬜ Ollama/vLLM belum tersedia. E5-small lokal dipakai untuk embedding teks. [Embedding](../ai_service/embeddings.py) |
| GA-SQ-10 | Kontrak API disepakati dengan Full Stack | 🟡 Setelah endpoint supplier/grounded ditambahkan, OpenAPI lokal memiliki 16 path. Salinan statis dan runtime masih perlu dicocokkan untuk komponen lain. Kesepakatan antar tim dan sinkronisasi skema masih terbuka. [OpenAPI statis](api-contract.json) · [Handoff](FULL_STACK_HANDOFF.md) |
| GA-SQ-11 | Tangani input invalid, kuota, dan upstream lambat | ✅ Tes mencakup 429, 504 strict, dan fallback. Latensi end-to-end di web belum diukur dalam audit. [Tes lokal](../tests/test_limits.py) · [Provider](../tests/test_llm.py) |
| GA-SQ-12 | Integrasi kanal yang dipakai UMKM | 🟡 Adapter Telegram dan konfirmasi diuji lokal dengan mock. Bukti pesan sampai ke grup dari alur web masih diperlukan. [Adapter](../ai_service/telegram.py) · [Tes aksi](../tests/test_actions.py) |
| GA-SQ-13 | Dokumentasi API interaktif | ✅ Swagger `/docs` dan `/openapi.json` lokal mengembalikan HTTP 200. URL Swagger untuk asesor masih perlu dikonfirmasi. [FastAPI](../ai_service/main.py) · [Panduan deploy](deploy.md) |

## Bukti pengujian audit

| Pemeriksaan | Hasil |
| --- | --- |
| `python -m unittest discover -s tests -q` | **207 lulus**. Pesan `RAG unavailable: Missing model` muncul ketika tes menjalankan kondisi penanganan model embedding yang hilang. |
| `python -m tools.evaluate_role_scenarios --out .local_data/tech-stack-role-audit.json` | **50/50 Koki, 50/50 Manajemen, 420/420 giliran**. Uji lokal memakai data stok simulasi, LLM cloud dimatikan, Telegram mock, dan label role menandai skenario. [Hasil per giliran yang disimpan di repo](role-scenario-results-after.json) |
| FastAPI TestClient | `GET /health` 200, `GET /docs` 200, `GET /openapi.json` 200. OpenAPI runtime versi aplikasi `0.12.0`, 15 path, 43 schema. |
| OpenAPI statis vs runtime | Runtime menambahkan `DraftDisplayItem`, `ErrorDetail`, `SearchResponse`, `SearchResult`, dan `Source` dibanding nama komponen di salinan statis. `ChatSource` hanya ada di salinan statis. |
| Smoke test online | Adapter dipasang ke API aktif. HTTPS health 200, stok dan follow-up cocok DB, draft DeepSeek berhasil. [Bukti staging](STAGING_API_VERIFICATION.md) |

## Alur data yang dituju

`FE → API bisnis (auth, validasi, DB) → FastAPI AE (intent, draft, RAG) → API bisnis → FE`.

DS mengirim katalog, resep, harga/penawaran, serta data prediksi yang berversi. FastAPI menerima snapshot bisnis untuk draft. Indeks RAG lokal menggunakan paket sintetis dan dokumen draft. GA-MQ-07 sudah diverifikasi melalui API online. Pengujian tampilan dan login widget masih perlu dilakukan oleh tim FE.

## Konfigurasi dan pengganti

- `GENAI_SERVICE_TOKEN`: autentikasi server-ke-server; wajib untuk endpoint `/api/v1/*`.
- `DEEPSEEK_API_KEY`, `GEMINI_API_KEY`, `LLM_PROVIDER`: konfigurasi pemilihan provider. Adapter `llm.py` memilih satu provider per panggilan. Jalur fallback bergantung endpoint.
- `AE_USE_SYNTHETIC_DEMO=1`: hanya untuk demo lokal; jangan aktifkan tanpa label data demo di lingkungan operasional.
- `GENAI_AUDIT_DB_PATH`: lokasi SQLite diagnostik lokal. Multi-instance membutuhkan penyimpanan terpusat.
- Data prediksi tidak layak bila histori bertanggal tidak cukup. Tampilkan analitik deskriptif dan label simulasi sampai model dievaluasi pada split waktu.

Lihat [DATA_REQUIREMENTS.md](DATA_REQUIREMENTS.md) untuk kebutuhan data dan [INTEGRATION.md](INTEGRATION.md) untuk handoff FS–AE.
