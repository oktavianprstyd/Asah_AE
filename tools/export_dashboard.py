"""Export dashboard evidence using only this AE checkout; no DS repo or network."""
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def export(output=None):
    from ai_service import aspects, forecast, sentiment
    from ai_service.demo_data import load_demo_context

    def read(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    def rows(path):
        with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    source = "data_science/supplier_jogja/review_aspects.csv"
    reviews = rows(source)
    for review in reviews:
        review["prediction"] = sentiment.analyze(review["teks_anotasi"])
        review["aspect_prediction"] = [k for k, v in aspects.analyze(review["teks_anotasi"]).items() if v["mentions"] > 0]
    history = ROOT / "dashboard/data/demo_forecast_history.csv"
    previous = os.environ.get("AE_FORECAST_DEMO_HISTORY")
    try:
        os.environ["AE_FORECAST_DEMO_HISTORY"] = str(history)
        forecast.series.cache_clear()
        forecast.trained.cache_clear()
        fit = forecast.trained()
        series = forecast.series()
        prediction = forecast.forecast(limit=100)
        evaluation = {
            "data_label": "synthetic_demo", "materials": len(series),
            "history_days": len(next(iter(series.values()))["dates"]),
            "history_end": max(max(x["dates"]) for x in series.values()).isoformat(),
            "selected_model": fit["best"], "metrics": fit["metrics"],
            "protocol": "Last 20% per material; model selected on the same holdout. Exploratory synthetic evaluation.",
        }
    finally:
        if previous is None:
            os.environ.pop("AE_FORECAST_DEMO_HISTORY", None)
        else:
            os.environ["AE_FORECAST_DEMO_HISTORY"] = previous
        forecast.series.cache_clear()
        forecast.trained.cache_clear()
    reports = {
        "sentiment": "docs/sentiment-report.json", "intent": "docs/intent-stack-evaluation.json",
        "rag": "docs/rag-semantic-local-evaluation.json", "fnb": "docs/fnb-nlp-evaluation.json",
        "guardrails": "docs/guardrail-evaluation.json", "tuning": "docs/intent-tuning-report.json",
    }
    paths = [source, "data_science/supplier_jogja/suppliers.csv", "dashboard/data/demo_forecast_history.csv",
             "models/intent/split.csv", "models/sentiment/sentiment.joblib", *reports.values()]
    bundle = {
        "schema_version": "1.0", "generated_at": datetime.now(timezone.utc).isoformat(),
        "origin": "Asah_AE; tools.export_dashboard; no runtime dependency on DS checkout",
        "report_note": "Stored model/RAG reports are prior local evaluations; dashboard export does not rerun benchmarks.",
        "review_data_label": "public_source_manual_paraphrases",
        "prediction_model_training_data": "synthetic_demo",
        "source_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths},
        "sentiment_model_sha256": hashlib.sha256(sentiment.MODEL.read_bytes()).hexdigest(),
        "suppliers": rows("data_science/supplier_jogja/suppliers.csv"), "reviews": reviews,
        "reports": {name: read(path) for name, path in reports.items()},
        "forecast_evaluation": evaluation, "forecast_snapshot": prediction,
        "procurement_context": load_demo_context(),
    }
    target = Path(output) if output else ROOT / "dashboard/data/ae_models.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


if __name__ == "__main__":
    print(export())
