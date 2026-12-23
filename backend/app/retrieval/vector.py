"""Vector semantic retrieval over stored cognitive facts."""

from __future__ import annotations

from typing import List, Tuple

from app.core.cke_engine import cosine_similarity, lexical_similarity
from app.graph.repositories import GraphRepository
from app.retrieval.embeddings import EmbeddingService
from app.schemas.common import FactStatus
from app.schemas.fact import FactRecord


class VectorRetriever:
    """Retrieves semantically similar facts using dense embeddings + lexical overlap smoothing."""

    def __init__(self, repo: GraphRepository, embeddings: EmbeddingService) -> None:
        self.repo = repo
        self.embeddings = embeddings

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        include_superseded: bool = False,
        include_contested: bool = True,
        include_retired: bool = False,
    ) -> List[Tuple[FactRecord, float]]:
        query_vec = self.embeddings.embed(query)
        scored: List[Tuple[FactRecord, float]] = []

        for fact in self.repo.store.facts.values():
            if not self._status_allowed(
                fact.status,
                include_superseded=include_superseded,
                include_contested=include_contested,
                include_retired=include_retired,
            ):
                continue

            fact_vec = fact.embedding or self.embeddings.embed(fact.statement)
            cos = cosine_similarity(query_vec, fact_vec)
            lex = lexical_similarity(query, fact.statement)
            score = 0.65 * cos + 0.35 * lex
            if score > 0.02:
                scored.append((fact, round(score, 4)))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]

    @staticmethod
    def _status_allowed(
        status: FactStatus,
        *,
        include_superseded: bool,
        include_contested: bool,
        include_retired: bool,
    ) -> bool:
        if status == FactStatus.INVALID:
            return False
        if status == FactStatus.SUPERSEDED and not include_superseded:
            return False
        if status == FactStatus.CONTESTED and not include_contested:
            return False
        if status == FactStatus.RETIRED and not include_retired:
            return False
        return True
