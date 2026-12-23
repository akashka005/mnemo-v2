"""API route registration."""

from app.api.routes import (
    conflicts,
    decisions,
    evaluation,
    health,
    knowledge,
    memory,
    sources,
    studio,
    timeline,
)

ALL_ROUTERS = [
    health.router,
    memory.router,
    knowledge.router,
    decisions.router,
    conflicts.router,
    sources.router,
    timeline.router,
    evaluation.router,
    studio.router,
]

__all__ = ["ALL_ROUTERS"]
