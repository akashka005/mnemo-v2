"""Immutable evolution event, timeline reconstruction, and reversibility schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.common import CKEState, EventType, utc_now
from app.schemas.fact import FactRecord


class EventRecord(BaseModel):
    """Immutable graph-evolution event supporting auditability and reversibility."""

    event_id: str = Field(default_factory=lambda: f"evt_{uuid4().hex[:12]}")
    event_type: EventType
    decision_state: Optional[CKEState] = None
    decision_id: Optional[str] = None
    previous_fact_id: Optional[str] = None
    new_fact_id: Optional[str] = None
    conflict_id: Optional[str] = None
    reason: str
    source_ids: List[str] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=utc_now)
    reversible: bool = True
    reverted: bool = False
    reverted_by_event_id: Optional[str] = None
    before_snapshot: Dict[str, Any] = Field(default_factory=dict)
    after_snapshot: Dict[str, Any] = Field(default_factory=dict)
    actor: str = "evolution_agent"


class TimelineListResponse(BaseModel):
    """Paginated event timeline response."""

    items: List[EventRecord]
    total: int
    limit: int
    offset: int


class ReconstructRequest(BaseModel):
    """Request to reconstruct historical memory state at a specific timestamp."""

    as_of: datetime
    timeline: str = Field(default="valid", pattern="^(valid|transaction|bitemporal)$")
    subject_filter: Optional[str] = None
    include_contested: bool = False


class ReconstructResponse(BaseModel):
    """Historical snapshot reconstructed from temporal intervals and immutable events."""

    as_of: datetime
    timeline: str
    active_facts: List[FactRecord]
    contested_facts: List[FactRecord] = Field(default_factory=list)
    total_facts: int
    events_applied: int


class RevertRequest(BaseModel):
    """Request payload for `/api/v1/memory/revert`."""

    event_id: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=3, max_length=1000)
    actor: str = Field(default="admin", min_length=1, max_length=128)


class RevertResponse(BaseModel):
    """Result of executing a compensating reversal operation."""

    reverted_event_id: str
    compensating_event: EventRecord
    restored_fact_ids: List[str] = Field(default_factory=list)
    affected_fact_ids: List[str] = Field(default_factory=list)
