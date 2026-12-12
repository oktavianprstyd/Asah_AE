"""Offline evaluation against the synthetic DS handoff; never calls Gemini."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from ai_service.logic import build_draft
from ai_service.demo_data import load_demo_context
from ai_service.models import GenerateRequest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data_science/handoff/paket_ai_engineer"


def evaluate():
    context = load_demo_context()
    mapping = {}
    with (PACKAGE / "05_format_api_ae/id_mapping_kode_ke_uuid.csv").open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            mapping[row["uuid_ae"]] = row["kode_ds"]
    cases = defaultdict(list)
    with (PACKAGE / "04_evaluasi/kasus_uji_draft_ASLI.csv").open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            cases[row["case_id"]].append(row)

    results = []
    for case_id, rows in sorted(cases.items()):
        request = GenerateRequest.model_validate({"message": rows[0]["pesan_koki"], **context})
        response = build_draft(request)
        status = rows[0]["expected_status"]
        expected = {
            (row["expected_id_bahan"], row["expected_satuan"]): float(row["expected_jumlah"])
            for row in rows if row["expected_status"] in {"OK", "TIDAK_ADA_SUPPLIER"} and row["expected_jumlah"]
        }
        actual = {(mapping.get(str(item.id_bahan), "UNKNOWN"), item.unit): item.quantity for item in response.draft_items}
        disputed = case_id in {"TC009", "TC016", "TC020", "TC027"}
        if status in {"OK", "TIDAK_ADA_SUPPLIER"}:
            matched = {key for key in expected.keys() & actual.keys() if abs(expected[key] - (actual[key] or 0)) < 0.0001}
            passed = expected == actual and response.outcome == "draft_ready"
            if status == "TIDAK_ADA_SUPPLIER":
                passed = passed and response.total_estimated_cost_idr is None and all(
                    item.id_toko is None and item.estimated_cost_idr is None for item in response.draft_items
                )
        else:
            matched = set()
            passed = response.outcome == "needs_clarification"
        results.append({"case_id": case_id, "message": rows[0]["pesan_koki"], "expected_status": status,
                        "outcome": response.outcome, "passed": passed, "disputed": disputed,
                        "matched_items": len(matched), "expected_items": len(expected), "actual_items": len(actual),
                        "missing_or_wrong": sorted(f"{key[0]}:{key[1]}={value}" for key, value in expected.items() if key not in matched),
                        "unexpected": sorted(f"{key[0]}:{key[1]}={value}" for key, value in actual.items() if key not in expected),
                        "reason": response.assistant_message if not passed else ""})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "docs/sprint1-evaluation.json")
    args = parser.parse_args()
    results = evaluate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    scored = [row for row in results if not row["disputed"]]
    print(f"Scored: {sum(row['passed'] for row in scored)}/{len(scored)} passed; disputed: TC009, TC016, TC020, TC027")
    print("Failed:", ", ".join(row["case_id"] for row in scored if not row["passed"]))
