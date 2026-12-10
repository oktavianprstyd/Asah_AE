# Laporan label intent AI Engineer v1

Sumber: 578 kalimat sintetis dari handoff Kemal v0.1.0. File hasil:
`intent-labels-oktavian-proposal.csv`. Label DS asli dipertahankan; kolom
`intent_ae_usulan` adalah keputusan kerja AI Engineer untuk router AE. Data
ini sintetis dan belum membuktikan kinerja lapangan. Skrip pembangkit:
`tools/label_intent_proposal.py`.

| Label AE | Jumlah | Aturan awal |
| --- | ---: | --- |
| `procurement_request` | 192 | Minta daftar belanja atau mengubah porsi draft aktif |
| `supplier_inquiry` | 277 | Mencari toko, harga, atau ketersediaan di supplier |
| `general_faq` | 67 | Bertanya resep, komposisi, atau takaran tanpa meminta daftar belanja |
| `urgent_stockout` | 0 | Belum ada contoh yang jelas menyebut stok **dapur** habis dan perlu tindakan segera |
| `out_of_scope` (`intent` kosong) | 42 | Di luar pengadaan, supplier, dan resep |

Saya tetapkan pertanyaan “supplier X kosong?” sebagai `supplier_inquiry`.
`urgent_stockout` memerlukan pernyataan stok **dapur** habis dan tindakan
segera. Pertanyaan komposisi dengan porsi tetap `general_faq` selama tidak
memerintahkan pembuatan draft. Jam buka/lalu lintas pasar di luar scope data
saat ini. Ulasan pelanggan diarahkan ke fitur sentimen terpisah.

Catatan review untuk Oktavian:

1. **52 kalimat perubahan porsi** diberi `butuh_konteks_draft=true`. Labelnya
   `procurement_request`, tetapi API harus meminta klarifikasi bila tidak ada
   draft sebelumnya.
2. **67 pertanyaan resep** diberi `general_faq`; cek apakah aturan “tanpa
   perintah belanja” sesuai desain chatbot.
3. **42 pesan luar scope** mencakup jam pasar, lalu lintas, dan ulasan. Cek
   batas cakupan produk; label bisa diubah jika fitur terkait benar-benar ada.
4. `urgent_stockout` masih **0 contoh**. Perlu menambah data sintetis yang
   berbeda dari pertanyaan stok toko, lalu meninjau kualitas kalimatnya bersama
   DS. Jangan melatih classifier empat kelas sebelum data kelas ini tersedia.

Semua baris berasal dari template sintetis. Pisahkan variasi template yang
serupa antar train/test agar evaluasi tidak terlalu optimistis. Setelah review
Oktavian, simpan label final pada file baru; jangan menimpa sumber DS. Mitra
hanya diperlukan untuk memastikan fakta operasional seperti ambang stok kritis
dan penerima alert, bukan untuk mengerjakan pelabelan ML.
