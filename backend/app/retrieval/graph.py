"""Structured graph retrieval: entity matching, multi-hop traversal, and temporal filtering."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Tuple

from app.core.cke_engine import lexical_similarity
from app.core.temporal import is_valid_at
from app.graph.repositories import GraphRepository
from app.schemas.common import FactStatus, utc_now
from app.schemas.fact import FactRecord


class GraphRetriever:
    """Retrieves temporally constrained facts via entity resolution and multi-hop graph traversal."""

    def __init__(self, repo: GraphRepository) -> None:
        self.repo = repo

    def search(
        self,
        query: str,
        *,
        as_of: Optional[datetime] = None,
        max_hops: int = 2,
        top_k: int = 10,
        include_superseded: bool = False,
        include_contested: bool = True,
        include_retired: bool = False,
    ) -> List[Tuple[FactRecord, float]]:
        target_time = as_of or utc_now()
        matched_entities = self.repo.find_entities_by_text(query)
        entity_ids = [e.entity_id for e in matched_entities]

        candidate_facts: List[FactRecord] = (
            self.repo.find_facts_for_entities(entity_ids, max_hops=max_hops)
            if entity_ids
            else list(self.repo.store.facts.values())
        )

        scored: List[Tuple[FactRecord, float]] = []
        for fact in candidate_facts:
            if fact.status == FactStatus.INVALID:
                continue
            if fact.status == FactStatus.RETIRED and not include_retired:
                continue
            if fact.status == FactStatus.CONTESTED and not include_contested:
                continue

            valid_now = is_valid_at(fact, target_time, timeline="valid")
            if not valid_now and not include_superseded:
                continue
            if fact.status == FactStatus.SUPERSEDED and not valid_now and not include_superseded:
                continue

            entity_boost = 0.55 if fact.subject_id in entity_ids or fact.object_id in entity_ids else 0.15
            lex = lexical_similarity(query, fact.statement)
            score = min(1.0, entity_boost + 0.45 * lex)
            if entity_ids or lex > 0.05:
                scored.append((fact, round(score, 4)))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]
