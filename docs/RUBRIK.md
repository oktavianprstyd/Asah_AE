# Peta bukti rubrik Gen AI (A26-CS130)

Per 10 Desember 2026. Dokumen ini memetakan setiap butir **Tech Stack — Gen AI**
ke bukti yang ada di repo, beserta batas klaimnya. Data simulasi memakai label `synthetic_demo`. Direktori pemasok lokal memakai
`public_directory` dan menautkan sumber per profil. Uji lokal belum mengukur
hasil pengadaan pada transaksi nyata Sultaf. [Audit stack 12 Desember](TECH_STACK.md)
memuat status terbaru beserta hasil uji lokal dan gap integrasi.

## Ringkasan status

| Kode | Butir | Status | Bukti |
| --- | --- | --- | --- |
| GA-MQ-01 | Latar belakang & masalah AI | ✅ | bagian [Latar belakang](#latar-belakang-masalah-ai) |
| GA-MQ-02 | Selaras data DS | ✅ | CSV DS dipakai via `demo_data.py`, `retrieval.py` |
| GA-MQ-03 | Preprocessing teks | ✅ | Normalisasi dan chunking. [Notebook F&B](../notebooks/fnb_supplier_nlp.ipynb) menunjukkan normalisasi, deduplikasi, dan penyaringan label. |
| GA-MQ-04 | Sumber data & lisensi | ✅ | bagian [Data & lisensi](#data-sumber-dan-lisensi) |
| GA-MQ-05 | Fitur generatif | ✅ | `/procurement/generate`, `/chat/respond` (DeepSeek) |
| GA-MQ-06 | ≥2 model dibandingkan | ✅ | LR vs LinearSVM + ROC-AUC ([tabel](#komparasi-model-intent)) |
| GA-MQ-07 | API serving | ✅ | Adapter API online ke AE telah diverifikasi dengan stok aktual, follow-up, draft DeepSeek, request ID dan tes RBAC. [Bukti staging](STAGING_API_VERIFICATION.md) |
| GA-SQ-01 | Class imbalance | ✅ | Distribusi kelas dan penanganan `class_weight=balanced` terdokumentasi di [notebook F&B](../notebooks/fnb_supplier_nlp.ipynb) dan README. |
| GA-SQ-02 | Tuning | ✅ | GridSearch di fold berkelompok pada set latih. Model default dipertahankan berdasarkan hasil holdout. [Laporan](intent-tuning-report.json) |
| GA-SQ-03 | Evaluasi holdout | ✅ | Holdout intent dan uji transfer NLP ke anotasi pemasok Jogja. [Laporan F&B](fnb-nlp-evaluation.json) |
| GA-SQ-04 | Model sentimen 2 kelas | ✅ | Model sintetis AE dan eksperimen F&B tersedia. Dashboard DS belum mengintegrasikan hasil F&B. [Eksperimen](FNB_NLP_EXPERIMENT.md) |
| GA-SQ-05 | RAG | ✅ | Multilingual E5-small opsional, ChromaDB + BM25 dan filter metadata. [Evaluasi](rag-semantic-evaluation.json) |
| GA-SQ-06 | Intent ≥4 | ⚠️ | Baseline lokal memiliki empat intent, akurasi 0,908, dan macro F1 0,880 pada set sintetis. Web memakai router LLM dengan evaluasi tersendiri. |
| GA-SQ-07 | Prompt engineering | ⚠️ | Pydantic JSON dan few-shot untuk jawaban bersumber serta abstain |
| GA-SQ-08 | Guardrails ≥10 | ✅ | 20/20 tolak, storm 36/36 |
| GA-SQ-09 | Local SLM | ❌ | tidak dikerjakan (di luar waktu) |
| GA-SQ-10 | Kontrak API | ⚠️ | 16 path lokal setelah endpoint supplier/grounded. Sinkronisasi seluruh komponen OpenAPI dan kesepakatan handoff tim masih terbuka. |
| GA-SQ-11 | Error & quota resiliency | ✅ | retry 429/5xx, budget 14 dtk, fallback lokal |
| GA-SQ-12 | Kanal UMKM | ⚠️ | Adapter dan alur konfirmasi Telegram teruji dengan mock. Bukti pengiriman dari web ke grup belum diverifikasi. |
| GA-SQ-13 | Swagger interaktif | ⚠️ | `/docs` lokal; akses Swagger publik belum diverifikasi |

---

## Latar belakang (masalah AI)

Sultaf mencatat kebutuhan belanja dapur di kertas. Koki menulis pesanan dalam
bahasa bebas ("nasi kebuli 30 porsi", "stok kapulaga menipis"), sementara staf
harus mencari toko, harga, dan ketersediaan. Masalah yang diselesaikan AI:

1. **Menafsirkan** pesan bebas menjadi bahan + jumlah dari katalog/resep.
2. **Menjawab** pertanyaan stok/menu/resep dari data, dengan sitasi.
3. **Menilai supplier** dari ulasan (aspek) dan memilih kandidat sesuai kebutuhan.
4. **Memproyeksikan** stok agar rekomendasi beli tidak menunggu kehabisan.
5. **Menolak** pertanyaan di luar pengadaan dan tetap memberi input manual saat AI gagal.

Prinsip: **angka dihitung lokal**, LLM hanya menafsirkan/memilih/menulis kalimat,
dan **tidak ada transaksi otomatis** — konfirmasi manusia wajib.

## Data, sumber, dan lisensi

| Dataset | Isi | Asal | Label |
| --- | --- | --- | --- |
| `data_science/handoff/paket_ai_engineer/` | 61 bahan, 20 resep, 211 komposisi, 16 toko, penawaran, 578 kalimat intent | handoff tim DS (sintetis) | `synthetic_demo` |
| `data_science/ulasan_supplier/` | 160 ulasan sintetis + 25 gold tulis tangan | dibuat AE (`tools/generate_supplier_reviews.py`) | `synthetic_demo` |
| `data_science/inventory/` | stok dapur 61 bahan, histori 120 hari | dibuat AE | `synthetic_demo` |
| `data_science/supplier_jogja/` | 25 profil pemasok, 14 rating publik, 59 anotasi ulasan | katalog usaha, platform, dan direktori dengan URL per baris | `public_directory` |
| `data_science/supplier_contacts/` | 16 kontak fiktif + jam operasional | dibuat AE | `synthetic_demo` |
| `knowledge_base/` | 3 panduan draft | ditulis AE | `status: draft` |

Lisensi dan atribusi: tim/DS menyiapkan korpus untuk demo. Nama dan alamat toko
mengacu pada informasi publik sebagaimana dicatat dalam README handoff. Harga,
stok, formula resep, dan kontak demo bersifat sintetis. Data pengadaan aktual
berasal dari backend atau mitra dan dikelola secara terpisah.

## Preprocessing

`ai_service/normalize.py` (dipakai semua jalur routing):
1. NFKC + casefold, buang tanda baca.
2. Collapse huruf berulang (`stooock` → `stock`).
3. Frasa Inggris → Indonesia (`out of stock` → `habis`, `how much` → `berapa`).
4. Kamus kata di `data_science/nlp/kamus_normalisasi.csv` (slang pasar, typo, EN).
5. Fuzzy matching (`difflib`) untuk nama menu dan kata kunci (`nasi kebli`, `kurng`).

Chunking dokumen RAG: resep >6 bahan dipecah per 6 dengan judul dipertahankan;
dokumen panjang 80 kata dengan overlap 16 (`rag.py`).

Checklist resmi meminta preprocessing. Master plan tim menargetkan Sastrawi
atau NLTK untuk lemmatisasi. Implementasi saat ini memakai normalisasi dan
kamus untuk chat, serta preprocessing Unicode, deduplikasi, dan TF-IDF untuk
ulasan. Lemmatisasi masih menjadi deviasi dari master plan tim.

## Komparasi model intent

Split beku: 528 train / 130 test, stratifikasi per label, `GroupShuffleSplit`
pada template ternormalisasi (tidak ada grup identik di dua sisi).

| Model | Macro F1 | Akurasi | ROC-AUC OvR |
| --- | ---: | ---: | ---: |
| Logistic Regression | 0,839 | 0,892 | 0,991 |
| **Linear SVM** (dipilih) | **0,880** | **0,908** | **0,995** |

Sumber: `models/intent/report.json`, `docs/intent-roc.json`. Kelas: 4 intent +
`out_of_scope`. **Recall `urgent_stockout` hanya 0,50** — karena itu ada aturan
override stok mendesak; hasil gabungan belum diuji independen.

## Class imbalance

Distribusi train: `supplier_inquiry` 222, `procurement_request` 159,
`urgent_stockout` 60, `general_faq` 53, `out_of_scope` 34.

Penanganan memakai `class_weight="balanced"` pada kedua model intent.
Model F&B juga memakai bobot kelas. Master plan tim menargetkan eksperimen
SMOTE atau augmentasi teks. Belum ada hasil eksperimen itu.

## Evaluasi (holdout)

- Metrik: macro F1, classification report per kelas, confusion matrix, ROC-AUC OvR.
- Test set tidak dipakai untuk tuning; artefak prediksi per baris ada di
  `models/intent/predictions.csv`.
- Batas: kalimat uji berasal dari template sintetis yang mirip data latih;
  generalisasi ke bahasa koki sungguhan belum dibuktikan.

## Sentimen dua kelas

- Model: TF-IDF (1–2 gram) + Logistic Regression, `class_weight=balanced`.
- Split **dikelompokkan per toko** (`id_toko`): 120 train / 40 test, toko uji
  T01/T06/T11/T16 — mencegah kebocoran template.
- Akurasi uji **0,95** pada ulasan sintetis; laporan lengkap
  `docs/sentiment-report.json`, artefak `models/sentiment/sentiment.joblib`.
- Endpoint `POST /api/v1/sentiment/analyze` aktif; bila artefak hilang → `503`
  (tidak mengarang label).
- **Catatan konflik dokumen:** SRS menyatakan model sentimen ulasan di luar
  masalah pengadaan, sedangkan Tech Stack memasukkannya sebagai Side Quest.
  Fitur ini dipertahankan sebagai bonus dan dipakai untuk memberi bobot aspek
  supplier; keputusan akhir ada di tim.

## RAG

- Corpus: katalog + resep + toko + penawaran + 3 panduan draft.
- Retrieval menggabungkan ChromaDB dan BM25 dengan RRF. Mode TF-IDF dan E5
  memakai filter jenis sumber, kategori, status, ID bahan, ID toko, wilayah,
  serta ketersediaan penawaran.
- Pada set sintetis baru, E5 mencapai Recall@5 14/14 dan TF-IDF 13/14.
  E5 mengembalikan kandidat pada satu kasus luar konteks. Uji jawaban akhir
  dengan katalog mitra masih diperlukan. [Laporan](rag-semantic-evaluation.json)

## Guardrails & prompt

- Guardrail domain: 20 pertanyaan luar konteks ditolak 20/20; 22 pertanyaan
  dalam konteks diterima. Storm test typo/EN/campur: 36/36.
- Model intent saja masih meloloskan 15/20 pertanyaan luar konteks — guardrail
  inilah yang menutupnya.
- Prompt: system prompt + output JSON ketat dengan Pydantic; angka divalidasi
  ulang terhadap payload (angka/nama supplier di luar data → fallback).
- Prompt jawaban RAG memakai contoh jawaban bersumber dan respons ketika
  bukti belum cukup.

## Resiliency & NFR-05

- Retry 429/5xx dengan backoff, `Retry-After` untuk 429 lokal.
- **Budget total LLM 14 detik** (`GENAI_LLM_BUDGET_SECONDS`) termasuk retry;
  sisa waktu dipakai sebagai timeout per percobaan. Bila habis → fallback lokal
  dengan catatan di jawaban. Uji latensi web tetap diperlukan untuk NFR-05 (≤15 detik).
- Adapter memilih satu provider per panggilan. Jalur fallback bergantung endpoint.

## Prediksi stok (pipeline DS dijalankan di AE)

- Histori sintetis 120 hari × 61 bahan (`histori_stok.csv`).
- Fitur lag 1/2/3/7, rolling mean 7, indikator akhir pekan; split waktu 20%.
- Moving average vs regresi linier: **MAE 100,0 vs 88,5**, RMSE 124,7 vs 105,6;
  regresi linier dipilih (~11,5% lebih baik). `docs/stock-forecast-report.json`.
- Keluaran: proyeksi 7 hari, hari sampai habis, rekomendasi beli; asumsi tanpa restock.
- Dipakai chat ("prediksi stok") dan endpoint `/api/v1/stock/forecast`.

## Gap yang masih terbuka

| Gap | Dampak | Rencana |
| --- | --- | --- |
| Lemmatisasi Sastrawi/NLTK | Deviasi master plan tim | Bandingkan dengan preprocessing saat ini pada split yang sama. |
| Uji jawaban RAG dengan katalog mitra | GA-SQ-05/FR-13 | butuh data mitra dan penilaian jawaban |
| SMOTE/augmentasi | Eksperimen tambahan yang ditargetkan master plan tim | Bandingkan dengan pembobotan kelas. |
| Local SLM | GA-SQ-09 | tidak dikerjakan |
| Deploy publik + Swagger live | GA-SQ-13, NFR | Dokumentasikan akses Swagger untuk asesor dengan token uji dan data sintetis. |
| Data asli & UAT | kredibilitas | butuh mitra/FS |

## Reproduksi

```powershell
$env:PYTHONPATH = "."
python -m unittest discover -q
python tools/evaluate_procurement.py
python tools/evaluate_rag.py
python tools/evaluate_guardrails.py
python tools/evaluate_routing.py
python tools/evaluate_aspects.py
python tools/evaluate_forecast.py
python tools/evaluate_intent_roc.py
python tools/train_sentiment.py
```
