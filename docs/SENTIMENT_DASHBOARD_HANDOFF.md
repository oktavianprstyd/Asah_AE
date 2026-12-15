# Kontrak hasil sentimen untuk dashboard

Diperbarui 15 Desember 2026. Usulan ini siap direview oleh tim DS dan FS. Persetujuan tim masih perlu dicatat.

Endpoint internal AE adalah `POST /api/v1/sentiment/analyze` dengan header `X-Service-Token`. Backend memanggilnya dan menyediakan respons untuk frontend setelah memeriksa autentikasi. Header layanan disimpan di server.

Contoh request:

```json
{"message":"Bahan segar dan pelayanan ramah"}
```

Contoh respons, nilai confidence bergantung input dan artefak:

```json
{"label":"positive","confidence":0.9}
```

Nilai label yang didukung adalah positive dan negative. Confidence berupa skor keluaran model dengan rentang 0–1. Endpoint memakai `models/sentiment/sentiment.joblib`, hasil pelatihan ulasan sintetis. Model eksperimen F&B yang tersedia di `.local_data/fnb-reviews/` memiliki laporan dan preprocessing sendiri.

## Task pemilik dashboard

- [ ] DS/FS menyepakati proxy API dan format data agregasi untuk dashboard.
- [x] Tampilkan jumlah ulasan positif dan negatif, periode, jumlah sampel dan sumber data.
- [x] Tampilkan status belum tersedia saat model atau API gagal.
- [x] Tautkan laporan evaluasi dan beri label sintetis pada contoh latihan.
- [ ] Catat persetujuan tim atas tampilan lokal yang mengonsumsi ekspor model dan API.

Halaman Hasil Model AI telah ditambahkan pada worktree DS lokal di atas commit 7faca73. URL uji http://127.0.0.1:18501/ai. Snapshot dan form inferensi server telah diuji. Review kontrak serta penerimaan tim DS masih terbuka.

## Kode error

| HTTP | Makna |
| --- | --- |
| 401 | Token layanan tidak valid |
| 422 | Pesan atau payload tidak valid |
| 429 | Kuota pemanggilan layanan dibatasi |
| 503 | Artefak model belum tersedia atau konfigurasi layanan belum lengkap |

Laporan sentimen sintetis memakai 120 contoh latih dan 40 contoh uji. Uji transfer eksperimen F&B ke anotasi Jogja memiliki macro F1 0,473 dan mengenali 0/4 negatif. Hasil tersebut harus dipertahankan dalam penjelasan saat memilih model. [Eksperimen F&B](FNB_NLP_EXPERIMENT.md) · [Laporan endpoint](sentiment-report.json) · [Uji lokal](local-task-verification.json)
