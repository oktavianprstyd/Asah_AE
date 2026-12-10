# Ringkasan PR — layanan AE (untuk tim FS/DS)

Branch: `AE_deployment` · Versi layanan: `0.11.0` · Tanggal: 9 Desember 2026

## Ringkasan

Layanan FastAPI untuk AI Procurement Assistant: draft belanja dari teks bebas,
alur percakapan menu → stok → prioritas → rekomendasi beli, penilaian supplier
berbasis aspek (NLP) dengan pemilihan oleh LLM, prediksi stok, guardrail domain,
dan pengiriman ringkasan/permintaan beli ke Telegram setelah konfirmasi.

LLM: **DeepSeek** (prioritas) → **Gemini** (cadangan) → **aturan lokal**.
Angka (jumlah, biaya, stok, skor) selalu dihitung lokal; LLM hanya memilih dan
menulis kalimat, dengan validasi angka/nama.

## Perubahan utama

- `ai_service/llm.py` — lapisan provider netral (DeepSeek/Gemini) + retry 429/5xx.
- `ai_service/chat.py`, `menu.py`, `inventory.py`, `agent.py`, `forecast.py` —
  alur menu/stok/supplier/prediksi, state sesi, rekomendasi per bahan.
- `ai_service/normalize.py` + `data_science/nlp/` — normalisasi typo/slang/Inggris.
- `ai_service/mcp_server.py` — MCP stdio dengan 6 tool.
- `docs/api-contract.json` — 12 path, 33 skema.
- `deploy/` — unit systemd, Nginx, dan template env untuk VPS (native venv).
- 17 file tes (182 tes), 6 tool evaluasi, artefak di `docs/*.json`.

## Bukti

| Uji | Hasil |
| --- | --- |
| `python -m unittest discover -q` | 182 OK |
| Procurement | 41/41 (4 kasus konversi dikecualikan) |
| RAG Recall@5 | 10/10 (set pengembangan) |
| Guardrail | 20/20 tolak, 22/22 terima |
| Routing typo/EN/campur | 36/36 |
| Supplier aspek | 25/25 (gold tulis tangan) |
| Prediksi stok | MAE 88,5 vs baseline 100,0 |

## Cara integrasi Express

1. `GENAI_SERVICE_URL=https://ae.sultaf.app`, `GENAI_SERVICE_TOKEN=<rahasia>` di
   environment Vercel (server-side).
2. Panggil endpoint dengan header `X-Service-Token`.
3. Endpoint utama:
   - `POST /api/v1/chat/respond` dan `POST /api/v1/assistant/turn` (state percakapan)
   - `POST /api/v1/procurement/generate`
   - `POST /api/v1/supplier/assess`, `/supplier/recommend`
   - `POST /api/v1/stock/forecast`
   - `POST /api/v1/actions/execute` (`confirmed=true` wajib)
   - `GET /api/v1/chat/logs`, `/chat/misses`
4. Timeout Express disarankan ≥20 dtk (retry LLM), fallback ke input manual.

## Risiko / batasan

- Semua data stok, kontak supplier, ulasan, dan histori **sintetis**.
- State sesi di memori (TTL): restart AE menghapus konteks; Express harus
  menyimpan riwayat permanen (`ai_conversations`).
- AE belum punya identitas/peran; RBAC tetap di Express.
- NFR-05 (timeout AI ≤15 dtk) belum sepenuhnya dipatuhi karena retry.
- FR-13 menyebut embedding; implementasi memakai TF-IDF/BM25 (dokumentasikan
  sebagai deviasi atau jadwalkan upgrade).
- Sentimen umum masih `503`; penilaian supplier berbasis aspek adalah fitur lain.

## Checklist review

- [ ] Kontrak `docs/api-contract.json` disetujui FS.
- [ ] `GENAI_SERVICE_TOKEN` sama di Vercel dan VPS.
- [ ] Token Telegram di-revoke lalu diganti sebelum produksi.
- [ ] Uji satu alur end-to-end di staging (Koki → AI → Staf → Manajer).
