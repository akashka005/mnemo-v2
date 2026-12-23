"""Tests for conflict quarantine resolution, compensating reversals, and historical reconstruction."""

from __future__ import annotations

from datetime import datetime, timezone

from app.dependencies import ServiceContainer
from app.schemas.common import CKEState, ConflictStatus, FactStatus, ResolutionOutcome, SourceType
from app.schemas.conflict import ConflictResolveRequest
from app.schemas.memory import MemoryIngestRequest
from app.schemas.source import SourceCreate
from app.schemas.timeline import ReconstructRequest, RevertRequest


def test_supersede_then_reconstruct_and_revert(container: ServiceContainer) -> None:
    r1 = container.orchestrator.ingest(
        MemoryIngestRequest(
            content="Apex Labs is headquartered in London.",
            valid_from=datetime(2024, 1, 1, tzinfo=timezone.utc),
            source=SourceCreate(
                name="Registry 2024",
                source_type=SourceType.DOCUMENT,
                reliability_score=0.72,
                independence_group="g1",
            ),
        )
    )
    assert r1.results[0].decision.selected_state == CKEState.NOVEL
    f1 = r1.results[0].fact
    assert f1 is not None

    r2 = container.orchestrator.ingest(
        MemoryIngestRequest(
            content="Apex Labs is headquartered in Berlin.",
            valid_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
            source=SourceCreate(
                name="Official Filing 2026",
                source_type=SourceType.OFFICIAL_RECORD,
                reliability_score=0.96,
                is_authoritative=True,
                independence_group="g2",
            ),
        )
    )
    assert r2.results[0].decision.selected_state == CKEState.SUPERSEDING
    supersede_event_id = r2.results[0].event_id
    assert supersede_event_id is not None

    # Reconstruct as of 2025 -> should return London
    hist_2025 = container.reversibility.reconstruct_at(
        ReconstructRequest(as_of=datetime(2025, 6, 1, tzinfo=timezone.utc), timeline="valid")
    )
    assert any("London" in f.object for f in hist_2025.active_facts)
    assert all("Berlin" not in f.object for f in hist_2025.active_facts)

    # Reconstruct as of 2026-06 -> should return Berlin
    hist_2026 = container.reversibility.reconstruct_at(
        ReconstructRequest(as_of=datetime(2026, 6, 1, tzinfo=timezone.utc), timeline="valid")
    )
    assert any("Berlin" in f.object for f in hist_2026.active_facts)

    # Revert the superseding event -> London restored to ACTIVE, Berlin marked INVALID
    rev = container.reversibility.revert_event(
        RevertRequest(event_id=supersede_event_id, reason="Filing was retracted", actor="admin")
    )
    assert f1.fact_id in rev.restored_fact_ids
    restored_f1 = container.repo.get_fact(f1.fact_id)
    assert restored_f1 is not None
    assert restored_f1.status == FactStatus.ACTIVE
    assert restored_f1.valid_until is None


def test_quarantine_and_resolve_conflict_outcomes(container: ServiceContainer) -> None:
    container.orchestrator.ingest(
        MemoryIngestRequest(
            content="Project Orion has status Active.",
            valid_from=datetime(2025, 5, 1, tzinfo=timezone.utc),
            source=SourceCreate(name="Note A", reliability_score=0.72, independence_group="team_a"),
        )
    )
    r2 = container.orchestrator.ingest(
        MemoryIngestRequest(
            content="Project Orion has status Paused.",
            valid_from=datetime(2025, 5, 1, tzinfo=timezone.utc),
            source=SourceCreate(name="Note B", reliability_score=0.70, independence_group="team_b"),
        )
    )
    assert r2.results[0].decision.selected_state == CKEState.CONTESTED
    conflict = r2.results[0].conflict
    assert conflict is not None
    assert conflict.status == ConflictStatus.OPEN

    resolved = container.quarantine.resolve_conflict(
        conflict.conflict_id,
        ConflictResolveRequest(
            outcome=ResolutionOutcome.ACCEPT_INCOMING,
            rationale="Confirmed project pause with engineering lead.",
            reviewer="lead_engineer",
        ),
    )
    assert resolved.conflict.status == ConflictStatus.RESOLVED
    assert resolved.conflict.resolution_outcome == ResolutionOutcome.ACCEPT_INCOMING

    incoming_fact = container.repo.get_fact(conflict.incoming_fact_id)
    existing_fact = container.repo.get_fact(conflict.existing_fact_id)
    assert incoming_fact is not None and incoming_fact.status == FactStatus.ACTIVE
    assert existing_fact is not None and existing_fact.status == FactStatus.SUPERSEDED
