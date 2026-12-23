"""Reasoning Agent: synthesizes evidence-grounded answers with explicit conflict disclosure."""

from __future__ import annotations

from typing import List, Optional, Tuple

from app.agents.base import AgentTokenAccounting, BaseAgent
from app.agents.retrieval import RetrievalResult
from app.llm.base import LLMProvider
from app.llm.prompts import REASONING_SYSTEM_PROMPT, build_reasoning_prompt
from app.schemas.common import FactStatus
from app.schemas.memory import MemoryQueryRequest, RetrievedFactItem


class ReasoningAgent(BaseAgent):
    """Generates evidence-grounded responses and refuses to hide contested facts."""

    agent_name = "reasoning_agent"

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    def run(
        self,
        request: MemoryQueryRequest,
        retrieval: RetrievalResult,
        *,
        tokens: Optional[AgentTokenAccounting] = None,
    ) -> Tuple[str, float, bool, List[str]]:
        """Return (answer, confidence, abstention, reasoning_trace)."""
        trace: List[str] = [
            f"Evaluated query as of {retrieval.effective_as_of.isoformat()} "
            f"(temporal_inferred={retrieval.temporal_inferred_from_query}).",
            f"Retrieved {len(retrieval.supporting_facts)} candidate facts and "
            f"{len(retrieval.unresolved_conflicts)} unresolved conflicts.",
        ]

        if not retrieval.supporting_facts:
            trace.append("No supporting facts matched the query and temporal constraints; abstaining.")
            return (
                "Insufficient evidence in cognitive memory to answer this query reliably for the requested timeframe.",
                0.0,
                True,
                trace,
            )

        established = [item for item in retrieval.supporting_facts if not item.is_contested]
        contested = [item for item in retrieval.supporting_facts if item.is_contested]

        # Try LLM-grounded synthesis if available and requested
        if request.use_llm_reasoning and self.llm.is_available:
            evidence_lines = [
                f"- [{item.fact.fact_id}] ({item.fact.status.value}, conf={item.fact.confidence:.2f}, "
                f"valid_from={item.fact.valid_from.isoformat()}): {item.fact.statement}"
                for item in retrieval.supporting_facts
            ]
            conflict_lines = [
                f"- Conflict {c.conflict_id}: {c.existing_fact_id} vs {c.incoming_fact_id} (status={c.status.value})"
                for c in retrieval.unresolved_conflicts
            ]
            resp = self.llm.complete(
                system_prompt=REASONING_SYSTEM_PROMPT,
                user_prompt=build_reasoning_prompt(
                    request.query,
                    retrieval.effective_as_of.isoformat(),
                    evidence_lines,
                    conflict_lines,
                ),
            )
            if tokens is not None:
                tokens.add(resp.prompt_tokens, resp.completion_tokens)
            if not resp.used_fallback and resp.content.strip():
                avg_conf = self._aggregate_confidence(established, contested)
                trace.append(f"Generated grounded answer using LLM model '{resp.model}'.")
                return resp.content.strip(), avg_conf, False, trace

        # Deterministic evidence-grounded synthesis
        answer_parts: List[str] = []
        if established:
            top = established[:3]
            statements = " ".join(f"{item.fact.statement} [{item.fact.fact_id}]" for item in top)
            answer_parts.append(statements)
            trace.append(f"Grounded answer on {len(top)} established fact(s).")

        if contested or retrieval.unresolved_conflicts:
            contested_summaries = "; ".join(
                f"'{item.fact.statement}' [{item.fact.fact_id}, conf={item.fact.confidence:.2f}]"
                for item in contested[:4]
            )
            if not established:
                answer_parts.append(
                    f"Knowledge on this topic is currently CONTESTED and quarantined for review: {contested_summaries}."
                )
            else:
                answer_parts.append(
                    f"Note: Unresolved conflicting claim(s) exist in quarantine ({len(retrieval.unresolved_conflicts)} open): "
                    f"{contested_summaries}."
                )
            trace.append("Explicitly surfaced unresolved contested claims instead of presenting them as settled truth.")

        answer = " ".join(answer_parts).strip()
        confidence = self._aggregate_confidence(established, contested)
        return answer, confidence, False, trace

    @staticmethod
    def _aggregate_confidence(
        established: List[RetrievedFactItem],
        contested: List[RetrievedFactItem],
    ) -> float:
        if established:
            base = sum(item.fact.confidence for item in established[:3]) / min(3, len(established))
            if contested:
                base *= 0.8
            return round(max(0.0, min(1.0, base)), 4)
        if contested:
            return round(
                min(0.5, sum(item.fact.confidence for item in contested) / len(contested) * 0.7),
                4,
            )
        return 0.0
