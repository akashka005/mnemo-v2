"""Evaluation metrics computation for CKE and cognitive memory benchmarks (v2.md Section 15)."""

from __future__ import annotations

from typing import Dict, List

from app.schemas.common import CKEState
from app.schemas.evaluation import EvaluationMetrics


def build_confusion_matrix(expected: List[CKEState], predicted: List[CKEState]) -> Dict[str, Dict[str, int]]:
    """Build a 4x4 confusion matrix over CKE states."""
    states = [s.value for s in CKEState]
    matrix: Dict[str, Dict[str, int]] = {row: {col: 0 for col in states} for row in states}
    for exp, pred in zip(expected, predicted):
        matrix[exp.value][pred.value] += 1
    return matrix


def compute_metrics(
    *,
    expected_states: List[CKEState],
    predicted_states: List[CKEState],
    stale_errors: int,
    temporal_checks_passed: int,
    temporal_checks_total: int,
    conflict_correct: int,
    conflict_total: int,
    provenance_completeness: float,
    reversal_success_rate: float,
    latencies_ms: List[float],
    total_tokens: int = 0,
) -> EvaluationMetrics:
    """Compute core and operational metrics from benchmark run outcomes."""
    total = max(1, len(expected_states))
    correct = sum(1 for e, p in zip(expected_states, predicted_states) if e == p)
    cke_acc = round(correct / total, 4)

    per_state: Dict[str, float] = {}
    for state in CKEState:
        idxs = [i for i, e in enumerate(expected_states) if e == state]
        if idxs:
            s_correct = sum(1 for i in idxs if predicted_states[i] == state)
            per_state[state.value] = round(s_correct / len(idxs), 4)
        else:
            per_state[state.value] = 1.0

    stale_rate = round(stale_errors / total, 4)
    temporal_acc = round(temporal_checks_passed / max(1, temporal_checks_total), 4)
    conflict_acc = round(conflict_correct / max(1, conflict_total), 4)
    consistency = round(max(0.0, 1.0 - stale_rate) * 0.5 + cke_acc * 0.5, 4)
    answer_acc = round(0.4 * cke_acc + 0.3 * temporal_acc + 0.3 * (1.0 - stale_rate), 4)
    avg_latency = round(sum(latencies_ms) / max(1, len(latencies_ms)), 3)

    return EvaluationMetrics(
        answer_accuracy=answer_acc,
        cke_classification_accuracy=cke_acc,
        stale_fact_error_rate=stale_rate,
        temporal_accuracy=temporal_acc,
        conflict_resolution_accuracy=conflict_acc,
        memory_consistency=consistency,
        provenance_completeness=round(provenance_completeness, 4),
        reversal_success_rate=round(reversal_success_rate, 4),
        avg_update_latency_ms=avg_latency,
        total_tokens=total_tokens,
        per_state_accuracy=per_state,
    )
