"""Neo4j driver wrapper with schema bootstrap, health check, and transactional execution."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from app.config import Settings
from app.graph.schema import all_schema_queries

logger = logging.getLogger(__name__)


class Neo4jClient:
    """Thin wrapper around the official Neo4j Python driver."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._driver: Any = None

    def connect(self) -> None:
        """Lazily initialize the Neo4j driver."""
        if self._driver is not None:
            return
        from neo4j import GraphDatabase

        self._driver = GraphDatabase.driver(
            self._settings.neo4j_uri,
            auth=(self._settings.neo4j_user, self._settings.neo4j_password),
        )
        logger.info("Connected to Neo4j at %s", self._settings.neo4j_uri)

    def close(self) -> None:
        """Close the Neo4j driver cleanly."""
        if self._driver is not None:
            self._driver.close()
            self._driver = None

    def verify_connectivity(self) -> bool:
        """Return True if Neo4j responds to connectivity verification."""
        try:
            self.connect()
            self._driver.verify_connectivity()
            return True
        except Exception as exc:  # pragma: no cover - requires live Neo4j
            logger.warning("Neo4j connectivity check failed: %s", exc)
            return False

    def initialize_schema(self) -> int:
        """Execute all constraints, indexes, and vector index DDL statements."""
        queries = all_schema_queries(self._settings.embedding_dimension)
        for query in queries:
            self.execute_write(query)
        return len(queries)

    def execute_read(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Execute a read Cypher query and return records as plain dicts."""
        self.connect()
        with self._driver.session(database=self._settings.neo4j_database) as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def execute_write(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Execute a write Cypher query inside an explicit write transaction."""
        self.connect()

        def _tx_work(tx: Any) -> List[Dict[str, Any]]:
            result = tx.run(query, parameters or {})
            return [record.data() for record in result]

        with self._driver.session(database=self._settings.neo4j_database) as session:
            return session.execute_write(_tx_work)

    def run_in_transaction(self, fn: Callable[[Any], Any]) -> Any:
        """Execute a multi-statement unit of work atomically inside a write transaction."""
        self.connect()
        with self._driver.session(database=self._settings.neo4j_database) as session:
            return session.execute_write(fn)
