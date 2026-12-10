# Asah AE — Sultaf Smart Procurement

Layanan AI Engineer untuk capstone **Asah 2026**, tim **A26-CS130**. Koki Sultaf Restaurant mendeskripsikan kebutuhan belanja dalam bahasa bebas. Layanan mengubahnya menjadi draft bahan dan jumlah, atau meminta rincian jika data belum cukup. Asisten juga membantu menjawab pertanyaan resep dan spesifikasi rempah dengan sumber yang bisa diperiksa.

Sebelumnya kebutuhan dapur dicatat di kertas dan staf logistik sering harus menelepon dapur dari pasar untuk memastikan varian rempah atau lokasi supplier. Target proyek adalah mempercepat keputusan belanja dan mengurangi kesalahan bahan. Penghematan waktu dan penurunan kejadian stok habis masih perlu diukur bersama mitra.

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
| 4. Sumber data | Paket, asal, jenis data, dan batas penggunaan ada di bagian data dan [peta bukti](docs/RUBRIK.md). |
| 5. Fitur generatif | DeepSeek atau Gemini membantu interpretasi permintaan dan jawaban bersumber. Respons terstruktur divalidasi dengan Pydantic. |
| 6. Perbandingan model | Logistic Regression dan Linear SVM diuji pada split yang sama. Tabel dan alasan pemilihan ada di bawah. |
| 7. Serving API | FastAPI menyediakan OpenAPI, autentikasi layanan, dan rute yang dapat dipanggil backend. Lihat [kontrak API](docs/API_CONTRACT.md) dan [panduan integrasi](docs/INTEGRATION.md). |

## Evaluasi model

Kedua model intent memakai representasi TF-IDF yang sama. Pengujian memakai 130 kalimat sintetis dan pengelompokan berdasarkan pola kalimat. Set latih berisi 528 kalimat.

| Model | Akurasi | Macro F1 |
| --- | ---: | ---: |
| Logistic Regression | 0,892 | 0,839 |
| **Linear SVM** | **0,908** | **0,880** |

Linear SVM dipilih untuk baseline intent karena Macro F1 lebih tinggi. Recall kelas stok mendesak pada model murni adalah 0,50. Angka ini berasal dari [laporan model intent](models/intent/report.json). Routing chat web memakai LLM dengan daftar aksi yang diizinkan. Evaluasi baseline ini tidak mengukur kualitas router LLM.

| Alur | Hasil dan batas evaluasi |
| --- | --- |
| Draft belanja | 41 dari 41 kasus sintetis yang dapat dinilai lulus pada parser deterministik. Empat kasus konversi satuan belum disepakati. [Laporan procurement](docs/sprint1-evaluation.json) |
| RAG | Recall@5 10/10 pada set pengembangan sintetis. Evaluasi tersebut mengukur pencarian sumber, dan belum memenuhi uji jawaban akhir pada katalog UMKM asli. Vektor saat ini menggunakan TF-IDF, bukan embedding semantik. [Laporan RAG](docs/rag-retrieval-evaluation.json) |
| Penolakan luar domain | 20 dari 20 pertanyaan luar domain ditolak pada set regresi guardrail lokal. Hasil untuk router LLM perlu dinilai terpisah. [Laporan guardrail](docs/guardrail-evaluation.json) |
| Prediksi stok | Regresi linier mencapai MAE 88,5 dibanding moving average 100,0 pada histori sintetis dengan split waktu. Satuan berbeda per bahan. Hasilnya hanya untuk simulasi. [Laporan forecast](docs/stock-forecast-report.json) |

## Data dan atribusi

| Data atau komponen | Sumber dan penggunaan |
| --- | --- |
| Katalog, resep, penawaran, kasus uji, intent | Tim Data Science A26-CS130. Harga, stok, resep, dan kalimat adalah sintetis. Nama dan alamat sebagian toko mengacu pada informasi publik. Lihat [README dan manifest handoff](data_science/handoff/paket_ai_engineer/README.md). |
| Histori stok, ulasan, kontak demo | Dibuat oleh tim AI Engineer untuk pengujian. Skrip generator ada di [tools](tools/). Kontak demo bersifat sintetis. |
| SOP dan panduan | Ditulis oleh tim sebagai [basis pengetahuan draft](knowledge_base/README.md). Validasi Sultaf masih diperlukan. |
| LLM dan library | [DeepSeek](https://platform.deepseek.com/), [Gemini](https://ai.google.dev/), [FastAPI](https://fastapi.tiangolo.com/), [ChromaDB](https://docs.trychroma.com/), dan [scikit-learn](https://scikit-learn.org/). Dependensi tersedia di [requirements.txt](ai_service/requirements.txt). |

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

## Dokumentasi

- [Peta bukti rubrik Asah](docs/RUBRIK.md) dan [status snapshot](docs/PROJECT_STATUS.md).
- [Kontrak REST API](docs/API_CONTRACT.md) dan [OpenAPI JSON](docs/api-contract.json).
- [RAG dan chatbot](docs/rag-chat.md), [penilaian supplier](docs/supplier-assessment.md), dan [MCP lokal](docs/mcp.md).
- [Deploy AE](docs/deploy.md), [integrasi Full Stack](docs/INTEGRATION.md), dan [kebutuhan data](docs/DATA_REQUIREMENTS.md).
