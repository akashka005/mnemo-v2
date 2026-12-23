from __future__ import annotations
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from app.dependencies import ServiceContainer, get_container
from app.schemas.common import FactStatus
from app.schemas.entity import EntityRecord
from app.schemas.fact import FactListResponse, FactProvenanceChain
from app.security import Principal, require_rate_limit, require_role

router = APIRouter(
    prefix="/api/v1/knowledge",
    tags=["knowledge"],
    dependencies=[Depends(require_rate_limit)],
)


@router.get("/facts", response_model=FactListResponse)
def list_facts(
    status: Optional[FactStatus] = Query(default=None),
    subject: Optional[str] = Query(default=None),
    predicate: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> FactListResponse:
    all_matching = container.repo.list_facts(
        status=status,
        subject=subject,
        predicate=predicate,
        limit=10000,
        offset=0,
    )
    paged = all_matching[offset : offset + limit]
    return FactListResponse(
        items=paged,
        total=len(all_matching),
        limit=limit,
        offset=offset,
    )


@router.get("/facts/{fact_id}", response_model=FactProvenanceChain)
def inspect_fact(
    fact_id: str,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> FactProvenanceChain:
    return container.provenance.get_fact_provenance(fact_id)


@router.get("/entities", response_model=List[EntityRecord])
def list_entities(
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> List[EntityRecord]:
    return container.repo.list_entities()


@router.get("/graph")
def export_graph(
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> Dict[str, Any]:
    nodes: List[Dict[str, Any]] = []
    for ent in container.repo.store.entities.values():
        nodes.append(
            {
                "id": ent.entity_id,
                "label": ent.name,
                "node_type": "Entity",
                "entity_type": ent.entity_type,
            }
        )
    for fact in container.repo.store.facts.values():
        nodes.append(
            {
                "id": fact.fact_id,
                "label": fact.statement,
                "node_type": "Fact",
                "status": fact.status.value,
                "confidence": fact.confidence,
                "valid_from": fact.valid_from.isoformat(),
                "valid_until": fact.valid_until.isoformat() if fact.valid_until else None,
            }
        )
    for conflict in container.repo.store.conflicts.values():
        nodes.append(
            {
                "id": conflict.conflict_id,
                "label": f"Conflict ({conflict.status.value})",
                "node_type": "Conflict",
                "status": conflict.status.value,
            }
        )

    links = [
        {"source": src, "target": dst, "type": rel}
        for src, rel, dst in container.repo.store.edges
    ]
    return {"nodes": nodes, "links": links}