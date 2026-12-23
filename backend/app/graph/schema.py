"""Neo4j graph schema DDL: constraints, indexes, and vector index definitions.

Matches the MNEMO v2 graph model (v2.md Section 5):
Nodes: Entity, Fact, Source, Decision, Conflict, Event
Relationships: SUBJECT_OF, OBJECT_OF, SUPPORTED_BY, CREATED_BY, EVOLVES, CONFLICTS_WITH, SUPERSEDED_BY, RECORDED_EVENT
"""

from __future__ import annotations

from typing import List

CONSTRAINT_QUERIES: List[str] = [
    "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.entity_id IS UNIQUE",
    "CREATE CONSTRAINT fact_id_unique IF NOT EXISTS FOR (f:Fact) REQUIRE f.fact_id IS UNIQUE",
    "CREATE CONSTRAINT source_id_unique IF NOT EXISTS FOR (s:Source) REQUIRE s.source_id IS UNIQUE",
    "CREATE CONSTRAINT decision_id_unique IF NOT EXISTS FOR (d:Decision) REQUIRE d.decision_id IS UNIQUE",
    "CREATE CONSTRAINT conflict_id_unique IF NOT EXISTS FOR (c:Conflict) REQUIRE c.conflict_id IS UNIQUE",
    "CREATE CONSTRAINT event_id_unique IF NOT EXISTS FOR (ev:Event) REQUIRE ev.event_id IS UNIQUE",
]

INDEX_QUERIES: List[str] = [
    "CREATE INDEX entity_canonical_name_idx IF NOT EXISTS FOR (e:Entity) ON (e.canonical_name)",
    "CREATE INDEX fact_status_idx IF NOT EXISTS FOR (f:Fact) ON (f.status)",
    "CREATE INDEX fact_predicate_idx IF NOT EXISTS FOR (f:Fact) ON (f.predicate)",
    "CREATE INDEX fact_subject_predicate_idx IF NOT EXISTS FOR (f:Fact) ON (f.subject_id, f.predicate)",
    "CREATE INDEX fact_valid_from_idx IF NOT EXISTS FOR (f:Fact) ON (f.valid_from)",
    "CREATE INDEX fact_recorded_at_idx IF NOT EXISTS FOR (f:Fact) ON (f.recorded_at)",
    "CREATE INDEX decision_state_idx IF NOT EXISTS FOR (d:Decision) ON (d.selected_state)",
    "CREATE INDEX conflict_status_idx IF NOT EXISTS FOR (c:Conflict) ON (c.status)",
    "CREATE INDEX event_timestamp_idx IF NOT EXISTS FOR (ev:Event) ON (ev.timestamp)",
    "CREATE INDEX source_content_hash_idx IF NOT EXISTS FOR (s:Source) ON (s.content_hash)",
]


def vector_index_query(dimension: int = 384) -> str:
    """Return the Cypher DDL for Neo4j 5.x native vector index on Fact embeddings."""
    return (
        "CREATE VECTOR INDEX fact_embedding_idx IF NOT EXISTS "
        "FOR (f:Fact) ON (f.embedding) "
        f"OPTIONS {{indexConfig: {{`vector.dimensions`: {dimension}, `vector.similarity_function`: 'cosine'}}}}"
    )


def all_schema_queries(embedding_dimension: int = 384) -> List[str]:
    """Return all schema initialization statements in execution order."""
    return [*CONSTRAINT_QUERIES, *INDEX_QUERIES, vector_index_query(embedding_dimension)]
