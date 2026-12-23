"""CKE Decision inspection endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.dependencies import ServiceContainer, get_container
from app.exceptions import NotFoundError
from app.schemas.common import CKEState
from app.schemas.decision import DecisionListResponse, DecisionRecord
from app.security import Principal, require_rate_limit, require_role

router = APIRouter(
    prefix="/api/v1/decisions",
    tags=["decisions"],
    dependencies=[Depends(require_rate_limit)],
)


@router.get("", response_model=DecisionListResponse)
def list_decisions(
    state: Optional[CKEState] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> DecisionListResponse:
    """List CKE classification decisions with state distribution summary."""
    all_items = container.repo.list_decisions(state=state, limit=10000, offset=0)
    return DecisionListResponse(
        items=all_items[offset : offset + limit],
        total=len(all_items),
        limit=limit,
        offset=offset,
        state_distribution=container.repo.decision_state_distribution(),
    )


@router.get("/{decision_id}", response_model=DecisionRecord)
def inspect_decision(
    decision_id: str,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> DecisionRecord:
    """Inspect a specific CKE decision record and its evidence breakdown."""
    decision = container.repo.get_decision(decision_id)
    if decision is None:
        raise NotFoundError("Decision", decision_id)
    return decision
