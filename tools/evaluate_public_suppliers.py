"""Run fixed public supplier scenarios against the AE endpoint used for web knowledge."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_service.main import app


CASES = [
    ("daging kambing yang segar", {}, {"JOG-01", "JOG-02", "JOG-13", "JOG-14", "JOG-15"}, None),
    ("daging kambing di Bantul yang bisa antar 4,5 kg", {}, {"JOG-02", "JOG-13"}, None),
    ("daging kambing di Sleman", {}, {"JOG-15"}, "JOG-15"),
    ("beli kambing hidup di Bantul", {}, {"JOG-04", "JOG-13"}, None),
    ("beras basmati di Kota Yogyakarta", {}, {"JOG-05", "JOG-12"}, None),
    ("rempah lokal di Sleman", {}, {"JOG-07", "JOG-16"}, None),
    ("rating Sayur Pawon Jogja", {}, {"JOG-01"}, "JOG-01"),
    ("rating Toko Hamidah", {}, {"JOG-05"}, "JOG-05"),
    ("Toko Hamidah", {"id_toko": "JOG-02"}, set(), None),
    ("daging kambing", {"id_toko": "JOG-03"}, set(), None),
    ("beras basmati", {"region": "Mlati"}, set(), None),
    ("kapulaga hijau", {}, set(), None),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["tfidf", "e5", "both"], default="tfidf")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    modes = ("tfidf", "e5") if args.mode == "both" else (args.mode,)
    client = TestClient(app)
    results = []
    for mode in modes:
        with patch.dict("os.environ", {"AE_RAG_EMBEDDING_MODE": mode,
                                       "GENAI_SERVICE_TOKEN": "local-scenario-only",
                                       "GENAI_RATE_LIMIT_PER_MINUTE": "1000"}):
            for query, filters, allowed, required in CASES:
                response = client.post("/api/v1/assistant/knowledge", headers={"X-Service-Token": "local-scenario-only"},
                                       json={"message": query, "source_type": "supplier", **filters})
                payload = response.json()
                sources = payload.get("sources", [])
                ids = [source["source_id"].removeprefix("supplier-public:") for source in sources]
                evidence = (
                    bool(ids) and set(ids) <= allowed and (required is None or required in ids)
                    and payload.get("data_label") == "public_directory"
                    and all(source.get("url", "").startswith("https://") for source in sources)
                ) if allowed else not ids and payload.get("generation_mode") == "no_source"
                results.append({"mode": mode, "query": query, "filters": filters,
                                "allowed_ids": sorted(allowed), "required_id": required,
                                "returned_ids": ids, "status_code": response.status_code,
                                "passed": response.status_code == 200 and evidence})
    for mode in modes:
        print(mode, sum(case["passed"] for case in results if case["mode"] == mode), "/", len(CASES))
    if args.out:
        args.out.write_text(json.dumps({"scope": "local FastAPI endpoint; no live web or LLM",
                                        "cases": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if any(not case["passed"] for case in results):
        raise SystemExit([case for case in results if not case["passed"]])


if __name__ == "__main__":
    main()
