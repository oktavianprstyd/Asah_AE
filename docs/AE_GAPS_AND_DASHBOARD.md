# Bukti Tech Stack AE Sultaf

Acuan: sheet `1. Gen AI (Oktavian)`, tabel A3:C22 pada workbook
`Asah_2026_Tech_Stack_Master_Plan_A26-CS130.xlsx`. Status di bawah
menunjukkan bukti teknis, dengan penerimaan tim dan verifikasi rilis tercatat terpisah.

| Kode | Status | Bukti dan batas |
| --- | --- | --- |
| MQ-01 | Ada | [README](../README.md) menjelaskan masalah pengadaan, pengguna, dan tujuan model. |
| MQ-02 | Ada | [Handoff DS](../data_science/handoff/paket_ai_engineer/README.md) menyediakan data sintetis yang dipakai oleh intent, RAG dan draft. |
| MQ-03 | Ada | [Normalisasi](../ai_service/normalize.py), TF-IDF untuk intent dan chunking dengan metadata untuk retrieval. |
| MQ-04 | Atribusi ada | [Manifest](DATA_SOURCE_MANIFEST.md) mencatat sumber dan versi. Izin redistribusi direktori publik belum diverifikasi menyeluruh. |
| MQ-05 | Ada, teruji lokal | DeepSeek merutekan permintaan pembelian di Docker AE. Gemini menjawab pertanyaan resep dari RAG dengan sumber. Draft mendukung konfigurasi DeepSeek saja, diuji dengan respons provider tiruan. |
| MQ-06 | Ada | [Perbandingan di README](../README.md#evaluasi-model) memakai split uji sama. Macro F1 LR 0,839 dan Linear SVM 0,880. |
| MQ-07 | Ada, verifikasi rilis ulang | FastAPI internal, adapter Express, [kontrak](API_CONTRACT.md) dan [bukti online terdahulu](STAGING_API_VERIFICATION.md). |
| SQ-01 | Ada | Distribusi kelas dan pembobotan kelas di [README](../README.md#distribusi-kelas-dan-preprocessing) serta [laporan](intent-stack-evaluation.json). |
| SQ-02 | Ada | [Grid search dan dampaknya](intent-tuning-report.json). Varian hasil tuning tidak menggantikan baseline saat metrik uji turun. |
| SQ-03 | Ada | [Evaluasi classifier baru](intent-repair-evaluation.json) memakai holdout lama 130 kalimat, tantangan DS, dan regresi percakapan sintetis. Recall urgent pada holdout lama naik dari 10/20 ke 20/20. |
| SQ-04 | Ada | [Sentimen dua kelas](sentiment-report.json) dan dashboard AE. Akurasi 0,95 pada holdout sintetis. Hasil transfer data F&B pada anotasi pemasok masih lemah. |
| SQ-05 | Ada, teruji lokal | [RAG](../ai_service/rag.py) memakai E5, ChromaDB, BM25, dan generator. Probe Docker menemukan resep R001 dan menjawab pertanyaan Mandhi Ayam dengan sumber R002. |
| SQ-06 | Ada, patch teruji lokal | Lima intent bisnis dan satu kelas di luar domain. Classifier baru membedakan pencarian supplier kambing dari kondisi mendesak. [Simulasi timeout cloud](intent-outage-after.json) memberi 36 aksi sesuai harapan dari 36 kasus regresi. |
| SQ-07 | Ada | Prompt dengan contoh dan [respons aksi terstruktur](../ai_service/interpret.py). Python dan Pydantic adalah implementasi yang dipakai. |
| SQ-08 | Lulus regresi lokal | 20/20 pertanyaan luar domain ditolak, 22/22 pertanyaan dalam domain tidak ditolak. Set pertanyaan dibuat manual. |
| SQ-09 | Di luar scope | Generator lokal opsional. Layanan generatif memakai provider proprietary. |
| SQ-10 | Kontrak ada, rilis perlu koordinasi | [OpenAPI AE](api-contract.json) dan adapter FS. Patch chatbot dan jalur rekomendasi terbaru masih perlu review serta rilis berpasangan. |
| SQ-11 | Ada | [Tes limit](../tests/test_limits.py), retry, timeout, validasi, dan fallback. |
| SQ-12 | Bukti historis | [UAT Telegram](local-uat-delivery.json) mencatat pengiriman uji. Rangkaian terbaru berhenti di pratinjau dan perlu bukti ulang saat rilis final. |
| SQ-13 | Teruji lokal | Swagger `/docs` dan `/openapi.json` merespons 200 di Docker AE. Akses interaktif untuk asesor masih perlu disepakati. |

## Prioritas sebelum finalisasi

1. Validasi classifier dengan kalimat staf yang tersedia dan uji rilis fallback dari Express. Pada 36 kasus regresi lokal, macro F1 model murni 0,707. Hasil belum mengukur kualitas produksi.
2. Pastikan izin penggunaan sumber dan catat penerimaan paket DS. Pertahankan label simulasi pada stok, resep, dan penawaran.
3. Siapkan bukti versi rilis bersama FS untuk intent, RAG bersumber, Swagger, serta kanal Telegram. Dashboard publik menampilkan snapshot dan tidak membuktikan runtime inference produksi.
