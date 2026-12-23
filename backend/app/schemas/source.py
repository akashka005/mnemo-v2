"""Source provenance schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.common import SourceType, utc_now


class SourceCreate(BaseModel):
    """Metadata describing the origin of ingested information."""

    source_id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=256)
    source_type: SourceType = SourceType.CONVERSATION
    uri: Optional[str] = None
    author: Optional[str] = None
    reliability_score: float = Field(default=0.7, ge=0.0, le=1.0)
    is_authoritative: bool = False
    independence_group: Optional[str] = None
    published_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SourceRecord(BaseModel):
    """Persisted Source node in the cognitive memory graph."""

    source_id: str = Field(default_factory=lambda: f"src_{uuid4().hex[:12]}")
    name: str
    source_type: SourceType = SourceType.CONVERSATION
    uri: Optional[str] = None
    author: Optional[str] = None
    reliability_score: float = Field(default=0.7, ge=0.0, le=1.0)
    is_authoritative: bool = False
    independence_group: str = Field(default="default")
    content_hash: Optional[str] = None
    published_at: Optional[datetime] = None
    ingested_at: datetime = Field(default_factory=utc_now)
    metadata: Dict[str, Any] = Field(default_factory=dict)
