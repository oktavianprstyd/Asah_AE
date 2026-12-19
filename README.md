# Asah AE — Sultaf Smart Procurement

Layanan AI Engineer untuk capstone **Asah 2026**, tim **A26-CS130**. Koki Sultaf Restaurant mendeskripsikan kebutuhan belanja dalam bahasa bebas. Layanan mengubahnya menjadi draft bahan dan jumlah, atau meminta rincian jika data belum cukup. Asisten juga membantu menjawab pertanyaan resep dan spesifikasi rempah dengan sumber yang bisa diperiksa.

Sebelumnya kebutuhan dapur dicatat di kertas dan staf logistik sering harus menelepon dapur dari pasar untuk memastikan varian rempah atau lokasi supplier. Target proyek adalah mempercepat keputusan belanja dan mengurangi kesalahan bahan. Penghematan waktu dan penurunan kejadian stok habis masih perlu diukur bersama mitra.

## Handoff tim Full Stack

Adapter chat, container AE dan integrasi supplier sudah aktif di VPS. Source adapter dan migrasi juga disertakan dalam rilis Asah_API. Mulai dari [handoff perubahan VPS](docs/FULL_STACK_HANDOFF.md) untuk daftar file, kontrak FE, status data dan tugas tiap tim.

## Alur aplikasi

```text
Koki / Manajemen → Web Sultaf → Backend aplikasi → FastAPI AE
                                │                  ├─ LLM untuk memahami pesan
                                │                  ├─ RAG katalog, resep, panduan
                                │                  └─ Model prediksi dari histori
                                └─ PostgreSQL: stok aktual, supplier, pesanan
```

Backend memeriksa identitas dan peran pengguna, mengambil data aktual, serta mengirim konteks yang diperlukan dengan `X-Service-Token`. AE memvalidasi hasil dan menghitung kuantitas dari katalog serta resep yang tersedia. Pemesanan dilakukan melalui backend setelah pengguna memeriksa dan mengonfirmasi draft. Staf logistik menggunakan checklist dan direktori supplier di web.

Repo ini berisi layanan Python AE, paket data demo, model, pengujian, dan kontrak API. Kode web, database operasional, serta konfigurasi VPS merupakan bagian integrasi Full Stack yang terpisah.

## Main Quest Gen AI

Acuan penomoran adalah tujuh butir Gen AI di **[Asah 2026] Checklist Tech Stack**. Matriks berikut menunjukkan artefak yang dapat diperiksa.

| Butir | Implementasi dan bukti |
| --- | --- |
| 1. Masalah model | Masalah pengadaan, pengguna, dan alur draft dijelaskan di atas. |
| 2. Penyelarasan data DS | [Paket handoff](data_science/handoff/paket_ai_engineer/README.md) berisi katalog, resep, penawaran, dan kalimat intent. ID bahan dan satuan diperiksa sebelum draft dibuat. |
| 3. Preprocessing | [Normalisasi](ai_service/normalize.py) memakai Unicode NFKC, penyamaan huruf, kamus slang/Inggris, dan pencocokan alias. Pelatihan intent memakai TF-IDF. [Pipeline RAG](ai_service/rag.py) memecah dokumen, mengindeks metadata, dan menggabungkan hasil ChromaDB serta BM25. |
| 4. Sumber data | [Manifest sumber](docs/DATA_SOURCE_MANIFEST.md) mencatat paket data, versi, sumber model/API, lisensi yang tercantum, dan izin yang masih perlu dikonfirmasi. |
| 5. Fitur generatif | DeepSeek atau Gemini membantu interpretasi permintaan dan jawaban bersumber. Respons terstruktur divalidasi dengan Pydantic. |
| 6. Perbandingan model | Logistic Regression dan Linear SVM diuji pada split yang sama. Tabel dan alasan pemilihan ada di bawah. |
| 7. Serving API | FastAPI menyediakan OpenAPI, autentikasi layanan, dan rute yang dapat dipanggil backend. Lihat [kontrak API](docs/API_CONTRACT.md) dan [panduan integrasi](docs/INTEGRATION.md). |

