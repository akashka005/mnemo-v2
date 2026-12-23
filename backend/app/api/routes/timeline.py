"""Timeline & historical memory reconstruction endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.dependencies import ServiceContainer, get_container
from app.schemas.timeline import (
    ReconstructRequest,
    ReconstructResponse,
    TimelineListResponse,
)
from app.security import Principal, require_rate_limit, require_role

router = APIRouter(
    prefix="/api/v1/timeline",
    tags=["timeline"],
    dependencies=[Depends(require_rate_limit)],
)


@router.get("", response_model=TimelineListResponse)
def get_timeline(
    since: Optional[datetime] = Query(default=None),
    until: Optional[datetime] = Query(default=None),
    ascending: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> TimelineListResponse:
    """Retrieve immutable graph evolution event history."""
    all_events = container.repo.list_events(
        since=since,
        until=until,
        limit=10000,
        offset=0,
        ascending=ascending,
    )
    return TimelineListResponse(
        items=all_events[offset : offset + limit],
        total=len(all_events),
        limit=limit,
        offset=offset,
    )


@router.post("/reconstruct", response_model=ReconstructResponse)
def reconstruct_memory(
    request: ReconstructRequest,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> ReconstructResponse:
    """Reconstruct historical cognitive memory at a specified timestamp."""
    return container.reversibility.reconstruct_at(request)
