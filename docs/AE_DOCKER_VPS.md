# AE Docker di VPS

Migrasi selesai 12 Desember 2026. Source yang dimasukkan ke image berasal dari AE aktif di `/opt/sultaf-ae`. Dockerfile deployment tersedia di [deploy/Dockerfile.vps](../deploy/Dockerfile.vps) dan konfigurasi service di [deploy/compose.vps.yml](../deploy/compose.vps.yml).

| Komponen | Konfigurasi aktif |
| --- | --- |
| Direktori deployment | `/var/www/asah/asah_ae` |
| Compose di VPS | `/var/www/asah/asah_ae/compose.yml`, project `sultaf-ae` |
| Container | `sultaf-ae-ae-1` |
| Image | `sultaf-ae:20261212` |
| Image ID | `sha256:e549ef84b205d9f638632c532537ee357f0e50755faa4d8859395e11ee8add66` |
| Runtime | Python 3.11, scikit-learn 1.6.1, 91 paket dengan versi dari runtime sebelum migrasi |
| Daftar versi runtime | `/var/www/asah/asah_ae/requirements.runtime.txt` |
| Env | `/etc/ae-sultaf.env`, dibaca Compose pada runtime |
| Port | `127.0.0.1:8000` menuju container port 8000 |
| User | `ae`, UID/GID 997 sesuai pemilik volume lama |
| Persistensi | Bind mount `/opt/sultaf-ae/.local_data` dan `/opt/sultaf-ae/.local_chroma` ke path yang sama dalam container |
| Restart | `unless-stopped`, Docker enabled saat boot |
| Service systemd lama | `ae-sultaf` inactive dan disabled setelah tes produksi berhasil |

## Hasil verifikasi

Container diuji pada port sementara 18080 dengan direktori data terpisah sebelum cutover. Health berstatus healthy. Interpretasi stok dan jawaban RAG DeepSeek menghasilkan HTTP 200.

Setelah cutover, API publik berhasil memanggil AE dalam container.

| Skenario | Hasil dan request ID |
| --- | --- |
| Stok Daging Kambing | HTTP 200, 6 kg dengan minimum 2 kg, sesuai DB. `3a3d82d2-6270-4367-a0f5-238927300b3f` |
| Draft 2 kg Daging Kambing | HTTP 200, mode DeepSeek. `130e5f71-ddc9-480e-9eaf-4d03c1a7c099` |
| Rekomendasi restock | HTTP 200, stok aktual aman dan forecast diberi label simulasi. `e42faf14-f5c4-41f4-91f5-248c8b43ac06` |

Ketiga request ID ditemukan pada log container AE dengan HTTP 200. Container produksi berstatus running dan healthy. Uji produksi dilakukan lewat API HTTPS dari server. Interaksi widget browser belum diverifikasi pada migrasi ini.

Image ID di atas mencatat saat migrasi awal. Endpoint supplier/grounded kemudian ditambahkan melalui rebuild. Periksa image ID container yang aktif sebelum rollback atau rilis berikutnya. [Perubahan supplier](SUPPLIER_DATABASE_INTEGRATION.md).

## Operasi

Jalankan perintah pada VPS dengan hak yang dapat mengakses Docker.

```bash
sudo docker compose -p sultaf-ae -f /var/www/asah/asah_ae/compose.yml ps
sudo docker compose -p sultaf-ae -f /var/www/asah/asah_ae/compose.yml logs --tail 100 ae
sudo docker compose -p sultaf-ae -f /var/www/asah/asah_ae/compose.yml up -d
```

Dockerfile.vps menggunakan `requirements.runtime.txt` yang dibuat saat migrasi dari metadata distribusi Python terpasang. Untuk membangun ulang snapshot yang sama, gunakan source dan file versi di direktori deployment.

```bash
sudo docker build -t sultaf-ae:20261212 /var/www/asah/asah_ae
```

## Backup dan rollback

Backup berada di `/var/backups/sultaf-ae-docker`. Arsip source menyimpan source, model dan dataset. Arsip state dibuat setelah service lama dihentikan dan menyimpan SQLite audit serta indeks Chroma. File unit systemd lama juga dicadangkan.

Jika rollback dibutuhkan, hentikan container sebelum mengaktifkan kembali service lama agar port 8000 bebas. Source venv lama tetap tersedia.

```bash
sudo docker compose -p sultaf-ae -f /var/www/asah/asah_ae/compose.yml stop
sudo systemctl enable --now ae-sultaf
curl -fsS http://127.0.0.1:8000/health
```

Snapshot Docker ini mengikuti source AE yang sudah aktif di VPS. Fitur lokal yang lebih baru perlu rilis terpisah beserta uji kompatibilitas adapter. Model forecast tetap memakai histori simulasi.
