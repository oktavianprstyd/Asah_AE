# Paket Dataset untuk AI Engineer (Gen AI): v0.1.0

**Dari:** Kemal (Data Science) · **Untuk:** Oktavian (AI Engineer) dan tim A26-CS130 · **Tanggal:** 4 Des 2026

> ⚠️ **SEMUA DATA DI SINI SINTETIS.** Data ini untuk development, pengujian, dan demo, **bukan** kondisi nyata Sultaf. Harga, stok, resep, dan kalimat koki semuanya buatan. Nama dan alamat toko diambil dari sumber publik, tetapi harga dan stoknya tetap sintetis. Jangan menampilkan angka dari paket ini sebagai data Sultaf.
>
> **Status: READY FOR HANDOFF (PROPOSED).** Pemetaan intent, jembatan UUID, dan kasus TC027-R1 masih **usulan** yang perlu disepakati bersama (lihat bagian 6). DS tidak mengubah kode atau arsitektur di branch `AE_deployment`.

---

## 1. Ringkasan isi

| Folder | Isi | Jumlah | Dipakai untuk |
|---|---|---|---|
| `01_katalog_resep/` | katalog bahan, resep standar, komposisi resep | 61 bahan, 20 resep, 211 baris komposisi | RAG/grounding, kalkulasi draft belanja |
| `02_toko_harga/` | daftar toko dan harga/ketersediaan terakhir per toko-bahan | 16 toko, 436 pasangan toko-bahan | menjawab cek harga, cari toko, cek stok |
| `03_intent/` | kalimat berlabel dan usulan pemetaan ke 4 intent AE | 578 kalimat, 7 label | melatih atau mengevaluasi klasifikasi intent |
| `04_evaluasi/` | kasus uji draft belanja (asli), usulan revisi, dan hasil cek DS | 304 baris (45 case) + 1 usulan | evaluasi output `/generate` |
| `05_format_api_ae/` | **siap kirim ke API AE**: JSON `catalog` / `recipes` / `supplier_offers` | 61 / 20 / 393 | langsung jadi body `POST /generate` |
| `MANIFEST.json` | daftar file, jumlah baris, dan sha256 | - | memastikan file tidak berubah |

Semua CSV memakai UTF-8, pemisah koma, dan punya kolom `label_data`.

---

## 2. Cara pakai cepat

**A. Langsung ke API AE.** `05_format_api_ae/contoh_request_TC001.json` sudah **lolos validasi model Pydantic `GenerateRequest`** dari branch `AE_deployment` (`extra="forbid"`, semua referensi `id_bahan` ada di katalog).

```bash
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d @05_format_api_ae/contoh_request_TC001.json
```

Untuk pesan lain, pakai `generate_context.json` dan tambahkan field `message`:

```python
import json
ctx = json.load(open("05_format_api_ae/generate_context.json", encoding="utf-8"))
body = {"message": "shawarma ayam 30 porsi tolong hitungin", **ctx}
```

**B. Evaluasi draft belanja dengan kasus uji.**

```python
import pandas as pd
kasus = pd.read_csv("04_evaluasi/kasus_uji_draft_ASLI.csv")
idmap = pd.read_csv("05_format_api_ae/id_mapping_kode_ke_uuid.csv")
uuid_bahan = dict(zip(idmap.kode_ds, idmap.uuid_ae))   # B001 -> uuid
for case_id, g in kasus.groupby("case_id"):
    pesan = g.pesan_koki.iloc[0]
    # kirim pesan ke /generate, lalu bandingkan draft_items dengan g[expected_id_bahan, expected_jumlah, expected_satuan]
```

**C. Klasifikasi intent.**

```python
intent = pd.read_csv("03_intent/intent_berlabel.csv")
pasti = intent[~intent.perlu_review]          # 337 kalimat dengan pemetaan jelas
```

---

## 3. Penjelasan per file

### 01_katalog_resep/

**`katalog_bahan.csv`** (61 baris)

