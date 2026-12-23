"""Unit tests for the four-state Cognitive Knowledge Evolution (CKE) engine."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.cke_engine import CKEEngine
from app.core.confidence import compute_evidence_strength
from app.schemas.common import CKEState, SourceType
from app.schemas.evaluation import AblationConfig
from app.schemas.fact import FactCandidate, FactRecord
from app.schemas.source import SourceRecord


def _make_source(
    source_id: str,
    *,
    reliability: float = 0.8,
    authoritative: bool = False,
    group: str = "group_a",
) -> SourceRecord:
    return SourceRecord(
        source_id=source_id,
        name=f"Source {source_id}",
        source_type=SourceType.OFFICIAL_RECORD if authoritative else SourceType.DOCUMENT,
        reliability_score=reliability,
        is_authoritative=authoritative,
        independence_group=group,
    )


def _make_fact(
    obj: str,
    *,
    source: SourceRecord,
    valid_from: datetime,
    confidence: float = 0.8,
) -> FactRecord:
    return FactRecord(
        fact_id="fact_existing_1",
        subject_id="ent_apex",
        subject_name="Apex Labs",
        predicate="headquartered_in",
        object=obj,
        statement=f"Apex Labs headquartered in {obj}.",
        confidence=confidence,
        evidence_strength=compute_evidence_strength(source, extraction_confidence=confidence),
        valid_from=valid_from,
        source_ids=[source.source_id],
        independence_groups=[source.independence_group],
    )


def test_cke_classifies_novel_when_no_existing_fact() -> None:
    engine = CKEEngine()
    cand = FactCandidate(subject="Apex Labs", predicate="headquartered_in", object="London")
    src = _make_source("s1")
    out = engine.evaluate(cand, src, [])
    assert out.decision.selected_state == CKEState.NOVEL
    assert out.decision.proposed_operation == "ADD_FACT"


def test_cke_classifies_reinforcing_for_independent_agreeing_source() -> None:
    engine = CKEEngine()
    s1 = _make_source("s1", group="press_a")
    s2 = _make_source("s2", group="ft_news", reliability=0.88)
    existing = _make_fact("London", source=s1, valid_from=datetime(2024, 1, 1, tzinfo=timezone.utc))
    cand = FactCandidate(
        subject="Apex Labs",
        predicate="headquartered_in",
        object="London",
        valid_from=datetime(2024, 6, 1, tzinfo=timezone.utc),
    )
    out = engine.evaluate(cand, s2, [existing])
    assert out.decision.selected_state == CKEState.REINFORCING
    assert out.is_independent is True
    assert out.decision.evidence.is_duplicate_source is False


def test_cke_detects_non_independent_duplicate_source() -> None:
    engine = CKEEngine()
    s1 = _make_source("s1", group="press_a")
    s1_copy = _make_source("s2", group="press_a")
    existing = _make_fact("London", source=s1, valid_from=datetime(2024, 1, 1, tzinfo=timezone.utc))
    cand = FactCandidate(subject="Apex Labs", predicate="headquartered_in", object="London")
    out = engine.evaluate(cand, s1_copy, [existing])
    assert out.decision.selected_state == CKEState.REINFORCING
    assert out.is_independent is False
    assert out.decision.evidence.is_duplicate_source is True


def test_cke_classifies_superseding_for_authoritative_newer_evidence() -> None:
    engine = CKEEngine()
    s1 = _make_source("s1", reliability=0.7, authoritative=False, group="blog")
    s2 = _make_source("s2", reliability=0.96, authoritative=True, group="registry")
    existing = _make_fact("London", source=s1, valid_from=datetime(2024, 1, 1, tzinfo=timezone.utc), confidence=0.72)
    cand = FactCandidate(
        subject="Apex Labs",
        predicate="headquartered_in",
        object="Berlin",
        valid_from=datetime(2026, 1, 15, tzinfo=timezone.utc),
        confidence=0.92,
    )
    out = engine.evaluate(cand, s2, [existing])
    assert out.decision.selected_state == CKEState.SUPERSEDING
    assert out.decision.proposed_operation == "SUPERSEDE_FACT"


def test_cke_quarantines_weak_or_tied_contradiction_as_contested() -> None:
    engine = CKEEngine()
    s1 = _make_source("s1", reliability=0.9, authoritative=True, group="official")
    s2 = _make_source("s2", reliability=0.4, authoritative=False, group="rumor")
    existing = _make_fact("London", source=s1, valid_from=datetime(2024, 1, 1, tzinfo=timezone.utc), confidence=0.88)
    cand = FactCandidate(
        subject="Apex Labs",
        predicate="headquartered_in",
        object="Berlin",
        valid_from=datetime(2026, 2, 1, tzinfo=timezone.utc),
        confidence=0.6,
    )
    out = engine.evaluate(cand, s2, [existing])
    assert out.decision.selected_state == CKEState.CONTESTED
    assert out.decision.proposed_operation == "QUARANTINE_CONFLICT"


def test_cke_ablation_disable_cke_defaults_to_novel() -> None:
    engine = CKEEngine()
    s1 = _make_source("s1", group="a")
    s2 = _make_source("s2", group="b")
    existing = _make_fact("London", source=s1, valid_from=datetime(2024, 1, 1, tzinfo=timezone.utc))
    cand = FactCandidate(subject="Apex Labs", predicate="headquartered_in", object="Berlin")
    out = engine.evaluate(cand, s2, [existing], ablation=AblationConfig(enable_cke=False))
    assert out.decision.selected_state == CKEState.NOVEL
