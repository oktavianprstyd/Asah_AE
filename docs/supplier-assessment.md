# Penilaian supplier berbasis aspek (prototipe)

Per 7 Desember 2026. Semua ulasan dan harga di sini **sintetis**; angka apa pun
tidak boleh dibaca sebagai kualitas supplier Sultaf yang sebenarnya.

## Tujuan

Manajer dan staf logistik butuh alasan yang bisa diperiksa ketika memilih
supplier, bukan satu skor gelap. Model memecah ulasan menjadi lima aspek
(`harga`, `kualitas`, `pengiriman`, `pelayanan`, `kelengkapan`), memberi bobot
eksplisit, lalu menghitung skor gabungan 0–100. LLM hanya menulis narasi dari
angka itu; bila LLM menyebut angka yang tidak ada di payload, jawabannya ditolak
dan diganti template.

## Cara kerja

1. `ai_service/aspects.py` mendeteksi kata kunci aspek dan sentimen dengan
   leksikon Indonesia, termasuk pembalikan negasi ("tidak mahal" dihitung
   positif).
2. Skor aspek = (positif − negatif) / kemunculan, dipetakan ke 0–100.
3. Bobot default `harga 0.25, kualitas 0.30, pengiriman 0.20, pelayanan 0.15,
   kelengkapan 0.10`; caller dapat mengirim `weights` sendiri (menggantikan
   seluruh bobot).
4. `composite` hanya memakai aspek yang benar-benar muncul di ulasan, sehingga
   supplier tanpa ulasan harga tidak otomatis dianggap 0.
5. `POST /api/v1/supplier/recommend` memadukan harga penawaran valid (55%) dan
   `composite` supplier (45%), lalu menampilkan alasannya.

## Alur rekomendasi supplier (agent)

1. **Baca kebutuhan** dari pesan: `needs.detect()` memilih profil bobot —
   `mendesak`, `cepat`, `hemat`, `kualitas`, `lengkap`, `layanan`, atau
   `default` (urutan prioritas; "menipis/habis/kurang" dianggap mendesak).
2. **Ambil data supplier** dari dokumen RAG/CSV sintetis: penawaran valid,
   toko, dan ulasan.
3. **NLP bobot**: skor aspek per supplier × bobot kebutuhan → `skor_akhir`
   per penawaran. Harga memakai indeks harga (termurah = 100); aspek lain
   memakai skor ulasan 0–100. Kekuatan/kelemahan tiap kandidat ditulis lokal.
4. **Rantai bila perlu**: "cari supplier untuk bahan yang menipis" memakai
   daftar stok di bawah minimum, lalu menghitung kandidat per bahan.
5. **LLM memilih**, bukan menghitung: untuk satu bahan, kandidat top-3 dikirim
   ke Gemini; untuk rantai, satu panggilan batch memilih satu supplier per
   bahan. Pilihan divalidasi — `id_toko` harus ada di kandidat bahan itu, dan
   angka di alasan harus ada di payload. Kalau gagal sebagian, hanya bagian itu
   yang jatuh ke aturan lokal (skor tertinggi).

Konsekuensi: urutan dan angka selalu bisa direproduksi; LLM hanya memilih di
antara kandidat yang sudah dihitung dan menjelaskan alasannya.

## Data

- Korpus: `data_science/ulasan_supplier/ulasan_supplier.csv` — 160 ulasan
  sintetis untuk 16 toko, dibuat oleh `tools/generate_supplier_reviews.py`
  (seed `20261207`, deterministik). Kolom `label_data=synthetic_demo`.
- Set uji tulisan tangan: `data_science/ulasan_supplier/gold_ulasan.csv` —
  25 kalimat, satu aspek per kalimat, sebagian memakai negasi.
- Data ulasan asli atau Kaggle belum dipakai: pengunduhan butuh kredensial dan
  keputusan izin. Jangan mengganti korpus dengan data nyata tanpa memperbarui
  dokumen ini dan label di UI.

## Hasil evaluasi

`python tools/evaluate_aspects.py` (menulis `docs/supplier-aspect-evaluation.json`):

| Metrik | Nilai |
| --- | --- |
| Akurasi set uji tulisan tangan | 25/25 (100%) |
| Macro F1 (positif/negatif) | 1,0 |
| Akurasi per aspek | harga, kualitas, pengiriman, pelayanan, kelengkapan = 1,0 |
| Supplier teratas (sintetis) | Pasar Terban 100,0; Pasar Prawirotaman 92,5; Pasar Kotagede 85,0 |

**Batas klaim:** leksikon disesuaikan dengan 25 kalimat itu, jadi angkanya uji
kewajaran, bukan benchmark independen. Korpus sintetis berasal dari template yang
sama, sehingga skor tinggi tidak membuktikan performa pada ulasan nyata. Set uji
independen, ulasan asli, dan validasi pemilik proses masih diperlukan.

## Batas dan risiko

- Leksikon Indonesia terbatas: sarkasme, singkatan pasar, dan kalimat panjang
  multi-aspek belum diuji.
- Bobot adalah keputusan produk, belum disepakati manajer Sultaf.
- ID supplier/bahan masih ID demo paket handoff (`T01`, `B001`), bukan UUID DB.
- Endpoint hanya membaca paket sintetis; integrasi DB Express belum ada.
- Rekomendasi tidak pernah memesan barang atau mengubah stok.
