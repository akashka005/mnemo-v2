from __future__ import annotations
import logging
from typing import Any, Callable, Dict, List, Optional
from app.config import Settings
from app.graph.schema import all_schema_queries

logger = logging.getLogger(__name__)


class Neo4jClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._driver: Any = None

    def connect(self) -> None:
        if self._driver is not None:
            return
        from neo4j import GraphDatabase

        self._driver = GraphDatabase.driver(
            self._settings.neo4j_uri,
            auth=(self._settings.neo4j_user, self._settings.neo4j_password),
        )
        logger.info("Connected to Neo4j at %s", self._settings.neo4j_uri)

    def close(self) -> None:
        if self._driver is not None:
            self._driver.close()
            self._driver = None

    def verify_connectivity(self) -> bool:
        try:
            self.connect()
            self._driver.verify_connectivity()
            return True
        except Exception as exc:
            logger.warning("Neo4j connectivity check failed: %s", exc)
            return False

    def initialize_schema(self) -> int:
        queries = all_schema_queries(self._settings.embedding_dimension)
        for query in queries:
            self.execute_write(query)
        return len(queries)

    def execute_read(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        self.connect()
        with self._driver.session(database=self._settings.neo4j_database) as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def execute_write(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        self.connect()

        def _tx_work(tx: Any) -> List[Dict[str, Any]]:
            result = tx.run(query, parameters or {})
            return [record.data() for record in result]

        with self._driver.session(database=self._settings.neo4j_database) as session:
            return session.execute_write(_tx_work)

    def run_in_transaction(self, fn: Callable[[Any], Any]) -> Any:
        self.connect()
        with self._driver.session(database=self._settings.neo4j_database) as session:
            return session.execute_write(fn)
