"""Tests for bitemporal validity intervals and independence-aware confidence calibration."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.confidence import (
    penalize_confidence_for_conflict,
    reinforce_confidence,
)
from app.core.temporal import (
    close_validity_interval,
    is_valid_at,
    parse_temporal_expression,
)
from app.schemas.common import FactStatus
from app.schemas.fact import FactRecord


def test_parse_temporal_expressions() -> None:
    assert parse_temporal_expression("Changed on 2026-03-15") == datetime(2026, 3, 15, tzinfo=timezone.utc)
    assert parse_temporal_expression("Joined in January 2025") == datetime(2025, 1, 1, tzinfo=timezone.utc)
    assert parse_temporal_expression("Operating since 2023") == datetime(2023, 1, 1, tzinfo=timezone.utc)


def test_bitemporal_valid_vs_transaction_time() -> None:
    # Fact became true in January 2026, but MNEMO only learned about it in March 2026
    fact = FactRecord(
        subject_id="ent_1",
        subject_name="Alice",
        predicate="works_at",
        object="DeepCore",
        statement="Alice works at DeepCore.",
        valid_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        recorded_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )

    feb_2026 = datetime(2026, 2, 1, tzinfo=timezone.utc)
    apr_2026 = datetime(2026, 4, 1, tzinfo=timezone.utc)

    # True in world time in Feb 2026, but not yet recorded in transaction time
    assert is_valid_at(fact, feb_2026, timeline="valid") is True
    assert is_valid_at(fact, feb_2026, timeline="transaction") is False
    assert is_valid_at(fact, feb_2026, timeline="bitemporal") is False

    # True in both timelines in April 2026
    assert is_valid_at(fact, apr_2026, timeline="bitemporal") is True

    # Supersede in May 2026
    close_validity_interval(fact, new_fact_id="fact_2", closed_at=datetime(2026, 5, 1, tzinfo=timezone.utc))
    assert fact.status == FactStatus.SUPERSEDED
    assert is_valid_at(fact, apr_2026, timeline="valid") is True
    assert is_valid_at(fact, datetime(2026, 6, 1, tzinfo=timezone.utc), timeline="valid") is False


def test_duplicate_source_does_not_inflate_confidence() -> None:
    unchanged = reinforce_confidence(0.75, 0.90, is_independent=False, is_authoritative=False)
    assert unchanged == 0.75

    boosted = reinforce_confidence(0.75, 0.90, is_independent=True, is_authoritative=False)
    assert boosted > 0.75
    assert boosted < 0.99

    penalized = penalize_confidence_for_conflict(0.80, contradiction_severity=0.9, incoming_evidence_strength=0.7)
    assert penalized < 0.80
