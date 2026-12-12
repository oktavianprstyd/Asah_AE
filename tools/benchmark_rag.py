"""Compare lexical and semantic hybrid retrieval on the same frozen questions."""

import argparse
import json
import statistics
import time
from pathlib import Path

from ai_service.rag import build_index, retrieve


ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data_science/nlp/rag_challenge.json"


def evaluate(cases, mode):
    start = time.perf_counter()
    chunk_count = build_index(mode)
    build_seconds = time.perf_counter() - start
    rows, latencies = [], []
    for case in cases:
        start = time.perf_counter()
        hits = retrieve(case["question"], metadata_filter=case["filters"], embedding_mode=mode)
        latencies.append((time.perf_counter() - start) * 1000)
        actual = [hit["source_id"] for hit in hits]
        expected = case["expected"]
        rows.append({**case, "retrieved": actual,
                     "rank": actual.index(expected) + 1 if expected in actual else None})
    positive = [row for row in rows if row["expected"] is not None]
    negative = [row for row in rows if row["expected"] is None]
    return {
        "mode": mode, "chunk_count": chunk_count, "build_seconds": round(build_seconds, 2),
        "positive_cases": len(positive), "negative_cases": len(negative),
        "recall_at_1": round(sum(row["rank"] == 1 for row in positive) / len(positive), 3),
        "recall_at_5": round(sum(row["rank"] is not None for row in positive) / len(positive), 3),
        "mrr_at_5": round(sum(1 / row["rank"] for row in positive if row["rank"]) / len(positive), 3),
        "no_source_correct": sum(not row["retrieved"] for row in negative),
        "median_query_ms": round(statistics.median(latencies), 1),
        "warm_median_query_ms": round(statistics.median(latencies[1:]), 1),
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["tfidf", "e5", "both"], default="both")
    parser.add_argument("--out", type=Path, default=ROOT / "docs/rag-semantic-evaluation.json")
    args = parser.parse_args()
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    modes = ("tfidf", "e5") if args.mode == "both" else (args.mode,)
    results = []
    for mode in modes:
        result = evaluate(cases, mode)
        results.append(result)
        print(json.dumps({key: value for key, value in result.items() if key != "cases"}), flush=True)
    args.out.write_text(json.dumps({"dataset": "synthetic challenge v1", "results": results},
                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
