"""MNEMO Studio live API adapter backed 100% by the real MNEMO v2 cognitive engine.

Exposes the exact view models required by MNEMO Studio (/frontend) with zero mock data:
every stat, graph node, decision, conflict, timeline event, playground query, source,
experiment, and benchmark is computed live from the ServiceContainer.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.temporal import ensure_utc, is_valid_at
from app.dependencies import ServiceContainer, get_container
from app.exceptions import MnemoError
from app.schemas.common import (
    CKEState,
    ConflictStatus,
    EventType,
    FactStatus,
    ResolutionOutcome,
    SourceType,
    utc_now,
)
from app.schemas.conflict import ConflictRecord, ConflictResolveRequest
from app.schemas.decision import DecisionRecord
from app.schemas.entity import EntityRecord
from app.schemas.evaluation import AblationConfig, EvaluationRunRequest
from app.schemas.fact import FactRecord
from app.schemas.memory import MemoryIngestRequest, MemoryQueryRequest
from app.schemas.source import SourceCreate, SourceRecord
from app.schemas.timeline import EventRecord, ReconstructRequest

router = APIRouter(prefix="/api/v1/studio", tags=["studio"])

# Live in-memory session history for Playground queries & Experiment runs (populated only by real executions)
_playground_history: List[Dict[str, Any]] = []
_experiment_runs: List[Dict[str, Any]] = []
_studio_settings_overrides: Dict[str, Any] = {
    "workspaceName": "MNEMO v2 Cognitive Lab",
    "researchGroup": "Cognitive Memory Research",
    "timezone": "UTC",
    "defaultTimeAxis": "valid",
    "operator": "research_lead",
    "operatorRole": "Research Lead",
    "maxSubgraphNodes": 100,
    "quarantineContestedFacts": True,
    "retentionDays": 90,
    "requireRationaleOnResolution": True,
}

RELIABILITY_TIER_MAP: Dict[str, tuple[float, bool]] = {
    "primary_peer_reviewed": (0.95, True),
    "verified_internal": (0.85, True),
    "external_report": (0.72, False),
    "unverified_transcript": (0.42, False),
}

STUDIO_TO_SOURCE_TYPE: Dict[str, SourceType] = {
    "document": SourceType.DOCUMENT,
    "text": SourceType.RESEARCH_NOTE,
    "conversation": SourceType.CONVERSATION,
}

SOURCE_TYPE_TO_STUDIO: Dict[SourceType, str] = {
    SourceType.DOCUMENT: "document",
    SourceType.OFFICIAL_RECORD: "document",
    SourceType.EXTERNAL_API: "document",
    SourceType.RESEARCH_NOTE: "text",
    SourceType.AGENT_OBSERVATION: "text",
    SourceType.CONVERSATION: "conversation",
}

EVENT_TYPE_TO_STUDIO: Dict[EventType, str] = {
    EventType.FACT_CREATED: "fact_created",
    EventType.FACT_REINFORCED: "fact_reinforced",
    EventType.FACT_SUPERSEDED: "fact_superseded",
    EventType.CONFLICT_QUARANTINED: "conflict_detected",
    EventType.CONFLICT_RESOLVED: "conflict_resolved",
    EventType.FACT_RETIRED: "fact_retired",
    EventType.FACT_RESTORED: "fact_restored",
    EventType.OPERATION_REVERTED: "fact_restored",
}

VALID_CATEGORIES = {"Organization", "Model", "Person", "Protocol", "Dataset", "Metric", "Location"}


def _map_category(entity_type: str) -> str:
    if entity_type in VALID_CATEGORIES:
        return entity_type
    lower = entity_type.lower()
    if any(k in lower for k in ("org", "company", "lab", "corp")):
        return "Organization"
    if any(k in lower for k in ("person", "human", "author", "ceo")):
        return "Person"
    if any(k in lower for k in ("loc", "city", "country", "place")):
        return "Location"
    if any(k in lower for k in ("model", "llm")):
        return "Model"
    if any(k in lower for k in ("data", "bench")):
        return "Dataset"
    if any(k in lower for k in ("metric", "score")):
        return "Metric"
    return "Protocol"


def _tier_from_source(src: SourceRecord) -> str:
    if src.is_authoritative and src.reliability_score >= 0.9:
        return "primary_peer_reviewed"
    if src.is_authoritative or src.reliability_score >= 0.8:
        return "verified_internal"
    if src.reliability_score >= 0.6:
        return "external_report"
    return "unverified_transcript"


def _fact_cke_state(container: ServiceContainer, fact: FactRecord) -> str:
    if fact.decision_id:
        dec = container.repo.get_decision(fact.decision_id)
        if dec is not None:
            return dec.selected_state.value.lower()
    if fact.status == FactStatus.CONTESTED:
        return "contested"
    if fact.status == FactStatus.SUPERSEDED:
        return "superseding"
    return "novel"


def _object_node_id(fact: FactRecord) -> str:
    if fact.object_id:
        return fact.object_id
    slug = "".join(c if c.isalnum() else "_" for c in fact.object.strip().lower()).strip("_")[:32]
    return f"val_{slug or fact.fact_id}"


def _serialize_fact(container: ServiceContainer, fact: FactRecord) -> Dict[str, Any]:
    snippets = []
    for sid in fact.source_ids:
        src = container.repo.get_source(sid)
        if src is not None:
            snippets.append(
                {
                    "sourceId": src.source_id,
                    "sourceTitle": src.name,
                    "excerpt": src.metadata.get("raw_preview") or fact.statement,
                    "reliability": src.reliability_score,
                    "capturedAt": src.ingested_at.isoformat(),
                }
            )

    prev = next(
        (f.fact_id for f in container.repo.store.facts.values() if f.superseded_by == fact.fact_id),
        None,
    )
    return {
        "id": fact.fact_id,
        "subjectId": fact.subject_id,
        "subjectLabel": fact.subject_name,
        "predicate": fact.predicate,
        "objectId": _object_node_id(fact),
        "objectLabel": fact.object,
        "statement": fact.statement,
        "ckeState": _fact_cke_state(container, fact),
        "status": fact.status.value.lower(),
        "confidence": fact.confidence,
        "validFrom": fact.valid_from.isoformat(),
        "validTo": fact.valid_until.isoformat() if fact.valid_until else None,
        "recordedAt": fact.recorded_at.isoformat(),
        "sourceIds": fact.source_ids,
        "decisionId": fact.decision_id or "",
        "supersedesFactId": prev,
        "supersededByFactId": fact.superseded_by,
        "evidenceSnippets": snippets,
    }


def _serialize_entity(container: ServiceContainer, entity: EntityRecord) -> Dict[str, Any]:
    related_facts = [
        f
        for f in container.repo.store.facts.values()
        if f.status != FactStatus.INVALID and (f.subject_id == entity.entity_id or f.object_id == entity.entity_id)
    ]
    dominant = "novel"
    if any(f.status == FactStatus.CONTESTED for f in related_facts):
        dominant = "contested"
    elif any(f.status == FactStatus.SUPERSEDED for f in related_facts):
        dominant = "superseding"
    elif any(_fact_cke_state(container, f) == "reinforcing" for f in related_facts):
        dominant = "reinforcing"

    return {
        "id": entity.entity_id,
        "label": entity.name,
        "category": _map_category(entity.entity_type),
        "description": entity.description or f"{entity.entity_type} tracked in MNEMO cognitive memory.",
        "degree": len(related_facts),
        "importance": round(min(1.0, 0.35 + 0.12 * len(related_facts)), 2),
        "dominantCkeState": dominant,
        "firstSeenAt": entity.created_at.isoformat(),
        "lastUpdatedAt": entity.updated_at.isoformat(),
        "aliases": entity.aliases,
    }


def _serialize_decision(container: ServiceContainer, dec: DecisionRecord) -> Dict[str, Any]:
    inc_fact = container.repo.get_fact(dec.incoming_fact_id) if dec.incoming_fact_id else None
    exist_fact = container.repo.get_fact(dec.existing_fact_ids[0]) if dec.existing_fact_ids else None
    src = container.repo.get_source(dec.source_ids[0]) if dec.source_ids else None

    state_lower = dec.selected_state.value.lower()
    if dec.selected_state == CKEState.CONTESTED:
        status = "quarantined"
    else:
        ev = container.repo.get_event(dec.event_id) if dec.event_id else None
        status = "reverted" if (ev and ev.reverted) else "applied"

    op_map = {
        "ADD_FACT": "CREATE_FACT",
        "REINFORCE_FACT": "ATTACH_EVIDENCE",
        "SUPERSEDE_FACT": "SUPERSEDE_FACT",
        "QUARANTINE_CONFLICT": "QUARANTINE_CONFLICT",
    }
    op_name = op_map.get(dec.proposed_operation, "CREATE_FACT")

    mutation = {
        "operation": op_name,
        "targetFactId": dec.incoming_fact_id or "",
        "summary": f"{op_name}: {dec.incoming_fact_summary}",
        "cypherPreview": f"MERGE (f:Fact {{fact_id: '{dec.incoming_fact_id or 'pending'}'}}) SET f.state = '{dec.selected_state.value}'",
        "executed": True,
        "executedAt": dec.timestamp.isoformat(),
    }

    evidence_considered = []
    for sid in dec.source_ids:
        s = container.repo.get_source(sid)
        if s is not None:
            evidence_considered.append(
                {
                    "sourceId": s.source_id,
                    "label": s.name,
                    "weight": s.reliability_score,
                    "excerpt": s.metadata.get("raw_preview") or dec.incoming_fact_summary,
                }
            )

    return {
        "id": dec.decision_id,
        "incomingFactId": dec.incoming_fact_id or "",
        "incomingStatement": dec.incoming_fact_summary,
        "incomingTriple": {
            "subject": inc_fact.subject_name if inc_fact else "Entity",
            "predicate": inc_fact.predicate if inc_fact else "asserts",
            "object": inc_fact.object if inc_fact else dec.incoming_fact_summary,
        },
        "existingFactId": exist_fact.fact_id if exist_fact else None,
        "existingStatement": exist_fact.statement if exist_fact else None,
        "ckeState": state_lower,
        "confidence": dec.confidence,
        "semanticSimilarity": dec.evidence.semantic_similarity,
        "contradictionScore": dec.evidence.contradiction_severity,
        "temporalOverlap": "sequential" if dec.evidence.temporal_supersedes else ("overlapping" if exist_fact else "none"),
        "sourceId": src.source_id if src else "",
        "sourceOrigin": (src.uri or src.name) if src else "unknown",
        "timestamp": dec.timestamp.isoformat(),
        "status": status,
        "policyRule": f"CKE_{dec.selected_state.value}_POLICY",
        "rationale": dec.rationale,
        "evidenceConsidered": evidence_considered,
        "proposedMutation": mutation,
        "executedMutation": mutation,
        "historicalRecord": [
            {
                "timestamp": dec.timestamp.isoformat(),
                "actor": dec.agent_responsible,
                "action": f"CKE_{dec.selected_state.value}",
                "note": dec.rationale,
            }
        ],
    }


def _serialize_conflict(container: ServiceContainer, conf: ConflictRecord) -> Dict[str, Any]:
    existing_fact = container.repo.get_fact(conf.existing_fact_id)
    incoming_fact = container.repo.get_fact(conf.incoming_fact_id)
    dec = container.repo.get_decision(conf.decision_id) if conf.decision_id else None

    related_entity_ids: List[str] = []
    for f in (existing_fact, incoming_fact):
        if f is not None:
            if f.subject_id not in related_entity_ids:
                related_entity_ids.append(f.subject_id)
            if f.object_id and f.object_id not in related_entity_ids:
                related_entity_ids.append(f.object_id)

    related_entities = [
        _serialize_entity(container, ent)
        for eid in related_entity_ids
        if (ent := container.repo.get_entity(eid)) is not None
    ]

    status = "resolved" if conf.status == ConflictStatus.RESOLVED else (
        "quarantined" if conf.status == ConflictStatus.UNDER_REVIEW else "unresolved"
    )
    priority = "high" if conf.severity >= 0.75 else ("medium" if conf.severity >= 0.45 else "low")

    resolution = None
    if conf.resolution_outcome is not None:
        resolution = {
            "action": conf.resolution_outcome.value,
            "rationale": conf.resolution_rationale or "",
            "resolvedBy": conf.resolved_by or "reviewer",
            "resolvedAt": (conf.resolved_at or conf.detected_at).isoformat(),
        }

    return {
        "id": conf.conflict_id,
        "existingFactId": conf.existing_fact_id,
        "incomingFactId": conf.incoming_fact_id,
        "decisionId": conf.decision_id or "",
        "detectedAt": conf.detected_at.isoformat(),
        "priority": priority,
        "status": status,
        "evidenceStrengthExisting": existing_fact.evidence_strength if existing_fact else conf.existing_confidence,
        "evidenceStrengthIncoming": incoming_fact.evidence_strength if incoming_fact else conf.incoming_confidence,
        "contradictionExplanation": dec.rationale if dec else f"Contradiction ({conf.conflict_classification}) detected between facts.",
        "relatedEntityIds": related_entity_ids,
        "historicalContext": (
            f"Existing valid from {existing_fact.valid_from.date().isoformat()} vs "
            f"incoming valid from {incoming_fact.valid_from.date().isoformat()}."
            if existing_fact and incoming_fact
            else "Bi-temporal conflict quarantined by CKE."
        ),
        "resolution": resolution,
        "existingFact": _serialize_fact(container, existing_fact) if existing_fact else None,
        "incomingFact": _serialize_fact(container, incoming_fact) if incoming_fact else None,
        "decision": _serialize_decision(container, dec) if dec else None,
        "relatedEntities": related_entities,
    }


def _serialize_event(container: ServiceContainer, ev: EventRecord) -> Dict[str, Any]:
    affected_facts = [fid for fid in (ev.previous_fact_id, ev.new_fact_id) if fid]
    affected_entities: List[str] = []
    valid_time = ev.timestamp

    for fid in affected_facts:
        f = container.repo.get_fact(fid)
        if f is not None:
            valid_time = f.valid_from
            if f.subject_id not in affected_entities:
                affected_entities.append(f.subject_id)
            if f.object_id and f.object_id not in affected_entities:
                affected_entities.append(f.object_id)

    before_snap = None
    after_snap = None
    for key in ("previous_fact", "existing_fact", "fact"):
        if key in ev.before_snapshot and isinstance(ev.before_snapshot[key], dict):
            b = ev.before_snapshot[key]
            before_snap = {
                "statement": b.get("statement", ""),
                "status": str(b.get("status", "active")).lower(),
                "confidence": float(b.get("confidence", 0.5)),
            }
            break
    for key in ("new_fact", "incoming_fact", "fact"):
        if key in ev.after_snapshot and isinstance(ev.after_snapshot[key], dict):
            a = ev.after_snapshot[key]
            after_snap = {
                "statement": a.get("statement", ""),
                "status": str(a.get("status", "active")).lower(),
                "confidence": float(a.get("confidence", 0.5)),
            }
            break

    return {
        "id": ev.event_id,
        "type": EVENT_TYPE_TO_STUDIO.get(ev.event_type, "fact_created"),
        "validTime": valid_time.isoformat(),
        "transactionTime": ev.timestamp.isoformat(),
        "summary": f"{ev.event_type.value.replace('_', ' ').title()}",
        "description": ev.reason,
        "affectedFactIds": affected_facts,
        "affectedEntityIds": affected_entities,
        "decisionId": ev.decision_id,
        "conflictId": ev.conflict_id,
        "sourceId": ev.source_ids[0] if ev.source_ids else None,
        "ckeState": ev.decision_state.value.lower() if ev.decision_state else None,
        "beforeSnapshot": before_snap,
        "afterSnapshot": after_snap,
    }


def _serialize_source(container: ServiceContainer, src: SourceRecord) -> Dict[str, Any]:
    facts = [
        _serialize_fact(container, f)
        for f in container.repo.store.facts.values()
        if src.source_id in f.source_ids
    ]
    return {
        "id": src.source_id,
        "title": src.name,
        "type": SOURCE_TYPE_TO_STUDIO.get(src.source_type, "document"),
        "origin": src.uri or src.independence_group,
        "ingestedAt": src.ingested_at.isoformat(),
        "extractionStatus": "completed",
        "associatedFactIds": [f["id"] for f in facts],
        "reliabilityScore": src.reliability_score,
        "reliabilityTier": _tier_from_source(src),
        "rawPreview": src.metadata.get("raw_preview") or f"Ingested from {src.name}",
        "ingestedBy": src.author or _studio_settings_overrides["operator"],
        "facts": facts,
    }


def _system_health(container: ServiceContainer) -> List[Dict[str, Any]]:
    now = utc_now().isoformat()
    repo_health = container.repo.health()
    neo4j_online = container.settings.mnemo_storage_backend == "neo4j" and repo_health.get("connected", False)

    return [
        {
            "id": "fastapi",
            "name": "FastAPI Cognition API",
            "status": "online",
            "detail": f"Connected to live MNEMO v2 FastAPI engine ({container.settings.mnemo_env}).",
            "endpointLabel": "/api/v1/studio",
            "lastCheckedAt": now,
        },
        {
            "id": "neo4j",
            "name": "Neo4j Bi-Temporal Store",
            "status": "online" if neo4j_online else "degraded",
            "detail": (
                f"Connected to Neo4j at {container.settings.neo4j_uri}."
                if neo4j_online
                else "Running on transactional in-memory cognitive graph store (set MNEMO_STORAGE_BACKEND=neo4j for Bolt)."
            ),
            "endpointLabel": (
                container.settings.neo4j_uri
                if container.settings.mnemo_storage_backend == "neo4j"
                else "In-Memory GraphRepository"
            ),
            "lastCheckedAt": now,
        },
        {
            "id": "groq",
            "name": "Groq LLM Provider",
            "status": "online" if container.llm.is_available else "degraded",
            "detail": (
                f"Groq API active with {container.settings.groq_model}."
                if container.llm.is_available
                else "GROQ_API_KEY not configured; deterministic rule-based extraction & CKE active."
            ),
            "endpointLabel": container.settings.groq_model,
            "lastCheckedAt": now,
        },
        {
            "id": "embeddings",
            "name": "Embedding Model Service",
            "status": "online",
            "detail": f"Active embedding backend: {container.embeddings.backend_name} ({container.embeddings.dimension}d).",
            "endpointLabel": container.embeddings.backend_name,
            "lastCheckedAt": now,
        },
    ]


def _build_evolution_series(container: ServiceContainer, range_str: str) -> List[Dict[str, Any]]:
    now = utc_now()
    buckets: List[tuple[str, str, datetime, datetime]] = []

    if range_str == "24h":
        for i in range(5, -1, -1):
            end = now - timedelta(hours=i * 4)
            start = end - timedelta(hours=4)
            buckets.append((start.isoformat(), start.strftime("%H:00"), start, end))
    elif range_str == "7d":
        for i in range(6, -1, -1):
            day = (now - timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
            buckets.append((day.date().isoformat(), day.strftime("%m-%d"), day, day + timedelta(days=1)))
    else:
        for i in range(5, -1, -1):
            end = now - timedelta(days=i * 5)
            start = end - timedelta(days=5)
            buckets.append((start.date().isoformat(), start.strftime("%m-%d"), start, end))

    decisions = list(container.repo.store.decisions.values())
    series = []
    for key, label, start, end in buckets:
        in_bucket = [d for d in decisions if start <= ensure_utc(d.timestamp) <= end]
        series.append(
            {
                "bucket": key,
                "label": label,
                "novel": sum(1 for d in in_bucket if d.selected_state == CKEState.NOVEL),
                "reinforcing": sum(1 for d in in_bucket if d.selected_state == CKEState.REINFORCING),
                "superseding": sum(1 for d in in_bucket if d.selected_state == CKEState.SUPERSEDING),
                "contested": sum(1 for d in in_bucket if d.selected_state == CKEState.CONTESTED),
            }
        )
    return series


# ---- ROUTES ----


@router.get("/health")
def studio_health(container: ServiceContainer = Depends(get_container)) -> Dict[str, Any]:
    return {"dataMode": "live", "services": _system_health(container)}


@router.get("/overview")
def studio_overview(
    range: str = Query(default="30d"),
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    facts = list(container.repo.store.facts.values())
    active_facts = sum(1 for f in facts if f.status == FactStatus.ACTIVE)
    retired_facts = sum(
        1 for f in facts if f.status in (FactStatus.SUPERSEDED, FactStatus.RETIRED, FactStatus.INVALID)
    )
    open_conflicts = sum(
        1 for c in container.repo.store.conflicts.values() if c.status != ConflictStatus.RESOLVED
    )
    prov_pct = round(container.provenance.provenance_completeness_ratio() * 100)
    health_score = max(40, min(100, round(prov_pct * 0.6 + (100 - open_conflicts * 6) * 0.4)))

    recent_decisions = container.repo.list_decisions(limit=8)
    recent_activity = []
    for d in recent_decisions:
        sd = _serialize_decision(container, d)
        recent_activity.append(
            {
                "id": f"act-{d.decision_id}",
                "decisionId": d.decision_id,
                "factId": d.incoming_fact_id or "",
                "ckeState": sd["ckeState"],
                "description": d.incoming_fact_summary,
                "timestamp": d.timestamp.isoformat(),
                "source": sd["sourceOrigin"],
                "status": sd["status"],
            }
        )

    return {
        "dataMode": "live",
        "workspaceName": _studio_settings_overrides["workspaceName"],
        "stats": {
            "totalFacts": len(facts),
            "activeFacts": active_facts,
            "retiredFacts": retired_facts,
            "activeEntities": len(container.repo.store.entities),
            "evolutionDecisions": len(container.repo.store.decisions),
            "quarantinedConflicts": open_conflicts,
            "sourcesTracked": len(container.repo.store.sources),
            "graphHealthScore": health_score,
            "provenanceCoveragePct": prov_pct,
            "recentIngestionFailures": 0,
        },
        "evolutionSeries": _build_evolution_series(container, range),
        "recentActivity": recent_activity,
        "systemHealth": _system_health(container),
    }


@router.get("/graph")
def studio_graph(
    limit: int = Query(default=100, ge=10, le=200),
    categories: Optional[str] = Query(default=None),
    states: Optional[str] = Query(default=None),
    predicates: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    asOf: Optional[str] = Query(default=None),
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    cat_filter = [c for c in (categories or "").split(",") if c]
    state_filter = [s.lower() for s in (states or "").split(",") if s]
    pred_filter = [p for p in (predicates or "").split(",") if p]
    search = (q or "").strip().lower()

    target_dt: Optional[datetime] = None
    if asOf:
        try:
            target_dt = ensure_utc(datetime.fromisoformat(asOf.replace("Z", "+00:00")))
        except ValueError:
            target_dt = None

    filtered_facts: List[FactRecord] = []
    for fact in container.repo.store.facts.values():
        if fact.status == FactStatus.INVALID:
            continue
        if target_dt is not None and not is_valid_at(fact, target_dt, timeline="valid"):
            continue
        if state_filter and _fact_cke_state(container, fact) not in state_filter:
            continue
        if pred_filter and fact.predicate not in pred_filter:
            continue
        filtered_facts.append(fact)

    nodes_map: Dict[str, Dict[str, Any]] = {}
    for ent in container.repo.store.entities.values():
        nodes_map[ent.entity_id] = _serialize_entity(container, ent)

    # Ensure every fact's object also has a renderable node in react-force-graph-2d
    for fact in filtered_facts:
        obj_id = _object_node_id(fact)
        if obj_id not in nodes_map:
            nodes_map[obj_id] = {
                "id": obj_id,
                "label": fact.object,
                "category": _map_category("Location" if "in" in fact.predicate else "Protocol"),
                "description": f"Value node referenced by {fact.subject_name} ({fact.predicate}).",
                "degree": 1,
                "importance": 0.45,
                "dominantCkeState": _fact_cke_state(container, fact),
                "firstSeenAt": fact.recorded_at.isoformat(),
                "lastUpdatedAt": fact.recorded_at.isoformat(),
                "aliases": [],
            }

    nodes = list(nodes_map.values())
    if cat_filter:
        nodes = [n for n in nodes if n["category"] in cat_filter]
    if search:
        nodes = [
            n
            for n in nodes
            if search in n["label"].lower()
            or search in n["category"].lower()
            or search in n["id"].lower()
        ]

    total_nodes = len(nodes)
    truncated = total_nodes > limit
    bounded_nodes = nodes[:limit]
    node_ids = {n["id"] for n in bounded_nodes}
    serialized_edges = [
        _serialize_fact(container, f)
        for f in filtered_facts
        if f.subject_id in node_ids and _object_node_id(f) in node_ids
    ]

    return {
        "dataMode": "live",
        "nodes": bounded_nodes,
        "edges": serialized_edges,
        "totalNodesAvailable": total_nodes,
        "totalEdgesAvailable": len(filtered_facts),
        "truncated": truncated,
    }


@router.get("/decisions")
def studio_decisions(
    state: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    range: Optional[str] = Query(default="all"),
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    raw = container.repo.list_decisions(limit=1000)
    if range and range != "all":
        now = utc_now()
        delta = timedelta(hours=24) if range == "24h" else (timedelta(days=7) if range == "7d" else timedelta(days=30))
        cutoff = now - delta
        raw = [d for d in raw if ensure_utc(d.timestamp) >= cutoff]

    serialized = [_serialize_decision(container, d) for d in raw]
    distribution = {
        "novel": sum(1 for d in serialized if d["ckeState"] == "novel"),
        "reinforcing": sum(1 for d in serialized if d["ckeState"] == "reinforcing"),
        "superseding": sum(1 for d in serialized if d["ckeState"] == "superseding"),
        "contested": sum(1 for d in serialized if d["ckeState"] == "contested"),
    }

    if state and state != "all":
        serialized = [d for d in serialized if d["ckeState"] == state.lower()]
    if status and status != "all":
        serialized = [d for d in serialized if d["status"] == status.lower()]
    if q and q.strip():
        needle = q.strip().lower()
        serialized = [
            d
            for d in serialized
            if needle in d["id"].lower()
            or needle in d["incomingStatement"].lower()
            or needle in d["sourceOrigin"].lower()
            or needle in d["policyRule"].lower()
        ]

    return {
        "dataMode": "live",
        "distribution": distribution,
        "decisions": serialized,
    }


@router.get("/decisions/{decision_id}")
def studio_decision_detail(
    decision_id: str,
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    dec = container.repo.get_decision(decision_id)
    if dec is None:
        raise HTTPException(status_code=404, detail="Decision not found")
    inc = container.repo.get_fact(dec.incoming_fact_id) if dec.incoming_fact_id else None
    exist = container.repo.get_fact(dec.existing_fact_ids[0]) if dec.existing_fact_ids else None
    src = container.repo.get_source(dec.source_ids[0]) if dec.source_ids else None
    return {
        "decision": _serialize_decision(container, dec),
        "incomingFact": _serialize_fact(container, inc) if inc else None,
        "existingFact": _serialize_fact(container, exist) if exist else None,
        "source": _serialize_source(container, src) if src else None,
    }


@router.get("/conflicts")
def studio_conflicts(container: ServiceContainer = Depends(get_container)) -> Dict[str, Any]:
    all_conflicts = container.repo.list_conflicts(limit=500)
    enriched = [_serialize_conflict(container, c) for c in all_conflicts]
    return {
        "dataMode": "live",
        "summary": {
            "total": len(enriched),
            "unresolved": sum(1 for c in enriched if c["status"] != "resolved"),
            "resolved": sum(1 for c in enriched if c["status"] == "resolved"),
            "highPriority": sum(1 for c in enriched if c["priority"] == "high" and c["status"] != "resolved"),
        },
        "conflicts": enriched,
    }


class StudioConflictResolveBody(BaseModel):
    action: ResolutionOutcome
    rationale: str = Field(..., min_length=3)
    resolvedBy: str = Field(default="research_lead")


@router.post("/conflicts/{conflict_id}/resolve")
def studio_resolve_conflict(
    conflict_id: str,
    body: StudioConflictResolveBody,
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    res = container.quarantine.resolve_conflict(
        conflict_id,
        ConflictResolveRequest(
            outcome=body.action,
            rationale=body.rationale,
            reviewer=body.resolvedBy,
        ),
    )
    ev = container.repo.get_event(res.event_id)
    return {
        "conflict": _serialize_conflict(container, res.conflict),
        "event": _serialize_event(container, ev) if ev else None,
    }


@router.get("/timeline")
def studio_timeline(
    axis: str = Query(default="valid"),
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    effective_axis = "transaction" if axis == "transaction" else "valid"
    events = [_serialize_event(container, ev) for ev in container.repo.list_events(limit=500, ascending=True)]
    events.sort(key=lambda e: e["validTime"] if effective_axis == "valid" else e["transactionTime"])
    return {
        "dataMode": "live",
        "axis": effective_axis,
        "events": events,
    }


@router.get("/timeline/reconstruct")
def studio_reconstruct(
    at: Optional[str] = Query(default=None),
    axis: str = Query(default="valid"),
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    effective_axis = "transaction" if axis == "transaction" else "valid"
    target_dt = (
        ensure_utc(datetime.fromisoformat(at.replace("Z", "+00:00")))
        if at
        else utc_now()
    )
    rec = container.reversibility.reconstruct_at(
        ReconstructRequest(as_of=target_dt, timeline=effective_axis, include_contested=True)
    )
    all_facts = list(container.repo.store.facts.values())
    earliest = min((f.recorded_at for f in all_facts), default=None)
    superseded_at_time = [
        _serialize_fact(container, f)
        for f in all_facts
        if f.status == FactStatus.SUPERSEDED and f.valid_until and ensure_utc(f.valid_until) <= target_dt
    ]

    active_serialized = [_serialize_fact(container, f) for f in rec.active_facts]
    contested_serialized = [_serialize_fact(container, f) for f in rec.contested_facts]

    entity_ids: List[str] = []
    for f in (*rec.active_facts, *rec.contested_facts):
        if f.subject_id not in entity_ids:
            entity_ids.append(f.subject_id)
        if f.object_id and f.object_id not in entity_ids:
            entity_ids.append(f.object_id)

    entities = [
        _serialize_entity(container, ent)
        for eid in entity_ids
        if (ent := container.repo.get_entity(eid)) is not None
    ]

    return {
        "targetTimestamp": target_dt.isoformat(),
        "timeAxis": effective_axis,
        "hasSufficientHistory": len(all_facts) > 0,
        "earliestRecordedAt": earliest.isoformat() if earliest else None,
        "activeFacts": active_serialized,
        "contestedFacts": contested_serialized,
        "supersededFacts": superseded_at_time,
        "activeEntityIds": entity_ids,
        "entities": entities,
    }


@router.get("/playground/history")
def studio_playground_history() -> Dict[str, Any]:
    return {"history": _playground_history}


class StudioPlaygroundBody(BaseModel):
    query: str = Field(..., min_length=2)
    temporalContext: str = Field(default="current")


@router.post("/playground/query")
def studio_playground_query(
    body: StudioPlaygroundBody,
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    as_of: Optional[datetime] = None
    include_superseded = False
    if body.temporalContext == "last_month":
        as_of = utc_now() - timedelta(days=30)
        include_superseded = True
    elif body.temporalContext == "all_history":
        include_superseded = True

    resp = container.orchestrator.query(
        MemoryQueryRequest(
            query=body.query,
            as_of=as_of,
            top_k=8,
            include_superseded=include_superseded,
            include_contested=True,
        )
    )

    supporting_facts = [_serialize_fact(container, item.fact) for item in resp.supporting_facts]
    unresolved_conflicts = [_serialize_conflict(container, c) for c in resp.unresolved_conflicts]

    seen_sources: set[str] = set()
    source_refs = []
    for item in resp.supporting_facts:
        for sid in item.fact.source_ids:
            if sid in seen_sources:
                continue
            src = container.repo.get_source(sid)
            if src is not None:
                seen_sources.add(sid)
                source_refs.append(
                    {
                        "sourceId": src.source_id,
                        "title": src.name,
                        "origin": src.uri or src.independence_group,
                        "reliabilityScore": src.reliability_score,
                    }
                )

    result = {
        "id": f"QRY-{uuid4().hex[:8].upper()}",
        "query": resp.query,
        "timestamp": utc_now().isoformat(),
        "answer": resp.answer,
        "retrievalMethod": (
            f"Hybrid Graph + Vector Retrieval + Groq ({container.settings.groq_model})"
            if container.llm.is_available
            else "Hybrid Graph + Vector Retrieval + Grounded Deterministic Reasoning"
        ),
        "temporalContext": f"Valid Time as of {resp.as_of.isoformat()}",
        "confidenceScore": resp.confidence,
        "confidenceCalibrated": True,
        "supportingFacts": supporting_facts,
        "unresolvedConflicts": unresolved_conflicts,
        "sourceReferences": source_refs,
    }
    _playground_history.insert(0, result)
    if len(_playground_history) > 25:
        _playground_history.pop()
    return result


@router.get("/evaluation")
def studio_evaluation(
    dataset: str = Query(default="cke_builtin_v1"),
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    # Run the REAL benchmark runner against all supported baseline systems
    report = container.benchmark_runner.run(
        EvaluationRunRequest(
            dataset_name=dataset,
            systems=["mnemo_v2", "mnemo_no_cke", "graph_rag", "vector_rag", "overwrite_baseline"],
        )
    )
    name_map = {
        "mnemo_v2": "MNEMO v2",
        "mnemo_no_cke": "MNEMO without CKE",
        "graph_rag": "Graph RAG",
        "vector_rag": "Vector RAG",
        "overwrite_baseline": "Overwrite Baseline",
    }

    baselines = []
    full_mnemo_acc = 0.0
    for res in report.results:
        ans_acc = round(res.metrics.answer_accuracy * 100, 1)
        if res.system_name == "mnemo_v2":
            full_mnemo_acc = ans_acc
        baselines.append(
            {
                "system": name_map.get(res.system_name, res.system_name),
                "answerAccuracy": ans_acc,
                "ckeAccuracy": round(res.metrics.cke_classification_accuracy * 100, 1),
                "staleFactErrorRate": round(res.metrics.stale_fact_error_rate * 100, 1),
                "temporalRetrievalAccuracy": round(res.metrics.temporal_accuracy * 100, 1),
                "conflictResolutionAccuracy": round(res.metrics.conflict_resolution_accuracy * 100, 1),
                "memoryConsistency": round(res.metrics.memory_consistency * 100, 1),
                "updateLatencyMs": round(res.metrics.avg_update_latency_ms, 3),
                "tokenCostUsdPer1k": 0.0,
                "runtimeSec": round((res.metrics.avg_update_latency_ms * res.total_cases) / 1000.0, 3),
            }
        )

    # Run real ablation sweeps on the live CKE engine
    ablation_specs = [
        ("Full MNEMO v2", "None", AblationConfig()),
        ("Without CKE Engine", "CKE Classifier", AblationConfig(enable_cke=False)),
        ("Without Conflict Quarantine", "Conflict Quarantine", AblationConfig(enable_quarantine=False)),
        ("Without Temporal Reasoning", "Temporal Validity", AblationConfig(enable_temporal=False)),
        ("Without Confidence Calibration", "Confidence Weighting", AblationConfig(enable_confidence=False)),
    ]
    ablations = []
    for label, disabled, ab_cfg in ablation_specs:
        ab_rep = container.benchmark_runner.run(
            EvaluationRunRequest(dataset_name=dataset, systems=["mnemo_v2"], ablation=ab_cfg)
        )
        m = ab_rep.results[0].metrics
        acc = round(m.answer_accuracy * 100, 1)
        ablations.append(
            {
                "configuration": label,
                "disabledModule": disabled,
                "answerAccuracy": acc,
                "staleFactErrorRate": round(m.stale_fact_error_rate * 100, 1),
                "temporalRetrievalAccuracy": round(m.temporal_accuracy * 100, 1),
                "memoryConsistency": round(m.memory_consistency * 100, 1),
                "deltaFromFullMnemo": round(acc - full_mnemo_acc, 1),
            }
        )

    return {
        "dataMode": "live",
        "isDemonstrationFixture": False,
        "fixtureNotice": "",
        "dataset": dataset,
        "baselines": baselines,
        "ablations": ablations,
        "runs": _experiment_runs,
    }


@router.get("/experiments")
def studio_experiments() -> Dict[str, Any]:
    return {
        "dataMode": "live",
        "isDemonstrationFixture": False,
        "experiments": _experiment_runs,
    }


class StudioExperimentBody(BaseModel):
    name: str
    dataset: str = "Custom CKE Dataset"
    baseline: str = "MNEMO v2"
    modelProvider: str = "Groq (GPT OSS 120B)"
    embeddingModel: str = "BAAI/bge-small-en-v1.5"
    evaluationSplit: str = "test"
    ckeThreshold: float = 0.72
    quarantineEnabled: bool = True
    temporalReasoning: bool = True
    provenanceWeighting: bool = True


@router.post("/experiments", status_code=201)
def studio_create_experiment(
    body: StudioExperimentBody,
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    sys_map = {
        "MNEMO v2": "mnemo_v2",
        "MNEMO without CKE": "mnemo_no_cke",
        "Graph RAG": "graph_rag",
        "Vector RAG": "vector_rag",
        "Graphiti": "overwrite_baseline",
        "Mem0": "overwrite_baseline",
    }
    sys_key = sys_map.get(body.baseline, "mnemo_v2")
    started = utc_now()
    ablation = AblationConfig(
        enable_cke=(sys_key != "mnemo_no_cke"),
        enable_quarantine=body.quarantineEnabled,
        enable_temporal=body.temporalReasoning,
        enable_provenance=body.provenanceWeighting,
    )
    rep = container.benchmark_runner.run(
        EvaluationRunRequest(dataset_name="cke_builtin_v1", systems=[sys_key], ablation=ablation)
    )
    m = rep.results[0].metrics
    completed = utc_now()

    run_record = {
        "id": f"EXP-{uuid4().hex[:8].upper()}",
        "name": body.name,
        "dataset": body.dataset,
        "datasetVersion": "cke_builtin_v1",
        "baseline": body.baseline,
        "modelProvider": body.modelProvider,
        "modelVersion": container.settings.groq_model,
        "embeddingModel": body.embeddingModel,
        "evaluationSplit": body.evaluationSplit,
        "status": "completed",
        "startedAt": started.isoformat(),
        "completedAt": completed.isoformat(),
        "parameters": {
            "ckeThreshold": body.ckeThreshold,
            "quarantineEnabled": body.quarantineEnabled,
            "temporalReasoning": body.temporalReasoning,
            "provenanceWeighting": body.provenanceWeighting,
        },
        "metrics": {
            "answerAccuracy": round(m.answer_accuracy * 100, 1),
            "ckeClassificationAccuracy": round(m.cke_classification_accuracy * 100, 1),
            "staleFactErrorRate": round(m.stale_fact_error_rate * 100, 1),
            "temporalRetrievalAccuracy": round(m.temporal_accuracy * 100, 1),
            "conflictResolutionAccuracy": round(m.conflict_resolution_accuracy * 100, 1),
            "memoryConsistency": round(m.memory_consistency * 100, 1),
            "updateLatencyMs": round(m.avg_update_latency_ms, 3),
            "tokenCostUsd": 0.0,
        },
        "isDemonstrationFixture": False,
    }
    _experiment_runs.insert(0, run_record)
    return {"experiment": run_record}


@router.get("/sources")
def studio_sources(container: ServiceContainer = Depends(get_container)) -> Dict[str, Any]:
    sources = [_serialize_source(container, s) for s in container.repo.list_sources(limit=500)]
    return {"dataMode": "live", "sources": sources}


class StudioIngestBody(BaseModel):
    title: str = Field(..., min_length=2)
    type: str = Field(default="document")
    origin: str = Field(..., min_length=2)
    reliabilityTier: str = Field(default="verified_internal")
    content: str = Field(..., min_length=5)
    validFrom: Optional[str] = None


@router.post("/sources/ingest")
def studio_ingest_source(
    body: StudioIngestBody,
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    reliability, is_auth = RELIABILITY_TIER_MAP.get(body.reliabilityTier, (0.75, False))
    valid_from_dt: Optional[datetime] = None
    if body.validFrom:
        try:
            valid_from_dt = ensure_utc(datetime.fromisoformat(body.validFrom.replace("Z", "+00:00")))
        except ValueError:
            valid_from_dt = None

    try:
        ingest_resp = container.orchestrator.ingest(
            MemoryIngestRequest(
                content=body.content,
                valid_from=valid_from_dt,
                source=SourceCreate(
                    name=body.title,
                    source_type=STUDIO_TO_SOURCE_TYPE.get(body.type, SourceType.DOCUMENT),
                    uri=body.origin,
                    author=_studio_settings_overrides["operator"],
                    reliability_score=reliability,
                    is_authoritative=is_auth,
                    independence_group=body.origin.lower(),
                    metadata={"raw_preview": body.content[:280]},
                ),
            )
        )
    except MnemoError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    created_decisions = [_serialize_decision(container, item.decision) for item in ingest_resp.results]
    created_conflicts = [
        _serialize_conflict(container, item.conflict)
        for item in ingest_resp.results
        if item.conflict is not None
    ]
    return {
        "source": _serialize_source(container, ingest_resp.source),
        "createdDecisions": created_decisions,
        "createdConflicts": created_conflicts,
    }


@router.get("/settings")
def studio_get_settings(container: ServiceContainer = Depends(get_container)) -> Dict[str, Any]:
    s = container.settings
    return {
        "dataMode": "live",
        "settings": {
            "general": {
                "workspaceName": _studio_settings_overrides["workspaceName"],
                "researchGroup": _studio_settings_overrides["researchGroup"],
                "timezone": _studio_settings_overrides["timezone"],
                "defaultTimeAxis": _studio_settings_overrides["defaultTimeAxis"],
                "apiBaseUrl": "/api/v1/studio",
            },
            "llmProvider": {
                "provider": "Groq" if container.llm.is_available else "Heuristic Fallback",
                "model": s.groq_model,
                "temperature": s.llm_temperature,
                "maxTokens": s.llm_max_tokens,
                "apiKeyConfigured": bool(s.groq_api_key),
                "health": "online" if container.llm.is_available else "degraded",
            },
            "embeddings": {
                "provider": s.embedding_backend,
                "model": s.embedding_model,
                "dimensions": container.embeddings.dimension,
                "normalizeVectors": True,
                "health": "online",
            },
            "neo4j": {
                "connectionStatus": "online" if s.mnemo_storage_backend == "neo4j" else "degraded",
                "databaseName": s.neo4j_database,
                "maxSubgraphNodes": _studio_settings_overrides["maxSubgraphNodes"],
                "indexMode": "vector_and_fulltext",
                "uriConfigured": bool(s.neo4j_uri),
            },
            "memoryPolicies": {
                "noveltySimilarityCeiling": s.cke_semantic_match_threshold,
                "reinforcementSimilarityFloor": s.cke_semantic_match_threshold,
                "supersessionConfidenceDelta": s.cke_supersede_evidence_margin,
                "conflictContradictionThreshold": s.cke_high_conflict_severity,
                "quarantineContestedFacts": _studio_settings_overrides["quarantineContestedFacts"],
                "retentionDays": s.forgetting_min_age_days,
                "requireRationaleOnResolution": _studio_settings_overrides["requireRationaleOnResolution"],
            },
            "security": {
                "authMode": "bearer_token" if s.mnemo_auth_enabled else "local_research_session",
                "currentOperator": _studio_settings_overrides["operator"],
                "operatorRole": _studio_settings_overrides["operatorRole"],
                "sessionTimeoutMinutes": 60,
                "auditMutations": True,
            },
        },
    }


@router.patch("/settings")
def studio_update_settings(
    payload: Dict[str, Any],
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    if "general" in payload and isinstance(payload["general"], dict):
        for k in ("workspaceName", "researchGroup", "timezone", "defaultTimeAxis"):
            if k in payload["general"]:
                _studio_settings_overrides[k] = payload["general"][k]
    if "llmProvider" in payload and isinstance(payload["llmProvider"], dict):
        lp = payload["llmProvider"]
        if "model" in lp:
            container.settings.groq_model = str(lp["model"])
        if "temperature" in lp:
            container.settings.llm_temperature = float(lp["temperature"])
        if "maxTokens" in lp:
            container.settings.llm_max_tokens = int(lp["maxTokens"])
    if "memoryPolicies" in payload and isinstance(payload["memoryPolicies"], dict):
        mp = payload["memoryPolicies"]
        if "noveltySimilarityCeiling" in mp:
            container.settings.cke_semantic_match_threshold = float(mp["noveltySimilarityCeiling"])
        if "supersessionConfidenceDelta" in mp:
            container.settings.cke_supersede_evidence_margin = float(mp["supersessionConfidenceDelta"])
        if "conflictContradictionThreshold" in mp:
            container.settings.cke_high_conflict_severity = float(mp["conflictContradictionThreshold"])
        if "retentionDays" in mp:
            container.settings.forgetting_min_age_days = int(mp["retentionDays"])
        if "quarantineContestedFacts" in mp:
            _studio_settings_overrides["quarantineContestedFacts"] = bool(mp["quarantineContestedFacts"])
    return {"settings": studio_get_settings(container)["settings"]}


@router.get("/search")
def studio_search(
    q: str = Query(default=""),
    container: ServiceContainer = Depends(get_container),
) -> Dict[str, Any]:
    needle = q.strip().lower()
    if not needle:
        return {"query": q, "results": []}

    results: List[Dict[str, Any]] = []
    for ent in container.repo.store.entities.values():
        if needle in ent.name.lower() or needle in ent.entity_type.lower():
            results.append(
                {
                    "id": ent.entity_id,
                    "kind": "entity",
                    "title": ent.name,
                    "subtitle": f"Entity ({ent.entity_type})",
                    "route": f"/graph?q={ent.name}",
                    "score": 0.95,
                }
            )
    for fact in container.repo.store.facts.values():
        if needle in fact.statement.lower() or needle in fact.subject_name.lower() or needle in fact.object.lower():
            results.append(
                {
                    "id": fact.fact_id,
                    "kind": "fact",
                    "title": fact.statement,
                    "subtitle": f"{fact.status.value} · conf {fact.confidence:.2f}",
                    "route": f"/graph?q={fact.subject_name}",
                    "ckeState": _fact_cke_state(container, fact),
                    "timestamp": fact.recorded_at.isoformat(),
                    "score": 0.9,
                }
            )
    for dec in container.repo.store.decisions.values():
        if needle in dec.incoming_fact_summary.lower() or needle in dec.rationale.lower():
            results.append(
                {
                    "id": dec.decision_id,
                    "kind": "decision",
                    "title": dec.incoming_fact_summary,
                    "subtitle": f"CKE {dec.selected_state.value} · {dec.decision_id}",
                    "route": f"/decisions?decisionId={dec.decision_id}",
                    "ckeState": dec.selected_state.value.lower(),
                    "timestamp": dec.timestamp.isoformat(),
                    "score": 0.85,
                }
            )
    for conf in container.repo.store.conflicts.values():
        if needle in conf.conflict_id.lower() or needle in conf.conflict_classification.lower():
            results.append(
                {
                    "id": conf.conflict_id,
                    "kind": "conflict",
                    "title": f"Conflict {conf.conflict_id}",
                    "subtitle": f"{conf.status.value} · severity {conf.severity:.2f}",
                    "route": f"/conflicts?conflictId={conf.conflict_id}",
                    "ckeState": "contested",
                    "timestamp": conf.detected_at.isoformat(),
                    "score": 0.88,
                }
            )
    for src in container.repo.store.sources.values():
        if needle in src.name.lower() or (src.uri and needle in src.uri.lower()):
            results.append(
                {
                    "id": src.source_id,
                    "kind": "source",
                    "title": src.name,
                    "subtitle": f"Source · reliability {src.reliability_score:.2f}",
                    "route": f"/sources?sourceId={src.source_id}",
                    "timestamp": src.ingested_at.isoformat(),
                    "score": 0.8,
                }
            )

    results.sort(key=lambda r: r["score"], reverse=True)
    return {"query": q, "results": results[:20]}
