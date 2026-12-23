"""Source provenance endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query

from app.dependencies import ServiceContainer, get_container
from app.exceptions import NotFoundError
from app.schemas.source import SourceRecord
from app.security import Principal, require_rate_limit, require_role

router = APIRouter(
    prefix="/api/v1/sources",
    tags=["sources"],
    dependencies=[Depends(require_rate_limit)],
)


@router.get("", response_model=List[SourceRecord])
def list_sources(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> List[SourceRecord]:
    """List recorded provenance sources."""
    return container.repo.list_sources(limit=limit, offset=offset)


@router.get("/{source_id}", response_model=SourceRecord)
def inspect_source(
    source_id: str,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> SourceRecord:
    """Inspect a specific Source record."""
    source = container.repo.get_source(source_id)
    if source is None:
        raise NotFoundError("Source", source_id)
    return source
