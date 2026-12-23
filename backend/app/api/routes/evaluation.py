"""Evaluation & benchmark execution endpoints."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends

from app.dependencies import ServiceContainer, get_container
from app.evaluation.datasets import get_builtin_cke_dataset
from app.schemas.evaluation import EvaluationRunRequest, EvaluationRunResponse
from app.security import Principal, require_rate_limit, require_role

router = APIRouter(
    prefix="/api/v1/evaluation",
    tags=["evaluation"],
    dependencies=[Depends(require_rate_limit)],
)


@router.post("/run", response_model=EvaluationRunResponse)
def run_evaluation(
    request: EvaluationRunRequest,
    container: ServiceContainer = Depends(get_container),
    _principal: Principal = Depends(require_role("writer", "admin")),
) -> EvaluationRunResponse:
    """Execute a reproducible CKE benchmark and baseline comparison run."""
    return container.benchmark_runner.run(request)


@router.get("/datasets")
def list_datasets(
    _principal: Principal = Depends(require_role("reader", "writer", "admin")),
) -> List[Dict[str, Any]]:
    """List available built-in evaluation datasets and their item counts."""
    builtin = get_builtin_cke_dataset()
    return [
        {
            "name": "cke_builtin_v1",
            "description": "Annotated four-state Cognitive Knowledge Evolution benchmark covering novel, reinforcing, duplicate, superseding, contested, and delayed-info cases.",
            "item_count": len(builtin),
        }
    ]
