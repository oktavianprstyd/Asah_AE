# Verifikasi integrasi API dan AE

## Perbaikan chat 13 Desember 2026

API dan AE dibangun ulang dari source VPS yang aktif. Pengujian di container sementara mencakup stok dari DB, permintaan mencatat pembelian, jawaban supplier, pratinjau Telegram, penolakan konfirmasi lintas percakapan, dan penolakan pengulangan setelah eksekusi tiruan. Konfigurasi Telegram produksi terdeteksi. Tes produksi berhenti di pratinjau.

| Uji HTTPS setelah deploy | Hasil |
| --- | --- |
| Health | HTTP 200 |
| Stok kambing | Jawaban cocok dengan API Barang. Request ID 60b34d68-8886-4431-b17d-6b42675ce476 |
| Pencatatan ayam | `manual_entry_required`. Request ID 4141cce8-d2bd-4926-9fff-02a3e887fc7f |
| Supplier ayam | Jawaban berisi kandidat terformat dan sumber. Request ID 2a325949-0206-46ec-b612-71411dd8e94a |
| Telegram | Pratinjau dengan kode konfirmasi. Request ID ee44c305-f7aa-4f4f-a90b-2a491b740343 |
| Kode Telegram di percakapan lain | Tetap memerlukan konfirmasi yang sah. Request ID 92a4297a-8cad-4131-9ed2-49e1221796a1 |

API menggunakan image `sha256:17328cfdac51fb701e8b2c547a78a22b11f132de10a78827d8b2489277e486752`. AE menggunakan image `sha256:7dd37858a1ff6e74a8fc99a896d39a8f9981c03b601d87d596e3c99544b4f1a0e`. Rilis ini memakai schema PostgreSQL yang sudah ada. Backup source berada di `/var/backups/sultaf-chat-polish-20261213`. Image rollback bertag `sultaf-api:before-chat-polish-20261213` dan `sultaf-ae:before-chat-polish-20261213`. Retag ke image yang dipakai Compose dan jalankan `up -d --no-build` bila rollback diperlukan. Rendering widget dan pengiriman ke grup sungguhan masih menunggu uji penerimaan.

AE kemudian dimigrasikan ke container `sultaf-ae-ae-1`. Stok, draft DeepSeek, dan forecast berhasil diuji ulang lewat API publik. [Bukti migrasi Docker](AE_DOCKER_VPS.md).

## Hasil setelah pemasangan adapter

Adapter dipasang pada 12 Desember 2026 pukul 21.32 WIB di source API aktif `/var/www/asah/asah_api`, berbasis commit `e865e6ea1bd126a97e82f9686c4455a124428e1b`. Image aktif setelah rebuild adalah `sha256:ab06fc16ac3f00225d2db13f0e934991d46c436d8691eb78be4fb0b611b872b3`.

| Uji melalui API aktif | Hasil |
| --- | --- |
| HTTPS publik health | HTTP 200 |
| Daftar stok | HTTP 200, Beras C4 Premium 27 kg, Daging Kambing 6 kg, Saffron 12 kg. Cocok dengan API barang saat pengujian. |
| Stok Daging Kambing | HTTP 200, 6 kg, minimum 2 kg. Request ID `040872c1-434b-4617-8881-ac411b987a2e`. |
| Follow-up stok bahan tadi | HTTP 200, tetap Daging Kambing 6 kg. Request ID `8c1b8109-dfab-4b77-84cf-abadfee69d4a`. |
| Draft beli 2 kg Daging Kambing | HTTP 200, `draft_ready`, `generation_mode=deepseek`, quantity 2 kg, bahanId 2. Request ID `b90c1f11-eb51-4bf6-b882-bd252411ec23`. |
| Restock | HTTP 200. Stok aktual aman. Proyeksi stok diberi label simulasi. |
| Koki dan Manajemen | Keduanya HTTP 200 dengan JWT uji dua menit untuk akun aktif yang sudah ada. Token dibuat di server dan tidak disimpan. |
| Logistik | HTTP 403 dengan JWT uji akun aktif. |
| Tanpa autentikasi | HTTP 401 |
| Korelasi API dan AE | Request ID `361f53af-090c-4171-bcf7-5d5879b64fee`, `f4a31274-49ca-4d6a-9b71-a9cb7bfd91ee`, `e2206ff8-dafa-416d-9d2e-71e948421f66`, dan `a874b8dc-0a94-4957-8fcf-2f363608a05b` muncul dalam log akses AE dengan HTTP 200. API mengirim header dan query request ID. |

