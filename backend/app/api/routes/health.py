"""Health and diagnostics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import ServiceContainer, get_container
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
@router.get("/api/v1/health", response_model=HealthResponse)
def health_check(container: ServiceContainer = Depends(get_container)) -> HealthResponse:
    """Return service health, active backends, and node counts."""
    return HealthResponse(
        status="ok",
        environment=container.settings.mnemo_env,
        storage_backend=container.settings.mnemo_storage_backend,
        llm_provider=container.llm.provider_name,
        embedding_model=container.embeddings.backend_name,
        details=container.repo.health(),
    )
