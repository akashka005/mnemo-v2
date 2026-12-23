"""Resolution Agent: resolves entities and retrieves matching existing facts from memory."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from app.agents.base import BaseAgent
from app.graph.repositories import GraphRepository
from app.retrieval.embeddings import EmbeddingService
from app.schemas.entity import EntityRecord
from app.schemas.fact import FactCandidate, FactRecord


@dataclass
class ResolutionContext:
    """Resolved graph entities, candidate embedding, and relevant existing facts."""

    subject_entity: EntityRecord
    object_entity: Optional[EntityRecord]
    candidate_embedding: List[float]
    existing_facts: List[FactRecord]


class ResolutionAgent(BaseAgent):
    """Matches incoming fact candidates against existing entities and stored facts."""

    agent_name = "resolution_agent"

    def __init__(self, repo: GraphRepository, embeddings: EmbeddingService) -> None:
        self.repo = repo
        self.embeddings = embeddings

    def run(self, candidate: FactCandidate) -> ResolutionContext:
        subject_entity = self.repo.resolve_or_create_entity(
            candidate.subject,
            entity_type=candidate.subject_type,
        )
        object_entity: Optional[EntityRecord] = None
        if candidate.object_is_entity:
            object_entity = self.repo.resolve_or_create_entity(
                candidate.object,
                entity_type=candidate.object_type,
            )

        statement = candidate.render_statement()
        cand_embedding = self.embeddings.embed(statement)

        # Primary lookup: active/contested facts sharing (subject_id, predicate)
        existing = self.repo.find_facts_by_subject_predicate(
            subject_entity.entity_id,
            candidate.predicate,
            include_inactive=False,
        )

        # Secondary lookup: other active facts attached to the same subject entity
        if not existing:
            for fact in self.repo.find_facts_for_entities([subject_entity.entity_id], max_hops=1):
                if fact.subject_id == subject_entity.entity_id and fact.status.value in ("ACTIVE", "CONTESTED"):
                    existing.append(fact)

        return ResolutionContext(
            subject_entity=subject_entity,
            object_entity=object_entity,
            candidate_embedding=cand_embedding,
            existing_facts=existing,
        )