GA-MQ-07 terverifikasi pada jalur API online ke AE. Pengujian browser widget dan login lewat password masih perlu dilakukan. Uji HTTPS memakai API key server, sedangkan uji RBAC memakai JWT sementara untuk akun aktif. Pengujian menghasilkan draft dan konteks chat, tanpa membuat pesanan.

Perubahan API mencakup `src/routes/chat.ts`, `src/routes/chatAe.ts`, dan penerusan userId di `src/index.ts`. File Compose menambahkan bind mount `./.local_data/chat-context:/app/.local_data/chat-context` untuk konteks enam pesan terakhir per pengguna dan percakapan. ID percakapan bawaan memakai `default` untuk kompatibilitas widget. Riwayat berbasis file ditujukan untuk satu proses API. Multi-instance memerlukan penyimpanan dan locking bersama.

Typecheck `tsc --noEmit` dan `node test-adapter.mjs` lulus lokal. Tes mencakup stok, konteks, isolasi pengguna, stok nol, supplier, pemetaan draft, ID tak dikenal, outage, dan validasi input.

Source dan tes yang bisa ditinjau tersimpan di [patch adapter](../deploy/asah-api-adapter.patch). Source integrasi disertakan dalam rilis Asah_API bersama migrasi dan tes. Branch terbaru API juga mempunyai perubahan tim di alur pesanan yang perlu diverifikasi sebelum deploy ulang.

## Backup dan rollback

Source awal tersimpan di `/var/backups/sultaf-api-adapter/before-adapter-20261212.tgz`. Image sebelumnya diberi tag `sultaf-api:before-adapter-20261212`. Untuk rollback, pulihkan source dan Compose dari backup, lalu rebuild API dengan Compose. Volume konteks bisa dipertahankan untuk investigasi. File env dan database menggunakan konfigurasi yang sudah aktif.

## Temuan sebelum pemasangan

Pemeriksaan 12 Desember 2026 melalui HTTPS publik dan SSH VPS yang diizinkan pengguna.

| Pemeriksaan | Hasil |
| --- | --- |
| HTTPS publik `/api/health` | HTTP 200 dari luar sandbox |
| Login akun koleksi Postman | HTTP 401 |
| Nginx domain Sultaf | Proxy API menuju `127.0.0.1:3010` |
| Source API aktif | `/var/www/asah/asah_api/src/routes/chat.ts` memanggil `replyFromDatabase(pesan)` |
| AE `127.0.0.1:8000/health` | Status ok, versi 0.12.0, provider deepseek |
| API `/api/auth/me` | HTTP 200 dengan API key konfigurasi server, role MANAJEMEN |
| API `/api/barang` | HTTP 200. Pencarian field `jenis` untuk kambing menghasilkan daftar kosong. |
| API `/api/chat` | HTTP 200 dengan API key. Pesan cek stok daging kambing dibalas ringkasan 3 jenis barang, 0 menipis, dan 2 pesanan menunggu. |
| Korelasi request AE | Respons API belum memiliki header X-Request-ID. Source handler aktif belum memanggil AE. |

GA-MQ-07 masih sebagian. Serving AE berjalan di VPS, sementara handler chat API publik belum memakai AE. Uji widget dengan JWT Koki atau Manajemen masih tertunda karena akun Postman ditolak. Pengujian API dilakukan dari VPS dengan API key yang sudah dikonfigurasi untuk pengguna Manajemen, sehingga bukti ini belum mencakup login pengguna dan interaksi widget.

Adapter API perlu mengikuti [handoff Full Stack](FULL_STACK_HANDOFF.md), meneruskan konteks bisnis aktual, memanggil aksi AE dan meneruskan request ID. Setelah adapter terpasang, ulangi login, chat stok, follow-up, dan pemeriksaan angka terhadap API barang.

Pemeriksaan hanya membaca konfigurasi dan mengirim pertanyaan stok. Kredensial tetap di server.
