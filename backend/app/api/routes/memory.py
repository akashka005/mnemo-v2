"""Memory endpoints: ingest, query, revert, selective forgetting, and statistics."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import ServiceContainer, get_container
from app.schemas.common import ConflictStatus, FactStatus
from app.schemas.memory import (
    ForgettingRunRequest,
    ForgettingRunResponse,
    MemoryIngestRequest,
    MemoryIngestResponse,
    MemoryQueryRequest,
    MemoryQueryResponse,
    MemoryStatsResponse,
)
from app.schemas.timeline import RevertRequest, RevertResponse
from app.security import Principal, require_rate_limit, require_role

router = APIRouter(
    prefix="/api/v1/memory",
    tags=["memory"],
    dependencies=[Depends(require_rate_limit)],
)


@router.post("/ingest", response_model=MemoryIngestResponse)
def ingest_memory(
    request: MemoryIngestRequest,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("writer", "admin")),
) -> MemoryIngestResponse:
    """Ingest new information through the multi-agent CKE evolution pipeline."""
    return container.orchestrator.ingest(request)


@router.post("/query", response_model=MemoryQueryResponse)
def query_memory(
    request: MemoryQueryRequest,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> MemoryQueryResponse:
    """Query cognitive memory using hybrid graph + vector retrieval and grounded reasoning."""
    return container.orchestrator.query(request)


@router.post("/revert", response_model=RevertResponse)
def revert_memory_operation(
    request: RevertRequest,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("admin")),
) -> RevertResponse:
    """Execute a compensating reversal for a previously committed reversible evolution event."""
    return container.reversibility.revert_event(request)


@router.post("/forget", response_model=ForgettingRunResponse)
def run_selective_forgetting(
    request: ForgettingRunRequest,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("admin")),
) -> ForgettingRunResponse:
    """Evaluate or apply selective forgetting / archival retirement on low-value facts."""
    return container.forgetting.run(request)


@router.get("/stats", response_model=MemoryStatsResponse)
def get_memory_stats(
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> MemoryStatsResponse:
    """Return high-level cognitive memory metrics for dashboards and monitoring."""
    facts = list(container.repo.store.facts.values())
    open_conflicts = sum(
        1 for c in container.repo.store.conflicts.values() if c.status != ConflictStatus.RESOLVED
    )
    return MemoryStatsResponse(
        total_entities=len(container.repo.store.entities),
        total_facts=len(facts),
        active_facts=sum(1 for f in facts if f.status == FactStatus.ACTIVE),
        superseded_facts=sum(1 for f in facts if f.status == FactStatus.SUPERSEDED),
        contested_facts=sum(1 for f in facts if f.status == FactStatus.CONTESTED),
        retired_facts=sum(1 for f in facts if f.status == FactStatus.RETIRED),
        open_conflicts=open_conflicts,
        total_decisions=len(container.repo.store.decisions),
        total_events=len(container.repo.store.events),
        total_sources=len(container.repo.store.sources),
        cke_state_distribution=container.repo.decision_state_distribution(),
    )
