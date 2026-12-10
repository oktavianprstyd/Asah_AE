"""Explicitly load synthetic handoff data for local development only."""

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data_science/handoff/paket_ai_engineer"


def load_demo_context() -> dict:
    context = json.loads((PACKAGE / "05_format_api_ae/generate_context.json").read_text(encoding="utf-8"))
    with (PACKAGE / "05_format_api_ae/id_mapping_kode_ke_uuid.csv").open(encoding="utf-8-sig", newline="") as file:
        mapping = {row["kode_ds"]: row["uuid_ae"] for row in csv.DictReader(file)}
    with (PACKAGE / "01_katalog_resep/katalog_bahan.csv").open(encoding="utf-8-sig", newline="") as file:
        aliases = {mapping[row["id_bahan"]]: [part.strip() for part in row["alias_nama"].split("|") if part.strip()]
                   for row in csv.DictReader(file)}
    for item in context["catalog"]:
        item["aliases"] = aliases.get(item["id_bahan"], [])
    return context
