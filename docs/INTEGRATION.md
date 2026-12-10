# Handoff integrasi FE, Express, AE, dan DS

Per 7 Desember 2026. Ini adalah urutan implementasi yang dapat diuji, bukan pernyataan bahwa integrasi sudah berjalan.

## Alur wajib

1. Koki login ke web dan memasukkan menu/bahan serta jumlah.
2. React mengirim permintaan ke Express. Express memeriksa autentikasi, peran, dan skema input.
3. Express mengambil katalog/resep/penawaran dari DB, lalu mengirim snapshot yang relevan ke FastAPI dengan `X-Service-Token`.
4. FastAPI mengembalikan `draft_ready` atau `needs_clarification`. Express memeriksa ID, satuan, harga, dan batas data sebelum meneruskan ke FE.
5. Koki melihat rincian, mengedit bila perlu, lalu **mengonfirmasi**. Barulah Express menyimpan permintaan dan menugaskan staf sesuai aturan bisnis tim.
6. Staf memakai checklist ponsel. Express menyimpan progres; dashboard membaca status dan rekap dari DB, bukan dari kalimat AI.
7. Manajer memantau progres dan biaya di dashboard, serta mengambil keputusan sesuai kebijakan yang disepakati. Rekomendasi AI/DS harus menampilkan sumber dan label data.

Layanan AE belum memiliki identitas/peran. Express harus menegakkan hak akses untuk Koki, Staf Logistik, dan Manajer; rincian kemampuan serta urutan upgrade ada di [USER_ROLES.md](USER_ROLES.md).

## Skenario verifikasi bersama

| Kasus | Yang harus terjadi |
| --- | --- |
| Bahan dan porsi jelas | Draft berisi ID valid, kuantitas/satuan benar, biaya hanya jika penawaran valid |
| Varian/menu/satuan ambigu | `needs_clarification`; tidak ada item atau harga rekaan |
| Harga/stok kosong | `null` atau pesan belum tersedia, tidak dianggap nol/tersedia |
| Gemini gagal atau lambat | Fallback aman atau pesan error dan input manual tetap bisa dipakai |
| Token salah | Express melihat `401`; token tidak pernah muncul di FE/log |
| Query RAG | Jawaban menyebut sumber yang benar dan label draft/sintetis; pertanyaan tanpa sumber tidak dikarang |
| Koki belum konfirmasi | Tidak ada order, penugasan, atau perubahan stok |
| Peran staf/manajemen | Akses sesuai peran; status dan dashboard berasal dari DB |
| Staf membuka tugas orang lain atau Koki membuka persetujuan Manajer | Express menolak akses meskipun FE menyembunyikan tombolnya |

## Bukti serah-terima

Simpan URL staging, contoh request/response tersanitasi, hasil tes tiap kasus, diagram alur DB, dan pemilik setiap endpoint. Sebelum UAT, tukar satu contoh data nyata/tervalidasi per tabel yang diizinkan mitra. Catat perbedaan dari `docs/api-contract.json` sebagai keputusan kontrak, jangan diam-diam mengubahnya.
