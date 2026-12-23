"""Common domain enums, timestamps, and structured error schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    """Return a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class CKEState(str, Enum):
    """Four-state Cognitive Knowledge Evolution classification."""

    NOVEL = "NOVEL"
    REINFORCING = "REINFORCING"
    SUPERSEDING = "SUPERSEDING"
    CONTESTED = "CONTESTED"


class FactStatus(str, Enum):
    """Lifecycle status of a Fact node in the cognitive memory graph."""

    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    CONTESTED = "CONTESTED"
    RETIRED = "RETIRED"
    INVALID = "INVALID"


class ConflictStatus(str, Enum):
    """Resolution lifecycle of a quarantined Conflict node."""

    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"


class ResolutionOutcome(str, Enum):
    """Supported conflict-quarantine resolution actions from v2.md Section 6."""

    ACCEPT_INCOMING = "accept_incoming"
    RETAIN_EXISTING = "retain_existing"
    MERGE_EVIDENCE = "merge_evidence"
    KEEP_CONTESTED = "keep_contested"
    MARK_INVALID = "mark_invalid"


class EventType(str, Enum):
    """Immutable graph-evolution event types."""

    FACT_CREATED = "FACT_CREATED"
    FACT_REINFORCED = "FACT_REINFORCED"
    FACT_SUPERSEDED = "FACT_SUPERSEDED"
    CONFLICT_QUARANTINED = "CONFLICT_QUARANTINED"
    CONFLICT_RESOLVED = "CONFLICT_RESOLVED"
    FACT_RETIRED = "FACT_RETIRED"
    FACT_RESTORED = "FACT_RESTORED"
    OPERATION_REVERTED = "OPERATION_REVERTED"


class SourceType(str, Enum):
    """Originating source channel for ingested knowledge."""

    CONVERSATION = "conversation"
    DOCUMENT = "document"
    RESEARCH_NOTE = "research_note"
    EXTERNAL_API = "external_api"
    AGENT_OBSERVATION = "agent_observation"
    OFFICIAL_RECORD = "official_record"


class ErrorResponse(BaseModel):
    """Structured API error envelope."""

    error: str
    code: str
    details: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)


class PaginationMeta(BaseModel):
    """Standard pagination metadata."""

    total: int
    limit: int
    offset: int
    has_more: bool


class HealthResponse(BaseModel):
    """Service health and storage connectivity snapshot."""

    status: str = "ok"
    version: str = "2.0.0"
    environment: str
    storage_backend: str
    llm_provider: str
    embedding_model: str
    timestamp: datetime = Field(default_factory=utc_now)
    details: Optional[Dict[str, Any]] = None
