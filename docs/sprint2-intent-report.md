# Sprint 2: baseline klasifikasi intent

Tanggal: 5 Desember 2026. Semua data dan hasil evaluasi di bawah **sintetis**.
Tidak ada klaim akurasi pada pesan koki Sultaf yang nyata.

## Data dan metode

- 578 kalimat handoff Kemal dengan label kerja AI Engineer v1, ditambah 80
  kalimat `urgent_stockout` buatan AE dari 8 pola × 10 nama bahan.
- Lima label evaluasi: empat intent dalam kontrak API dan `out_of_scope`.
- Split tetap dengan seed 42, per kelas dan berdasarkan pola teks yang
  dinormalisasi. Ada 528 train dan 130 test; tidak ada grup identik di kedua
  sisi. Kunci grup menutupi angka dan beberapa nama bahan, namun masih mungkin
  melewatkan kemiripan template lain.
- Kedua model memakai TF-IDF unigram+bigrams, `class_weight=balanced`, dan
  test set yang sama. Tidak ada tuning pada test set.

| Model | Macro F1 | F1 urgent | Recall urgent | Waktu prediksi batch per teks* | Ukuran artefak |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression | 0,839 | 0,667 | 0,50 | sekitar 0,01–0,02 ms | 111.556 B |
| Linear SVM | **0,880** | 0,667 | 0,50 | sekitar 0,01–0,02 ms | 111.408 B |

\* Pengukuran satu batch lokal; bukan latency HTTP produksi. Detail metrik
per kelas, confusion matrix, split, serta prediksi tiap baris ada di
`models/intent/report.json`, `split.csv`, dan `predictions.csv`. Artefak model
ada di `models/intent/*.joblib`. Jalankan ulang dengan:

```powershell
python tools/label_intent_proposal.py
python tools/train_intent.py
```

**Model terpilih sementara: Linear SVM** karena macro F1 lebih tinggi pada
holdout yang sama. `urgent_stockout` masih gagal pada 10 dari 20 contoh uji;
semuanya diprediksi sebagai `supplier_inquiry`. Jadi model belum layak dipakai
untuk alert stok mendesak tanpa aturan tambahan atau data yang lebih beragam.
Pertanyaan resep dan permintaan draft dalam data uji ini mudah dibedakan karena
template sintetisnya jelas; skor tinggi pada kelas tersebut tidak membuktikan
generalisasi ke bahasa percakapan nyata.

## Langkah berikutnya

1. Periksa baris salah di `predictions.csv`, tambah variasi darurat yang tidak
   hanya mengulang delapan pola, dan bekukan test set sebelum mengulang training.
2. Uji kalimat tantangan yang ditulis terpisah dari template training.
3. Model kini terhubung ke `/api/v1/intent/route` sebagai prototipe lokal
   dengan override aturan darurat. Hasil gabungan belum diuji independen dan
   belum boleh dipakai sebagai alert otomatis tanpa konfirmasi manusia.
