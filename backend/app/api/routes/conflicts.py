"""Conflict Quarantine endpoints: inspect and resolve quarantined contradictions."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.dependencies import ServiceContainer, get_container
from app.exceptions import NotFoundError
from app.schemas.common import ConflictStatus
from app.schemas.conflict import (
    ConflictListResponse,
    ConflictRecord,
    ConflictResolveRequest,
    ConflictResolveResponse,
)
from app.security import Principal, require_rate_limit, require_role

router = APIRouter(
    prefix="/api/v1/conflicts",
    tags=["conflicts"],
    dependencies=[Depends(require_rate_limit)],
)


@router.get("", response_model=ConflictListResponse)
def list_conflicts(
    status: Optional[ConflictStatus] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> ConflictListResponse:
    """List quarantined conflicts with optional status filtering."""
    all_items = container.repo.list_conflicts(status=status, limit=10000, offset=0)
    open_count = sum(
        1 for c in container.repo.store.conflicts.values() if c.status != ConflictStatus.RESOLVED
    )
    return ConflictListResponse(
        items=all_items[offset : offset + limit],
        total=len(all_items),
        open_count=open_count,
        limit=limit,
        offset=offset,
    )


@router.get("/{conflict_id}", response_model=ConflictRecord)
def inspect_conflict(
    conflict_id: str,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> ConflictRecord:
    """Inspect a specific quarantined conflict."""
    conflict = container.repo.get_conflict(conflict_id)
    if conflict is None:
        raise NotFoundError("Conflict", conflict_id)
    return conflict


@router.post("/{conflict_id}/resolve", response_model=ConflictResolveResponse)
def resolve_conflict(
    conflict_id: str,
    request: ConflictResolveRequest,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("writer", "admin")),
) -> ConflictResolveResponse:
    """Resolve a quarantined conflict using accept_incoming, retain_existing, merge_evidence, keep_contested, or mark_invalid."""
    return container.quarantine.resolve_conflict(conflict_id, request)