| Kolom | Arti |
|---|---|
| `id_bahan` | kode stabil `B001`–`B061` |
| `nama_bahan` | nama baku |
| `alias_nama` | sebutan lain yang dipakai koki, dipisah `\|`. Contoh: `basmati\|beras india\|nasi basmati`. Berguna untuk mencocokkan teks bebas |
| `spesifikasi` | spesifikasi beli (asal, kualitas, kemasan) |
| `satuan_baku` | satuan resep dan harga: `g`, `ml`, `butir`, atau `lembar` |
| `dimensi_satuan` | `massa` / `volume` / `hitungan` |
| `kategori` | contoh: `bahan_pokok_impor`, `rempah_impor`, `daging` |

**`resep_standar.csv`** (20 menu): `recipe_id`, `nama_menu`, `porsi_dasar` (umumnya 10), `satuan_porsi`. Ini resep umum Timur Tengah, **bukan resep internal Sultaf**.

**`komposisi_resep.csv`** (211 baris): bahan per resep untuk `porsi_dasar`.
- `jumlah_untuk_porsi_dasar` dan `satuan` sudah dikonversi ke satuan baku. Kolom `jumlah_sumber` dan `satuan_sumber` menyimpan tulisan aslinya.
- **1 baris kosong:** R009 (Shawarma Ayam) / B056 roti pita, sumbernya `10 pcs`. DS tidak menyamakan `pcs` dengan `lembar` tanpa dasar, jadi baris ini dibiarkan kosong (lihat TC009 di bagian 5).

### 02_toko_harga/

**`toko.csv`** (16 toko): nama, tipe (pasar tradisional/supermarket/toko khusus), alamat publik, dan tautan Google Maps. Tidak ada nomor telepon atau kontak pribadi.

**`penawaran_terkini.csv`** (436 pasangan toko-bahan): kondisi terakhir per toko-bahan.

| Kolom | Arti |
|---|---|
| `ketersediaan_observasi_terakhir` | `tersedia` 384 · `terbatas` 33 · `habis` 18 · kosong 1 |
| `status_harga` | `TERBARU_VALID` 405 · `FALLBACK_HISTORIS_HARGA_KOSONG` 28 · `FALLBACK_HISTORIS_OUTLIER` 3 |
| `is_fallback_historis` | `True` berarti harga diambil dari observasi lama karena harga terbaru kosong atau outlier. **Ini bukan harga terkini** |
| `tanggal_harga`, `umur_harga_hari` | sejak kapan harga itu berlaku |
| `harga_per_satuan_baku`, `satuan_baku` | harga per g/ml/butir/lembar, **cocok dengan satuan resep** |
| `harga_per_satuan`, `satuan_harga` | harga dalam satuan jual (misalnya per kg) |

Harga kosong berarti **tidak diketahui**, bukan Rp0.

### 03_intent/

**`intent_berlabel.csv`** (578 kalimat). Label DS asli **tidak diubah**, dan usulan pemetaan ditambahkan sebagai kolom baru:

| Kolom | Arti |
|---|---|
| `text`, `label` | kalimat dan label DS (7 kelas) |
| `source`, `is_synthetic` | semua berasal dari template sintetis |
| `usulan_intent_ae` | usulan intent AE. Kosong berarti di luar scope |
| `alternatif_intent_ae` | intent lain yang juga masuk akal |
| `usulan_in_scope` | `False` hanya untuk `di_luar_topik` |
| `perlu_review` | `True` berarti pemetaannya ambigu dan perlu dicek manusia |
| `status_pemetaan` | `PROPOSED` |

**`pemetaan_intent_ds_ke_ae.csv`**: ringkasan pemetaan 7 → 4:

