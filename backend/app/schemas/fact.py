"""Fact schemas with bitemporal validity, confidence, and provenance."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.common import FactStatus, utc_now


class FactCandidate(BaseModel):
    """Structured knowledge candidate produced by the Extraction Agent."""

    subject: str = Field(..., min_length=1, max_length=256)
    subject_type: str = Field(default="Entity", max_length=64)
    predicate: str = Field(..., min_length=1, max_length=128)
    object: str = Field(..., min_length=1, max_length=1024)
    object_is_entity: bool = False
    object_type: str = Field(default="Value", max_length=64)
    statement: Optional[str] = None
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    temporal_expression: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def render_statement(self) -> str:
        """Return natural-language statement for embedding and display."""
        if self.statement:
            return self.statement
        return f"{self.subject} {self.predicate.replace('_', ' ')} {self.object}."


class FactRecord(BaseModel):
    """Persisted Fact node in the MNEMO v2 temporal knowledge graph."""

    fact_id: str = Field(default_factory=lambda: f"fact_{uuid4().hex[:12]}")
    subject_id: str
    subject_name: str
    predicate: str
    object: str
    object_id: Optional[str] = None
    statement: str
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    evidence_strength: float = Field(default=0.7, ge=0.0, le=1.0)
    valid_from: datetime = Field(default_factory=utc_now)
    valid_until: Optional[datetime] = None
    recorded_at: datetime = Field(default_factory=utc_now)
    superseded_by: Optional[str] = None
    status: FactStatus = FactStatus.ACTIVE
    source_ids: List[str] = Field(default_factory=list)
    independence_groups: List[str] = Field(default_factory=list)
    decision_id: Optional[str] = None
    conflict_ids: List[str] = Field(default_factory=list)
    retrieval_count: int = 0
    last_retrieved_at: Optional[datetime] = None
    embedding: List[float] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class FactProvenanceChain(BaseModel):
    """Full provenance audit trail for a single fact."""

    fact: FactRecord
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    decisions: List[Dict[str, Any]] = Field(default_factory=list)
    events: List[Dict[str, Any]] = Field(default_factory=list)
    conflicts: List[Dict[str, Any]] = Field(default_factory=list)
    supersession_chain: List[str] = Field(default_factory=list)


class FactListResponse(BaseModel):
    """Paginated response for `/api/v1/knowledge/facts`."""

    items: List[FactRecord]
    total: int
    limit: int
    offset: int
