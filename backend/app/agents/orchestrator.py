"""Stateful multi-agent orchestrator powered by LangGraph (v2.md Section 4 & 10)."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional, TypedDict

from app.agents.base import AgentTokenAccounting
from app.agents.cke import CKEAgent
from app.agents.evidence import EvidenceAgent
from app.agents.evolution import EvolutionAgent
from app.agents.extraction import ExtractionAgent
from app.agents.ingestion import IngestionAgent
from app.agents.reasoning import ReasoningAgent
from app.agents.resolution import ResolutionAgent
from app.agents.retrieval import RetrievalAgent
from app.core.cke_engine import CKEEngine
from app.core.quarantine import QuarantineService
from app.graph.repositories import GraphRepository
from app.llm.base import LLMProvider
from app.retrieval.embeddings import EmbeddingService
from app.retrieval.hybrid import HybridRetriever
from app.schemas.common import CKEState
from app.schemas.evaluation import AblationConfig
from app.schemas.memory import (
    MemoryIngestItemResult,
    MemoryIngestRequest,
    MemoryIngestResponse,
    MemoryQueryRequest,
    MemoryQueryResponse,
)

logger = logging.getLogger(__name__)


class IngestPipelineState(TypedDict, total=False):
    request: MemoryIngestRequest
    ablation: Optional[AblationConfig]
    tokens: AgentTokenAccounting
    source: Any
    sanitized_content: str
    warnings: List[str]
    candidates: List[Any]
    results: List[MemoryIngestItemResult]


class MemoryOrchestrator:
    """Coordinates MNEMO's multi-agent ingestion and retrieval-reasoning pipelines."""

    def __init__(
        self,
        *,
        repo: GraphRepository,
        llm: LLMProvider,
        embeddings: EmbeddingService,
        cke_engine: CKEEngine,
        quarantine: QuarantineService,
    ) -> None:
        self.repo = repo
        self.llm = llm
        self.embeddings = embeddings
        self.ingestion_agent = IngestionAgent(repo)
        self.extraction_agent = ExtractionAgent(llm)
        self.resolution_agent = ResolutionAgent(repo, embeddings)
        self.evidence_agent = EvidenceAgent()
        self.cke_agent = CKEAgent(cke_engine, llm=llm)
        self.evolution_agent = EvolutionAgent(repo, quarantine)
        self.hybrid_retriever = HybridRetriever(repo, embeddings)
        self.retrieval_agent = RetrievalAgent(self.hybrid_retriever)
        self.reasoning_agent = ReasoningAgent(llm)
        self._ingest_graph = self._build_langgraph_ingest_pipeline()

    def _build_langgraph_ingest_pipeline(self) -> Any:
        """Compile a LangGraph StateGraph for the ingestion -> extraction -> CKE -> evolution flow."""
        try:
            from langgraph.graph import END, StateGraph

            graph = StateGraph(IngestPipelineState)
            graph.add_node("ingest", self._node_ingest)
            graph.add_node("extract", self._node_extract)
            graph.add_node("evolve_all", self._node_evolve_all)

            graph.set_entry_point("ingest")
            graph.add_edge("ingest", "extract")
            graph.add_edge("extract", "evolve_all")
            graph.add_edge("evolve_all", END)
            return graph.compile()
        except Exception as exc:  # pragma: no cover - fallback if LangGraph unavailable
            logger.warning("LangGraph compilation unavailable; using sequential runner: %s", exc)
            return None

    def _node_ingest(self, state: IngestPipelineState) -> Dict[str, Any]:
        ingested = self.ingestion_agent.run(state["request"])
        return {
            "source": ingested.source,
            "sanitized_content": ingested.sanitized_content,
            "warnings": ingested.warnings,
        }

    def _node_extract(self, state: IngestPipelineState) -> Dict[str, Any]:
        req = state["request"]
        candidates = self.extraction_agent.run(
            state["sanitized_content"],
            structured_facts=req.structured_facts,
            default_valid_from=req.valid_from,
            allow_llm=req.allow_llm_extraction,
            tokens=state["tokens"],
        )
        return {"candidates": candidates}

    def _node_evolve_all(self, state: IngestPipelineState) -> Dict[str, Any]:
        source = state["source"]
        ablation = state.get("ablation")
        tokens = state["tokens"]
        results: List[MemoryIngestItemResult] = []

        for candidate in state["candidates"]:
            resolution = self.resolution_agent.run(candidate)
            # Run evidence assessment for auditability
            self.evidence_agent.run(
                candidate,
                source,
                resolution.existing_facts[0] if resolution.existing_facts else None,
            )
            cke_output = self.cke_agent.run(
                candidate,
                source,
                resolution.existing_facts,
                candidate_embedding=resolution.candidate_embedding,
                ablation=ablation,
                tokens=tokens,
            )
            item_result = self.evolution_agent.run(
                candidate=candidate,
                source=source,
                resolution=resolution,
                cke_output=cke_output,
            )
            results.append(item_result)

        return {"results": results}

    def ingest(
        self,
        request: MemoryIngestRequest,
        *,
        ablation: Optional[AblationConfig] = None,
    ) -> MemoryIngestResponse:
        """Execute the full ingestion -> extraction -> CKE -> evolution pipeline with idempotency."""
        if request.idempotency_key:
            cached = self.repo.get_idempotency_result(request.idempotency_key)
            if cached is not None:
                resp = MemoryIngestResponse.model_validate(cached)
                resp.deduplicated = True
                return resp

        start = time.perf_counter()
        tokens = AgentTokenAccounting()
        initial_state: IngestPipelineState = {
            "request": request,
            "ablation": ablation,
            "tokens": tokens,
        }

        if self._ingest_graph is not None:
            final_state = self._ingest_graph.invoke(initial_state)
        else:  # pragma: no cover
            final_state = dict(initial_state)
            final_state.update(self._node_ingest(final_state))
            final_state.update(self._node_extract(final_state))
            final_state.update(self._node_evolve_all(final_state))

        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        results: List[MemoryIngestItemResult] = final_state["results"]
        state_counts = {s.value: 0 for s in CKEState}
        for item in results:
            key = item.decision.selected_state.value
            state_counts[key] = state_counts.get(key, 0) + 1

        response = MemoryIngestResponse(
            source=final_state["source"],
            deduplicated=False,
            extracted_count=len(results),
            results=results,
            state_counts=state_counts,
            latency_ms=elapsed_ms,
            token_usage=tokens.as_dict(),
            warnings=final_state.get("warnings", []),
        )

        if request.idempotency_key:
            self.repo.save_idempotency_result(request.idempotency_key, response.model_dump(mode="json"))

        return response

    def query(self, request: MemoryQueryRequest) -> MemoryQueryResponse:
        """Execute the hybrid retrieval -> grounded reasoning pipeline."""
        start = time.perf_counter()
        tokens = AgentTokenAccounting()
        retrieval = self.retrieval_agent.run(request)
        answer, confidence, abstention, trace = self.reasoning_agent.run(
            request,
            retrieval,
            tokens=tokens,
        )
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

        return MemoryQueryResponse(
            query=request.query,
            as_of=retrieval.effective_as_of,
            answer=answer,
            confidence=confidence,
            supporting_facts=retrieval.supporting_facts,
            unresolved_conflicts=retrieval.unresolved_conflicts,
            abstention=abstention,
            reasoning_trace=trace,
            latency_ms=elapsed_ms,
            token_usage=tokens.as_dict(),
        )
