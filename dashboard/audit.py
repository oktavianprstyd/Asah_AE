"""Rubric evidence with remaining work; local evidence is not release sign-off."""
import pandas as pd
import streamlit as st

ROWS = [
 ("MQ-01","Masalah dan tujuan di README","Bukti lokal","README.md","Perbarui narasi final mengikuti alur pengadaan yang disetujui."),
 ("MQ-02","Model memakai data DS","Bukti lokal","data_science/handoff/paket_ai_engineer","Data mitra belum tersedia; handoff masih simulasi."),
 ("MQ-03","Preprocessing","Bukti lokal","tools/evaluate_intent_stack.py","Sastrawi adalah stemming; jangan disebut lemmatisasi."),
 ("MQ-04","Sumber data dan atribusi","Sebagian","docs/DATA_SOURCE_MANIFEST.md","Izin redistribusi direktori supplier dan persetujuan paket DS masih perlu ditutup."),
 ("MQ-05","Generatif API proprietary","Bukti lokal","ai_service/llm.py","Simpan bukti permintaan cloud berhasil pada rilis final."),
 ("MQ-06","Perbandingan minimal dua model","Bukti lokal","docs/intent-stack-evaluation.json","Encoder DistilBERT beku + head terlatih; bukan fine-tuning seluruh encoder."),
 ("MQ-07","Serving FastAPI untuk backend online","Verifikasi rilis","docs/STAGING_API_VERIFICATION.md","Ulangi pada pasangan API/FE terbaru dan simpan request ID."),
 ("SQ-01","Distribusi kelas dan penanganan imbalance","Bukti lokal","docs/intent-stack-evaluation.json","Bandingkan tanpa bobot vs class_weight pada split sama; hasil sintetis."),
 ("SQ-02","Tuning dan dampaknya","Bukti lokal","docs/intent-tuning-report.json","Baseline dipertahankan saat tuning tidak memperbaiki holdout."),
 ("SQ-03","Holdout dan metrik sesuai tugas","Bukti lokal","models/intent/report.json; docs/intent-roc.json","Data uji beku urgent DS harus tetap dipisahkan dari tuning/training."),
 ("SQ-04","Model sentimen dan tampilan web/dashboard","Bukti lokal","dashboard/app.py; docs/sentiment-report.json","Dashboard sekarang mandiri di AE; transfer data nyata masih lemah."),
 ("SQ-05","RAG generation + embedding + vector DB","Verifikasi rilis","docs/rag-semantic-evaluation.json","Pastikan runtime final memakai E5/ChromaDB dan tunjukkan sumber jawaban."),
 ("SQ-06","Minimal empat intent untuk routing","Verifikasi rilis","ai_service/interpret.py; ai_service/intent.py","Buktikan empat alur melalui API/FE terbaru serta batas fallback LLM."),
 ("SQ-07","Prompt terstruktur dan few-shot","Bukti lokal","ai_service/interpret.py; ai_service/models.py","Template Python/Pydantic; LangChain bukan library yang dipakai."),
 ("SQ-08","Minimal 10 penolakan di luar domain","Bukti lokal","docs/guardrail-evaluation.json","Ulangi terhadap alur rilis bila shortcut/router berubah."),
 ("SQ-09","SLM generator lokal","Di luar scope","Keputusan pengguna","Opsional dalam Excel; tidak dikerjakan."),
 ("SQ-10","Kontrak API bersama FS","Sebagian","docs/API_CONTRACT.md; docs/api-contract.json","Catat persetujuan tim dan review PR API/FE pasangan."),
 ("SQ-11","Validasi, timeout, kuota, fallback","Bukti lokal","ai_service/circuit.py; tests/test_llm.py","Uji kegagalan end-to-end pada rilis final."),
 ("SQ-12","Integrasi kanal UMKM","Verifikasi rilis","docs/local-uat-delivery.json","UAT lokal Telegram pernah lulus; perlu bukti pasangan rilis final. Dashboard tidak mengirim Telegram."),
 ("SQ-13","Swagger/OpenAPI dapat dicoba","Verifikasi rilis","docs/api-contract.json","Verifikasi URL, autentikasi, dan contoh request untuk asesor."),
]


def render_audit():
    st.header("Checklist tech stack AE")
    st.caption("Acuan: Excel master plan A26-CS130, sheet 1. Gen AI (Oktavian), 7 Main Quest dan 13 Side Quest.")
    st.info("Status menunjukkan keberadaan bukti di repo. Penerimaan tim, kualitas data lapangan, dan akses rilis diperiksa terpisah. SLM lokal di luar scope sesuai keputusan pengguna.")
    table = pd.DataFrame(ROWS,columns=["Kode","Ketentuan","Status","Bukti repo","Yang perlu diperhatikan"])
    st.dataframe(table,hide_index=True,width="stretch")
    st.download_button("Unduh checklist AE",table.to_csv(index=False),"checklist_ae.csv","text/csv")
