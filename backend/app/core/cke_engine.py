"""Cognitive Knowledge Evolution (CKE) Decision Engine (v2.md Section 2).

Evaluates incoming structured facts against existing graph knowledge and assigns one of
the four explicit evolution states:
- NOVEL: No sufficiently equivalent knowledge exists in memory.
- REINFORCING: Incoming evidence agrees with an existing fact.
- SUPERSEDING: Strong evidence (and/or temporal progression with sufficient authority)
  establishes that an existing fact is outdated or no longer valid.
- CONTESTED: Incoming information contradicts existing knowledge, but evidence is weak,
  ambiguous, or tied -> preserve both claims and quarantine for review.

By design (v2.md Section 10), this engine is completely independent of any LLM provider.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Tuple

from app.config import Settings
from app.core.confidence import compute_evidence_strength, is_independent_evidence
from app.core.temporal import ensure_utc, is_temporally_newer
from app.graph.repositories import canonicalize_name
from app.schemas.common import CKEState, utc_now
from app.schemas.decision import DecisionRecord, EvidenceBreakdown
from app.schemas.evaluation import AblationConfig
from app.schemas.fact import FactCandidate, FactRecord
from app.schemas.source import SourceRecord


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def lexical_similarity(a: str, b: str) -> float:
    """Compute Jaccard token similarity in [0, 1] as a fast deterministic semantic proxy."""
    ta = _tokenize(a)
    tb = _tokenize(b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot = sum(x * y for x, y in zip(v1, v2))
    n1 = sum(x * x for x in v1) ** 0.5
    n2 = sum(y * y for y in v2) ** 0.5
    if n1 == 0.0 or n2 == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (n1 * n2)))


def objects_agree(existing_obj: str, incoming_obj: str) -> Tuple[bool, float]:
    """Determine whether two fact objects are logically compatible or contradictory.

    Returns (agrees: bool, contradiction_severity: float in [0, 1]).
    """
    norm_a = canonicalize_name(existing_obj)
    norm_b = canonicalize_name(incoming_obj)

    if norm_a == norm_b:
        return True, 0.0

    # Check direct negation cues
    neg_prefixes = ("not ", "no longer ", "never ")
    a_neg = norm_a.startswith(neg_prefixes)
    b_neg = norm_b.startswith(neg_prefixes)
    if a_neg != b_neg:
        return False, 0.95

    sim = lexical_similarity(norm_a, norm_b)
    # High token overlap (e.g., "London, UK" vs "London") -> compatible / equivalent
    if sim >= 0.75 or (norm_a in norm_b and len(norm_a) >= 4) or (norm_b in norm_a and len(norm_b) >= 4):
        return True, 0.0

    # Numeric conflict check (different numbers for same predicate)
    nums_a = re.findall(r"\d+(?:\.\d+)?", norm_a)
    nums_b = re.findall(r"\d+(?:\.\d+)?", norm_b)
    if nums_a and nums_b and nums_a != nums_b:
        return False, 0.85

    # Distinct categorical values for same (subject, predicate)
    return False, round(max(0.65, 1.0 - sim), 4)


@dataclass
class CKEDecisionOutput:
    """Structured output returned by `CKEEngine.evaluate`."""

    decision: DecisionRecord
    target_fact: Optional[FactRecord] = None
    is_independent: bool = True
    incoming_evidence_strength: float = 0.7


class CKEEngine:
    """Deterministic, rule-validated Cognitive Knowledge Evolution engine."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or Settings()

    def evaluate(
        self,
        candidate: FactCandidate,
        incoming_source: SourceRecord,
        existing_facts: List[FactRecord],
        *,
        candidate_embedding: Optional[List[float]] = None,
        ablation: Optional[AblationConfig] = None,
        llm_hint: Optional[str] = None,
    ) -> CKEDecisionOutput:
        """Classify an incoming fact candidate against relevant existing facts."""
        ablation = ablation or AblationConfig()
        incoming_valid_from = ensure_utc(candidate.valid_from) if candidate.valid_from else utc_now()
        incoming_strength = (
            compute_evidence_strength(incoming_source, extraction_confidence=candidate.confidence)
            if ablation.enable_confidence
            else 0.7
        )

        # Ablation: CKE disabled -> naive append-only (always NOVEL)
        if not ablation.enable_cke:
            decision = DecisionRecord(
                incoming_fact_summary=candidate.render_statement(),
                existing_fact_ids=[f.fact_id for f in existing_facts],
                selected_state=CKEState.NOVEL,
                evidence=EvidenceBreakdown(
                    source_reliability=incoming_source.reliability_score,
                    incoming_evidence_strength=incoming_strength,
                ),
                confidence=candidate.confidence,
                uncertainty=round(1.0 - candidate.confidence, 4),
                rationale="CKE disabled by ablation configuration; defaulting to append-only NOVEL.",
                proposed_operation="ADD_FACT",
                source_ids=[incoming_source.source_id],
            )
            return CKEDecisionOutput(
                decision=decision,
                target_fact=None,
                is_independent=True,
                incoming_evidence_strength=incoming_strength,
            )

        # Step 1: Select best matching existing fact on same (subject, predicate) or high semantic overlap
        best_match, sem_sim, entity_match, pred_match = self._find_best_match(
            candidate, existing_facts, candidate_embedding
        )

        # No equivalent or competing knowledge -> NOVEL
        if best_match is None:
            decision = DecisionRecord(
                incoming_fact_summary=candidate.render_statement(),
                existing_fact_ids=[],
                selected_state=CKEState.NOVEL,
                evidence=EvidenceBreakdown(
                    semantic_similarity=sem_sim,
                    entity_match=entity_match,
                    predicate_match=pred_match,
                    logical_compatibility=1.0,
                    contradiction_severity=0.0,
                    source_reliability=incoming_source.reliability_score,
                    incoming_evidence_strength=incoming_strength,
                    existing_evidence_strength=0.0,
                    is_independent_source=True,
                    is_duplicate_source=False,
                    temporal_supersedes=False,
                    existing_confidence=0.0,
                ),
                confidence=round(min(0.95, max(0.3, incoming_strength)), 4),
                uncertainty=round(1.0 - min(0.95, max(0.3, incoming_strength)), 4),
                rationale=(
                    f"No equivalent or competing assertion found for "
                    f"({candidate.subject}, {candidate.predicate}); adding as NOVEL knowledge."
                ),
                proposed_operation="ADD_FACT",
                source_ids=[incoming_source.source_id],
            )
            return CKEDecisionOutput(
                decision=decision,
                target_fact=None,
                is_independent=True,
                incoming_evidence_strength=incoming_strength,
            )

        # Step 2: Check agreement vs contradiction
        agrees, contradiction_severity = objects_agree(best_match.object, candidate.object)
        independent = is_independent_evidence(best_match, incoming_source)
        is_duplicate = incoming_source.source_id in best_match.source_ids or not independent
        temporally_newer = (
            is_temporally_newer(incoming_valid_from, best_match.valid_from)
            if ablation.enable_temporal
            else False
        )

        existing_strength = best_match.evidence_strength if ablation.enable_confidence else 0.7

        evidence = EvidenceBreakdown(
            semantic_similarity=round(sem_sim, 4),
            entity_match=entity_match,
            predicate_match=pred_match,
            logical_compatibility=1.0 if agrees else round(1.0 - contradiction_severity, 4),
            contradiction_severity=contradiction_severity,
            source_reliability=incoming_source.reliability_score,
            incoming_evidence_strength=incoming_strength,
            existing_evidence_strength=existing_strength,
            is_independent_source=independent,
            is_duplicate_source=is_duplicate,
            temporal_supersedes=temporally_newer,
            existing_confidence=best_match.confidence,
        )

        # Case A: Incoming evidence agrees with existing fact -> REINFORCING
        if agrees:
            rationale = (
                f"Incoming claim agrees with existing fact {best_match.fact_id} "
                f"('{best_match.statement}'). "
            )
            if independent:
                rationale += "Independent source provides additional corroborating evidence."
            else:
                rationale += "Source is not independent of existing provenance; attaching reference without inflating confidence."

            decision = DecisionRecord(
                incoming_fact_summary=candidate.render_statement(),
                existing_fact_ids=[best_match.fact_id],
                selected_state=CKEState.REINFORCING,
                evidence=evidence,
                confidence=round(min(0.98, max(best_match.confidence, incoming_strength)), 4),
                uncertainty=round(1.0 - min(0.98, max(best_match.confidence, incoming_strength)), 4),
                rationale=rationale,
                proposed_operation="REINFORCE_FACT",
                source_ids=[incoming_source.source_id],
            )
            return CKEDecisionOutput(
                decision=decision,
                target_fact=best_match,
                is_independent=independent,
                incoming_evidence_strength=incoming_strength,
            )

        # Case B: Contradiction detected -> decide between SUPERSEDING vs CONTESTED
        # Principle (v2.md Section 2): Newer information must NOT automatically be treated as more accurate.
        evidence_margin = incoming_strength - existing_strength
        strong_authority_override = (
            incoming_source.is_authoritative
            and incoming_strength >= self.settings.cke_min_authority_for_supersede
            and (temporally_newer or evidence_margin >= 0.05)
        )
        clear_evidence_dominance = (
            evidence_margin >= self.settings.cke_supersede_evidence_margin
            and incoming_strength >= self.settings.cke_min_authority_for_supersede
        )
        temporal_with_strong_evidence = (
            temporally_newer
            and incoming_strength >= self.settings.cke_min_authority_for_supersede
            and incoming_strength >= existing_strength - 0.05
        )

        should_supersede = (
            not ablation.enable_quarantine
            or strong_authority_override
            or clear_evidence_dominance
            or temporal_with_strong_evidence
        )

        # Respect explicit weak-evidence guard: never supersede if incoming source has low reliability (<0.55)
        if ablation.enable_quarantine and incoming_source.reliability_score < 0.55:
            should_supersede = False

        if should_supersede:
            reasons: List[str] = []
            if strong_authority_override:
                reasons.append("authoritative source")
            if clear_evidence_dominance:
                reasons.append(f"stronger evidence (+{evidence_margin:.2f})")
            if temporal_with_strong_evidence:
                reasons.append("newer valid_from timestamp with sufficient evidence")
            if not ablation.enable_quarantine:
                reasons.append("quarantine disabled by ablation")

            rationale = (
                f"Incoming assertion contradicts {best_match.fact_id} ('{best_match.object}' -> "
                f"'{candidate.object}') and qualifies for SUPERSEDING due to {', '.join(reasons)}."
            )
            if llm_hint:
                rationale += f" Semantic note: {llm_hint}"

            decision_conf = round(min(0.96, max(0.6, incoming_strength)), 4)
            decision = DecisionRecord(
                incoming_fact_summary=candidate.render_statement(),
                existing_fact_ids=[best_match.fact_id],
                selected_state=CKEState.SUPERSEDING,
                evidence=evidence,
                confidence=decision_conf,
                uncertainty=round(1.0 - decision_conf, 4),
                rationale=rationale,
                proposed_operation="SUPERSEDE_FACT",
                source_ids=[incoming_source.source_id],
            )
            return CKEDecisionOutput(
                decision=decision,
                target_fact=best_match,
                is_independent=independent,
                incoming_evidence_strength=incoming_strength,
            )

        # Otherwise -> CONTESTED (quarantine both claims)
        rationale = (
            f"Incoming assertion contradicts {best_match.fact_id} ('{best_match.object}' vs. "
            f"'{candidate.object}'), but incoming evidence ({incoming_strength:.2f}) does not "
            f"decisively outweigh existing evidence ({existing_strength:.2f}) or lacks sufficient "
            f"authority/temporal justification. Quarantining conflict for review."
        )
        if llm_hint:
            rationale += f" Semantic note: {llm_hint}"

        uncertainty = round(min(0.9, max(0.35, 1.0 - abs(evidence_margin))), 4)
        decision = DecisionRecord(
            incoming_fact_summary=candidate.render_statement(),
            existing_fact_ids=[best_match.fact_id],
            selected_state=CKEState.CONTESTED,
            evidence=evidence,
            confidence=round(1.0 - uncertainty, 4),
            uncertainty=uncertainty,
            rationale=rationale,
            proposed_operation="QUARANTINE_CONFLICT",
            source_ids=[incoming_source.source_id],
        )
        return CKEDecisionOutput(
            decision=decision,
            target_fact=best_match,
            is_independent=independent,
            incoming_evidence_strength=incoming_strength,
        )

    def _find_best_match(
        self,
        candidate: FactCandidate,
        existing_facts: List[FactRecord],
        candidate_embedding: Optional[List[float]],
    ) -> Tuple[Optional[FactRecord], float, bool, bool]:
        """Locate the most relevant existing fact for CKE comparison."""
        cand_subj = canonicalize_name(candidate.subject)
        cand_pred = canonicalize_name(candidate.predicate)
        cand_stmt = candidate.render_statement()

        best_fact: Optional[FactRecord] = None
        best_score = 0.0
        best_ent = False
        best_pred = False

        for fact in existing_facts:
            ent_match = canonicalize_name(fact.subject_name) == cand_subj
            pred_match = canonicalize_name(fact.predicate) == cand_pred

            vec_sim = (
                cosine_similarity(candidate_embedding, fact.embedding)
                if candidate_embedding and fact.embedding
                else 0.0
            )
            lex_sim = lexical_similarity(cand_stmt, fact.statement)
            sem_sim = max(vec_sim, lex_sim)

            if ent_match and pred_match:
                # Exact structural slot match always qualifies for CKE evaluation
                score = 1.0 + sem_sim
            elif sem_sim >= self.settings.cke_semantic_match_threshold and ent_match:
                score = sem_sim
            else:
                continue

            if score > best_score:
                best_score = score
                best_fact = fact
                best_ent = ent_match
                best_pred = pred_match

        norm_sim = min(1.0, best_score - 1.0) if best_score >= 1.0 else best_score
        return best_fact, norm_sim, best_ent, best_pred
