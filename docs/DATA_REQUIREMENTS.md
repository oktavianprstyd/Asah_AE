# Kebutuhan data dan tata kelola

Per 7 Desember 2026. Data yang ada di `data_science/handoff/paket_ai_engineer/` adalah **sintetis**; jangan pakai harga, stok, atau prediksi sebagai keputusan nyata Sultaf.

| Kebutuhan | Minimum field / keputusan | Status lokal |
| --- | --- | --- |
| Katalog bahan | ID stabil, nama, alias/slang, spesifikasi, satuan baku, kategori, foto berizin | 61 bahan sintetis di handoff DS; foto operasional belum tervalidasi |
| Resep | ID menu, porsi dasar, ID bahan, kuantitas dan satuan per bahan, versi persetujuan koki | 20 resep dan 211 baris komposisi sintetis |
| Supplier | ID toko, nama, alamat/peta, kontak yang boleh ditampilkan, bahan tersedia, waktu pembaruan | 16 toko sintetis; izin dan kontak nyata belum dipastikan |
| Penawaran | ID bahan/toko, harga, satuan harga, ketersediaan, tanggal harga/observasi, status valid | CSV sintetis; harga kosong tidak boleh jadi nol atau dianggap terkini |
| Kontak supplier | ID toko, WhatsApp/telepon, email, jam operasional, izin tampil | 16 kontak sintetis di `data_science/supplier_contacts/`; **bukan kontak asli**, nomor disamarkan sebelum dikirim ke LLM |
| Stok dapur | ID bahan, stok saat ini, stok minimum/reorder point, satuan, tanggal update, siapa mengubah | 61 baris sintetis di `data_science/inventory/`; 11 di bawah minimum (2 habis, 4 kritis, 5 menipis). **Belum ada stok gudang asli** |
| Histori stok untuk prediksi | Tanggal, stok awal, pembelian/restock, pemakaian, stok akhir, satuan, bahan, koreksi/retur; horizon target mingguan | 120 hari sintetis × 61 bahan di `data_science/inventory/histori_stok.csv`; pipeline AE memakai split waktu. **Belum ada histori operasional asli** |
| Ulasan untuk sentimen | Teks, label positif/negatif yang disetujui, asal, izin dan tanggal | Belum ada dataset/model sentimen siap |
| Ulasan untuk penilaian supplier | Teks ulasan, ID toko, aspek (harga/kualitas/pengiriman/pelayanan/kelengkapan), label sentimen per aspek, izin, tanggal | 160 ulasan sintetis buatan AE + 25 kalimat gold tulis tangan; **belum ada ulasan asli** |
| Knowledge RAG | Dokumen kebijakan/SOP/FAQ dengan pemilik, tanggal berlaku, status persetujuan dan ID sumber | Tiga panduan prototipe `status=draft`; belum disahkan mitra |
| Uji nyata | Pertanyaan staf/koki terpisah dari template training, jawaban acuan, penilai | Belum tersedia; hasil uji saat ini sintetis |

## Pemeriksaan sebelum data dipakai

1. Simpan asal, izin, versi, dan label `real`/`synthetic` per dataset. Jangan campur tanpa penanda.
2. Pastikan ID bahan/resep/toko cocok lintas CSV, database Express, dan payload AE.
3. Normalisasi satuan dan selesaikan konversi roti pita serta telur bersama pemilik proses. Jangan menebak faktor.
4. Untuk prediksi, split berdasarkan waktu dan bandingkan baseline sederhana dengan model lain memakai MAE/RMSE pada horizon yang sama. Bila historinya hanya sintetis, laporkan sebagai simulasi.
5. Bekukan set uji independen untuk intent, retrieval, kualitas jawaban, dan out-of-scope. Laporkan kegagalan per kasus, bukan hanya skor agregat.
6. Periksa tanggal dan ketersediaan penawaran tepat sebelum menampilkan rekomendasi supplier; keputusan pembelian perlu konfirmasi manusia.

Rujukan data: `data_science/handoff/paket_ai_engineer/README.md`, `MANIFEST.json`, dan `docs/ai-ds-working-agreement.md`.
