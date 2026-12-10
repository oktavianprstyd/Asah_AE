# MCP server (prototipe stdio)

Per 7 Desember 2026. Layanan AE bisa dipakai sebagai **MCP server** lewat
`ai_service/mcp_server.py`: JSON-RPC 2.0 di atas stdio, tanpa dependency baru.
Ini adaptor tipis — logika tetap di modul yang sama dengan FastAPI.

## Tool yang tersedia

| Tool | Isi | Catatan |
| --- | --- | --- |
| `sultaf_chat` | Tanya asisten: draft belanja, resep, harga, kontak | `session_id` opsional untuk lanjutkan edit draft |
| `sultaf_supplier_assess` | Peringkat supplier per aspek berbobot | `top`, `weights` opsional |
| `sultaf_supplier_recommend` | Rekomendasi cepat untuk satu bahan | `id_bahan`, `limit` |
| `sultaf_knowledge_search` | Pencarian RAG lokal | `query`, `limit` |
| `sultaf_low_stock` | Bahan di bawah stok minimum + menu terdampak | `limit` |

Semua hasil memakai data sintetis (`data_label=synthetic_demo`) dan **kontak
supplier disamarkan** sebelum masuk ke hasil tool, karena konsumen MCP hampir
selalu LLM. Nilai kontak hanya tersedia lewat HTTP API untuk klien lokal yang
tidak meneruskan konteks ke model lain.

Tool ini **tidak** memesan barang, mengubah stok, atau mengirim Telegram. Aksi
tersebut tetap di `POST /api/v1/actions/execute` dengan `confirmed=true`.

## Menjalankan

```powershell
cd "C:\path\to\Asah_AE"
$env:PYTHONPATH = "."
python -m ai_service.mcp_server
```

Server membaca JSON-RPC per baris dari stdin dan menulis balasan per baris ke
stdout; log status ke stderr. `AE_USE_SYNTHETIC_DEMO` otomatis `1` bila belum
diset.

Uji cepat:

```powershell
'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' |
  python -m ai_service.mcp_server
```

## Menyambungkan ke DeepSeek Harness

DSH memakai paket terpasang `@deepseek-ai/dsh-mcp-client`. Buat bundle
config-only (`package.json` + `cordis.patch.yml`), lalu pasang lewat
`plugin_manager`. Isi patch:

```yaml
- insert:
    - id: sultaf-mcp
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: sultaf
        transport: stdio
        command: python
        args: ['-m', 'ai_service.mcp_server']
        cwd: 'C:\path\to\Asah_AE'
        failOnStartupError: true
```

Setelah aktif, tool muncul sebagai `mcp__sultaf__sultaf_chat`,
`mcp__sultaf__sultaf_supplier_assess`, dan seterusnya. `serverName` menentukan
awalan nama tool; ganti bila bentrok.

Jika `python` tidak ada di PATH saat DSH menjalankan proses, tulis path absolut
interpreter-nya di `command`.

## Klien lain

Claude Desktop / Cursor memakai bentuk standar:

```json
{
  "mcpServers": {
    "sultaf": {
      "command": "python",
      "args": ["-m", "ai_service.mcp_server"],
      "cwd": "C:\\path\\to\\Asah_AE"
    }
  }
}
```

## Batas

- Transport baru **stdio**. Versi streamable-http (di belakang FastAPI, dengan
  `X-Service-Token`) belum dibuat.
- Belum ada autentikasi MCP: siapa pun yang bisa menjalankan proses ini punya
  akses tool. Jangan dipakai sebagai layanan jaringan publik.
- Rate limit dan token URL tidak berlaku di jalur stdio karena tool memanggil
  fungsi langsung.
- Belum ada tool untuk kontak supplier mentah maupun aksi bisnis, dan itu
  disengaja.

## Bukti

`python -m unittest tests.test_mcp_server` — 10 tes: bentuk protokol, daftar
tool, pemanggilan tool, penolakan tool tidak dikenal, dan redaksi kontak.