| Label DS | n | Usulan AE | Alternatif | Review? |
|---|---|---|---|---|
| `buat_draft_belanja` | 140 | `procurement_request` | - | tidak |
| `cek_harga` | 110 | `supplier_inquiry` | - | tidak |
| `cari_toko` | 87 | `supplier_inquiry` | - | tidak |
| `cek_ketersediaan` | 80 | `supplier_inquiry` | `urgent_stockout` | **ya** |
| `tanya_resep` | 67 | `procurement_request` | `general_faq` | **ya** |
| `ubah_porsi` | 52 | `procurement_request` (follow-up) | - | **ya** |
| `di_luar_topik` | 42 | `in_scope=false`, `intent=null` | `general_faq` | **ya** |

**Celah data:**
- `urgent_stockout` **tidak punya contoh sama sekali**.
- `general_faq` hanya bisa diisi setelah sebagian `tanya_resep` atau `di_luar_topik` dilabel ulang.
- Semua kalimat berasal dari template, jadi akurasi di dataset ini akan **terlalu optimistis** dibanding kalimat koki asli.

### 04_evaluasi/

**`kasus_uji_draft_ASLI.csv`** (304 baris, 45 case, satu baris per bahan yang diharapkan). Ini **fixture evaluasi historis dan tidak diubah**.
- Kolom: `case_id`, `pesan_koki`, `expected_recipe_id`, `expected_id_bahan`, `expected_jumlah`, `expected_satuan`, `expected_status`.
- `expected_status` selain `OK` berarti sistem seharusnya tidak membuat draft biasa (misalnya bahan tidak dikenal atau perlu klarifikasi).

**`kasus_uji_usulan_revisi.csv`**: **TC027-R1 (PROPOSED)**, ditambahkan di samping TC027 asli, bukan sebagai pengganti.
- Pesan "butuh telur 2 kg" seharusnya menghasilkan `outcome = needs_clarification`, `expected_jumlah` kosong, dan pertanyaan klarifikasi ke koki.

**`rekonsiliasi_kasus_uji.csv`**: hasil cek DS untuk setiap baris kasus uji terhadap data bersih (kolom `hasil`, `alasan`):

| Hasil | Jumlah | Arti |
|---|---|---|
| `COCOK` | 279 | kunci sesuai resep × porsi atau sesuai katalog |
| `KONSISTEN` | 23 | case dengan status non-OK yang konsisten dengan data |
| `TIDAK_COCOK` | 1 | **TC009**: roti pita, kunci 30 `lembar` vs resep `10 pcs` |
| `TIDAK_BISA_DIVERIFIKASI` | 1 | **TC027**: kunci 32 butir menyiratkan 16 butir/kg, padahal faktor ini tidak bersumber |

### 05_format_api_ae/

| File | Isi |
|---|---|
| `generate_context.json` | `catalog` (61), `recipes` (20, total 210 bahan), dan `supplier_offers` (393) mengikuti `ai_service/models.py` |
| `contoh_request_TC001.json` | context di atas + `message` dari TC001. **Lolos validasi `GenerateRequest`** |
| `id_mapping_kode_ke_uuid.csv` | `kode_ds` (B001/T01) ↔ `uuid_ae`, untuk menerjemahkan `draft_items` balik ke kode DS |
| `baris_tidak_dikirim.csv` | 44 baris yang sengaja **tidak** dimasukkan ke JSON, beserta alasannya |

**Aturan konversi ke skema AE:**
1. **ID.** AE mewajibkan UUID, sedangkan DS memakai kode `B001`/`T01`. DS membuat **UUIDv5 deterministik** (namespace `uuid5(NAMESPACE_DNS, "sultaf-ds.a26-cs130")`, nama `bahan:B001` / `toko:T01`), jadi UUID-nya selalu sama setiap kali dibangun. Ini **jembatan sementara**: tipe ID final adalah keputusan tim.
2. **Satuan.** `catalog.satuan`, `ingredients.unit`, dan `supplier_offers.unit` semuanya memakai **satuan baku** (g/ml/butir/lembar), jadi harga per satuan bisa langsung dikalikan dengan jumlah.
3. **`price_per_unit_idr`** = `harga_per_satuan_baku`. Contoh: beras basmati Rp55.000/kg menjadi 55 per g.
4. **`available`** = `ketersediaan_observasi_terakhir == "tersedia"`. Status `terbatas` (33) dan kosong (1) ikut menjadi `false`, sehingga informasi "terbatas" hilang. Usulan: tambahkan field opsional `availability`.
5. **Tidak dikirim** (43 penawaran + 1 komposisi):
   - 13 penawaran tanpa harga. **Tidak dikirim sebagai 0**, karena skema AE `ge=0` akan menganggapnya gratis.
   - 30 penawaran dengan harga fallback historis (27 karena harga kosong, 3 karena outlier). Harga lama tidak dikirim sebagai harga terkini.
   - 1 komposisi R009/B056 tanpa jumlah, karena skema AE mewajibkan `quantity > 0`.

