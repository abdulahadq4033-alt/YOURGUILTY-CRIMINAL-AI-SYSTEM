"""FastAPI application factory, health checks, and versioned API router."""

from __future__ import annotations

from fastapi import APIRouter, FastAPI, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.api.dependencies import IngestionRuntime
from yourguilty.api.errors import register_exception_handlers
from yourguilty.api.routes.evidence import router as evidence_router
from yourguilty.case_intelligence.ingest.filestore import FileStore
from yourguilty.case_intelligence.ingest.jobs import IngestionJobRunner
from yourguilty.case_intelligence.ingest.validate import QuarantineStore
from yourguilty.core.config import AppSettings, get_settings
from yourguilty.core.logging import CorrelationMiddleware, configure_logging

API_V1_PREFIX = "/api/v1"


class HealthResponse(BaseModel):
    """Liveness response schema."""

    status: str
    environment: str


def _build_health_response(request: Request) -> HealthResponse:
    """Build liveness payload from app-bound settings."""
    settings: AppSettings = request.app.state.settings
    return HealthResponse(status="ok", environment=settings.environment)


def create_v1_router() -> APIRouter:
    """Create the versioned /api/v1 router."""
    router = APIRouter(prefix=API_V1_PREFIX, tags=["v1"])

    @router.get("/health", response_model=HealthResponse, tags=["system"])
    async def health_v1(request: Request) -> HealthResponse:
        return _build_health_response(request)

    router.include_router(evidence_router)
    return router


def create_app(
    settings: AppSettings | None = None,
    *,
    session_factory: sessionmaker[Session] | None = None,
    file_store: FileStore | None = None,
    quarantine_store: QuarantineStore | None = None,
    job_runner: IngestionJobRunner | None = None,
) -> FastAPI:
    """Construct and configure the YOURGUILTY FastAPI application."""
    resolved_settings = settings if settings is not None else get_settings()
    configure_logging(level=resolved_settings.log_level, settings=resolved_settings)

    app = FastAPI(
        title="YOURGUILTY API",
        version="0.1.0",
        description="Spectator-only AI-vs-AI fictional courtroom simulation API.",
    )
    app.state.settings = resolved_settings
    app.state.ingestion_runtime = IngestionRuntime(
        resolved_settings,
        session_factory=session_factory,
        file_store=file_store,
        quarantine_store=quarantine_store,
        job_runner=job_runner,
    )

    app.add_middleware(CorrelationMiddleware)
    register_exception_handlers(app)

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def health_root(request: Request) -> HealthResponse:
        return _build_health_response(request)

    app.include_router(create_v1_router())
    return app
