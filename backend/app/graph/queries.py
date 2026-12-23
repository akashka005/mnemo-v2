"""Parameterized Cypher queries for the MNEMO v2 temporal knowledge graph."""

from __future__ import annotations

UPSERT_ENTITY = """
MERGE (e:Entity {entity_id: $entity_id})
SET e.name = $name,
    e.canonical_name = $canonical_name,
    e.entity_type = $entity_type,
    e.aliases = $aliases,
    e.description = $description,
    e.metadata_json = $metadata_json,
    e.created_at = $created_at,
    e.updated_at = $updated_at
RETURN e
"""

FIND_ENTITY_BY_CANONICAL = """
MATCH (e:Entity)
WHERE e.canonical_name = $canonical_name OR $canonical_name IN e.aliases
RETURN e
LIMIT 1
"""

UPSERT_SOURCE = """
MERGE (s:Source {source_id: $source_id})
SET s.name = $name,
    s.source_type = $source_type,
    s.uri = $uri,
    s.author = $author,
    s.reliability_score = $reliability_score,
    s.is_authoritative = $is_authoritative,
    s.independence_group = $independence_group,
    s.content_hash = $content_hash,
    s.published_at = $published_at,
    s.ingested_at = $ingested_at,
    s.metadata_json = $metadata_json
RETURN s
"""

UPSERT_FACT = """
MERGE (f:Fact {fact_id: $fact_id})
SET f.subject_id = $subject_id,
    f.subject_name = $subject_name,
    f.predicate = $predicate,
    f.object = $object,
    f.object_id = $object_id,
    f.statement = $statement,
    f.confidence = $confidence,
    f.evidence_strength = $evidence_strength,
    f.valid_from = $valid_from,
    f.valid_until = $valid_until,
    f.recorded_at = $recorded_at,
    f.superseded_by = $superseded_by,
    f.status = $status,
    f.source_ids = $source_ids,
    f.independence_groups = $independence_groups,
    f.decision_id = $decision_id,
    f.conflict_ids = $conflict_ids,
    f.retrieval_count = $retrieval_count,
    f.last_retrieved_at = $last_retrieved_at,
    f.embedding = $embedding,
    f.metadata_json = $metadata_json
WITH f
OPTIONAL MATCH (subj:Entity {entity_id: $subject_id})
FOREACH (_ IN CASE WHEN subj IS NOT NULL THEN [1] ELSE [] END |
    MERGE (subj)-[:SUBJECT_OF]->(f)
)
WITH f
OPTIONAL MATCH (obj:Entity {entity_id: $object_id})
FOREACH (_ IN CASE WHEN obj IS NOT NULL THEN [1] ELSE [] END |
    MERGE (f)-[:OBJECT_OF]->(obj)
)
RETURN f
"""

LINK_FACT_SOURCE = """
MATCH (f:Fact {fact_id: $fact_id})
MATCH (s:Source {source_id: $source_id})
MERGE (f)-[:SUPPORTED_BY]->(s)
"""

UPSERT_DECISION = """
MERGE (d:Decision {decision_id: $decision_id})
SET d.incoming_fact_summary = $incoming_fact_summary,
    d.incoming_fact_id = $incoming_fact_id,
    d.existing_fact_ids = $existing_fact_ids,
    d.selected_state = $selected_state,
    d.evidence_json = $evidence_json,
    d.confidence = $confidence,
    d.uncertainty = $uncertainty,
    d.rationale = $rationale,
    d.proposed_operation = $proposed_operation,
    d.agent_responsible = $agent_responsible,
    d.source_ids = $source_ids,
    d.event_id = $event_id,
    d.conflict_id = $conflict_id,
    d.timestamp = $timestamp,
    d.metadata_json = $metadata_json
WITH d
OPTIONAL MATCH (f:Fact {fact_id: $incoming_fact_id})
FOREACH (_ IN CASE WHEN f IS NOT NULL THEN [1] ELSE [] END |
    MERGE (f)-[:CREATED_BY]->(d)
    MERGE (d)-[:EVOLVES]->(f)
)
RETURN d
"""

UPSERT_CONFLICT = """
MERGE (c:Conflict {conflict_id: $conflict_id})
SET c.existing_fact_id = $existing_fact_id,
    c.incoming_fact_id = $incoming_fact_id,
    c.conflicting_fact_ids = $conflicting_fact_ids,
    c.source_ids = $source_ids,
    c.existing_confidence = $existing_confidence,
    c.incoming_confidence = $incoming_confidence,
    c.conflict_classification = $conflict_classification,
    c.severity = $severity,
    c.detected_at = $detected_at,
    c.status = $status,
    c.resolution_outcome = $resolution_outcome,
    c.resolution_rationale = $resolution_rationale,
    c.resolved_by = $resolved_by,
    c.resolved_at = $resolved_at,
    c.decision_id = $decision_id,
    c.metadata_json = $metadata_json
WITH c
OPTIONAL MATCH (f1:Fact {fact_id: $existing_fact_id})
FOREACH (_ IN CASE WHEN f1 IS NOT NULL THEN [1] ELSE [] END |
    MERGE (f1)-[:CONFLICTS_WITH]->(c)
)
WITH c
OPTIONAL MATCH (f2:Fact {fact_id: $incoming_fact_id})
FOREACH (_ IN CASE WHEN f2 IS NOT NULL THEN [1] ELSE [] END |
    MERGE (f2)-[:CONFLICTS_WITH]->(c)
)
RETURN c
"""

UPSERT_EVENT = """
MERGE (ev:Event {event_id: $event_id})
SET ev.event_type = $event_type,
    ev.decision_state = $decision_state,
    ev.decision_id = $decision_id,
    ev.previous_fact_id = $previous_fact_id,
    ev.new_fact_id = $new_fact_id,
    ev.conflict_id = $conflict_id,
    ev.reason = $reason,
    ev.source_ids = $source_ids,
    ev.timestamp = $timestamp,
    ev.reversible = $reversible,
    ev.reverted = $reverted,
    ev.reverted_by_event_id = $reverted_by_event_id,
    ev.before_snapshot_json = $before_snapshot_json,
    ev.after_snapshot_json = $after_snapshot_json,
    ev.actor = $actor
RETURN ev
"""

VECTOR_SEARCH_FACTS = """
CALL db.index.vector.queryNodes('fact_embedding_idx', $top_k, $embedding)
YIELD node, score
RETURN node.fact_id AS fact_id, score
ORDER BY score DESC
"""

MULTI_HOP_ENTITY_FACTS = """
MATCH (e:Entity)
WHERE e.entity_id IN $entity_ids
MATCH (e)-[:SUBJECT_OF|OBJECT_OF*1..2]-(f:Fact)
RETURN DISTINCT f.fact_id AS fact_id
LIMIT $limit
"""
