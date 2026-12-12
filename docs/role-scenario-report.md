# Hasil uji perjalanan Koki dan Manajemen

Dijalankan lokal pada 11 Desember 2026. Ada 100 skenario dengan 420 giliran.
Setiap skenario memakai sesi sendiri, terdiri dari 4–5 giliran, dan hanya
lulus jika seluruh pemeriksaannya lulus. Beberapa skenario mengulangi jenis
perjalanan dengan bahan, menu, jumlah, kondisi, dan hasil yang diharapkan
berbeda. Skenario ditulis untuk menguji perilaku yang diharapkan di Sultaf.

| Perjalanan | ID | Skenario lulus | Giliran gagal |
| --- | --- | ---: | ---: |
| Koki, skala resep dan perubahan porsi | K01–K10 | 10/10 | 0 |
| Koki, edit kuantitas dan hapus bahan | K11–K20 | 8/10 | 8 |
| Koki, varian ambigu dan satuan yang salah | K21–K30 | 9/10 | 2 |
| Koki, dampak stok ke menu dan bukti resep | K31–K40 | 0/10 | 12 |
| Koki, stok lalu pencarian pemasok publik | K41–K50 | 3/10 | 7 |
| Manajemen, revisi porsi dan dasar rekomendasi | M01–M10 | 0/10 | 10 |
| Manajemen, stok lalu perbandingan horizon forecast | M11–M20 | 5/10 | 5 |
| Manajemen, evaluasi pemasok dengan bobot berubah | M21–M30 | 10/10 | 0 |
| Manajemen, konfirmasi dan anti-duplikat Telegram | M31–M40 | 10/10 | 0 |
| Manajemen, guardrail dan isolasi dua sesi | M41–M50 | 10/10 | 0 |
| **Total** | | **65/100** | **44/420** |

## Temuan

- **Dampak stok salah rute.** K31–K40 mengharapkan daftar menu yang memakai
  bahan tersebut. Saat kalimat juga menyebut kemungkinan stok habis, respons
  beralih ke penawaran pemasok simulasi. Endpoint resep terpisah tetap menemukan
  resep yang diminta.
- **Porsi dengan catatan kehilangan konteks.** M01–M10 menguji jawaban seperti
  *“30 porsi, tolong siapkan draf agar bisa saya review setelah rapat.”*
  Menu sebelumnya ada dalam sesi, tetapi draft meminta bahan atau menu lagi.
  Jawaban yang hanya berisi jumlah dan kata `porsi` lulus pada K01–K10.
- **Keterangan tambahan dapat mengalihkan maksud utama.** K13 membaca kata
  ayam dalam catatan sebagai bahan kedua. K14 memilih informasi resep kebab
  saat pengguna sudah memberi jumlah dua bahan untuk draft. Giliran edit
  berikutnya ikut gagal karena draft awal belum terbentuk.
- **Komponen supplier dan forecast lulus ketika dipanggil langsung.** Di
  K41–K50, ketujuh kegagalan terjadi pada chat stok awal. Tiga langkah
  pencarian pemasok di tiap skenario lulus. Di M11–M20, kelima kegagalan
  juga terjadi pada chat stok awal. Ketiga variasi forecast pada tiap
  skenario lulus, termasuk horizon, filter bahan, dan bentuk proyeksi.

## Menjalankan ulang

```powershell
python -m tools.evaluate_role_scenarios
```

Opsional: tambahkan `--role Koki` atau `--role Manajemen` dan `--out` untuk
menyimpan hasil lintasan itu ke berkas lain. Runner mengembalikan exit code
1 bila ada skenario gagal. [Fixture lengkap](../tests/fixtures/role_scenarios.json)
dan [hasil per giliran](role-scenario-results.json) dapat diperiksa langsung.

Pengujian menjalankan FastAPI dan indeks lokal. Stok, resep, dan histori
forecast memakai data simulasi, sedangkan pencarian pemasok memakai direktori
publik. LLM cloud dinonaktifkan. Telegram memakai mode tiruan. Nama peran
menentukan skenario pengguna. Uji RBAC, database operasional, widget produksi,
dan pengiriman Telegram sungguhan memerlukan integrasi Full Stack.
