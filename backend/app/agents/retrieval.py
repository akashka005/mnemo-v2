"""Retrieval Agent: resolves query temporal context and executes hybrid retrieval."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from app.agents.base import BaseAgent
from app.core.temporal import ensure_utc, parse_temporal_expression
from app.retrieval.hybrid import HybridRetriever
from app.schemas.common import utc_now
from app.schemas.conflict import ConflictRecord
from app.schemas.memory import MemoryQueryRequest, RetrievedFactItem


@dataclass
class RetrievalResult:
    """Structured context assembled for the Reasoning Agent."""

    effective_as_of: datetime
    supporting_facts: List[RetrievedFactItem]
    unresolved_conflicts: List[ConflictRecord]
    temporal_inferred_from_query: bool = False


class RetrievalAgent(BaseAgent):
    """Interprets temporal constraints in queries and retrieves grounded memory context."""

    agent_name = "retrieval_agent"

    def __init__(self, retriever: HybridRetriever) -> None:
        self.retriever = retriever

    def run(self, request: MemoryQueryRequest) -> RetrievalResult:
        inferred_time: Optional[datetime] = None
        if request.as_of is not None:
            effective_as_of = ensure_utc(request.as_of)
            inferred = False
        else:
            inferred_time = parse_temporal_expression(request.query)
            if inferred_time is not None:
                effective_as_of = inferred_time
                inferred = True
            else:
                effective_as_of = utc_now()
                inferred = False

        facts, conflicts = self.retriever.retrieve(
            request.query,
            as_of=effective_as_of if (request.as_of is not None or inferred) else None,
            top_k=request.top_k,
            include_superseded=request.include_superseded or inferred or (request.as_of is not None),
            include_contested=request.include_contested,
            include_retired=request.include_retired,
        )

        return RetrievalResult(
            effective_as_of=effective_as_of,
            supporting_facts=facts,
            unresolved_conflicts=conflicts,
            temporal_inferred_from_query=inferred,
        )