Demo Main Quest tersedia di [dashboard mandiri AE](dashboard/README.md). Mode lokal menyediakan draft menu, uji intent, dan analisis sentimen lewat FastAPI. Mode publik memakai snapshot hasil evaluasi serta prediksi dan penawaran simulasi. [Matriks bukti Tech Stack](docs/AE_GAPS_AND_DASHBOARD.md) memisahkan evaluasi model, verifikasi runtime lokal, dan pekerjaan rilis yang tersisa.

## Evaluasi model

Kedua model intent memakai representasi TF-IDF yang sama. Pengujian memakai 130 kalimat sintetis dan pengelompokan berdasarkan pola kalimat. Set latih berisi 528 kalimat.

| Model | Akurasi | Macro F1 |
| --- | ---: | ---: |
| Logistic Regression | 0,892 | 0,839 |
| **Linear SVM** | **0,908** | **0,880** |

Linear SVM dipilih untuk baseline intent karena Macro F1 lebih tinggi. Recall kelas stok mendesak pada artefak lama adalah 0,50. Angka historis berasal dari [laporan baseline](models/intent/report.json). Web mengutamakan LLM dan menggunakan classifier lokal bila layanan cloud tidak menghasilkan aksi yang dapat digunakan.

Uji lanjutan baseline memakai split sintetis yang sama. **TF-IDF + Linear SVM berbobot kelas** mencapai macro F1 **0,880** dengan median **0,43 ms** per permintaan setelah pemanasan. **DistilBERT multibahasa beku + Logistic Regression** mencapai macro F1 **0,775**, median **17,21 ms**, dan recall stok mendesak **0,80**. Varian Sastrawi mencapai macro F1 **0,838**. Waktu dan penggunaan memori diukur pada satu lingkungan CPU. [Eksperimen dan metrik per kelas](docs/intent-stack-evaluation.json)

### Perbaikan classifier dan fallback lokal

Permintaan **“Cari supplier daging kambing”** sebelumnya diprediksi sebagai `urgent_stockout`. Artefak lokal baru mengembalikan `supplier_inquiry`. Pelatihan memakai 528 baris train lama, 57 contoh urgent sintetis DS, dan 138 contoh pembeda antarintent. Kelas baru `inventory_status` memisahkan pengecekan stok biasa dari laporan mendesak. Dua konfigurasi TF-IDF dibandingkan dengan tiga fold berkelompok di train. Model kata dipilih berdasarkan validasi tersebut. [Skrip reproduksi](tools/train_intent_repair.py)

| Evaluasi model murni | Sebelum | Sesudah |
| --- | ---: | ---: |
| Macro F1 holdout lama, 130 kasus | 0,880 | 0,965 |
| Recall urgent pada holdout lama | 10/20 | 20/20 |
| Macro F1 tantangan DS, 39 kasus | 0,637 | 0,789 |
| Recall urgent pada tantangan DS | 13/24 | 24/24 |
| Macro F1 regresi percakapan, 36 kasus | 0,459 | 0,707 |

Set uji tidak dipakai untuk pelatihan atau pemilihan kandidat. Satu kasus tantangan DS (`UC-033`) dikeluarkan dari kedua sisi perbandingan karena pola kalimatnya sudah ada di train lama. Holdout lama dan tantangan DS tidak memuat kelas `inventory_status`, sehingga Macro F1 di sana dirata-ratakan atas kelas yang terwakili. Data sintetis dan tantangan DS yang ditulis penulis yang sama dengan sebagian data latih membatasi klaim performa lapangan. [Metrik dan prediksi per kasus](docs/intent-repair-evaluation.json)

| Alur saat provider cloud timeout | Sebelum | Sesudah |
| --- | ---: | ---: |
| Cari supplier | 4/6 | 6/6 |
| Lapor stok mendesak | 3/6 | 6/6 |
| Cek stok | 1/6 | 6/6 |
| Draft pengadaan | 4/6 | 6/6 |
| Tanya resep/katalog/SOP | 5/6 | 6/6 |
| Tolak pertanyaan luar domain | 5/6 | 6/6 |
| **Total** | **22/36** | **36/36** |

