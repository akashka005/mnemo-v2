"""Independence-aware confidence and evidence strength management (v2.md Section 5.6).

Key design guarantees:
1. Repeating the same source or same independence group does NOT artificially inflate confidence.
2. Independent supporting evidence increases confidence asymptotically (Noisy-OR style).
3. Authoritative sources carry higher weight than casual or unverified sources.
4. Contradictory evidence reduces confidence appropriately.
5. Temporally outdated evidence is discounted relative to fresh evidence.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from app.core.temporal import ensure_utc
from app.schemas.common import utc_now
from app.schemas.fact import FactRecord
from app.schemas.source import SourceRecord


def compute_evidence_strength(
    source: SourceRecord,
    *,
    extraction_confidence: float = 0.8,
    reference_time: Optional[datetime] = None,
) -> float:
    """Compute effective evidence strength in [0.05, 1.0] for an incoming source + extraction."""
    base = 0.65 * source.reliability_score + 0.35 * extraction_confidence
    if source.is_authoritative:
        base = min(1.0, base + 0.15)

    # Mild temporal decay for very old published sources (half-life ~10 years)
    if source.published_at is not None:
        now = ensure_utc(reference_time) if reference_time else utc_now()
        age_days = max(0.0, (now - ensure_utc(source.published_at)).total_seconds() / 86400.0)
        decay = math.exp(-age_days / 3650.0)
        # Keep decay bounded so historical primary sources still carry substantial weight
        base *= 0.85 + 0.15 * decay

    return round(max(0.05, min(1.0, base)), 4)


def is_independent_evidence(existing_fact: FactRecord, incoming_source: SourceRecord) -> bool:
    """Return True only if the incoming source is neither the same source nor in an existing independence group."""
    if incoming_source.source_id in existing_fact.source_ids:
        return False
    group = (incoming_source.independence_group or "").strip().lower()
    existing_groups = {(g or "").strip().lower() for g in existing_fact.independence_groups}
    if group and group != "default" and group in existing_groups:
        return False
    return True


def reinforce_confidence(
    existing_confidence: float,
    incoming_evidence_strength: float,
    *,
    is_independent: bool,
    is_authoritative: bool = False,
) -> float:
    """Update confidence when incoming evidence agrees with an existing fact.

    - Duplicate / non-independent source: returns existing confidence unchanged (unless
      upgraded by an authoritative confirmation, capped to a tiny delta).
    - Independent source: Noisy-OR Bayesian-style combination that approaches 0.99 asymptotically.
    """
    if not is_independent:
        if is_authoritative and existing_confidence < 0.9:
            return round(min(0.95, existing_confidence + 0.02), 4)
        return round(existing_confidence, 4)

    # Independent reinforcement: 1 - (1 - c_old) * (1 - alpha * e_new)
    alpha = 0.55 if is_authoritative else 0.38
    updated = 1.0 - (1.0 - existing_confidence) * (1.0 - alpha * incoming_evidence_strength)
    return round(max(existing_confidence, min(0.99, updated)), 4)


def penalize_confidence_for_conflict(
    existing_confidence: float,
    contradiction_severity: float,
    incoming_evidence_strength: float,
) -> float:
    """Reduce confidence on a contested fact proportional to contradiction severity and opposing evidence."""
    penalty = 0.25 * contradiction_severity * incoming_evidence_strength
    return round(max(0.15, existing_confidence - penalty), 4)
