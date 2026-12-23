"""Core cognitive memory engines: CKE, temporal, confidence, provenance, quarantine, reversibility, forgetting."""

from app.core.cke_engine import CKEDecisionOutput, CKEEngine, cosine_similarity, lexical_similarity
from app.core.confidence import (
    compute_evidence_strength,
    is_independent_evidence,
    penalize_confidence_for_conflict,
    reinforce_confidence,
)
from app.core.forgetting import SelectiveForgettingService
from app.core.provenance import ProvenanceService
from app.core.quarantine import QuarantineService
from app.core.reversibility import ReversibilityService
from app.core.temporal import (
    close_validity_interval,
    ensure_utc,
    is_temporally_newer,
    is_valid_at,
    parse_temporal_expression,
    temporal_relevance_score,
)

__all__ = [
    "CKEDecisionOutput",
    "CKEEngine",
    "ProvenanceService",
    "QuarantineService",
    "ReversibilityService",
    "SelectiveForgettingService",
    "close_validity_interval",
    "compute_evidence_strength",
    "cosine_similarity",
    "ensure_utc",
    "is_independent_evidence",
    "is_temporally_newer",
    "is_valid_at",
    "lexical_similarity",
    "parse_temporal_expression",
    "penalize_confidence_for_conflict",
    "reinforce_confidence",
    "temporal_relevance_score",
]
