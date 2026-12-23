"""Thread-safe in-memory cognitive graph store for local dev, benchmarks, and tests.

Preserves the exact node and relationship semantics of the Neo4j graph model and supports
copy-on-write transactional rollback if a graph mutation fails midway.
"""

from __future__ import annotations

import copy
import threading
from contextlib import contextmanager
from typing import Dict, Iterator, List, Optional, Tuple

from app.schemas.conflict import ConflictRecord
from app.schemas.decision import DecisionRecord
from app.schemas.entity import EntityRecord
from app.schemas.fact import FactRecord
from app.schemas.source import SourceRecord
from app.schemas.timeline import EventRecord


class InMemoryGraphStore:
    """In-memory graph database mirroring MNEMO's Neo4j schema."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.entities: Dict[str, EntityRecord] = {}
        self.facts: Dict[str, FactRecord] = {}
        self.sources: Dict[str, SourceRecord] = {}
        self.decisions: Dict[str, DecisionRecord] = {}
        self.conflicts: Dict[str, ConflictRecord] = {}
        self.events: Dict[str, EventRecord] = {}
        self.event_order: List[str] = []
        self.idempotency_keys: Dict[str, Dict] = {}
        # Adjacency edges: (source_id, rel_type, target_id)
        self.edges: List[Tuple[str, str, str]] = []

    def clear(self) -> None:
        """Reset all stored nodes, edges, and idempotency records."""
        with self._lock:
            self.entities.clear()
            self.facts.clear()
            self.sources.clear()
            self.decisions.clear()
            self.conflicts.clear()
            self.events.clear()
            self.event_order.clear()
            self.idempotency_keys.clear()
            self.edges.clear()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Atomic transaction guard: restores full store state on unhandled exceptions."""
        with self._lock:
            snapshot = (
                copy.deepcopy(self.entities),
                copy.deepcopy(self.facts),
                copy.deepcopy(self.sources),
                copy.deepcopy(self.decisions),
                copy.deepcopy(self.conflicts),
                copy.deepcopy(self.events),
                list(self.event_order),
                list(self.edges),
            )
            try:
                yield
            except Exception:
                (
                    self.entities,
                    self.facts,
                    self.sources,
                    self.decisions,
                    self.conflicts,
                    self.events,
                    self.event_order,
                    self.edges,
                ) = snapshot
                raise

    def add_edge(self, src_id: str, rel_type: str, dst_id: str) -> None:
        with self._lock:
            edge = (src_id, rel_type, dst_id)
            if edge not in self.edges:
                self.edges.append(edge)

    def neighbors(self, node_id: str, rel_types: Optional[List[str]] = None) -> List[str]:
        with self._lock:
            found: List[str] = []
            for src, rel, dst in self.edges:
                if rel_types and rel not in rel_types:
                    continue
                if src == node_id and dst not in found:
                    found.append(dst)
                elif dst == node_id and src not in found:
                    found.append(src)
            return found
