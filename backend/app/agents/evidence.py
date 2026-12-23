"""Evidence Agent: evaluates source reliability, independence, and evidence strength."""

from __future__ import annotations

from dataclasses import dataclass

from app.agents.base import BaseAgent
from app.core.confidence import compute_evidence_strength, is_independent_evidence
from app.schemas.fact import FactCandidate, FactRecord
from app.schemas.source import SourceRecord


@dataclass
class EvidenceAssessment:
    """Structured evidence evaluation attached to a CKE decision."""

    incoming_strength: float
    is_independent: bool
    is_authoritative: bool
    reliability_score: float


class EvidenceAgent(BaseAgent):
    """Evaluates source credibility and independence relative to existing graph facts."""

    agent_name = "evidence_agent"

    def run(
        self,
        candidate: FactCandidate,
        source: SourceRecord,
        existing_fact: FactRecord | None = None,
    ) -> EvidenceAssessment:
        strength = compute_evidence_strength(
            source,
            extraction_confidence=candidate.confidence,
        )
        independent = is_independent_evidence(existing_fact, source) if existing_fact else True
        return EvidenceAssessment(
            incoming_strength=strength,
            is_independent=independent,
            is_authoritative=source.is_authoritative,
            reliability_score=source.reliability_score,
        )
