# Audit Tech Stack AE — 15 Desember 2026

Acuan audit adalah lembar **1. Gen AI (Oktavian)** pada workbook master plan A26-CS130, baris 3–22. Kolom C memuat ketentuan rubrik, dan kolom E–F memuat rancangan serta library tim. Angka 7/7 dan 13/13 pada Executive Summary adalah target. Penilaian di bawah membedakan keberadaan bukti lokal dari pemenuhan target teknis, integrasi tim, dan verifikasi eksternal.

Pemeriksaan 15 Desember mencakup pencocokan 20 kode secara berurutan dengan workbook, pengecekan OpenAPI runtime terhadap salinan statis, pengecekan provider dan mode RAG aktif, serta `python -m unittest discover -q` pada checkout AE dengan hasil **213 tes lulus**.

## Main Quest

| Kode | Bukti saat ini | Yang perlu ditutup untuk mengikuti master plan |
| --- | --- | --- |
| GA-MQ-01 | README menjelaskan masalah pengadaan, pengguna, dan alur asisten. | Buat contoh yang menelusuri konversi porsi, gramasi, spesifikasi bumbu, dan pemilihan supplier dalam satu skenario yang dapat direproduksi. |
| GA-MQ-02 | Paket DS menyediakan katalog, formulasi resep, penawaran, dan contoh intent sintetis. Parser dan RAG membaca paket ini. | Samakan dan beri versi schema handoff. Jalur draft Express lokal saat ini mengirim daftar bahan, tetapi mengirim `recipes: []` dan `supplier_offers: []`. Hubungkan data demo DS yang sah dan catat kebutuhan data mitra yang belum tersedia. |
| GA-MQ-03 | Ada normalisasi Unicode dan slang, tokenisasi TF-IDF serta chunking RAG. | Buktikan stopword removal dan normalisasi morfologi Bahasa Indonesia pada pipeline yang digunakan. Rancangan menyebut NLTK/Sastrawi dan Hugging Face Tokenizers. Sastrawi melakukan stemming, sehingga klaim lemmatisasi perlu pipeline atau penjelasan tersendiri. Lindungi negasi, unit, dan istilah bahan. |
| GA-MQ-04 | README mendokumentasikan paket DS, sumber F&B, dan direktori publik Jogja. | Periksa izin atau lisensi masing-masing sumber. URL atribusi membantu pelacakan sumber. Izin penggunaan tetap perlu dibuktikan per dataset. |
| GA-MQ-05 | Endpoint procurement generatif aktif. Worktree Express memanggil FastAPI. Runtime AE Docker lokal memilih DeepSeek dan kode punya adapter Gemini. | Uji permintaan menu → porsi → gramasi → penawaran supplier dari browser dengan data yang sama. Untuk mengikuti pilihan provider tim, verifikasi jalur Gemini yang masih didukung dan catat versi yang dipakai. |
| GA-MQ-06 | README membandingkan Logistic Regression dan Linear SVM pada split yang sama, dengan macro F1 0,839 dan 0,880. Ini memenuhi bentuk komparasi minimal di rubrik. | Rancangan tim juga meminta DistilBERT/IndoBERT dan tabel F1, latensi, serta memori. Bandingkan dengan data dan protokol yang sama. |
| GA-MQ-07 | `FE → Express/Joi → FastAPI` jalan di Docker lokal. Endpoint health Express dan FastAPI, `/docs`, serta `/openapi.json` merespons HTTP 200. | Ulangi uji web setelah integrasi tim, lalu simpan bukti dengan versi image, commit dan request ID. |

## Side Quest

