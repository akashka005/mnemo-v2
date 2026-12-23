"""Application service container and FastAPI dependency providers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.agents.orchestrator import MemoryOrchestrator
from app.config import Settings, get_settings
from app.core.cke_engine import CKEEngine
from app.core.forgetting import SelectiveForgettingService
from app.core.provenance import ProvenanceService
from app.core.quarantine import QuarantineService
from app.core.reversibility import ReversibilityService
from app.evaluation.runner import BenchmarkRunner
from app.graph.memory_store import InMemoryGraphStore
from app.graph.neo4j_client import Neo4jClient
from app.graph.repositories import GraphRepository
from app.llm.groq_client import GroqLLMClient
from app.retrieval.embeddings import EmbeddingService


@dataclass
class ServiceContainer:
    """Holds initialized singleton services for the MNEMO v2 backend."""

    settings: Settings
    repo: GraphRepository
    llm: GroqLLMClient
    embeddings: EmbeddingService
    cke_engine: CKEEngine
    quarantine: QuarantineService
    provenance: ProvenanceService
    reversibility: ReversibilityService
    forgetting: SelectiveForgettingService
    orchestrator: MemoryOrchestrator
    benchmark_runner: BenchmarkRunner
    neo4j_client: Optional[Neo4jClient] = None

    def close(self) -> None:
        if self.neo4j_client is not None:
            self.neo4j_client.close()


_container: Optional[ServiceContainer] = None


def build_container(settings: Optional[Settings] = None) -> ServiceContainer:
    """Construct a fresh, fully wired ServiceContainer."""
    cfg = settings or get_settings()
    neo4j_client: Optional[Neo4jClient] = None
    if cfg.mnemo_storage_backend == "neo4j":
        neo4j_client = Neo4jClient(cfg)

    repo = GraphRepository(store=InMemoryGraphStore(), neo4j_client=neo4j_client)
    llm = GroqLLMClient(cfg)
    embeddings = EmbeddingService(cfg)
    cke_engine = CKEEngine(cfg)
    quarantine = QuarantineService(repo)
    provenance = ProvenanceService(repo)
    reversibility = ReversibilityService(repo)
    forgetting = SelectiveForgettingService(repo)
    orchestrator = MemoryOrchestrator(
        repo=repo,
        llm=llm,
        embeddings=embeddings,
        cke_engine=cke_engine,
        quarantine=quarantine,
    )
    benchmark_runner = BenchmarkRunner(cfg)

    return ServiceContainer(
        settings=cfg,
        repo=repo,
        llm=llm,
        embeddings=embeddings,
        cke_engine=cke_engine,
        quarantine=quarantine,
        provenance=provenance,
        reversibility=reversibility,
        forgetting=forgetting,
        orchestrator=orchestrator,
        benchmark_runner=benchmark_runner,
        neo4j_client=neo4j_client,
    )


def get_container() -> ServiceContainer:
    """FastAPI dependency returning the active ServiceContainer."""
    global _container
    if _container is None:
        _container = build_container()
    return _container


def reset_container(settings: Optional[Settings] = None) -> ServiceContainer:
    """Reset the global container (used by tests and lifecycle hooks)."""
    global _container
    if _container is not None:
        _container.close()
    _container = build_container(settings)
    return _container
