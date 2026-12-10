# Workflow AE Sultaf

- Baca [status proyek](docs/PROJECT_STATUS.md), [kontrak API](docs/API_CONTRACT.md), dan berkas terkait sebelum mengubah kode. Periksa perubahan Git yang sudah ada.
- Web memanggil AE melalui backend. Simpan token layanan dan kunci provider di environment server. Backend memegang autentikasi, data aktual, serta aksi bisnis.
- AE membuat draft dan jawaban bersumber. Hitung jumlah dan biaya dari data terstruktur, dan minta klarifikasi untuk varian atau satuan yang ambigu.
- Pertahankan label data sintetis dan SOP draft. Sinkronkan perubahan API dengan contoh, OpenAPI, dokumentasi, dan tim Full Stack.
- Untuk perubahan API atau chat: jalankan `python -m unittest discover -q` dan `git diff --check`. Untuk retrieval atau procurement, jalankan evaluator terkait dari akar repo.
- Laporkan file dan hasil verifikasi. Tunggulah permintaan yang jelas sebelum commit, push, atau deploy.