| Kode | Bukti saat ini | Yang perlu ditutup untuk mengikuti master plan |
| --- | --- | --- |
| GA-SQ-01 | Distribusi kelas intent dianalisis dan classifier memakai bobot kelas. | Publikasikan perbandingan sebelum/sesudah balancing pada test set beku. Coba augmentasi hanya di data latih jika mengejar teknik yang disebut master plan. |
| GA-SQ-02 | GridSearchCV dan pembanding holdout tersedia. Model dasar dipertahankan berdasarkan hasil evaluasi. | Jika memakai IndoBERT, catat ruang pencarian learning rate dan batch serta percobaannya. |
| GA-SQ-03 | Holdout terpisah, laporan ukuran klasifikasi, dan evaluator ROC tersedia. | Buat paket bukti yang mudah diperiksa berisi versi split, macro F1, precision/recall, confusion matrix, serta ROC-AUC dengan strategi multikelas yang dijelaskan. |
| GA-SQ-04 | Model sentimen positif/negatif dan endpoint tersedia. Ada eksperimen transfer ke ulasan F&B. | Verifikasi tab dashboard, sumber data, metode yang dipakai, dan batas klaim untuk ulasan supplier nyata. |
| GA-SQ-05 | Kode mendukung generator, ChromaDB, BM25, dan embedding E5 opsional. Docker lokal sekarang memakai mode TF-IDF. | Aktifkan dan buktikan mode embedding semantik di runtime demo, termasuk indexing resep dan supplier, kualitas retrieval, dan jawaban bersumber. |
| GA-SQ-06 | Classifier memiliki empat intent bisnis plus `out_of_scope`. Endpoint `/intent/route` tersedia. Web memanggil `/assistant/interpret` dan memiliki pengenalan frasa di Express. | Tunjukkan classifier berperan dalam routing web dan rekam bukti empat alur. Ukur kasus urgent, negasi, dan follow-up. Tetapkan kapan LLM menafsirkan pesan dan kapan classifier digunakan, termasuk ketika provider gagal. |
| GA-SQ-07 | Prompt, contoh, dan schema Pydantic tersedia. | Simpan bukti evaluasi few-shot dan kegagalan JSON. Jika penerapan library harus persis sesuai kolom F, gunakan atau sepakati pengganti LangChain ChatPromptTemplate. |
| GA-SQ-08 | Laporan lokal mendokumentasikan 20/20 penolakan di luar domain. | Jalankan kembali melalui Express yang aktif agar bukti mencakup shortcut dan router LLM sekarang. |
| GA-SQ-09 | Belum ada generator SLM yang di-host lokal. | Jalankan model lewat Ollama atau vLLM, uji pembuatan respons saat cloud tidak tersedia, dan ukur kualitas serta latensinya. |
| GA-SQ-10 | Kontrak statis dan runtime lokal sama-sama punya 17 path dan 50 schema. Properti `input` dan `ctx` pada `ValidationError` berbeda. Docker menggunakan FastAPI 0.167.0, host 0.127.1. | Samakan versi runtime/ekspor, jadikan pemeriksaan kontrak bagian dari CI, dan simpan sign-off tim FS untuk kontrak browser dan FastAPI. |
| GA-SQ-11 | Ada penanganan 429, retry, timeout, dan fallback. | Circuit breaker belum ditemukan. Buktikan fallback dari Express ketika provider lambat, kuota habis, dan layanan putus. |
| GA-SQ-12 | Koneksi Telegram ke SultafGrup sudah dicek. Pratinjau dan pembatasan konfirmasi oleh Manajemen lulus uji lokal. | Simpan bukti satu pesan uji diterima. Workflow persetujuan lintas akun, reminder serta query masuk dari bot masih perlu dibuktikan untuk rancangan lengkap tim. |
| GA-SQ-13 | Swagger lokal dan JSON OpenAPI merespons HTTP 200. | Verifikasi URL Swagger/Redoc bagi asesor dengan contoh request yang bisa dicoba, dan pertahankan autentikasi endpoint. |

## Keputusan integrasi

