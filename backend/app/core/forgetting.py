"""Selective Forgetting / Archival & Retirement engine (v2.md Section 8).

Retires low-value or redundant facts without destroying historical evidence or provenance.
Protects unresolved conflicts, high-centrality/historically significant facts, and provenance.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import List, Optional

from app.core.temporal import ensure_utc
from app.graph.repositories import GraphRepository
from app.schemas.common import EventType, FactStatus, utc_now
from app.schemas.fact import FactRecord
from app.schemas.memory import (
    ForgettingCandidate,
    ForgettingRunRequest,
    ForgettingRunResponse,
)
from app.schemas.timeline import EventRecord


class SelectiveForgettingService:
    """Computes retention priority and archives eligible low-value facts."""

    def __init__(self, repo: GraphRepository) -> None:
        self.repo = repo

    def compute_retention_score(self, fact: FactRecord, now: Optional[datetime] = None) -> float:
        """Compute retention priority in [0, 1] using frequency, confidence, age, and graph centrality."""
        now_utc = ensure_utc(now) if now else utc_now()
        age_days = max(0.0, (now_utc - ensure_utc(fact.recorded_at)).total_seconds() / 86400.0)
        recency_score = math.exp(-age_days / 365.0)
        retrieval_score = min(1.0, math.log1p(fact.retrieval_count) / math.log1p(10))
        source_score = min(1.0, len(fact.source_ids) / 3.0)
        degree = len(self.repo.store.neighbors(fact.subject_id))
        centrality_score = min(1.0, degree / 10.0)

        score = (
            0.35 * fact.confidence
            + 0.25 * retrieval_score
            + 0.20 * recency_score
            + 0.10 * source_score
            + 0.10 * centrality_score
        )
        return round(max(0.0, min(1.0, score)), 4)

    def _protection_reason(self, fact: FactRecord, min_age_days: int, now: datetime) -> Optional[str]:
        if fact.status == FactStatus.CONTESTED or self.repo.find_open_conflicts_for_facts([fact.fact_id]):
            return "protected_unresolved_conflict"
        if fact.status == FactStatus.SUPERSEDED:
            return "protected_historical_supersession_record"
        if fact.status in (FactStatus.RETIRED, FactStatus.INVALID):
            return "already_inactive"
        if fact.metadata.get("historically_significant") is True:
            return "protected_historically_significant"
        age_days = (now - ensure_utc(fact.recorded_at)).total_seconds() / 86400.0
        if age_days < min_age_days:
            return "below_minimum_age"
        return None

    def run(self, request: ForgettingRunRequest) -> ForgettingRunResponse:
        """Evaluate facts for retirement; apply archival only when `dry_run=False`."""
        now = utc_now()
        candidates: List[ForgettingCandidate] = []
        retired_ids: List[str] = []
        protected_count = 0

        for fact in list(self.repo.store.facts.values()):
            retention = self.compute_retention_score(fact, now=now)
            protected = self._protection_reason(fact, request.min_age_days, now)
            eligible = protected is None and retention < request.retention_threshold
            if protected is not None:
                protected_count += 1

            candidates.append(
                ForgettingCandidate(
                    fact_id=fact.fact_id,
                    statement=fact.statement,
                    retention_score=retention,
                    eligible_for_retirement=eligible,
                    protected_reason=protected,
                )
            )

            if eligible and not request.dry_run:
                before = {"fact": fact.model_dump(mode="json")}
                fact.status = FactStatus.RETIRED
                self.repo.save_fact(fact)
                event = EventRecord(
                    event_type=EventType.FACT_RETIRED,
                    previous_fact_id=fact.fact_id,
                    reason=(
                        f"Selective forgetting retired fact with retention score "
                        f"{retention:.3f} < {request.retention_threshold:.3f}."
                    ),
                    source_ids=fact.source_ids,
                    reversible=True,
                    before_snapshot=before,
                    after_snapshot={"fact": fact.model_dump(mode="json")},
                    actor="selective_forgetting",
                )
                self.repo.save_event(event)
                retired_ids.append(fact.fact_id)

        return ForgettingRunResponse(
            dry_run=request.dry_run,
            evaluated_count=len(candidates),
            retired_fact_ids=retired_ids,
            protected_count=protected_count,
            candidates=candidates,
        )
