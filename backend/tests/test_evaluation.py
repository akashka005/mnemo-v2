"""Tests for the CKE evaluation harness, baseline comparisons, and ablation runner."""

from __future__ import annotations

from app.evaluation.runner import BenchmarkRunner
from app.schemas.evaluation import AblationConfig, EvaluationRunRequest


def test_benchmark_runner_mnemo_outperforms_naive_baselines() -> None:
    runner = BenchmarkRunner()
    report = runner.run(
        EvaluationRunRequest(
            dataset_name="cke_builtin_v1",
            systems=["mnemo_v2", "mnemo_no_cke", "vector_rag", "overwrite_baseline"],
        )
    )
    by_name = {res.system_name: res for res in report.results}

    mnemo = by_name["mnemo_v2"]
    vector = by_name["vector_rag"]
    overwrite = by_name["overwrite_baseline"]
    no_cke = by_name["mnemo_no_cke"]

    assert mnemo.metrics.cke_classification_accuracy == 1.0
    assert mnemo.metrics.stale_fact_error_rate == 0.0
    assert mnemo.metrics.cke_classification_accuracy > vector.metrics.cke_classification_accuracy
    assert mnemo.metrics.cke_classification_accuracy > overwrite.metrics.cke_classification_accuracy
    assert mnemo.metrics.cke_classification_accuracy > no_cke.metrics.cke_classification_accuracy
    assert mnemo.metrics.conflict_resolution_accuracy > overwrite.metrics.conflict_resolution_accuracy


def test_ablation_disabling_quarantine_reduces_conflict_accuracy() -> None:
    runner = BenchmarkRunner()
    report = runner.run(
        EvaluationRunRequest(
            dataset_name="cke_builtin_v1",
            systems=["mnemo_v2"],
            ablation=AblationConfig(enable_quarantine=False),
        )
    )
    result = report.results[0]
    assert result.metrics.conflict_resolution_accuracy == 0.0
