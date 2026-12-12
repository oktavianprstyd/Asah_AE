# Usulan data `urgent_stockout` dari DS untuk Gen AI (SINTETIS)

Status: **diusulkan**. Belum ditinjau, disepakati, atau dipakai Oktavian. Tidak ada kode, model, atau berkas milik Gen AI yang diubah.

## Isi
| Berkas | Peran | Baris |
| --- | --- | ---: |
| `urgent_stockout_tambahan_v2.csv` | Calon tambahan data latih. 20 keluarga pola x 3 gaya kalimat, ditulis tangan | 60 |
| `urgent_stockout_tantangan_beku.csv` | Set tantangan **beku**: 24 kalimat urgent + 16 pengecoh berlabel kelas lain. Jangan dipakai melatih, memilih model, atau menyetel | 40 |
| `validasi_urgent_stockout.json` | Hasil validasi dengan kode latih asli Gen AI (commit 9df1f67). Salinan dari `reports/` di repo DS | - |

Kolom 1-9 sama dengan `docs/intent-labels-oktavian-proposal.csv`; `keluarga` dan `peran` ditambahkan di akhir (loader `tools/train_intent.py` membaca kolom berdasarkan nama, jadi kolom tambahan tidak mengganggu).

## Cara memakai (bila disetujui)
1. Tambahkan baris `urgent_stockout_tambahan_v2.csv` ke data latih. Saat membagi latih/uji, jaga satu `keluarga` tetap di satu sisi.
2. Simpan tantangan beku di luar proses latih; pakai hanya untuk mengukur.
3. Pertimbangkan menambah pengecoh `general_faq` dan `out_of_scope` yang berbeda dari tantangan beku, lihat hasil di bawah.

## Hasil validasi (sintetis, bukan akurasi lapangan)
Dilatih ulang dengan `tools/train_intent.py` asli, `LABELS`/`OUT` diarahkan ke berkas sementara. Pada tantangan beku yang sama:

| | Recall urgent (24 kalimat) | Pengecoh salah dibaca urgent (dari 16) |
| --- | ---: | ---: |
| Data Gen AI apa adanya, Linear SVM | 13/24 = 0,54 | 1 |
| + 60 kalimat tambahan DS, Linear SVM | 24/24 = 1,00 | 2 |

Batasan yang harus dibaca bersama angka itu:
- Tantangan beku ditulis oleh pihak yang sama (DS) dengan data tambahan, jadi gaya bahasanya mirip. Recall 1,00 hampir pasti terlalu optimistis untuk pesan koki yang nyata.
- Dua pengecoh `general_faq` ("apa beda sumac dan lemon kering...", "kenapa daging kambing harus dimarinasi...") terbaca urgent setelah penambahan. Pengecoh `out_of_scope` ("jam buka pasar induk", "ulasan pelanggan") salah dibaca `supplier_inquiry` baik sebelum maupun sesudah tambahan; data `out_of_scope` hanya 42 kalimat.
- Skor di split internal Gen AI setelah penambahan (macro F1 0,968) **tidak sebanding** dengan 0,880 sebelumnya: split berubah (kalimat tambahan ikut masuk uji).
- Satu keluarga (`K15`, pesan sangat singkat seperti "garam habis!!") tidak punya tindakan eksplisit; definisi Gen AI mensyaratkan tindakan segera. Dilabeli urgent sebagai usulan, butuh keputusan Oktavian.
- Hasil memakai scikit-learn 1.9.1; versi di `requirements-train.txt` Gen AI bisa menghasilkan angka sedikit berbeda.

## Pembangkit (di repo DS)
`scripts/susun_usulan_urgent_stockout.py` (data), `scripts/validasi_urgent_stockout.py` (validasi, perlu `SULTAF_AE_DIR`), `tests/test_usulan_urgent_stockout.py` (kebersihan data).
