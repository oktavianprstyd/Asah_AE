"""Evaluate the stock forecasting pipeline and write a report artifact.

    python tools/evaluate_forecast.py

The comparison uses the same time-based split for both models. Data is synthetic,
so the numbers demonstrate the pipeline, not Sultaf's real stock behaviour.
"""

import csv
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai_service.forecast import forecast, series, trained  # noqa: E402


HISTORY = ROOT / "data_science/inventory/histori_stok.csv"
OUT = ROOT / "docs/stock-forecast-report.json"


def main() -> None:
    with HISTORY.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    metrics = trained()["metrics"]
    best = trained()["best"]
    result = forecast(limit=10)
    per_material = []
    for material_id, fit in trained()["fits"].items():
        per_material.append({
            "id_bahan": material_id,
            "mae_moving_average": round(fit["mae"]["moving_average"], 2),
            "mae_linear_regression": round(fit["mae"]["linear_regression"], 2),
            "test_size": fit["test_size"],
        })
    per_material.sort(key=lambda item: item["mae_linear_regression"])
    report = {
        "dataset": "histori_stok_synthetic_v1",
        "label_data": "synthetic_demo",
        "caveat": ("120 hari simulasi per bahan, dibuat mundur dari stok saat ini. "
                   "Bukan histori belanja Sultaf; angka hanya membuktikan pipeline berjalan."),
        "summary": {
            "rows": len(rows),
            "materials": len(series()),
            "history_days": len(next(iter(series().values()))["dates"]),
            "models": list(metrics["mae"].keys()),
            "best_model": best,
            "mean_mae": {name: round(value, 2) for name, value in metrics["mae"].items()},
            "mean_rmse": {name: round(value, 2) for name, value in metrics["rmse"].items()},
            "improvement_vs_baseline_pct": round(
                (metrics["mae"]["moving_average"] - metrics["mae"][best])
                / metrics["mae"]["moving_average"] * 100, 1)
            if metrics["mae"]["moving_average"] else 0.0,
        },
        "top_urgent": [
            {"nama_bahan": item["nama_bahan"], "stok_sekarang": item["stok_sekarang"],
             "hari_habis": item["hari_habis"], "rekomendasi_beli": item["rekomendasi_beli"],
             "satuan": item["satuan"]}
            for item in result["items"]
        ],
        "per_material_sample": per_material[:10],
    }
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = report["summary"]
    print(f"Rows: {summary['rows']} | materials: {summary['materials']} | days: {summary['history_days']}")
    print(f"Best model: {summary['best_model']}")
    for name, value in summary["mean_mae"].items():
        print(f"  MAE {name}: {value}")
    print(f"  RMSE {summary['mean_rmse']}")
    print(f"Improvement vs baseline: {summary['improvement_vs_baseline_pct']}%")
    for item in report["top_urgent"][:5]:
        print(f"  {item['nama_bahan']}: habis {item['hari_habis']} hari, beli {item['rekomendasi_beli']} {item['satuan']}")


if __name__ == "__main__":
    main()
