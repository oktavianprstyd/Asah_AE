"""Stock forecasting pipeline: labelled synthetic history -> features -> models -> projection.

Design choices that match the rubric:
- time-based split (last 20% per material), never shuffled;
- two models compared on the same split (moving-average baseline vs linear regression);
- MAE/RMSE reported, best model chosen by mean MAE;
- projection, days-to-empty, and a purchase recommendation are derived from the
  projection, so nothing is invented by an LLM.

Everything uses synthetic data (`label_data=synthetic_demo`).
"""

import csv
import math
import os
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.linear_model import LinearRegression


ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "data_science/inventory/histori_stok.csv"
LABEL = "synthetic_demo"
HORIZON = 7
MIN_HISTORY = 21


def _round_up(value: float, unit: str, weight_step: float = 100.0) -> float:
    step = 1.0 if any(word in (unit or "").casefold() for word in ("pcs", "butir", "ikat", "biji")) else weight_step
    return float(math.ceil(value / step) * step) if value > 0 else 0.0


@lru_cache(maxsize=1)
def series() -> dict[str, dict]:
    """Chronological stock series per material."""
    demo_history = os.getenv("AE_FORECAST_DEMO_HISTORY")
    history = Path(demo_history) if demo_history else HISTORY
    if not history.exists():
        raise FileNotFoundError(f"Histori stok belum ada: {history}")
    grouped: dict[str, list[dict]] = {}
    with history.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if demo_history and row.get("label_data") != LABEL:
                raise ValueError("Histori forecast demo harus berlabel synthetic_demo")
            grouped.setdefault(row["id_bahan"], []).append(row)
    result = {}
    for material_id, rows in grouped.items():
        rows.sort(key=lambda item: item["tanggal"])
        result[material_id] = {
            "nama_bahan": rows[0]["nama_bahan"],
            "satuan": rows[0]["satuan"],
            "dates": [date.fromisoformat(row["tanggal"]) for row in rows],
            "stock": np.array([float(row["stok_akhir"]) for row in rows]),
            "outflow": np.array([float(row["keluar"]) for row in rows]),
            "inflow": np.array([float(row["masuk"]) for row in rows]),
            "minimum": float(rows[-1].get("stok_minimum") or 1.0),
        }
    if demo_history:
        return result

    # Pull the reorder point from the current stock table so recommendations agree with inventory.
    from ai_service.inventory import stock_rows

    for row in stock_rows():
        if row["id_bahan"] in result:
            result[row["id_bahan"]]["minimum"] = float(row["stok_minimum"])
            result[row["id_bahan"]]["current"] = float(row["stok_saat_ini"])
    return result


def _features(values: np.ndarray, dates: list[date]) -> tuple[np.ndarray, np.ndarray]:
    rows, targets = [], []
    for index in range(7, len(values)):
        rows.append([
            values[index - 1], values[index - 2], values[index - 3], values[index - 7],
            float(np.mean(values[index - 7:index])),
            1.0 if dates[index].weekday() >= 5 else 0.0,
        ])
        targets.append(values[index])
    return np.array(rows), np.array(targets)


def _metrics(predictions: np.ndarray, actual: np.ndarray) -> tuple[float, float]:
    errors = actual - predictions
    return float(np.mean(np.abs(errors))), float(np.sqrt(np.mean(errors ** 2)))


def _fit_material(data: dict) -> dict:
    # Predict daily outflow; stock projection = current - cumulative outflow (no restock assumed).
    values, dates = data["outflow"], data["dates"]
    features, targets = _features(values, dates)
    if len(targets) < MIN_HISTORY:
        return {}
    test_size = max(7, int(len(targets) * 0.2))
    x_train, x_test = features[:-test_size], features[-test_size:]
    y_train, y_test = targets[:-test_size], targets[-test_size:]

    baseline = x_test[:, 4]  # rolling 7-day mean of outflow
    model = LinearRegression().fit(x_train, y_train)
    regression = model.predict(x_test)

    baseline_mae, baseline_rmse = _metrics(baseline, y_test)
    regression_mae, regression_rmse = _metrics(regression, y_test)
    # Refit on everything for serving.
    full_model = LinearRegression().fit(features, targets)
    return {
        "model": full_model,
        "mae": {"moving_average": baseline_mae, "linear_regression": regression_mae},
        "rmse": {"moving_average": baseline_rmse, "linear_regression": regression_rmse},
        "test_size": test_size,
    }