---

## 4. Yang **jangan** dilakukan dengan data ini

- Jangan menyebut angka di sini sebagai harga, stok, atau resep Sultaf. Semuanya sintetis.
- Jangan mengubah kunci di `kasus_uji_draft_ASLI.csv` diam-diam. Usulan perubahan dibuat sebagai baris terpisah, seperti TC027-R1.
- Jangan menebak konversi **telur kg → butir** atau **roti pita pak/pcs → lembar**. Supervisor sudah menolak faktor tebakan. Sistem sebaiknya meminta klarifikasi.
- Jangan mengirim harga kosong sebagai 0.
- Jangan melaporkan akurasi intent dari kalimat template sebagai akurasi lapangan.

---

## 5. Kasus uji yang perlu keputusan

| Case | Pesan | Masalah | Usulan |
|---|---|---|---|
| **TC009** | "shawarma ayam 30 porsi tolong hitungin" | Kunci: roti pita 30 `lembar`. Resep: `10 pcs` per 10 porsi. 11 bahan lain cocok | Oktavian/Sultaf konfirmasi apakah 1 pcs = 1 lembar untuk roti pita. Bila ya, faktor dicatat **bersumber** di `config/konversi_khusus.csv`, dan komposisi R009/B056 bisa ikut dikirim |
| **TC027** | "butuh telur 2 kg" | Kunci: 32 butir, berarti 16 butir/kg tanpa sumber | TC027 asli tetap disimpan. Tambahkan **TC027-R1**: `needs_clarification` |

---

## 6. Keputusan yang dibutuhkan dari Oktavian dan tim

1. **Pemetaan intent 7 → 4**, terutama `ubah_porsi`, `tanya_resep`, `cek_ketersediaan`, dan `di_luar_topik` (241 kalimat `perlu_review = True`).
2. **Sumber data `urgent_stockout`**: dilabel ulang dari `cek_ketersediaan`, ditulis baru, atau diminta dari Sultaf?
3. **TC009**: pcs = lembar untuk roti pita?
4. **TC027-R1**: diterima sebagai kasus tambahan?
5. **Tipe ID**: AE menerima ID string (`B001` atau ID integer app), atau app menyediakan UUID? Sampai diputuskan, pakai `id_mapping_kode_ke_uuid.csv`.
6. **Field `availability`** (`tersedia`/`terbatas`/`habis`/`tidak_diketahui`) di `SupplierOffer`: perlu ditambahkan?

Silakan balas di grup atau langsung ke Kemal. Paket akan diperbarui (v0.2) setelah ada keputusan.

---

## 7. Asal-usul dan reprodusibilitas

- Sumber: pipeline DS di `data_science/` branch `ds/kemal-data-audit` (https://github.com/Morxidia/asah_kece/tree/ds/kemal-data-audit/data_science).
- Bangun ulang: `python run_pipeline.py`, lalu `python scripts/build_paket_ai_engineer.py`.
- Hasilnya deterministik: UUID dan isi file selalu sama untuk data yang sama. sha256 setiap file ada di `MANIFEST.json`.
- Dokumen terkait: `handoff/GENAI_OKTAVIAN_HANDOFF.md`, `contracts/KONTRAK_DATA_ANALITIK.md` (v0.2.0, PROPOSED).