- Workbook meminta classifier minimal empat intent. Workbook tidak mewajibkan seluruh intent diputuskan LLM. Agar classifier dan LLM sama-sama punya peran yang bisa dibuktikan, jadikan LLM router utama untuk percakapan bebas dan classifier sebagai fallback terukur. Express menjalankan autentikasi, validasi, akses data, serta tindakan bisnis.
- Sintetis diperbolehkan sebagai data demo berlabel. Akurasi pada transaksi mitra dan rekomendasi operasional baru dapat dievaluasi ketika tersedia data yang telah disetujui. Informasi publik supplier punya jalur atribusi terpisah.
- Urutan penutupan: sambungkan paket DS ke jalur procurement dan buktikan konversi porsi serta rekomendasi supplier, aktifkan semantic RAG dan uji routing, tambah eksperimen preprocessing serta komparasi model, lalu lengkapi SLM, circuit breaker, kontrak dan verifikasi kanal.

## Rujukan implementasi

[README dan metrik](../README.md) · [Peta rubrik sebelumnya](RUBRIK.md) · [FastAPI](../ai_service/main.py) · [Provider](../ai_service/llm.py) · [Implementasi RAG](../ai_service/rag.py) · [OpenAPI](api-contract.json) · [Handoff Full Stack](FULL_STACK_HANDOFF.md)

## Perbaikan lokal setelah audit

- **MQ-02/MQ-05.** Draft menu berbasis porsi membaca paket resep dan penawaran sintetis DS dari AE. Percobaan Nasi Kebuli Kambing 30 porsi menghasilkan 17 bahan, Daging Kambing 4.500 g, dan estimasi simulasi Rp889.650 dengan sumber `resep:R001`. Bahan sekaligus penawaran ini hanya dipakai pada jalur demo lokal.
- **SQ-05/SQ-06.** Compose lokal mengaktifkan E5 + ChromaDB/BM25 dan memilih Gemini. Jalur web dapat meminta sumber publik. Ketika LLM tidak memberi aksi, FastAPI merutekan dengan model intent yang juga melayani `/intent/route`. Benchmark RAG sintetis menghasilkan Recall@5 **14/14 E5**, **13/14 TF-IDF**. [Hasil RAG](rag-semantic-evaluation.json)
- **MQ-03/MQ-06/SQ-01.** Eksperimen memakai 528 data latih dan 130 data uji sintetis dengan kelompok pola terpisah. Macro F1 **0,880** untuk TF-IDF/SVM berbobot kelas, **0,838** setelah stemming Sastrawi dan penyaringan kata pengisi, dan **0,775** untuk encoder DistilBERT multibahasa beku dengan head Logistic Regression. Sastrawi melakukan stemming. Konfigurasi pemenang tetap dipakai. [Metrik per kelas, confusion matrix, latensi dan memori](intent-stack-evaluation.json)
- **MQ-07/SQ-10/SQ-11.** Circuit breaker per provider melindungi jalur panggilan cloud bersama. Setelah tiga kegagalan sementara berturut-turut, panggilan dijeda 30 detik, diikuti satu probe. OpenAPI diekspor dari FastAPI Docker dan workflow memeriksa kesesuaiannya menggunakan versi dependency yang sama.
- **SQ-09 dikeluarkan dari scope.** SLM lokal tidak diperlukan untuk rencana kerja ini.
- **SQ-12/SQ-13 masih memerlukan verifikasi rilis.** Pratinjau lokal dan pembatasan konfirmasi sudah diuji. Bukti pesan diterima dan akses Swagger oleh asesor memerlukan pengujian pengguna dan deploy yang disepakati. Sign-off kontrak tetap milik tim.
- **Bukti pengujian setelah perbaikan.** 216 unit test AE lulus, evaluator procurement lulus 41/41 kasus yang dinilai, dan Docker Express menolak 20/20 pertanyaan di luar domain. Empat alur (draft, supplier, stok mendesak, FAQ) melewati Express dan classifier ketika kedua provider cloud disetel nonaktif di instance pengujian terpisah. Smoke test browser Manajemen pada layar 390 px menampilkan draft menu beserta sumber dan mempertahankan keranjang kosong.
