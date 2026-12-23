"""Hybrid cognitive retrieval fusing structured graph traversal, vector search, and temporal validity."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional, Tuple

from app.core.temporal import is_valid_at, temporal_relevance_score
from app.graph.repositories import GraphRepository
from app.retrieval.embeddings import EmbeddingService
from app.retrieval.graph import GraphRetriever
from app.retrieval.vector import VectorRetriever
from app.schemas.common import FactStatus, utc_now
from app.schemas.conflict import ConflictRecord
from app.schemas.memory import RetrievedFactItem


class HybridRetriever:
    """Combines graph and vector retrieval with temporal scoring and conflict awareness."""

    def __init__(
        self,
        repo: GraphRepository,
        embeddings: EmbeddingService,
        *,
        graph_weight: float = 0.50,
        vector_weight: float = 0.35,
        confidence_weight: float = 0.15,
    ) -> None:
        self.repo = repo
        self.embeddings = embeddings
        self.graph_retriever = GraphRetriever(repo)
        self.vector_retriever = VectorRetriever(repo, embeddings)
        self.graph_weight = graph_weight
        self.vector_weight = vector_weight
        self.confidence_weight = confidence_weight

    def retrieve(
        self,
        query: str,
        *,
        as_of: Optional[datetime] = None,
        top_k: int = 8,
        include_superseded: bool = False,
        include_contested: bool = True,
        include_retired: bool = False,
    ) -> Tuple[List[RetrievedFactItem], List[ConflictRecord]]:
        target_time = as_of or utc_now()

        # When querying a historical timestamp, allow superseded facts that were valid at `as_of`
        historical_query = as_of is not None
        allow_superseded = include_superseded or historical_query

        graph_hits = self.graph_retriever.search(
            query,
            as_of=target_time,
            top_k=top_k * 2,
            include_superseded=allow_superseded,
            include_contested=include_contested,
            include_retired=include_retired,
        )
        vector_hits = self.vector_retriever.search(
            query,
            top_k=top_k * 2,
            include_superseded=allow_superseded,
            include_contested=include_contested,
            include_retired=include_retired,
        )

        merged: Dict[str, Dict] = {}
        for fact, g_score in graph_hits:
            merged[fact.fact_id] = {"fact": fact, "graph": g_score, "vector": 0.0}
        for fact, v_score in vector_hits:
            if fact.fact_id in merged:
                merged[fact.fact_id]["vector"] = v_score
            else:
                merged[fact.fact_id] = {"fact": fact, "graph": 0.0, "vector": v_score}

        items: List[RetrievedFactItem] = []
        for entry in merged.values():
            fact = entry["fact"]
            valid_at_target = is_valid_at(fact, target_time, timeline="valid")
            if not valid_at_target and not include_superseded:
                continue

            t_score = temporal_relevance_score(fact, target_time)
            combined = (
                self.graph_weight * entry["graph"]
                + self.vector_weight * entry["vector"]
                + self.confidence_weight * fact.confidence
            ) * t_score

            items.append(
                RetrievedFactItem(
                    fact=fact,
                    combined_score=round(combined, 4),
                    vector_score=round(entry["vector"], 4),
                    graph_score=round(entry["graph"], 4),
                    temporal_score=round(t_score, 4),
                    is_contested=fact.status == FactStatus.CONTESTED,
                )
            )

        items.sort(key=lambda item: item.combined_score, reverse=True)
        top_items = items[:top_k]

        for item in top_items:
            self.repo.record_fact_retrieval(item.fact.fact_id)

        unresolved_conflicts = self.repo.find_open_conflicts_for_facts(
            [item.fact.fact_id for item in top_items]
        )
        return top_items, unresolved_conflicts
