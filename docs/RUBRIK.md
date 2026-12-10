# Peta bukti rubrik Gen AI (A26-CS130)

Per 9 Desember 2026. Dokumen ini memetakan setiap butir **Tech Stack — Gen AI**
ke bukti yang ada di repo, beserta batas klaimnya. Semua dataset di repo adalah
**sintetis** (`label_data=synthetic_demo`); angka di sini membuktikan pipeline
dan ketahanan, bukan performa pada data Sultaf yang nyata.

## Ringkasan status

| Kode | Butir | Status | Bukti |
| --- | --- | --- | --- |
| GA-MQ-01 | Latar belakang & masalah AI | ✅ | bagian [Latar belakang](#latar-belakang-masalah-ai) |
| GA-MQ-02 | Selaras data DS | ✅ | CSV DS dipakai via `demo_data.py`, `retrieval.py` |
| GA-MQ-03 | Preprocessing teks | ⚠️ | `normalize.py` + chunking; **Sastrawi/NLTK belum** |
| GA-MQ-04 | Sumber data & lisensi | ✅ | bagian [Data & lisensi](#data-sumber-dan-lisensi) |
| GA-MQ-05 | Fitur generatif | ✅ | `/procurement/generate`, `/chat/respond` (DeepSeek) |
| GA-MQ-06 | ≥2 model dibandingkan | ✅ | LR vs LinearSVM + ROC-AUC ([tabel](#komparasi-model-intent)) |
| GA-MQ-07 | API serving | ✅ | FastAPI/async dan integrasi server ke server di VPS. Swagger lokal dan OpenAPI tersedia. |
| GA-SQ-01 | Class imbalance | ⚠️ | analisis ✅, `class_weight=balanced`; SMOTE tidak |
| GA-SQ-02 | Tuning | ❌ | belum ada Optuna/GridSearch |
| GA-SQ-03 | Evaluasi holdout | ✅ | F1, precision/recall, confusion matrix, ROC-AUC |
| GA-SQ-04 | Model sentimen 2 kelas | ✅ | `models/sentiment/`, `docs/sentiment-report.json` |
| GA-SQ-05 | RAG | ⚠️ | Chroma + BM25 ✅; embedding masih TF-IDF |
| GA-SQ-06 | Intent ≥4 | ⚠️ | Baseline lokal memiliki empat intent, akurasi 0,908, dan macro F1 0,880 pada set sintetis. Web memakai router LLM dengan evaluasi tersendiri. |
| GA-SQ-07 | Prompt engineering | ⚠️ | Pydantic JSON ✅; few-shot/LangChain tidak |
| GA-SQ-08 | Guardrails ≥10 | ✅ | 20/20 tolak, storm 36/36 |
| GA-SQ-09 | Local SLM | ❌ | tidak dikerjakan (di luar waktu) |
| GA-SQ-10 | Kontrak API | ✅ | `docs/api-contract.json` 12 path / 33 skema |
| GA-SQ-11 | Error & quota resiliency | ✅ | retry 429/5xx, budget 14 dtk, fallback lokal |
| GA-SQ-12 | Kanal UMKM | ✅ | bot Telegram nyata; WhatsApp tidak |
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

**Deviasi:** Tech Stack menyebut Sastrawi/NLTK untuk stemming/lemmatisasi;
implementasi memakai kamus + fuzzy. Konsekuensinya: bentuk kata yang tidak ada
di kamus bisa lolos, dan biaya pemeliharaan kamus lebih tinggi.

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

Penanganan: `class_weight="balanced"` pada kedua model. **SMOTE/oversampling
tidak dipakai** karena data teks sintetis berulang; augmentasi teks lebih tepat
tapi belum dikerjakan (gap GA-SQ-01).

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
- Vektor: TF-IDF (Chroma) + BM25, digabung dengan RRF; filter metadata
  (`source_type`, `category`, `status`).
- Evaluasi: Recall@5 **10/10** pada 10 pertanyaan yang dipakai saat pengembangan
  → bukan holdout independen.
- Deviasi: Tech Stack menyebut `sentence-transformers`; implementasi belum
  memakai embedding semantik.

## Guardrails & prompt

- Guardrail domain: 20 pertanyaan luar konteks ditolak 20/20; 22 pertanyaan
  dalam konteks diterima. Storm test typo/EN/campur: 36/36.
- Model intent saja masih meloloskan 15/20 pertanyaan luar konteks — guardrail
  inilah yang menutupnya.
- Prompt: system prompt + output JSON ketat dengan Pydantic; angka divalidasi
  ulang terhadap payload (angka/nama supplier di luar data → fallback).
- Few-shot dan LangChain belum dipakai (gap GA-SQ-07).

## Resiliency & NFR-05

- Retry 429/5xx dengan backoff, `Retry-After` untuk 429 lokal.
- **Budget total LLM 14 detik** (`GENAI_LLM_BUDGET_SECONDS`) termasuk retry;
  sisa waktu dipakai sebagai timeout per percobaan. Bila habis → fallback lokal
  dengan catatan di jawaban. Uji latensi web tetap diperlukan untuk NFR-05 (≤15 detik).
- Fallback berlapis: DeepSeek → Gemini → aturan lokal.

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
| Sastrawi/lemmatisasi | GA-MQ-03 belum penuh | tambah dependency + ulangi storm test |
| Embedding semantik | GA-SQ-05/FR-13 | upgrade bila waktu, atau sahkan deviasi |
| Tuning (Optuna/GridSearch) | GA-SQ-02 | opsional, waktu terbatas |
| SMOTE/augmentasi | GA-SQ-01 | augmentasi teks lebih tepat |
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