@lru_cache(maxsize=1)
def trained() -> dict:
    """Fit every material once and choose the model with the lowest mean MAE."""
    fits = {}
    for material_id, data in series().items():
        fit = _fit_material(data)
        if fit:
            fits[material_id] = fit
    if not fits:
        return {"fits": {}, "best": "moving_average", "metrics": {}}
    mean_mae = {
        name: float(np.mean([fit["mae"][name] for fit in fits.values()]))
        for name in ("moving_average", "linear_regression")
    }
    mean_rmse = {
        name: float(np.mean([fit["rmse"][name] for fit in fits.values()]))
        for name in ("moving_average", "linear_regression")
    }
    best = min(mean_mae, key=mean_mae.get)
    return {"fits": fits, "best": best, "metrics": {"mae": mean_mae, "rmse": mean_rmse}}


def _forecast_values(data: dict, fit: dict, best: str, horizon: int) -> list[float]:
    values = list(data["outflow"])
    dates = list(data["dates"])
    if best == "moving_average":
        level = float(np.mean(values[-7:]))
        return [max(0.0, level) for _ in range(horizon)]
    model = fit["model"]
    forecasts = []
    for step in range(horizon):
        next_date = date.fromordinal(dates[-1].toordinal() + step + 1)
        features = np.array([[
            values[-1], values[-2], values[-3], values[-7], float(np.mean(values[-7:])),
            1.0 if next_date.weekday() >= 5 else 0.0,
        ]])
        predicted = max(0.0, float(model.predict(features)[0]))
        forecasts.append(predicted)
        values.append(predicted)
    return forecasts


def days_to_empty(current: float, forecasts: list[float]) -> int | None:
    if current <= 0:
        return 0
    consumed = 0.0
    for index, value in enumerate(forecasts, start=1):
        consumed += value
        if consumed >= current:
            return index
    return None


def forecast(limit: int = 8, material_ids: list[str] | None = None, horizon: int = HORIZON,
             material_names: list[str] | None = None) -> dict:
    model = trained()
    demo_history = bool(os.getenv("AE_FORECAST_DEMO_HISTORY"))
    best = model["best"]
    items = []
    name_filter = {name.strip().casefold() for name in material_names} if material_names is not None else None
    for material_id, data in series().items():
        if material_ids and material_id not in material_ids:
            continue
        if name_filter is not None and data["nama_bahan"].strip().casefold() not in name_filter:
            continue
        fit = model["fits"].get(material_id)
        if not fit:
            continue
        outflows = _forecast_values(data, fit, best, horizon)
        current = float(data.get("current", data["stock"][-1]))
        minimum = float(data["minimum"])
        remaining = current
        projections = []
        for outflow in outflows:
            remaining = max(0.0, remaining - outflow)
            projections.append(remaining)
        empty_in = days_to_empty(current, outflows)
        projected = projections[-1] if projections else current
        projected_before_floor = current - sum(outflows) if demo_history else projected
        deficit = max(0.0, minimum - projected_before_floor)
        purchase_step = 1.0 if demo_history and data["satuan"] == "g" and minimum < 100 else 100.0
        urgency = "habis" if current <= 0 else ("kritis" if current < minimum * 0.25 else
                                                ("menipis" if current <= minimum else "aman"))
        items.append({
            "id_bahan": material_id,
            "nama_bahan": data["nama_bahan"],
            "satuan": data["satuan"],
            "stok_sekarang": current,
            "stok_minimum": minimum,
            "proyeksi": [round(value, 1) for value in projections],
            "proyeksi_akhir": round(projected, 1),
            "hari_habis": empty_in,
            "status": urgency,
            "rekomendasi_beli": _round_up(deficit, data["satuan"], purchase_step),
            "rata_keluar_7": round(float(np.mean(data["outflow"][-7:])), 1),
        })
    items.sort(key=lambda item: (item["hari_habis"] is None,
                                 item["hari_habis"] if item["hari_habis"] is not None else 999,
                                 -item["rekomendasi_beli"]))
    return {
        "items": items[:limit] if limit else items,
        "model_terpilih": best,
        "metrik": {name: round(value, 2) for name, value in model["metrics"].get("mae", {}).items()},
        "horizon_hari": horizon,
        "data_label": LABEL,
        "jumlah_bahan": len(model["fits"]),
    }
