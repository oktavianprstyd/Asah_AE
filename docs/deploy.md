# Deploy AE di VPS 1 GB (native venv + systemd)

Dokumen ini menyimpan prosedur native sebelum migrasi Docker. Deployment aktif memakai container sejak 12 Desember 2026. Untuk operasi dan rollback saat ini, baca [AE_DOCKER_VPS.md](AE_DOCKER_VPS.md).

Per 9 Desember 2026. Target: **Frontend + DB di Vercel/Supabase**, **AE FastAPI
native di VPS** (`venv + systemd + Nginx`), dipanggil Express server-to-server.

```
Browser → Vercel (React) → Vercel (Express) --HTTPS + X-Service-Token--> VPS
                                                     Nginx → 127.0.0.1:8000 (uvicorn)
                                                     AE → DeepSeek API / Telegram API
```

AE tidak dipanggil browser, jadi **tidak perlu CORS**.

## 1. Prasyarat

- VPS Ubuntu 22.04/24.04, 1 vCPU, 1 GB RAM, 10–20 GB disk.
- Domain/subdomain, misal `ae.sultaf.app` (A record ke IP VPS).
- Akses SSH dan repo Git.

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 2. Paket sistem

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git nginx certbot python3-certbot-nginx
python3 --version   # butuh 3.11+
```

## 3. Kode dan venv

```bash
sudo adduser --system --group --home /opt/sultaf-ae ae
sudo -u ae git clone https://github.com/oktavianprstyd/Asah_AE.git /opt/sultaf-ae
cd /opt/sultaf-ae
sudo -u ae python3 -m venv .venv
sudo -u ae .venv/bin/pip install --upgrade pip
sudo -u ae .venv/bin/pip install -r ai_service/requirements.txt
```

## 4. Environment

```bash
sudo cp deploy/ae.env.example /etc/ae-sultaf.env
sudo chmod 600 /etc/ae-sultaf.env
sudo nano /etc/ae-sultaf.env
```

Isi minimal:
- `GENAI_SERVICE_TOKEN` = string acak panjang (nilai sama dipakai Express).
- `DEEPSEEK_API_KEY`, `DEEPSEEK_MODEL=deepseek-chat`.
- `LLM_PROVIDER=deepseek` bila ingin tanpa fallback Gemini.
- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (boleh kosong = mode mock).
- `AE_USE_SYNTHETIC_DEMO=0` di produksi.

## 5. systemd

```bash
sudo cp deploy/ae-sultaf.service /etc/systemd/system/ae-sultaf.service
sudo systemctl daemon-reload
sudo systemctl enable --now ae-sultaf
systemctl status ae-sultaf --no-pager
curl -s http://127.0.0.1:8000/health
```

`/health` menampilkan `version` dan `llm`. Catatan: **satu worker** karena state
sesi (edit draft, konteks menu, tiket aksi) disimpan di memori proses.

## 6. Nginx + HTTPS

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/sultaf-ae
sudo sed -i 's/ae.sultaf.example/ae.sultaf.app/g' /etc/nginx/sites-available/sultaf-ae
sudo ln -sf /etc/nginx/sites-available/sultaf-ae /etc/nginx/sites-enabled/sultaf-ae
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d ae.sultaf.app
```

## 7. Firewall

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80,443/tcp
sudo ufw enable
# port 8000 hanya 127.0.0.1 (uvicorn --host 127.0.0.1 di unit systemd)
```

## 8. Verifikasi

```bash
curl -s https://ae.sultaf.app/health
curl -s https://ae.sultaf.app/openapi.json | head -c 200
curl -s -X POST https://ae.sultaf.app/api/v1/chat/respond \
  -H "Content-Type: application/json" \
  -H "X-Service-Token: $GENAI_SERVICE_TOKEN" \
  -d '{"message":"bahan untuk nasi kebuli","session_id":"deploy-check-01"}'
```

Swagger: `https://ae.sultaf.app/docs`.

## 9. Integrasi Express (Vercel)

Environment Vercel (server-side, bukan `NEXT_PUBLIC_*`):

```
GENAI_SERVICE_URL=https://ae.sultaf.app
GENAI_SERVICE_TOKEN=<sama dengan AE>
```

Express memanggil endpoint AE dengan header `X-Service-Token`, lalu meneruskan
hasil ke FE. Kontrak: [API_CONTRACT.md](API_CONTRACT.md).

## 10. Operasi harian

```bash
sudo systemctl status ae-sultaf
sudo journalctl -u ae-sultaf -f --no-pager
sudo systemctl restart ae-sultaf

# update kode
sudo -u ae git -C /opt/sultaf-ae pull
sudo -u ae /opt/sultaf-ae/.venv/bin/pip install -r /opt/sultaf-ae/ai_service/requirements.txt
sudo systemctl restart ae-sultaf

# jalankan tes di server (opsional)
cd /opt/sultaf-ae
sudo -u ae env PYTHONPATH=/opt/sultaf-ae .venv/bin/python -m unittest discover -q
```

Backup data lokal (audit SQLite + indeks Chroma):

```bash
sudo tar czf /root/ae-backup-$(date +%F).tgz -C /opt/sultaf-ae .local_data .local_chroma
```

## 11. Troubleshooting

| Gejala | Penyebab | Tindakan |
| --- | --- | --- |
| 502 Bad Gateway | service mati | `systemctl status ae-sultaf`, `journalctl -u ae-sultaf -n 80` |
| 401 | token Express ≠ token AE | samakan `GENAI_SERVICE_TOKEN` |
| 429 | rate limit per IP | naikkan `GENAI_RATE_LIMIT_PER_MINUTE` |
| Health lambat saat start | indeks Chroma dibangun ulang | sekali jalan; indeks tersimpan di `.local_chroma` |
| RAM tinggi | lebih dari 1 worker | pastikan unit memakai `--workers 1` |
| `Permission denied` | service user `ae` tidak punya folder | `chown -R ae:ae /opt/sultaf-ae` |

## 12. Kapasitas (terukur)

- Proses AE setelah memuat RAG: ±250–400 MB RSS.
- Nginx + OS: ±200 MB. Sisa nyaman di 1 GB, swap 2 GB sebagai cadangan.
- LLM berjalan di API eksternal, tidak memakan RAM VPS.
- Build/indeks ulang memakai CPU singkat; jadwalkan di jam sepi.

## Batas yang tetap berlaku

- State sesi di memori: restart layanan menghapus konteks; Express/Supabase pemilik riwayat permanen.
- Data stok, ulasan, kontak, dan histori masih sintetis.
- Token yang pernah terekspos di chat sebaiknya di-revoke lalu diganti sebelum produksi.
