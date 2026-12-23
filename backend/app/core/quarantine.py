"""Conflict Quarantine and Resolution workflow (v2.md Section 6)."""

from __future__ import annotations

from typing import List

from app.core.confidence import penalize_confidence_for_conflict
from app.core.temporal import close_validity_interval
from app.exceptions import ConflictResolutionError, NotFoundError
from app.graph.repositories import GraphRepository
from app.schemas.common import (
    ConflictStatus,
    EventType,
    FactStatus,
    ResolutionOutcome,
    utc_now,
)
from app.schemas.conflict import (
    ConflictRecord,
    ConflictResolveRequest,
    ConflictResolveResponse,
)
from app.schemas.fact import FactRecord
from app.schemas.timeline import EventRecord


class QuarantineService:
    """Manages quarantined conflicts and executes auditable human/automated resolutions."""

    def __init__(self, repo: GraphRepository) -> None:
        self.repo = repo

    def quarantine_conflict(
        self,
        *,
        existing_fact: FactRecord,
        incoming_fact: FactRecord,
        decision_id: str,
        severity: float,
        source_ids: List[str],
        incoming_evidence_strength: float,
    ) -> ConflictRecord:
        """Create a persistent Conflict node and mark both competing facts as CONTESTED."""
        existing_fact.status = FactStatus.CONTESTED
        existing_fact.confidence = penalize_confidence_for_conflict(
            existing_fact.confidence, severity, incoming_evidence_strength
        )
        incoming_fact.status = FactStatus.CONTESTED

        conflict = ConflictRecord(
            existing_fact_id=existing_fact.fact_id,
            incoming_fact_id=incoming_fact.fact_id,
            conflicting_fact_ids=[existing_fact.fact_id, incoming_fact.fact_id],
            source_ids=list(dict.fromkeys([*existing_fact.source_ids, *source_ids])),
            existing_confidence=existing_fact.confidence,
            incoming_confidence=incoming_fact.confidence,
            conflict_classification="direct_contradiction" if severity >= 0.7 else "ambiguous_overlap",
            severity=severity,
            status=ConflictStatus.OPEN,
            decision_id=decision_id,
        )

        if conflict.conflict_id not in existing_fact.conflict_ids:
            existing_fact.conflict_ids.append(conflict.conflict_id)
        if conflict.conflict_id not in incoming_fact.conflict_ids:
            incoming_fact.conflict_ids.append(conflict.conflict_id)

        self.repo.save_fact(existing_fact)
        self.repo.save_fact(incoming_fact)
        self.repo.save_conflict(conflict)
        return conflict

    def resolve_conflict(
        self,
        conflict_id: str,
        request: ConflictResolveRequest,
    ) -> ConflictResolveResponse:
        """Resolve a quarantined conflict using one of the 5 v2.md outcomes."""
        conflict = self.repo.get_conflict(conflict_id)
        if conflict is None:
            raise NotFoundError("Conflict", conflict_id)

        if conflict.status == ConflictStatus.RESOLVED:
            raise ConflictResolutionError(
                f"Conflict '{conflict_id}' is already resolved with outcome '{conflict.resolution_outcome}'."
            )

        existing = self.repo.get_fact(conflict.existing_fact_id)
        incoming = self.repo.get_fact(conflict.incoming_fact_id)
        if existing is None or incoming is None:
            raise ConflictResolutionError("One or both conflicting facts could not be loaded.")

        before_snapshot = {
            "existing_fact": existing.model_dump(mode="json"),
            "incoming_fact": incoming.model_dump(mode="json"),
            "conflict": conflict.model_dump(mode="json"),
        }

        affected: List[str] = [existing.fact_id, incoming.fact_id]

        with self.repo.transaction():
            if request.outcome == ResolutionOutcome.ACCEPT_INCOMING:
                close_validity_interval(
                    existing,
                    new_fact_id=incoming.fact_id,
                    closed_at=incoming.valid_from,
                )
                incoming.status = FactStatus.ACTIVE
                conflict.status = ConflictStatus.RESOLVED

            elif request.outcome == ResolutionOutcome.RETAIN_EXISTING:
                existing.status = FactStatus.ACTIVE
                incoming.status = FactStatus.INVALID
                conflict.status = ConflictStatus.RESOLVED

            elif request.outcome == ResolutionOutcome.MERGE_EVIDENCE:
                if request.merged_object:
                    existing.object = request.merged_object
                    existing.statement = (
                        f"{existing.subject_name} {existing.predicate.replace('_', ' ')} {existing.object}."
                    )
                for sid in incoming.source_ids:
                    if sid not in existing.source_ids:
                        existing.source_ids.append(sid)
                for grp in incoming.independence_groups:
                    if grp not in existing.independence_groups:
                        existing.independence_groups.append(grp)
                if request.merged_confidence is not None:
                    existing.confidence = request.merged_confidence
                else:
                    existing.confidence = round(max(existing.confidence, incoming.confidence), 4)
                existing.status = FactStatus.ACTIVE
                incoming.status = FactStatus.SUPERSEDED
                incoming.superseded_by = existing.fact_id
                conflict.status = ConflictStatus.RESOLVED

            elif request.outcome == ResolutionOutcome.KEEP_CONTESTED:
                existing.status = FactStatus.CONTESTED
                incoming.status = FactStatus.CONTESTED
                conflict.status = ConflictStatus.UNDER_REVIEW

            elif request.outcome == ResolutionOutcome.MARK_INVALID:
                existing.status = FactStatus.INVALID
                incoming.status = FactStatus.INVALID
                conflict.status = ConflictStatus.RESOLVED

            conflict.resolution_outcome = request.outcome
            conflict.resolution_rationale = request.rationale
            conflict.resolved_by = request.reviewer
            conflict.resolved_at = utc_now()

            self.repo.save_fact(existing)
            self.repo.save_fact(incoming)
            self.repo.save_conflict(conflict)

            event = EventRecord(
                event_type=EventType.CONFLICT_RESOLVED,
                previous_fact_id=existing.fact_id,
                new_fact_id=incoming.fact_id,
                conflict_id=conflict.conflict_id,
                reason=f"Conflict resolved ({request.outcome.value}): {request.rationale}",
                source_ids=conflict.source_ids,
                reversible=True,
                before_snapshot=before_snapshot,
                after_snapshot={
                    "existing_fact": existing.model_dump(mode="json"),
                    "incoming_fact": incoming.model_dump(mode="json"),
                    "conflict": conflict.model_dump(mode="json"),
                },
                actor=request.reviewer,
            )
            self.repo.save_event(event)

        return ConflictResolveResponse(
            conflict=conflict,
            event_id=event.event_id,
            affected_fact_ids=affected,
        )
