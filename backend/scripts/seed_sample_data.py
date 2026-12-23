"""Seed a running or local MNEMO v2 instance with a temporal knowledge evolution scenario."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.dependencies import build_container
from app.schemas.common import SourceType
from app.schemas.memory import MemoryIngestRequest
from app.schemas.source import SourceCreate


def main() -> None:
    container = build_container()

    samples = [
        MemoryIngestRequest(
            content="Apex Labs is headquartered in London.",
            valid_from=datetime(2024, 1, 1, tzinfo=timezone.utc),
            source=SourceCreate(
                name="UK Corporate Registry 2024",
                source_type=SourceType.OFFICIAL_RECORD,
                reliability_score=0.92,
                is_authoritative=True,
                independence_group="uk_registry",
            ),
        ),
        MemoryIngestRequest(
            content="Apex Labs is headquartered in London.",
            valid_from=datetime(2024, 6, 1, tzinfo=timezone.utc),
            source=SourceCreate(
                name="Financial Times Profile",
                source_type=SourceType.DOCUMENT,
                reliability_score=0.86,
                is_authoritative=False,
                independence_group="ft_news",
            ),
        ),
        MemoryIngestRequest(
            content="Apex Labs is headquartered in Paris.",
            valid_from=datetime(2024, 9, 1, tzinfo=timezone.utc),
            source=SourceCreate(
                name="Anonymous Forum Rumor",
                source_type=SourceType.CONVERSATION,
                reliability_score=0.35,
                is_authoritative=False,
                independence_group="forum_rumor",
            ),
        ),
        MemoryIngestRequest(
            content="Apex Labs is headquartered in Berlin.",
            valid_from=datetime(2026, 2, 1, tzinfo=timezone.utc),
            source=SourceCreate(
                name="Official Relocation Filing 2026",
                source_type=SourceType.OFFICIAL_RECORD,
                reliability_score=0.96,
                is_authoritative=True,
                independence_group="relocation_filing",
            ),
        ),
    ]

    for idx, req in enumerate(samples, start=1):
        resp = container.orchestrator.ingest(req)
        states = [item.decision.selected_state.value for item in resp.results]
        print(f"[{idx}] Source='{resp.source.name}' -> States={states} ({resp.latency_ms}ms)")


if __name__ == "__main__":
    main()
