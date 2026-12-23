"""Provenance tracking and audit chain assembly (v2.md Section 5.5)."""

from __future__ import annotations

from typing import List

from app.exceptions import NotFoundError
from app.graph.repositories import GraphRepository
from app.schemas.fact import FactProvenanceChain, FactRecord


class ProvenanceService:
    """Constructs complete auditable provenance chains for stored facts."""

    def __init__(self, repo: GraphRepository) -> None:
        self.repo = repo

    def get_fact_provenance(self, fact_id: str) -> FactProvenanceChain:
        """Assemble sources, CKE decisions, evolution events, conflicts, and supersession chain."""
        fact = self.repo.get_fact(fact_id)
        if fact is None:
            raise NotFoundError("Fact", fact_id)

        sources = [
            src.model_dump(mode="json")
            for sid in fact.source_ids
            if (src := self.repo.get_source(sid)) is not None
        ]

        decisions = [
            d.model_dump(mode="json")
            for d in self.repo.store.decisions.values()
            if d.incoming_fact_id == fact_id or fact_id in d.existing_fact_ids or d.decision_id == fact.decision_id
        ]
        decisions.sort(key=lambda d: d["timestamp"])

        events = [
            ev.model_dump(mode="json")
            for ev in self.repo.list_events(limit=500, ascending=True)
            if ev.new_fact_id == fact_id or ev.previous_fact_id == fact_id
        ]

        conflicts = [
            c.model_dump(mode="json")
            for c in self.repo.store.conflicts.values()
            if c.existing_fact_id == fact_id or c.incoming_fact_id == fact_id
        ]

        supersession_chain = self._trace_supersession_chain(fact)

        return FactProvenanceChain(
            fact=fact,
            sources=sources,
            decisions=decisions,
            events=events,
            conflicts=conflicts,
            supersession_chain=supersession_chain,
        )

    def _trace_supersession_chain(self, fact: FactRecord) -> List[str]:
        """Trace forward and backward supersession links for a fact."""
        # Trace backwards to earliest predecessor
        predecessors: List[str] = []
        current_id = fact.fact_id
        visited = {current_id}
        while True:
            prev = next(
                (f for f in self.repo.store.facts.values() if f.superseded_by == current_id),
                None,
            )
            if prev is None or prev.fact_id in visited:
                break
            predecessors.append(prev.fact_id)
            visited.add(prev.fact_id)
            current_id = prev.fact_id

        predecessors.reverse()

        # Trace forwards to latest successor
        successors: List[str] = []
        cursor = fact
        while cursor.superseded_by and cursor.superseded_by not in visited:
            next_fact = self.repo.get_fact(cursor.superseded_by)
            if next_fact is None:
                break
            successors.append(next_fact.fact_id)
            visited.add(next_fact.fact_id)
            cursor = next_fact

        return [*predecessors, fact.fact_id, *successors]

    def provenance_completeness_ratio(self) -> float:
        """Compute fraction of facts that have complete source + decision provenance."""
        facts = list(self.repo.store.facts.values())
        if not facts:
            return 1.0
        complete = sum(1 for f in facts if len(f.source_ids) > 0 and f.decision_id is not None)
        return round(complete / len(facts), 4)
