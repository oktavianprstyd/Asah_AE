# Basis pengetahuan RAG (draft lokal)

File Markdown di folder ini diindeks bersama data sintetis DS. Setiap file wajib
memiliki metadata `source_id`, `category`, dan `status` pada blok `---` di awal.
`status: draft` berarti isinya adalah usulan untuk prototipe, **bukan SOP resmi
Sultaf**. Jangan mengubahnya menjadi `approved` tanpa validasi pemilik proses.

Pencarian mendukung filter metadata `source_type`, `category`, dan `status`.
Perubahan file akan memicu rebuild indeks saat proses aplikasi baru membaca
corpus; restart layanan lokal bila file diubah saat server masih berjalan.
