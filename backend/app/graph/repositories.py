"""Graph repositories providing a clean persistence boundary over InMemoryGraphStore & Neo4j."""

from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, Iterator, List, Optional

from app.graph import queries
from app.graph.memory_store import InMemoryGraphStore
from app.graph.neo4j_client import Neo4jClient
from app.schemas.common import CKEState, ConflictStatus, FactStatus, utc_now
from app.schemas.conflict import ConflictRecord
from app.schemas.decision import DecisionRecord
from app.schemas.entity import EntityRecord
from app.schemas.fact import FactRecord
from app.schemas.source import SourceRecord
from app.schemas.timeline import EventRecord

logger = logging.getLogger(__name__)


def canonicalize_name(name: str) -> str:
    """Normalize an entity name for case-insensitive resolution."""
    return " ".join(name.strip().lower().split())


class GraphRepository:
    """Unified repository for all MNEMO v2 graph nodes and relationships.

    Uses `InMemoryGraphStore` as the fast local/test store and optionally mirrors every
    write to Neo4j when a `Neo4jClient` is attached (`MNEMO_STORAGE_BACKEND=neo4j`).
    """

    def __init__(
        self,
        store: Optional[InMemoryGraphStore] = None,
        neo4j_client: Optional[Neo4jClient] = None,
    ) -> None:
        self.store = store or InMemoryGraphStore()
        self.neo4j = neo4j_client

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Run a multi-step graph mutation atomically."""
        with self.store.transaction():
            yield

    def health(self) -> Dict[str, Any]:
        """Return storage diagnostics."""
        if self.neo4j is not None:
            connected = self.neo4j.verify_connectivity()
            return {"backend": "neo4j", "connected": connected}
        return {
            "backend": "memory",
            "connected": True,
            "nodes": {
                "entities": len(self.store.entities),
                "facts": len(self.store.facts),
                "sources": len(self.store.sources),
                "decisions": len(self.store.decisions),
                "conflicts": len(self.store.conflicts),
                "events": len(self.store.events),
            },
        }

    # --- Entities ---

    def resolve_or_create_entity(
        self,
        name: str,
        entity_type: str = "Concept",
        aliases: Optional[List[str]] = None,
    ) -> EntityRecord:
        """Find an existing entity by canonical name or alias, otherwise create one."""
        canonical = canonicalize_name(name)
        for existing in self.store.entities.values():
            if existing.canonical_name == canonical or canonical in [
                canonicalize_name(a) for a in existing.aliases
            ]:
                if aliases:
                    for alias in aliases:
                        if alias not in existing.aliases:
                            existing.aliases.append(alias)
                    existing.updated_at = utc_now()
                    self._sync_entity_neo4j(existing)
                return existing

        entity = EntityRecord(
            name=name.strip(),
            canonical_name=canonical,
            entity_type=entity_type,
            aliases=list(aliases or []),
        )
        self.store.entities[entity.entity_id] = entity
        self._sync_entity_neo4j(entity)
        return entity

    def get_entity(self, entity_id: str) -> Optional[EntityRecord]:
        return self.store.entities.get(entity_id)

    def find_entities_by_text(self, text: str) -> List[EntityRecord]:
        """Return entities whose canonical name or aliases appear inside `text`."""
        lowered = canonicalize_name(text)
        matches: List[EntityRecord] = []
        for entity in self.store.entities.values():
            names = [entity.canonical_name, *(canonicalize_name(a) for a in entity.aliases)]
            if any(n and n in lowered for n in names):
                matches.append(entity)
        return matches

    def list_entities(self) -> List[EntityRecord]:
        return list(self.store.entities.values())

    def _sync_entity_neo4j(self, entity: EntityRecord) -> None:
        if self.neo4j is None:
            return
        self.neo4j.execute_write(
            queries.UPSERT_ENTITY,
            {
                "entity_id": entity.entity_id,
                "name": entity.name,
                "canonical_name": entity.canonical_name,
                "entity_type": entity.entity_type,
                "aliases": entity.aliases,
                "description": entity.description,
                "metadata_json": json.dumps(entity.metadata),
                "created_at": entity.created_at.isoformat(),
                "updated_at": entity.updated_at.isoformat(),
            },
        )

    # --- Sources ---

    def save_source(self, source: SourceRecord) -> SourceRecord:
        self.store.sources[source.source_id] = source
        if self.neo4j is not None:
            self.neo4j.execute_write(
                queries.UPSERT_SOURCE,
                {
                    "source_id": source.source_id,
                    "name": source.name,
                    "source_type": source.source_type.value,
                    "uri": source.uri,
                    "author": source.author,
                    "reliability_score": source.reliability_score,
                    "is_authoritative": source.is_authoritative,
                    "independence_group": source.independence_group,
                    "content_hash": source.content_hash,
                    "published_at": source.published_at.isoformat() if source.published_at else None,
                    "ingested_at": source.ingested_at.isoformat(),
                    "metadata_json": json.dumps(source.metadata),
                },
            )
        return source

    def get_source(self, source_id: str) -> Optional[SourceRecord]:
        return self.store.sources.get(source_id)

    def find_source_by_hash(self, content_hash: str) -> Optional[SourceRecord]:
        for src in self.store.sources.values():
            if src.content_hash == content_hash:
                return src
        return None

    def list_sources(self, limit: int = 50, offset: int = 0) -> List[SourceRecord]:
        ordered = sorted(self.store.sources.values(), key=lambda s: s.ingested_at, reverse=True)
        return ordered[offset : offset + limit]

    # --- Facts ---

    def save_fact(self, fact: FactRecord) -> FactRecord:
        self.store.facts[fact.fact_id] = fact
        self.store.add_edge(fact.subject_id, "SUBJECT_OF", fact.fact_id)
        if fact.object_id:
            self.store.add_edge(fact.fact_id, "OBJECT_OF", fact.object_id)
        for src_id in fact.source_ids:
            self.store.add_edge(fact.fact_id, "SUPPORTED_BY", src_id)
        if fact.decision_id:
            self.store.add_edge(fact.fact_id, "CREATED_BY", fact.decision_id)

        if self.neo4j is not None:
            self.neo4j.execute_write(
                queries.UPSERT_FACT,
                {
                    "fact_id": fact.fact_id,
                    "subject_id": fact.subject_id,
                    "subject_name": fact.subject_name,
                    "predicate": fact.predicate,
                    "object": fact.object,
                    "object_id": fact.object_id,
                    "statement": fact.statement,
                    "confidence": fact.confidence,
                    "evidence_strength": fact.evidence_strength,
                    "valid_from": fact.valid_from.isoformat(),
                    "valid_until": fact.valid_until.isoformat() if fact.valid_until else None,
                    "recorded_at": fact.recorded_at.isoformat(),
                    "superseded_by": fact.superseded_by,
                    "status": fact.status.value,
                    "source_ids": fact.source_ids,
                    "independence_groups": fact.independence_groups,
                    "decision_id": fact.decision_id,
                    "conflict_ids": fact.conflict_ids,
                    "retrieval_count": fact.retrieval_count,
                    "last_retrieved_at": fact.last_retrieved_at.isoformat() if fact.last_retrieved_at else None,
                    "embedding": fact.embedding,
                    "metadata_json": json.dumps(fact.metadata),
                },
            )
            for src_id in fact.source_ids:
                self.neo4j.execute_write(
                    queries.LINK_FACT_SOURCE,
                    {"fact_id": fact.fact_id, "source_id": src_id},
                )
        return fact

    def get_fact(self, fact_id: str) -> Optional[FactRecord]:
        return self.store.facts.get(fact_id)

    def delete_fact_hard(self, fact_id: str) -> None:
        """Used only for test cleanup; production operations preserve history."""
        self.store.facts.pop(fact_id, None)

    def list_facts(
        self,
        *,
        status: Optional[FactStatus] = None,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[FactRecord]:
        items = list(self.store.facts.values())
        if status is not None:
            items = [f for f in items if f.status == status]
        if subject:
            subj_norm = canonicalize_name(subject)
            items = [f for f in items if subj_norm in canonicalize_name(f.subject_name)]
        if predicate:
            pred_norm = canonicalize_name(predicate)
            items = [f for f in items if pred_norm == canonicalize_name(f.predicate)]
        items.sort(key=lambda f: f.recorded_at, reverse=True)
        return items[offset : offset + limit]

    def find_facts_by_subject_predicate(
        self,
        subject_id: str,
        predicate: str,
        *,
        include_inactive: bool = False,
    ) -> List[FactRecord]:
        pred_norm = canonicalize_name(predicate)
        results: List[FactRecord] = []
        for fact in self.store.facts.values():
            if fact.subject_id != subject_id:
                continue
            if canonicalize_name(fact.predicate) != pred_norm:
                continue
            if not include_inactive and fact.status not in (FactStatus.ACTIVE, FactStatus.CONTESTED):
                continue
            results.append(fact)
        results.sort(key=lambda f: f.recorded_at, reverse=True)
        return results

    def find_facts_for_entities(self, entity_ids: List[str], max_hops: int = 2) -> List[FactRecord]:
        """Multi-hop graph traversal starting from seed entity IDs."""
        visited_entities = set(entity_ids)
        frontier = list(entity_ids)
        found_fact_ids: set[str] = set()

        for _ in range(max_hops):
            next_frontier: List[str] = []
            for ent_id in frontier:
                for neighbor in self.store.neighbors(ent_id, ["SUBJECT_OF", "OBJECT_OF"]):
                    if neighbor in self.store.facts:
                        found_fact_ids.add(neighbor)
                        fact = self.store.facts[neighbor]
                        for linked in (fact.subject_id, fact.object_id):
                            if linked and linked not in visited_entities:
                                visited_entities.add(linked)
                                next_frontier.append(linked)
            frontier = next_frontier
            if not frontier:
                break

        return [self.store.facts[fid] for fid in found_fact_ids if fid in self.store.facts]

    def record_fact_retrieval(self, fact_id: str) -> None:
        fact = self.store.facts.get(fact_id)
        if fact is not None:
            fact.retrieval_count += 1
            fact.last_retrieved_at = utc_now()

    # --- Decisions ---

    def save_decision(self, decision: DecisionRecord) -> DecisionRecord:
        self.store.decisions[decision.decision_id] = decision
        if decision.incoming_fact_id:
            self.store.add_edge(decision.decision_id, "EVOLVES", decision.incoming_fact_id)
        if self.neo4j is not None:
            self.neo4j.execute_write(
                queries.UPSERT_DECISION,
                {
                    "decision_id": decision.decision_id,
                    "incoming_fact_summary": decision.incoming_fact_summary,
                    "incoming_fact_id": decision.incoming_fact_id,
                    "existing_fact_ids": decision.existing_fact_ids,
                    "selected_state": decision.selected_state.value,
                    "evidence_json": decision.evidence.model_dump_json(),
                    "confidence": decision.confidence,
                    "uncertainty": decision.uncertainty,
                    "rationale": decision.rationale,
                    "proposed_operation": decision.proposed_operation,
                    "agent_responsible": decision.agent_responsible,
                    "source_ids": decision.source_ids,
                    "event_id": decision.event_id,
                    "conflict_id": decision.conflict_id,
                    "timestamp": decision.timestamp.isoformat(),
                    "metadata_json": json.dumps(decision.metadata),
                },
            )
        return decision

    def get_decision(self, decision_id: str) -> Optional[DecisionRecord]:
        return self.store.decisions.get(decision_id)

    def list_decisions(
        self,
        *,
        state: Optional[CKEState] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[DecisionRecord]:
        items = list(self.store.decisions.values())
        if state is not None:
            items = [d for d in items if d.selected_state == state]
        items.sort(key=lambda d: d.timestamp, reverse=True)
        return items[offset : offset + limit]

    def decision_state_distribution(self) -> Dict[str, int]:
        dist = {s.value: 0 for s in CKEState}
        for d in self.store.decisions.values():
            dist[d.selected_state.value] = dist.get(d.selected_state.value, 0) + 1
        return dist

    # --- Conflicts ---

    def save_conflict(self, conflict: ConflictRecord) -> ConflictRecord:
        self.store.conflicts[conflict.conflict_id] = conflict
        self.store.add_edge(conflict.existing_fact_id, "CONFLICTS_WITH", conflict.conflict_id)
        self.store.add_edge(conflict.incoming_fact_id, "CONFLICTS_WITH", conflict.conflict_id)
        if self.neo4j is not None:
            self.neo4j.execute_write(
                queries.UPSERT_CONFLICT,
                {
                    "conflict_id": conflict.conflict_id,
                    "existing_fact_id": conflict.existing_fact_id,
                    "incoming_fact_id": conflict.incoming_fact_id,
                    "conflicting_fact_ids": conflict.conflicting_fact_ids,
                    "source_ids": conflict.source_ids,
                    "existing_confidence": conflict.existing_confidence,
                    "incoming_confidence": conflict.incoming_confidence,
                    "conflict_classification": conflict.conflict_classification,
                    "severity": conflict.severity,
                    "detected_at": conflict.detected_at.isoformat(),
                    "status": conflict.status.value,
                    "resolution_outcome": conflict.resolution_outcome.value if conflict.resolution_outcome else None,
                    "resolution_rationale": conflict.resolution_rationale,
                    "resolved_by": conflict.resolved_by,
                    "resolved_at": conflict.resolved_at.isoformat() if conflict.resolved_at else None,
                    "decision_id": conflict.decision_id,
                    "metadata_json": json.dumps(conflict.metadata),
                },
            )
        return conflict

    def get_conflict(self, conflict_id: str) -> Optional[ConflictRecord]:
        return self.store.conflicts.get(conflict_id)

    def list_conflicts(
        self,
        *,
        status: Optional[ConflictStatus] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ConflictRecord]:
        items = list(self.store.conflicts.values())
        if status is not None:
            items = [c for c in items if c.status == status]
        items.sort(key=lambda c: c.detected_at, reverse=True)
        return items[offset : offset + limit]

    def find_open_conflicts_for_facts(self, fact_ids: List[str]) -> List[ConflictRecord]:
        id_set = set(fact_ids)
        return [
            c
            for c in self.store.conflicts.values()
            if c.status != ConflictStatus.RESOLVED
            and (c.existing_fact_id in id_set or c.incoming_fact_id in id_set)
        ]

    # --- Events ---

    def save_event(self, event: EventRecord) -> EventRecord:
        if event.event_id not in self.store.events:
            self.store.event_order.append(event.event_id)
        self.store.events[event.event_id] = event
        if self.neo4j is not None:
            self.neo4j.execute_write(
                queries.UPSERT_EVENT,
                {
                    "event_id": event.event_id,
                    "event_type": event.event_type.value,
                    "decision_state": event.decision_state.value if event.decision_state else None,
                    "decision_id": event.decision_id,
                    "previous_fact_id": event.previous_fact_id,
                    "new_fact_id": event.new_fact_id,
                    "conflict_id": event.conflict_id,
                    "reason": event.reason,
                    "source_ids": event.source_ids,
                    "timestamp": event.timestamp.isoformat(),
                    "reversible": event.reversible,
                    "reverted": event.reverted,
                    "reverted_by_event_id": event.reverted_by_event_id,
                    "before_snapshot_json": json.dumps(event.before_snapshot, default=str),
                    "after_snapshot_json": json.dumps(event.after_snapshot, default=str),
                    "actor": event.actor,
                },
            )
        return event

    def get_event(self, event_id: str) -> Optional[EventRecord]:
        return self.store.events.get(event_id)

    def list_events(
        self,
        *,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
        ascending: bool = False,
    ) -> List[EventRecord]:
        ordered = [self.store.events[eid] for eid in self.store.event_order if eid in self.store.events]
        if since is not None:
            ordered = [e for e in ordered if e.timestamp >= since]
        if until is not None:
            ordered = [e for e in ordered if e.timestamp <= until]
        if not ascending:
            ordered = list(reversed(ordered))
        return ordered[offset : offset + limit]

    # --- Idempotency ---

    def get_idempotency_result(self, key: str) -> Optional[Dict[str, Any]]:
        return self.store.idempotency_keys.get(key)

    def save_idempotency_result(self, key: str, payload: Dict[str, Any]) -> None:
        self.store.idempotency_keys[key] = payload
