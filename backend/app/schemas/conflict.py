"""Conflict Quarantine schemas for managing contradictory assertions."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.common import ConflictStatus, ResolutionOutcome, utc_now


class ConflictRecord(BaseModel):
    """Persisted Conflict node representing an unresolved or resolved disagreement."""

    conflict_id: str = Field(default_factory=lambda: f"conf_{uuid4().hex[:12]}")
    existing_fact_id: str
    incoming_fact_id: str
    conflicting_fact_ids: List[str] = Field(default_factory=list)
    source_ids: List[str] = Field(default_factory=list)
    existing_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    incoming_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    conflict_classification: str = "direct_contradiction"
    severity: float = Field(default=0.7, ge=0.0, le=1.0)
    detected_at: datetime = Field(default_factory=utc_now)
    status: ConflictStatus = ConflictStatus.OPEN
    resolution_outcome: Optional[ResolutionOutcome] = None
    resolution_rationale: Optional[str] = None
    resolved_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    decision_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ConflictResolveRequest(BaseModel):
    """Request payload for `/api/v1/conflicts/{id}/resolve`."""

    outcome: ResolutionOutcome
    rationale: str = Field(..., min_length=3, max_length=2000)
    reviewer: str = Field(default="human_reviewer", min_length=1, max_length=128)
    merged_object: Optional[str] = None
    merged_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class ConflictResolveResponse(BaseModel):
    """Response after resolving a quarantined conflict."""

    conflict: ConflictRecord
    event_id: str
    affected_fact_ids: List[str] = Field(default_factory=list)


class ConflictListResponse(BaseModel):
    """Paginated response for `/api/v1/conflicts`."""

    items: List[ConflictRecord]
    total: int
    open_count: int
    limit: int
    offset: int
