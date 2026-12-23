"""Ingestion Agent: source identification, normalization, integrity hashing, and prompt-injection checks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from app.agents.base import BaseAgent
from app.exceptions import PromptInjectionDetectedError
from app.graph.repositories import GraphRepository
from app.schemas.memory import MemoryIngestRequest
from app.schemas.source import SourceRecord
from app.security import compute_content_hash, sanitize_untrusted_content


@dataclass
class IngestionResult:
    """Normalized ingestion payload with persisted source provenance."""

    source: SourceRecord
    sanitized_content: str
    content_hash: str
    warnings: List[str]
    is_duplicate_content: bool = False


class IngestionAgent(BaseAgent):
    """Processes incoming information, enforces security sanitization, and records Source provenance."""

    agent_name = "ingestion_agent"

    def __init__(self, repo: GraphRepository, *, reject_on_injection: bool = True) -> None:
        self.repo = repo
        self.reject_on_injection = reject_on_injection

    def run(self, request: MemoryIngestRequest) -> IngestionResult:
        sanitized, matched_patterns = sanitize_untrusted_content(request.content)
        warnings: List[str] = []

        if matched_patterns:
            if self.reject_on_injection:
                raise PromptInjectionDetectedError(matched_patterns)
            warnings.append(f"Prompt-injection patterns neutralized: {', '.join(matched_patterns)}")

        content_hash = compute_content_hash(sanitized, request.source.uri)
        existing_source: Optional[SourceRecord] = self.repo.find_source_by_hash(content_hash)

        source_id = request.source.source_id
        if source_id and self.repo.get_source(source_id) is not None:
            source = self.repo.get_source(source_id)
            assert source is not None
        else:
            source = SourceRecord(
                source_id=source_id or f"src_{content_hash[:12]}",
                name=request.source.name,
                source_type=request.source.source_type,
                uri=request.source.uri,
                author=request.source.author,
                reliability_score=request.source.reliability_score,
                is_authoritative=request.source.is_authoritative,
                independence_group=request.source.independence_group or request.source.name.lower(),
                content_hash=content_hash,
                published_at=request.source.published_at,
                metadata=dict(request.source.metadata),
            )
            self.repo.save_source(source)

        return IngestionResult(
            source=source,
            sanitized_content=sanitized,
            content_hash=content_hash,
            warnings=warnings,
            is_duplicate_content=existing_source is not None,
        )
