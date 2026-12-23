"""CKE Decision schemas capturing full explainability and evidence breakdown."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.common import CKEState, utc_now


class EvidenceBreakdown(BaseModel):
    """Quantitative signals evaluated by the CKE Decision Engine."""

    semantic_similarity: float = Field(default=0.0, ge=0.0, le=1.0)
    entity_match: bool = False
    predicate_match: bool = False
    logical_compatibility: float = Field(default=1.0, ge=0.0, le=1.0)
    contradiction_severity: float = Field(default=0.0, ge=0.0, le=1.0)
    source_reliability: float = Field(default=0.7, ge=0.0, le=1.0)
    incoming_evidence_strength: float = Field(default=0.7, ge=0.0, le=1.0)
    existing_evidence_strength: float = Field(default=0.0, ge=0.0, le=1.0)
    is_independent_source: bool = True
    is_duplicate_source: bool = False
    temporal_supersedes: bool = False
    existing_confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class DecisionRecord(BaseModel):
    """Persisted CKE Decision node linking incoming facts, existing facts, rationale, and events."""

    decision_id: str = Field(default_factory=lambda: f"dec_{uuid4().hex[:12]}")
    incoming_fact_summary: str
    incoming_fact_id: Optional[str] = None
    existing_fact_ids: List[str] = Field(default_factory=list)
    selected_state: CKEState
    evidence: EvidenceBreakdown = Field(default_factory=EvidenceBreakdown)
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    uncertainty: float = Field(default=0.25, ge=0.0, le=1.0)
    rationale: str
    proposed_operation: str
    agent_responsible: str = "cke_engine"
    source_ids: List[str] = Field(default_factory=list)
    event_id: Optional[str] = None
    conflict_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=utc_now)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DecisionListResponse(BaseModel):
    """Paginated response for `/api/v1/decisions`."""

    items: List[DecisionRecord]
    total: int
    limit: int
    offset: int
    state_distribution: Dict[str, int] = Field(default_factory=dict)
