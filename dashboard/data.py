"""Read local evidence and make optional service calls exclusively on the server."""
import json
import math
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BUNDLE = Path(__file__).resolve().parent / "data/ae_models.json"
ALLOWED = {"sentiment/analyze", "intent/route", "stock/forecast", "procurement/generate"}


def load_bundle():
    value = json.loads(BUNDLE.read_text(encoding="utf-8"))
    if value.get("schema_version") != "1.0" or not isinstance(value.get("reviews"), list):
        raise ValueError("Paket hasil model AE tidak didukung.")
    for key in ("suppliers", "reports", "forecast_evaluation", "procurement_context", "forecast_snapshot"):
        if key not in value:
            raise ValueError("Paket hasil model AE tidak lengkap.")
    return value


def _request(url, headers, payload=None, timeout=25):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("Alamat layanan server belum sesuai.")
    request = urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(), headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        messages = {401: "Autentikasi layanan belum sesuai.", 429: "Batas permintaan AI tercapai; coba lagi nanti.",
                    503: "Layanan atau model belum tersedia.", 504: "Layanan AI melewati batas waktu."}
        raise ValueError(messages.get(error.code, "Permintaan belum bisa diproses. Status HTTP " + str(error.code))) from None
    except (OSError, ValueError):
        raise ValueError("Layanan sedang tidak tersedia atau respons belum sesuai. Coba lagi nanti.") from None
    if not isinstance(result, dict):
        raise ValueError("Respons layanan bukan objek yang didukung.")
    return result


def call_service(path, payload, timeout=25):
    if os.getenv("AE_DASHBOARD_MODE", "public") != "local":
        raise ValueError("Mode publik hanya menampilkan snapshot; panggilan model dinonaktifkan.")
    if path not in ALLOWED:
        raise ValueError("Endpoint ini tidak tersedia di dashboard.")
    base = os.getenv("AE_DASHBOARD_SERVICE_URL", "").strip().rstrip("/")
    token = os.getenv("AE_DASHBOARD_SERVICE_TOKEN", "").strip()
    if not base or not token:
        raise ValueError("Layanan analisis langsung belum dikonfigurasi di server dashboard.")
    return _request(base + "/api/v1/" + path, {"Content-Type": "application/json", "X-Service-Token": token}, payload, timeout)


def predict_review(text):
    value = call_service("sentiment/analyze", {"message": text}, timeout=12)
    confidence = value.get("confidence")
    if value.get("label") not in {"positive", "negative"} or not isinstance(confidence, (float, int)) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
        raise ValueError("Respons analisis AE tidak valid.")
    return value


def load_live_suppliers():
    if os.getenv("AE_DASHBOARD_MODE", "public") != "local":
        raise ValueError("Profil database hanya tersedia di mode lokal.")
    base = os.getenv("AE_DASHBOARD_API_URL", "").strip().rstrip("/")
    key = os.getenv("AE_DASHBOARD_AI_KEY", "").strip()
    if not base or not key:
        raise ValueError("Endpoint toko AI belum dikonfigurasi di server dashboard.")
    results = []
    for offset in range(0, 1000, 100):
        value = _request(base + f"/api/ai/toko?limit=100&offset={offset}", {"X-API-Key": key})
        items = value.get("items")
        if not isinstance(items, list):
            raise ValueError("Respons profil toko belum sesuai kontrak API.")
        results.extend(items)
        if len(items) < 100:
            return results
    raise ValueError("Jumlah profil melebihi batas dashboard; persempit data pada layanan API.")
