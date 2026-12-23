"""Initialize Neo4j constraints, indexes, and vector index for MNEMO v2."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.graph.neo4j_client import Neo4jClient


def main() -> None:
    settings = get_settings()
    client = Neo4jClient(settings)
    try:
        if not client.verify_connectivity():
            print(f"ERROR: Cannot connect to Neo4j at {settings.neo4j_uri}")
            sys.exit(1)
        count = client.initialize_schema()
        print(f"Successfully executed {count} Neo4j schema statements.")
    finally:
        client.close()


if __name__ == "__main__":
    main()