Fallback memadukan classifier dengan aturan untuk permintaan eksplisit seperti cek stok bahan, stok aman, dan draft dengan jumlah yang disebut. Skor 36/36 mengukur **aksi fallback**, termasuk aturan yang diperiksa terhadap kasus regresi tersebut. Skor model murni dilaporkan terpisah di tabel atas. Saat hanya DeepSeek gagal dan Gemini tersedia, lapisan provider masih bisa mencoba Gemini. Jika provider tidak dapat dipakai, backend menerima aksi fallback lokal. [Sebelum](docs/intent-outage-before.json) · [Sesudah](docs/intent-outage-after.json)

Checkpoint eksperimen DistilBERT menggunakan lisensi Apache 2.0. Versi dikunci pada revisi `45c032ab32cc946ad88a166f7cb282f58c753c2e`. [Sumber checkpoint](https://huggingface.co/distilbert/distilbert-base-multilingual-cased/tree/45c032ab32cc946ad88a166f7cb282f58c753c2e)

| Alur | Hasil dan batas evaluasi |
| --- | --- |
| Draft belanja | 41 dari 41 kasus sintetis yang dapat dinilai lulus pada parser deterministik. Empat kasus konversi satuan belum disepakati. [Laporan procurement](docs/sprint1-evaluation.json) |
| RAG | Mode TF-IDF dan embedding E5 tersedia dengan ChromaDB + BM25. [Evaluasi retrieval](#evaluasi-retrieval-rag) memakai kasus sintetis. Uji jawaban akhir dengan katalog mitra masih diperlukan. |
| Penolakan luar domain | 20 dari 20 pertanyaan luar domain ditolak pada set regresi guardrail lokal. Uji melalui Express lokal dicatat pada laporan pengujian lokal. [Laporan guardrail](docs/guardrail-evaluation.json) |
| Prediksi stok | Holdout 30 hari pada 61 bahan simulasi, dengan horizon 7 hari. Macro WAPE 24,54% untuk regresi linear, 25,53% untuk Gradient Boosting, dan 28,38% untuk moving average. MAE dan RMSE disajikan per satuan di [laporan holdout](docs/ds-forecast-holdout.json). Evaluasi yang dipakai model aktif masih ada di [laporan serving](docs/stock-forecast-report.json). |

Pengujian ulang melalui Express lokal mencakup 20 pertanyaan di luar domain, alur Koki–Manajemen sampai pratinjau, konteks pembelian dan pemilihan supplier melalui DeepSeek, serta endpoint sentimen yang dicocokkan ke artefak. [Laporan lokal per skenario](docs/local-task-verification.json)

## Distribusi kelas dan preprocessing

Dataset intent menggabungkan 578 kalimat sintetis dari DS dan 80 kalimat tambahan AE. Split beku berisi 528 kalimat latih dan 130 kalimat uji.

| Kelas | Latih | Uji |
| --- | ---: | ---: |
| procurement_request | 159 | 33 |
| supplier_inquiry | 222 | 55 |
| urgent_stockout | 60 | 20 |
| general_faq | 53 | 14 |
| out_of_scope | 34 | 8 |

Kelas latih terbesar memiliki 222 contoh dan terkecil 34, sehingga classifier diberi bobot kelas berbanding terbalik dengan frekuensi melalui `class_weight="balanced"`. Dalam eksperimen split yang sama, macro F1 SVM naik dari **0,839 tanpa bobot** menjadi **0,880 dengan bobot**. Pemisahan memakai kelompok pola kalimat per label, dengan seed 42 dan nol kelompok yang beririsan. Normalisasi pola mungkin belum menangkap semua parafrasa yang serupa. [Split beku](models/intent/split.csv) · [Pembuat split](tools/train_intent.py) · [Laporan eksperimen](docs/intent-stack-evaluation.json)

Pipeline menormalisasi Unicode, huruf, spasi dan slang sebelum routing. TF-IDF menokenisasi kata, sedangkan RAG memotong dokumen dengan overlap. Eksperimen Sastrawi menyaring kata pengisi dan melakukan stemming sambil mempertahankan negasi, satuan, dan istilah bahan. Macro F1 varian ini **0,838** pada eksperimen baseline. [Preprocessing eksperimen](tools/evaluate_intent_stack.py)

Reproduksi eksperimen dari akar repo AE:

```powershell
python -m pip install -r ai_service/requirements-intent-benchmark.txt
python -m tools.evaluate_intent_stack
python -m tools.benchmark_rag --mode both
```

Benchmark transformer memerlukan checkpoint yang revisinya disebut dalam laporan tersimpan pada cache Hugging Face. Pemanggilan tokenizer memakai checkpoint yang sama dengan encoder. Artefak produksi dipertahankan ketika eksperimen memberi hasil lebih rendah.

## Main Quest Data Science

Tujuh butir resmi dipetakan di [peta bukti DS](docs/DS_MAIN_QUEST.md). Urutan notebook dimulai dari [wrangling dan audit kualitas](notebooks/01_data_wrangling.ipynb), lalu [EDA kebutuhan rempah dan harga](notebooks/02_exploratory_data_analysis.ipynb). [Notebook forecasting](notebooks/04_forecasting_model.ipynb) menyiapkan evaluasi model dan contoh payload untuk dashboard. Hasil stok dan harga berasal dari fixture simulasi.

## EDA dan evaluasi NLP ulasan F&B

Eksperimen membandingkan dua konfigurasi pada fold yang sama. Sentimen
menyisihkan satu outlet pada tiap fold. Deteksi aspek mengelompokkan teks
ternormalisasi pada lima fold. Kedua konfigurasi memakai bobot kelas seimbang.
Pada data sentimen, 1.304 ulasan positif dan 185 negatif masuk evaluasi.

| Konfigurasi | Macro F1 sentimen F&B | Macro F1 deteksi aspek F&B |
| --- | ---: | ---: |
| TF-IDF kata + Logistic Regression | **0,852** | 0,758 |
| TF-IDF karakter + Linear SVM | 0,844 | **0,804** |

Logistic Regression dipilih untuk sentimen dan Linear SVM untuk aspek
berdasarkan Macro F1 validasi silang. Pada uji transfer 59 anotasi Jogja,
sentimen F&B mencapai 0,473 dan mendeteksi 0 dari 4 negatif. Deteksi aspek
mencapai 0,755 pada 38 anotasi yang sesuai dengan tiga label model.
Kedua model F&B tersedia untuk eksperimen. Endpoint sentimen tetap memakai
model yang sudah ada. [Notebook](notebooks/fnb_supplier_nlp.ipynb) ·
[Laporan evaluasi](docs/fnb-nlp-evaluation.json)

Sumber publik adalah [dataset sentimen F&B Zenodo](https://zenodo.org/records/19238471)
dan [dataset aspek restoran Telkom University Dataverse](https://doi.org/10.34820/FK2/UVHF0F).
Detail atribusi dan pemetaan label ada di [catatan eksperimen](docs/FNB_NLP_EXPERIMENT.md).

## Evaluasi retrieval RAG

Kedua mode memakai indeks Chroma terpisah dengan corpus yang sama, 533 potongan dan 17 pertanyaan uji sintetis. Empat belas pertanyaan punya target sumber. Tiga kasus mengharapkan hasil kosong.

| Mode | Recall@1 | Recall@5 | MRR@5 | Hasil kosong yang benar | Median pencarian setelah pemanasan |
| --- | ---: | ---: | ---: | ---: | ---: |
| TF-IDF + BM25 | 11/14 | 13/14 | 0,845 | 3/3 | 4,9 ms |
| Multilingual E5-small + BM25 | 11/14 | 14/14 | 0,860 | 2/3 | 16,5 ms |

Library memakai TF-IDF bila environment tidak diatur. Docker demo lokal mengaktifkan E5. LLM interpretasi aksi mengutamakan DeepSeek, sementara generator umum mengikuti konfigurasi provider. Latensi diukur di mesin pengembangan. Uji ini mengukur pencarian sumber, sedangkan ketepatan jawaban LLM perlu diuji terpisah. [Kasus uji](data_science/nlp/rag_challenge.json) · [Laporan per kasus](docs/rag-semantic-evaluation.json)

GridSearch pada tiga fold data latih memilih Linear SVM unigram dengan C=0,25. Macro F1 pada split uji turun dari 0,880 ke 0,781, sehingga artefak intent baseline dipertahankan. [Laporan tuning intent](docs/intent-tuning-report.json)

## Direktori pemasok publik

AE dapat mencari profil 25 pemasok Jogja dengan indeks tersendiri. Hasil
menyertakan bukti produk, tautan profil, dan sumber rating jika tersedia.
Rating direktori lama ditandai sebagai snapshot. Harga, stok, jumlah dan
pengiriman perlu konfirmasi dari penawaran aktual. Lihat
[dataset](data_science/supplier_jogja/README.md) dan
[laporan uji endpoint](docs/public-supplier-evaluation.json).

## Status integrasi sentimen

Endpoint sentimen aktif menggunakan model pada `models/sentiment/sentiment.joblib`. Uji positif dan negatif dicocokkan dengan prediksi artefak yang sama. Dashboard DS lokal pada main 7faca73 kini memiliki halaman Hasil Model AI dengan filter ulasan, sumber supplier, metrik model dan form inferensi langsung. Paket snapshot berisi 59 anotasi parafrasa dari 52 ulasan sumber. Review tim DS atas kontrak integrasi masih terbuka. [Handoff dashboard](docs/SENTIMENT_DASHBOARD_HANDOFF.md) · [Hasil uji endpoint](docs/local-task-verification.json)

## Data dan atribusi

| Data atau komponen | Sumber dan penggunaan |
| --- | --- |
| Katalog, resep, penawaran, kasus uji, intent | Tim Data Science A26-CS130. Harga, stok, resep, dan kalimat adalah sintetis. Nama dan alamat sebagian toko mengacu pada informasi publik. Lihat [README dan manifest handoff](data_science/handoff/paket_ai_engineer/README.md). |
| Histori stok, ulasan, kontak demo | Dibuat oleh tim AI Engineer untuk pengujian. Skrip generator ada di [tools](tools/). Kontak demo bersifat sintetis. |
| Profil pemasok dan rating publik | 25 profil bersumber, 14 rating dengan atribusi. Ada 59 anotasi parafrasa ulasan untuk eksplorasi NLP. [Sumber per baris dan batas penggunaan](data_science/supplier_jogja/README.md). |
| SOP dan panduan | Ditulis oleh tim sebagai [basis pengetahuan draft](knowledge_base/README.md). Validasi Sultaf masih diperlukan. |
| Embedding semantik | [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), lisensi MIT, digunakan lokal pada revisi yang dipatok. |
| LLM dan library | [DeepSeek](https://platform.deepseek.com/), [Gemini](https://ai.google.dev/), [FastAPI](https://fastapi.tiangolo.com/), [ChromaDB](https://docs.trychroma.com/), dan [scikit-learn](https://scikit-learn.org/), [Sastrawi](https://github.com/sastrawi/sastrawi), [Transformers](https://github.com/huggingface/transformers), [PyTorch](https://pytorch.org/), [Pydantic](https://docs.pydantic.dev/), [NumPy](https://numpy.org/), [joblib](https://joblib.readthedocs.io/), [httpx](https://www.python-httpx.org/), [Uvicorn](https://www.uvicorn.org/) dan [psutil](https://github.com/giampaolo/psutil). Dependensi tersedia di [requirements.txt](ai_service/requirements.txt). |

Sumber, versi, ketentuan penggunaan dan generator dicatat pada [manifest sumber AE](docs/DATA_SOURCE_MANIFEST.md).

Data simulasi ditandai `synthetic_demo`. Stok riil diambil dari backend pada alur web. Resep operasional, penawaran aktif, dan histori pemakaian perlu berasal dari data mitra yang disetujui.

## Menjalankan layanan

Gunakan Python 3.11 atau lebih baru. Dari PowerShell:

```powershell
git clone https://github.com/oktavianprstyd/Asah_AE.git
Set-Location Asah_AE
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ai_service/requirements.txt
Copy-Item .env.example .env
# Atur GENAI_SERVICE_TOKEN di .env. Isi kunci provider hanya untuk mencoba mode LLM.
.\.venv\Scripts\python.exe -m uvicorn ai_service.main:app --host 127.0.0.1 --port 8000
```

Buka [Swagger lokal](http://127.0.0.1:8000/docs) dan masukkan token layanan melalui **Authorize**. `GET /health` menunjukkan status dan provider yang terkonfigurasi. Untuk mencoba UI lokal dengan data simulasi, atur `AE_USE_SYNTHETIC_DEMO=1` di `.env`, lalu buka [demo chat](http://127.0.0.1:8000/demo/chat). Mode demo diakses melalui loopback.

| Endpoint | Kegunaan |
| --- | --- |
| `POST /api/v1/procurement/generate` | Draft dari pesan koki dan snapshot katalog, resep, atau penawaran. Coba [fixture sintetis](tests/fixtures/synthetic_request.json). |
| `POST /api/v1/assistant/interpret` | Tafsirkan pesan terbaru dan konteks menjadi aksi yang dikenali backend. |
| `POST /api/v1/assistant/knowledge` | Jawaban RAG dengan label dan sumber. |
| `POST /api/v1/intent/route` | Klasifikasi intent dengan baseline model lokal. |
| `POST /api/v1/stock/forecast` | Prediksi stok simulasi dan saran restock, dengan filter nama bahan opsional. |
| `POST /api/v1/supplier/assess`, `/api/v1/supplier/recommend` | Penilaian aspek dan rekomendasi supplier dari data demo. |

Jalankan pengujian dari akar repo:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -q
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe tools/evaluate_procurement.py
.\.venv\Scripts\python.exe tools/evaluate_rag.py
```

Untuk mencoba mode semantik, lihat [persiapan E5 dan benchmark](docs/rag-chat.md#menjalankan-mode-semantik).

## Dokumentasi

- [Peta bukti rubrik Asah](docs/RUBRIK.md) dan [status snapshot](docs/PROJECT_STATUS.md).
- [Kontrak REST API](docs/API_CONTRACT.md) dan [OpenAPI JSON](docs/api-contract.json).
- [RAG dan chatbot](docs/rag-chat.md), [penilaian supplier](docs/supplier-assessment.md), dan [MCP lokal](docs/mcp.md).
- [Deploy AE](docs/deploy.md), [integrasi Full Stack](docs/INTEGRATION.md), dan [kebutuhan data](docs/DATA_REQUIREMENTS.md).

## AE untuk katalog per restoran

[Katalog per restoran](docs/RESTAURANT_CATALOG.md) mendukung daftar menu, dampak
bahan, resep, dan estimasi berdasarkan snapshot dari backend. [Contoh Sultaf](data_science/restaurant_samples/README.md)
memakai nama menu publik dan menautkan resep referensi. [Uji ulang 100 skenario](docs/role-scenario-results-after.json)
lulus 100/100 pada FastAPI lokal setelah perbaikan routing dan konteks. Baseline
dan batas uji dijelaskan di [laporan awal](docs/role-scenario-report.md).

Bangun image AE dari akar repo dan jalankan dengan konfigurasi server.

```powershell
docker build -t sultaf-ae:local .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 sultaf-ae:local
```

Container memakai retrieval TF-IDF bawaan. Gunakan `GENAI_SERVICE_TOKEN` di
`.env`. Pada Compose VPS, tempatkan AE di jaringan internal dan arahkan
API bisnis ke `http://ae:8000`. Gunakan volume untuk `/app/.local_chroma`
dan `/app/.local_data` jika indeks dan log perlu dipertahankan.


## Dashboard hasil model mandiri AE

Dashboard Streamlit berada di repo ini; integrasi dashboard ke repo DS dibatalkan. Jalankan `docker compose -p sultaf-ae-dashboard -f deploy/compose.dashboard.yml up --build -d --wait`, lalu buka http://127.0.0.1:18502. Detail konfigurasi, sumber data dan tes ada di [dashboard/README.md](dashboard/README.md). [Kekurangan AE terkini](docs/AE_GAPS_AND_DASHBOARD.md) membedakan bukti lokal, kualitas model dan pekerjaan rilis. SLM lokal tidak digunakan.
