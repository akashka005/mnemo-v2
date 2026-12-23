"""Reversibility & Historical Memory Reconstruction (v2.md Section 7).

Reversibility is implemented through compensating operations recorded as immutable
`OPERATION_REVERTED` events—never by deleting historical records.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from app.core.temporal import ensure_utc, is_valid_at
from app.exceptions import NotFoundError, ReversibilityError
from app.graph.repositories import GraphRepository, canonicalize_name
from app.schemas.common import ConflictStatus, EventType, FactStatus
from app.schemas.conflict import ConflictRecord
from app.schemas.fact import FactRecord
from app.schemas.timeline import (
    EventRecord,
    ReconstructRequest,
    ReconstructResponse,
    RevertRequest,
    RevertResponse,
)


class ReversibilityService:
    """Executes compensating reversals and point-in-time historical reconstructions."""

    def __init__(self, repo: GraphRepository) -> None:
        self.repo = repo

    def revert_event(self, request: RevertRequest) -> RevertResponse:
        """Compensate for a previously committed reversible event without deleting history."""
        target = self.repo.get_event(request.event_id)
        if target is None:
            raise NotFoundError("Event", request.event_id)

        if not target.reversible:
            raise ReversibilityError(f"Event '{request.event_id}' is marked non-reversible.")
        if target.reverted:
            raise ReversibilityError(
                f"Event '{request.event_id}' has already been reverted by '{target.reverted_by_event_id}'."
            )

        restored_ids: List[str] = []
        affected_ids: List[str] = []

        with self.repo.transaction():
            if target.event_type == EventType.FACT_CREATED:
                if target.new_fact_id:
                    fact = self.repo.get_fact(target.new_fact_id)
                    if fact is not None:
                        fact.status = FactStatus.INVALID
                        self.repo.save_fact(fact)
                        affected_ids.append(fact.fact_id)

            elif target.event_type == EventType.FACT_REINFORCED:
                prev_snap = target.before_snapshot.get("fact")
                if prev_snap:
                    restored = FactRecord.model_validate(prev_snap)
                    self.repo.save_fact(restored)
                    restored_ids.append(restored.fact_id)
                    affected_ids.append(restored.fact_id)

            elif target.event_type == EventType.FACT_SUPERSEDED:
                prev_snap = target.before_snapshot.get("previous_fact")
                if prev_snap:
                    restored = FactRecord.model_validate(prev_snap)
                    self.repo.save_fact(restored)
                    restored_ids.append(restored.fact_id)
                    affected_ids.append(restored.fact_id)
                if target.new_fact_id:
                    new_fact = self.repo.get_fact(target.new_fact_id)
                    if new_fact is not None:
                        new_fact.status = FactStatus.INVALID
                        self.repo.save_fact(new_fact)
                        affected_ids.append(new_fact.fact_id)

            elif target.event_type == EventType.CONFLICT_QUARANTINED:
                prev_snap = target.before_snapshot.get("existing_fact")
                if prev_snap:
                    restored = FactRecord.model_validate(prev_snap)
                    self.repo.save_fact(restored)
                    restored_ids.append(restored.fact_id)
                    affected_ids.append(restored.fact_id)
                if target.new_fact_id:
                    inc = self.repo.get_fact(target.new_fact_id)
                    if inc is not None:
                        inc.status = FactStatus.INVALID
                        self.repo.save_fact(inc)
                        affected_ids.append(inc.fact_id)
                if target.conflict_id:
                    conf = self.repo.get_conflict(target.conflict_id)
                    if conf is not None:
                        conf.status = ConflictStatus.RESOLVED
                        conf.resolution_rationale = f"Reverted via {request.reason}"
                        self.repo.save_conflict(conf)

            elif target.event_type == EventType.CONFLICT_RESOLVED:
                for key in ("existing_fact", "incoming_fact"):
                    snap = target.before_snapshot.get(key)
                    if snap:
                        restored = FactRecord.model_validate(snap)
                        self.repo.save_fact(restored)
                        restored_ids.append(restored.fact_id)
                        affected_ids.append(restored.fact_id)
                conf_snap = target.before_snapshot.get("conflict")
                if conf_snap:
                    restored_conf = ConflictRecord.model_validate(conf_snap)
                    self.repo.save_conflict(restored_conf)

            elif target.event_type == EventType.FACT_RETIRED:
                prev_snap = target.before_snapshot.get("fact")
                if prev_snap:
                    restored = FactRecord.model_validate(prev_snap)
                    self.repo.save_fact(restored)
                    restored_ids.append(restored.fact_id)
                    affected_ids.append(restored.fact_id)
            else:
                raise ReversibilityError(f"Reverting event type '{target.event_type.value}' is not supported.")

            compensating = EventRecord(
                event_type=EventType.OPERATION_REVERTED,
                decision_id=target.decision_id,
                previous_fact_id=target.new_fact_id,
                new_fact_id=target.previous_fact_id,
                conflict_id=target.conflict_id,
                reason=f"Compensating reversal of {target.event_id}: {request.reason}",
                source_ids=target.source_ids,
                reversible=False,
                before_snapshot=target.after_snapshot,
                after_snapshot=target.before_snapshot,
                actor=request.actor,
            )
            target.reverted = True
            target.reverted_by_event_id = compensating.event_id
            self.repo.save_event(target)
            self.repo.save_event(compensating)

        return RevertResponse(
            reverted_event_id=target.event_id,
            compensating_event=compensating,
            restored_fact_ids=restored_ids,
            affected_fact_ids=list(dict.fromkeys(affected_ids)),
        )

    def reconstruct_at(self, request: ReconstructRequest) -> ReconstructResponse:
        """Reconstruct the knowledge graph state as of `request.as_of`."""
        as_of = ensure_utc(request.as_of)
        subject_filter = canonicalize_name(request.subject_filter) if request.subject_filter else None

        active_facts: List[FactRecord] = []
        contested_facts: List[FactRecord] = []

        for fact in self.repo.store.facts.values():
            if fact.status == FactStatus.INVALID:
                continue
            if subject_filter and subject_filter not in canonicalize_name(fact.subject_name):
                continue
            if not is_valid_at(fact, as_of, timeline=request.timeline):
                continue

            if fact.status == FactStatus.CONTESTED:
                if request.include_contested:
                    contested_facts.append(fact)
            else:
                active_facts.append(fact)

        events_applied = sum(
            1 for ev in self.repo.list_events(limit=10000, ascending=True) if ensure_utc(ev.timestamp) <= as_of
        )

        active_facts.sort(key=lambda f: f.valid_from)
        contested_facts.sort(key=lambda f: f.valid_from)

        return ReconstructResponse(
            as_of=as_of,
            timeline=request.timeline,
            active_facts=active_facts,
            contested_facts=contested_facts,
            total_facts=len(active_facts) + len(contested_facts),
            events_applied=events_applied,
        )
