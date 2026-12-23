"""Entity schema representing real or conceptual objects in the knowledge graph."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.common import utc_now


class EntityCreate(BaseModel):
    """Input model for creating or resolving an Entity."""

    name: str = Field(..., min_length=1, max_length=256)
    entity_type: str = Field(default="Concept", min_length=1, max_length=64)
    aliases: List[str] = Field(default_factory=list)
    description: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EntityRecord(BaseModel):
    """Persisted Entity node in MNEMO's cognitive graph."""

    entity_id: str = Field(default_factory=lambda: f"ent_{uuid4().hex[:12]}")
    name: str
    canonical_name: str
    entity_type: str = "Concept"
    aliases: List[str] = Field(default_factory=list)
    description: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
