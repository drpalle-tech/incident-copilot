"""Run the golden questions through the real graph and models, then report quality metrics.

python evals/run.py [--min-outcome 0.7]
"""

import argparse
import json
import sys
import uuid
from datetime import date
from pathlib import Path

from copilot.config import get_settings
from copilot.service import create_service


def doc_ids(chunks: list[dict]) -> set[str]:
    return {c["id"].split("#")[0] for c in chunks}


def evaluate(service, cases: list[dict]) -> tuple[dict, list[dict]]:
    rows = []
    for case in cases:
        thread_id = str(uuid.uuid4())
        final = list(service.ask(thread_id, case["question"]))[-1]
        state = service.graph.get_state({"configurable": {"thread_id": thread_id}}).values
        cited = doc_ids(final["sources"])
        expected = set(case["expected"])
        rows.append(
            {
                "question": case["question"],
                "expected_outcome": case["outcome"],
                "outcome": final["outcome"],
                "retrieved": sorted(doc_ids(state.get("documents", []))),
                "cited": sorted(cited),
                "hit": bool(expected & doc_ids(state.get("documents", []))) if expected else None,
                "citation_precision": len(cited & expected) / len(cited) if cited else None,
                "seconds": round(final["ms"] / 1000, 1),
            }
        )

    def mean(values):
        values = [v for v in values if v is not None]
        return round(sum(values) / len(values), 2) if values else 0.0

    times = sorted(r["seconds"] for r in rows)
    metrics = {
        "outcome_accuracy": mean([r["outcome"] == r["expected_outcome"] for r in rows]),
        "retrieval_hit_rate": mean([r["hit"] for r in rows]),
        "citation_precision": mean([r["citation_precision"] for r in rows]),
        "median_seconds": times[len(times) // 2],
    }
    return metrics, rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-outcome", type=float, default=0.0, help="fail below this accuracy")
    args = parser.parse_args()
    settings = get_settings()
    lines = Path(__file__).with_name("golden.jsonl").read_text("utf-8").splitlines()
    metrics, rows = evaluate(create_service(settings), [json.loads(x) for x in lines if x.strip()])

    model = (
        settings.azure_openai_chat_deployment
        if settings.profile == "azure"
        else settings.ollama_chat_model
    )
    report = {
        "date": date.today().isoformat(),
        "profile": settings.profile,
        "model": model,
        "metrics": metrics,
        "cases": rows,
    }
    out = Path(__file__).with_name(f"results-{settings.profile}.json")
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    for r in rows:
        mark = "ok  " if r["outcome"] == r["expected_outcome"] else "FAIL"
        print(f"{mark} {r['outcome']:<12} {r['seconds']:>6}s {r['cited']} {r['question']}")
    if metrics["outcome_accuracy"] < args.min_outcome:
        sys.exit(1)


if __name__ == "__main__":
    main()
