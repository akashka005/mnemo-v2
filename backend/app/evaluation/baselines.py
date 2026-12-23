"""Baseline memory architectures for empirical comparison against MNEMO v2 (v2.md Section 14)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.core.cke_engine import CKEEngine
from app.schemas.common import CKEState
from app.schemas.evaluation import AblationConfig
from app.schemas.fact import FactCandidate, FactRecord
from app.schemas.source import SourceRecord


@dataclass
class BaselinePrediction:
    """Single-case prediction from a baseline or MNEMO system."""

    predicted_state: CKEState
    stale_fact_left_active: bool
    temporal_preserved: bool
    provenance_recorded: bool


def evaluate_case_for_system(
    system_name: str,
    *,
    existing_fact: Optional[FactRecord],
    candidate: FactCandidate,
    incoming_source: SourceRecord,
    expected_state: CKEState,
    cke_engine: CKEEngine,
    ablation: AblationConfig,
) -> BaselinePrediction:
    """Run a single CKE benchmark case under the specified architecture."""
    existing_list = [existing_fact] if existing_fact is not None else []

    if system_name == "vector_rag":
        # Append-only vector store: always treats every incoming fact as NOVEL
        stale = expected_state == CKEState.SUPERSEDING
        return BaselinePrediction(
            predicted_state=CKEState.NOVEL,
            stale_fact_left_active=stale,
            temporal_preserved=False,
            provenance_recorded=False,
        )

    if system_name == "graph_rag":
        # Non-CKE knowledge graph: appends novel facts, reinforces exact matches, appends conflicts
        if existing_fact is None:
            pred = CKEState.NOVEL
        elif existing_fact.object.strip().lower() == candidate.object.strip().lower():
            pred = CKEState.REINFORCING
        else:
            pred = CKEState.NOVEL
        return BaselinePrediction(
            predicted_state=pred,
            stale_fact_left_active=(expected_state == CKEState.SUPERSEDING),
            temporal_preserved=False,
            provenance_recorded=True,
        )

    if system_name == "overwrite_baseline":
        # Naive overwrite memory: replaces any existing fact on contradiction regardless of evidence
        if existing_fact is None:
            pred = CKEState.NOVEL
        elif existing_fact.object.strip().lower() == candidate.object.strip().lower():
            pred = CKEState.REINFORCING
        else:
            pred = CKEState.SUPERSEDING
        return BaselinePrediction(
            predicted_state=pred,
            stale_fact_left_active=False,
            temporal_preserved=False,
            provenance_recorded=False,
        )

    if system_name == "mnemo_no_cke":
        no_cke_ablation = ablation.model_copy(update={"enable_cke": False})
        out = cke_engine.evaluate(
            candidate,
            incoming_source,
            existing_list,
            ablation=no_cke_ablation,
        )
        return BaselinePrediction(
            predicted_state=out.decision.selected_state,
            stale_fact_left_active=(expected_state == CKEState.SUPERSEDING),
            temporal_preserved=no_cke_ablation.enable_temporal,
            provenance_recorded=no_cke_ablation.enable_provenance,
        )

    # Default: full MNEMO v2 with CKE engine + requested ablation config
    out = cke_engine.evaluate(
        candidate,
        incoming_source,
        existing_list,
        ablation=ablation,
    )
    pred = out.decision.selected_state
    stale = expected_state == CKEState.SUPERSEDING and pred != CKEState.SUPERSEDING
    return BaselinePrediction(
        predicted_state=pred,
        stale_fact_left_active=stale,
        temporal_preserved=ablation.enable_temporal,
        provenance_recorded=ablation.enable_provenance,
    )
