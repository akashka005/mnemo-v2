"""CLI script to run the MNEMO v2 CKE benchmark and baseline comparison suite."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.evaluation.runner import BenchmarkRunner
from app.schemas.evaluation import EvaluationRunRequest


def main() -> None:
    runner = BenchmarkRunner()
    req = EvaluationRunRequest(
        dataset_name="cke_builtin_v1",
        systems=["mnemo_v2", "mnemo_no_cke", "graph_rag", "vector_rag", "overwrite_baseline"],
    )
    report = runner.run(req)
    summary = [
        {
            "system": res.system_name,
            "cke_accuracy": res.metrics.cke_classification_accuracy,
            "stale_fact_error_rate": res.metrics.stale_fact_error_rate,
            "temporal_accuracy": res.metrics.temporal_accuracy,
            "conflict_resolution_accuracy": res.metrics.conflict_resolution_accuracy,
            "provenance_completeness": res.metrics.provenance_completeness,
            "avg_latency_ms": res.metrics.avg_update_latency_ms,
        }
        for res in report.results
    ]
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
