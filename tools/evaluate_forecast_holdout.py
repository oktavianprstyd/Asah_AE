"""Benchmark seven-day usage forecasts on the final 30 days of simulated data."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import LinearRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai_service.forecast import HORIZON, LABEL, _features, series

HOLDOUT_DAYS = 30
BASELINE = "moving_average"


def metrics(actual, predicted):
    error = np.asarray(predicted) - actual
    absolute = np.abs(error)
    nonzero = actual > 0
    return {
        "mae": round(float(absolute.mean()), 4),
        "rmse": round(float(np.sqrt(np.mean(error ** 2))), 4),
        "mape_percent": round(float(100 * np.mean(absolute[nonzero] / actual[nonzero])), 4)
        if nonzero.any() else None,
        "wape_percent": round(float(100 * absolute.sum() / actual.sum()), 4)
        if actual.sum() > 0 else None,
    }


def evaluate():
    results = []
    observations = {}
    sample = None
    for material_id, data in sorted(series().items()):
        values, dates = data["outflow"], data["dates"]
        split = len(values) - HOLDOUT_DAYS
        if split <= 7 or any((b - a).days != 1 for a, b in zip(dates, dates[1:])):
            raise ValueError(f"{material_id}: butuh histori harian lengkap untuk holdout")
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError(f"{material_id}: nilai pemakaian tidak valid")
        x_train, y_train = _features(values[:split], dates[:split])
        models = {
            "linear_regression": LinearRegression().fit(x_train, y_train),
            "gradient_boosting": GradientBoostingRegressor(
                n_estimators=60, max_depth=2, random_state=42,
            ).fit(x_train, y_train),
        }
        actual, predictions = [], {name: [] for name in (BASELINE, *models)}
        for origin in range(split, len(values) - HORIZON + 1):
            actual.extend(values[origin:origin + HORIZON])
            episode = {BASELINE: [float(values[origin - 7:origin].mean())] * HORIZON}
            for name, model in models.items():
                lag = list(values[origin - 7:origin])
                for day in dates[origin:origin + HORIZON]:
                    features = [[lag[-1], lag[-2], lag[-3], lag[-7],
                                 float(np.mean(lag[-7:])), float(day.weekday() >= 5)]]
                    lag.append(max(0.0, float(model.predict(features)[0])))
                episode[name] = lag[-HORIZON:]
            for name, predicted in episode.items():
                predictions[name].extend(predicted)
            if sample is None:
                sample = {
                    "id_bahan": material_id, "nama_bahan": data["nama_bahan"],
                    "satuan": data["satuan"],
                    "dates": [day.isoformat() for day in dates[origin:origin + HORIZON]],
                    "actual": values[origin:origin + HORIZON].tolist(),
                    "predictions": {name: np.round(items, 4).tolist() for name, items in episode.items()},
                }
        actual = np.asarray(actual)
        unit = data["satuan"]
        pooled = observations.setdefault(unit, {"actual": [], **{name: [] for name in predictions}})
        pooled["actual"].extend(actual)
        for name, predicted in predictions.items():
            pooled[name].extend(predicted)
        results.append({
            "id_bahan": material_id, "nama_bahan": data["nama_bahan"], "satuan": unit,
            "train_end": dates[split - 1].isoformat(),
            "holdout_start": dates[split].isoformat(), "holdout_end": dates[-1].isoformat(),
            "predictions_per_model": len(actual),
            "metrics": {name: metrics(actual, predicted) for name, predicted in predictions.items()},
        })
    model_names = list(results[0]["metrics"])
    return {
        "data_label": LABEL, "holdout_days": HOLDOUT_DAYS, "horizon_days": HORIZON,
        "origins_per_material": HOLDOUT_DAYS - HORIZON + 1,
        "stock_movement": "keluar",
        "protocol": "Fit before holdout. At each origin use only prior observations and forecast recursively.",
        "material_count": len(results),
        "by_unit": {
            unit: {name: metrics(np.asarray(pool["actual"]), pool[name]) for name in model_names}
            for unit, pool in sorted(observations.items())
        },
        "macro_wape_percent": {
            name: {
                "wape_percent": round(float(np.mean(scores)), 4) if scores else None,
                "material_count": len(scores),
            }
            for name in model_names
            for scores in [[item["metrics"][name]["wape_percent"] for item in results
                            if item["metrics"][name]["wape_percent"] is not None]]
        },
        "sample": sample,
        "materials": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/ds-forecast-holdout.json")
    args = parser.parse_args()
    report = evaluate()
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(report["macro_wape_percent"])


if __name__ == "__main__":
    main()
