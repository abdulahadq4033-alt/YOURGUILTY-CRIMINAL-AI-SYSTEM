"""FastAPI dependencies: owner checks, sessions, and lazy ingestion runtime wiring."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.api.auth import require_authenticated_user
from yourguilty.api.errors import UnauthorizedAccessError
from yourguilty.case_intelligence.ingest.filestore import FileStore
from yourguilty.case_intelligence.ingest.handlers import build_default_job_runner
from yourguilty.case_intelligence.ingest.jobs import IngestionJobRunner
from yourguilty.case_intelligence.ingest.service import is_case_owned_by
from yourguilty.case_intelligence.ingest.validate import QuarantineStore, UploadLimits
from yourguilty.core.config import AppSettings
from yourguilty.store.db import create_app_engine, create_session_factory


class IngestionRuntime:
    """Lazily constructed ingestion dependencies bound to one FastAPI app.

    Production wiring creates the engine, file store, quarantine store, and job
    runner only on first use so health checks and unit tests have no filesystem
    or database side effects. Tests may inject each component explicitly.
    """

    def __init__(
        self,
        settings: AppSettings,
        *,
        session_factory: sessionmaker[Session] | None = None,
        file_store: FileStore | None = None,
        quarantine_store: QuarantineStore | None = None,
        job_runner: IngestionJobRunner | None = None,
    ) -> None:
        self._settings = settings
        self._lock = threading.RLock()
        self._engine: Engine | None = None
        self._session_factory = session_factory
        self._file_store = file_store
        self._quarantine_store = quarantine_store
        self._job_runner = job_runner

    @property
    def limits(self) -> UploadLimits:
        """Return server-side upload and parser limits from app settings."""
        return UploadLimits.from_settings(self._settings)

    @property
    def session_factory(self) -> sessionmaker[Session]:
        """Return the configured session factory, creating the app engine lazily."""
        if self._session_factory is None:
            with self._lock:
                if self._session_factory is None:
                    self._engine = create_app_engine(self._settings)
                    self._session_factory = create_session_factory(self._engine)
        return self._session_factory

    @property
    def file_store(self) -> FileStore:
        """Return the immutable original store, creating it lazily."""
        if self._file_store is None:
            with self._lock:
                if self._file_store is None:
                    self._file_store = FileStore(self._settings.original_storage_dir)
        return self._file_store

    @property
    def quarantine_store(self) -> QuarantineStore:
        """Return the rejected-upload quarantine store, creating it lazily."""
        if self._quarantine_store is None:
            with self._lock:
                if self._quarantine_store is None:
                    self._quarantine_store = QuarantineStore(
                        self._settings.quarantine_storage_dir
                    )
        return self._quarantine_store

    @property
    def job_runner(self) -> IngestionJobRunner:
        """Return the ingestion job runner with the baseline EXTRACT handler."""
        if self._job_runner is None:
            with self._lock:
                if self._job_runner is None:
                    self._job_runner = build_default_job_runner(
                        self.file_store,
                        limits=self.limits,
                        default_timeout_seconds=float(
                            self._settings.parser_timeout_seconds
                        ),
                    )
        return self._job_runner


def get_ingestion_runtime(request: Request) -> IngestionRuntime:
    """Return the app-bound ingestion runtime."""
    runtime = getattr(request.app.state, "ingestion_runtime", None)
    if not isinstance(runtime, IngestionRuntime):
        raise RuntimeError("Ingestion runtime is not configured")
    return runtime


def get_db_session(request: Request) -> Iterator[Session]:
    """Yield one transactional app-role session, committing or rolling back."""
    runtime = get_ingestion_runtime(request)
    session = runtime.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def require_owned_case(
    case_id: str,
    user_id: Annotated[str, Depends(require_authenticated_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> str:
    """Authorize the case owner; missing and foreign cases share uniform 404 (INV-11)."""
    if not is_case_owned_by(session, case_id=case_id, owner_user_id=user_id):
        raise UnauthorizedAccessError()
    return case_id


__all__ = [
    "IngestionRuntime",
    "get_db_session",
    "get_ingestion_runtime",
    "require_owned_case",
]
