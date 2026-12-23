"""Memory ingestion, query, and selective forgetting schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.common import CKEState, utc_now
from app.schemas.conflict import ConflictRecord
from app.schemas.decision import DecisionRecord
from app.schemas.fact import FactCandidate, FactRecord
from app.schemas.source import SourceCreate, SourceRecord


class MemoryIngestRequest(BaseModel):
    """Request payload for `/api/v1/memory/ingest`."""

    content: str = Field(..., min_length=1, max_length=50000)
    source: SourceCreate
    structured_facts: Optional[List[FactCandidate]] = None
    idempotency_key: Optional[str] = None
    valid_from: Optional[datetime] = None
    allow_llm_extraction: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)


class MemoryIngestItemResult(BaseModel):
    """Outcome for a single extracted fact candidate during ingestion."""

    candidate: FactCandidate
    decision: DecisionRecord
    fact: Optional[FactRecord] = None
    superseded_fact_id: Optional[str] = None
    conflict: Optional[ConflictRecord] = None
    event_id: Optional[str] = None


class MemoryIngestResponse(BaseModel):
    """Structured response for `/api/v1/memory/ingest`."""

    source: SourceRecord
    deduplicated: bool = False
    extracted_count: int
    results: List[MemoryIngestItemResult] = Field(default_factory=list)
    state_counts: Dict[str, int] = Field(default_factory=dict)
    latency_ms: float
    token_usage: Dict[str, int] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)


class MemoryQueryRequest(BaseModel):
    """Request payload for `/api/v1/memory/query`."""

    query: str = Field(..., min_length=1, max_length=4000)
    as_of: Optional[datetime] = None
    top_k: int = Field(default=8, ge=1, le=50)
    include_superseded: bool = False
    include_contested: bool = True
    include_retired: bool = False
    use_llm_reasoning: bool = True


class RetrievedFactItem(BaseModel):
    """A fact retrieved via hybrid graph + vector search with scoring breakdown."""

    fact: FactRecord
    combined_score: float
    vector_score: float = 0.0
    graph_score: float = 0.0
    temporal_score: float = 1.0
    is_contested: bool = False


class MemoryQueryResponse(BaseModel):
    """Evidence-grounded response from `/api/v1/memory/query`."""

    query: str
    as_of: datetime = Field(default_factory=utc_now)
    answer: str
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_facts: List[RetrievedFactItem] = Field(default_factory=list)
    unresolved_conflicts: List[ConflictRecord] = Field(default_factory=list)
    abstention: bool = False
    reasoning_trace: List[str] = Field(default_factory=list)
    latency_ms: float
    token_usage: Dict[str, int] = Field(default_factory=dict)


class ForgettingCandidate(BaseModel):
    """Fact evaluated by the Selective Forgetting policy."""

    fact_id: str
    statement: str
    retention_score: float
    eligible_for_retirement: bool
    protected_reason: Optional[str] = None


class ForgettingRunRequest(BaseModel):
    """Request to evaluate or apply selective forgetting / archival."""

    dry_run: bool = True
    min_age_days: int = Field(default=90, ge=0)
    retention_threshold: float = Field(default=0.35, ge=0.0, le=1.0)


class ForgettingRunResponse(BaseModel):
    """Outcome of a selective forgetting pass."""

    dry_run: bool
    evaluated_count: int
    retired_fact_ids: List[str] = Field(default_factory=list)
    protected_count: int
    candidates: List[ForgettingCandidate] = Field(default_factory=list)


class MemoryStatsResponse(BaseModel):
    """High-level cognitive memory statistics for overview dashboards."""

    total_entities: int
    total_facts: int
    active_facts: int
    superseded_facts: int
    contested_facts: int
    retired_facts: int
    open_conflicts: int
    total_decisions: int
    total_events: int
    total_sources: int
    cke_state_distribution: Dict[str, int] = Field(default_factory=dict)
