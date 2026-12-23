from __future__ import annotations
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4
from pydantic import BaseModel, Field
from app.schemas.common import CKEState, utc_now


class CKEDatasetItem(BaseModel):
    item_id: str
    existing_fact: Optional[Dict[str, Any]] = None
    incoming_fact: Dict[str, Any]
    existing_source: Optional[Dict[str, Any]] = None
    incoming_source: Dict[str, Any]
    expected_state: CKEState
    expected_action: str
    category: str = "general"
    annotation_rationale: str


class AblationConfig(BaseModel):
    enable_cke: bool = True
    enable_provenance: bool = True
    enable_temporal: bool = True
    enable_quarantine: bool = True
    enable_confidence: bool = True


class EvaluationMetrics(BaseModel):
    answer_accuracy: float = Field(default=0.0, ge=0.0, le=1.0)
    cke_classification_accuracy: float = Field(default=0.0, ge=0.0, le=1.0)
    stale_fact_error_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    temporal_accuracy: float = Field(default=0.0, ge=0.0, le=1.0)
    conflict_resolution_accuracy: float = Field(default=0.0, ge=0.0, le=1.0)
    memory_consistency: float = Field(default=0.0, ge=0.0, le=1.0)
    provenance_completeness: float = Field(default=0.0, ge=0.0, le=1.0)
    reversal_success_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_update_latency_ms: float = 0.0
    total_tokens: int = 0
    per_state_accuracy: Dict[str, float] = Field(default_factory=dict)


class EvaluationRunRequest(BaseModel):
    dataset_name: str = Field(default="cke_builtin_v1")
    systems: List[str] = Field(
        default_factory=lambda: ["mnemo_v2", "mnemo_no_cke", "vector_rag", "overwrite_baseline"]
    )
    ablation: AblationConfig = Field(default_factory=AblationConfig)
    seed: int = 42


class SystemEvaluationResult(BaseModel):
    system_name: str
    metrics: EvaluationMetrics
    total_cases: int
    correct_cases: int
    confusion_matrix: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    case_results: List[Dict[str, Any]] = Field(default_factory=list)


class EvaluationRunResponse(BaseModel):
    run_id: str = Field(default_factory=lambda: f"eval_{uuid4().hex[:12]}")
    dataset_name: str
    seed: int
    ablation: AblationConfig
    results: List[SystemEvaluationResult]
    executed_at: datetime = Field(default_factory=utc_now)
