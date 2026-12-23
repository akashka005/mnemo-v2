"""FastAPI application entrypoint for MNEMO v2 — Self-Evolving Cognitive Knowledge Engine."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import ALL_ROUTERS
from app.config import Settings, get_settings
from app.dependencies import get_container, reset_container
from app.exceptions import MnemoError
from app.schemas.common import ErrorResponse

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory creating a configured FastAPI instance."""
    cfg = settings or get_settings()

    logging.basicConfig(
        level=getattr(logging, cfg.mnemo_log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        container = get_container()
        logger.info(
            "MNEMO v2 backend starting (env=%s, storage=%s, llm=%s, embeddings=%s)",
            cfg.mnemo_env,
            cfg.mnemo_storage_backend,
            container.llm.provider_name,
            container.embeddings.backend_name,
        )
        yield
        container.close()
        logger.info("MNEMO v2 backend shut down cleanly.")

    app = FastAPI(
        title=cfg.app_name,
        version="2.0.0",
        description=(
            "Self-Evolving Cognitive Knowledge Engine powered by four-state "
            "Cognitive Knowledge Evolution (CKE), bitemporal graphs, conflict quarantine, "
            "and reversible provenance."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(MnemoError)
    async def mnemo_error_handler(_request: Request, exc: MnemoError) -> JSONResponse:
        payload = ErrorResponse(
            error=exc.message,
            code=exc.code,
            details=exc.details,
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))

    for router in ALL_ROUTERS:
        app.include_router(router)

    if settings is not None:
        reset_container(settings)

    return app


app = create_app()
