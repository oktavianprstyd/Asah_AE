# Eksperimen NLP ulasan F&B untuk pemasok

Eksperimen melatih dua model terpisah. Model sentimen membaca satu teks ulasan
dan mengeluarkan polaritas biner. Model aspek memprediksi kategori yang muncul
dalam teks. Evaluasi pemasok Jogja mengukur transfer awal, karena bahasanya
berbeda dari ulasan restoran dan teks Jogja sudah diparafrasa per aspek.

## Sumber dan pemetaan label

- **Sentimen.** Harris dan Hadi, [Indonesian Food and Beverage Review Dataset](https://zenodo.org/records/19238471),
  lisensi CC BY 4.0 pada halaman penerbit. File `Reviews_all_outlets_200.csv`
  berisi 1.600 baris dari 8 outlet. File yang tersedia hanya berisi nama outlet,
  teks, dan rating, sehingga bintang 1–2 dipakai sebagai label negatif dan 4–5
  sebagai label positif. Bintang 3, teks terlalu pendek, duplikat, dan konflik
  antaroutlet disaring. Hasil akhirnya 1.489 teks dengan 185 negatif.
- **Aspek.** Ade Romadhony, [Aspect Based Sentiment Analysis - Indonesian Restaurant Review](https://doi.org/10.34820/FK2/UVHF0F),
  lisensi CC0 pada metadata Dataverse. File berisi token dengan tag BIO. Setelah
  digabung berdasarkan ID teks, 860 teks digunakan untuk mendeteksi `FOOD`
  sebagai proksi `kualitas`, `PRICE` sebagai `harga`, dan `SERVICE` sebagai
  `pelayanan`. Pengiriman dan kelengkapan berada di luar label model ini.

Preprocessing memakai Unicode NFKC, case folding, spasi konsisten, dan
penghilangan URL serta kontak. Raw CSV dan artefak eksperimen disimpan dalam
direktori lokal yang diabaikan Git. Sumber ulasan pihak ketiga perlu ditinjau
bersama tim sebelum artefak eksperimental dipakai untuk SaaS komersial.

## Hasil

| Tugas dan model | Macro F1 validasi silang |
| --- | ---: |
| Sentimen, kelas mayoritas | 0,467 |
| Sentimen, TF-IDF kata + Logistic Regression | **0,852** |
| Sentimen, TF-IDF karakter + Linear SVM | 0,844 |
| Deteksi aspek, TF-IDF kata + Logistic Regression | 0,758 |
| Deteksi aspek, TF-IDF karakter + Linear SVM | **0,804** |

Sentimen memakai leave-one-outlet-out. Deteksi aspek memakai lima fold
yang dikelompokkan berdasarkan teks ternormalisasi. Dataset aspek tidak
menyertakan ID outlet. Nilai ini dipakai untuk pemilihan konfigurasi.
Kedua model terpilih dilatih ulang dengan semua data sumber, lalu diuji
pada anotasi Jogja yang disisihkan dari training.

Pada 59 anotasi Jogja, sentimen F&B mencapai Macro F1 **0,473** dan mengenali
**0/4** negatif. Baseline pemasok yang dilatih pada data sintetis mencapai
**0,518** dan mengenali **2/4** negatif. Model aspek F&B mencapai Macro F1
**0,755** pada 38 anotasi yang mencakup tiga aspek yang didukung. Sampel
Jogja hanya memuat 52 ulasan dari tujuh pemasok, sehingga hasil transfer
masih eksploratif. Model eksperimen belum dipakai oleh endpoint produksi
atau pembobotan rekomendasi pemasok.

## Notebook dan reproduksi lokal

[Notebook EDA NLP F&B](../notebooks/fnb_supplier_nlp.ipynb) berisi profil data,
ketimpangan kelas, perbandingan model, dan confusion matrix pada data Jogja.
Notebook memanggil skrip training yang sama setelah dataset tersedia di cache.

```powershell
python -m tools.train_fnb_nlp --download
```

Skrip memverifikasi checksum file sumber. Artefak hasil training ada di
`.local_data/fnb-reviews/fnb_sentiment.joblib` dan
`.local_data/fnb-reviews/fnb_aspects.joblib`. Gunakan fungsi
`normalized_review` yang sama sebelum memanggil model. Model aspek
menyertakan urutan label sebagai bagian dari artefak.

[Laporan lengkap dengan distribusi kelas dan confusion matrix](fnb-nlp-evaluation.json)
dan [cakupan pemasok Jogja](../data_science/supplier_jogja/README.md).
