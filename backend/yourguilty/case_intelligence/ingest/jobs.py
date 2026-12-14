"""In-process ingestion job runner with a durable, idempotent state machine (ING-003).

A job is one pipeline stage (``extract``/``chunk``/``index``) for one immutable
evidence version. Jobs are persisted in ``ingestion_jobs`` so ``GET /jobs/{id}``
and failure reasons survive a process restart.

Guarantees:

- **Idempotent enqueue**: the default key is derived from the stage, version, and
  handler identity/version, so submitting the same work twice returns the same
  row. ``rerun=True`` is an explicit new execution (e.g. a new extractor run).
- **Atomic claim**: only a queued row can transition to running.
- **No partial derived rows**: handlers run inside a SAVEPOINT. A failing or
  timed-out handler is rolled back, then the job records the failure.
- **Bounded retries**: retryable failures return to ``queued`` until
  ``max_attempts``; non-retryable failures become ``failed`` immediately.
- **Error audit**: terminal failures retain a stable code and a truncated detail
  for server-side inspection. Unexpected exception text is not persisted (it may
  contain private content); only the exception class name is recorded.

The timeout is enforced after the handler returns because an in-process thread
cannot be safely killed. Handlers that can block must enforce their own deadline
(``context.remaining_seconds``) or run the risky work in a subprocess; checked
here as a backstop so the job is still marked timed out and its writes roll back.
Handlers must not call ``session.commit()``.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from yourguilty.domain.enums import IngestionJobStatus, IngestionStage
from yourguilty.domain.ids import make_id
from yourguilty.store.models.evidence import EvidenceRow, EvidenceVersionRow
from yourguilty.store.models.ingest import IngestionJobRow

DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_TIMEOUT_SECONDS = 60.0
_MAX_ERROR_DETAIL = 2000

_PIPELINE_STATUS = {
    IngestionStage.EXTRACT: "extracted",
    IngestionStage.CHUNK: "chunked",
    IngestionStage.INDEX: "indexed",
}


class JobStateError(RuntimeError):
    """A job transition was requested from a state that does not allow it."""


class JobError(Exception):
    """A handler failure with a stable code, detail, and retry policy."""

    def __init__(
        self,
        detail: str = "",
        *,
        code: str = "job_error",
        retryable: bool = True,
    ) -> None:
        self.code = code
        self.detail = detail
        self.retryable = retryable
        super().__init__(detail or code)


class PermanentJobError(JobError):
    """A failure that will not succeed on retry (corrupt input, bad config)."""

    def __init__(self, detail: str = "", *, code: str = "permanent_error") -> None:
        super().__init__(detail, code=code, retryable=False)


class JobTimeout(JobError):
    """The handler exceeded its configured timeout."""

    def __init__(self, detail: str = "", *, code: str = "timeout") -> None:
        super().__init__(detail, code=code, retryable=True)


@dataclass(frozen=True)
class JobContext:
    """Everything a handler may use during one attempt."""

    session: Session
    job: IngestionJobRow
    evidence: EvidenceRow
    evidence_version: EvidenceVersionRow
    deadline: float

    @property
    def timeout_seconds(self) -> float:
        """Configured wall-clock limit for this attempt."""
        return float(self.job.timeout_seconds)

    @property
    def remaining_seconds(self) -> float:
        """Seconds left before the runner considers the attempt timed out."""
        return max(0.0, self.deadline - time.monotonic())


class JobHandler(Protocol):
    """A single-stage ingestion handler registered on the runner."""

    name: str
    version: str
    stage: IngestionStage

    def run(self, context: JobContext) -> Mapping[str, Any] | None:
        """Run the stage, returning a small JSON-safe result summary."""
        ...


def _utcnow() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(UTC)


def _idempotency_key(
    stage: IngestionStage,
    evidence_version_id: str,
    handler: JobHandler,
) -> str:
    """Derive the stable default key for one stage/version/handler combination."""
    raw = "\0".join(
        (stage.value, evidence_version_id, handler.name, handler.version)
    )
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"{stage.value}:{digest}"


def pipeline_status(session: Session, evidence_version_id: str) -> str:
    """Return ``registered``/``extracted``/``chunked``/``indexed``/``failed``.

    The latest job per stage wins, so a successful re-run clears an earlier
    failure. A queued or running stage leaves the status at the previous
    completed stage; a failed latest stage reports ``failed``.
    """
    jobs = session.scalars(
        select(IngestionJobRow)
        .where(IngestionJobRow.evidence_version_id == evidence_version_id)
        .order_by(IngestionJobRow.created_at, IngestionJobRow.id)
    ).all()
    latest: dict[IngestionStage, IngestionJobRow] = {}
    for job in jobs:
        latest[IngestionStage(job.stage)] = job

    status = "registered"
    for stage in (IngestionStage.EXTRACT, IngestionStage.CHUNK, IngestionStage.INDEX):
        job = latest.get(stage)
        if job is None:
            break
        if job.status == IngestionJobStatus.FAILED.value:
            return "failed"
        if job.status != IngestionJobStatus.SUCCEEDED.value:
            break
        status = _PIPELINE_STATUS[stage]
    return status


class IngestionJobRunner:
    """Register stage handlers, enqueue idempotent jobs, and execute them."""

    def __init__(
        self,
        handlers: Iterable[JobHandler] = (),
        *,
        default_timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        default_max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> None:
        if default_timeout_seconds <= 0:
            raise ValueError("default_timeout_seconds must be > 0")
        if default_max_attempts < 1:
            raise ValueError("default_max_attempts must be >= 1")
        self._default_timeout_seconds = float(default_timeout_seconds)
        self._default_max_attempts = default_max_attempts
        self._handlers: dict[IngestionStage, JobHandler] = {}
        for handler in handlers:
            self.register(handler)

    @property
    def handlers(self) -> dict[IngestionStage, JobHandler]:
        """Return a copy of the stage-handler registry."""
        return dict(self._handlers)

    def register(self, handler: JobHandler) -> None:
        """Register exactly one handler per stage."""
        try:
            stage = IngestionStage(handler.stage)
        except ValueError as exc:
            raise ValueError(f"Unsupported handler stage: {handler.stage!r}") from exc
        name = str(handler.name).strip()
        version = str(handler.version).strip()
        if not name or len(name) > 64:
            raise ValueError("handler.name must contain 1..64 characters")
        if not version or len(version) > 64:
            raise ValueError("handler.version must contain 1..64 characters")
        if stage in self._handlers:
            raise ValueError(f"A handler is already registered for {stage.value!r}")
        self._handlers[stage] = handler

    def enqueue(
        self,
        session: Session,
        *,
        evidence_id: str,
        evidence_version_id: str,
        stage: IngestionStage,
        idempotency_key: str | None = None,
        max_attempts: int | None = None,
        timeout_seconds: float | None = None,
        rerun: bool = False,
    ) -> IngestionJobRow:
        """Create (or return) one durable job for an evidence version.

        Repeating an enqueue with the same stage/version/handler returns the
        existing row. Pass ``rerun=True`` to create a distinct execution, or an
        explicit ``idempotency_key`` when the caller owns the dedup identity.
        """
        stage_enum = IngestionStage(stage)
        handler = self._handlers.get(stage_enum)
        if handler is None:
            raise LookupError(f"No handler registered for stage {stage_enum.value!r}")
        if rerun and idempotency_key is not None:
            raise ValueError("rerun=True cannot be combined with idempotency_key")

        resolved_attempts = (
            self._default_max_attempts if max_attempts is None else max_attempts
        )
        resolved_timeout = (
            self._default_timeout_seconds
            if timeout_seconds is None
            else float(timeout_seconds)
        )
        if resolved_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if resolved_timeout <= 0:
            raise ValueError("timeout_seconds must be > 0")

        evidence = session.get(EvidenceRow, evidence_id)
        if evidence is None:
            raise LookupError(f"Evidence {evidence_id!r} does not exist")
        version = session.get(EvidenceVersionRow, evidence_version_id)
        if version is None:
            raise LookupError(
                f"Evidence version {evidence_version_id!r} does not exist"
            )
        if version.evidence_id != evidence_id or version.case_id != evidence.case_id:
            raise ValueError(
                f"Evidence version {evidence_version_id!r} does not belong to "
                f"evidence {evidence_id!r}"
            )

        if idempotency_key is None:
            key = _idempotency_key(stage_enum, version.id, handler)
        else:
            key = idempotency_key.strip()
            if not key or len(key) > 255:
                raise ValueError("idempotency_key must contain 1..255 characters")
        if rerun:
            key = f"{key}:rerun:{uuid4().hex}"
        if len(key) > 255:
            raise ValueError("idempotency_key must contain 1..255 characters")

        existing = session.scalar(
            select(IngestionJobRow).where(IngestionJobRow.idempotency_key == key)
        )
        if existing is not None:
            return existing

        job = IngestionJobRow(
            id=make_id("job_"),
            case_id=evidence.case_id,
            evidence_id=evidence.id,
            evidence_version_id=version.id,
            handler_name=str(handler.name).strip(),
            handler_version=str(handler.version).strip(),
            stage=stage_enum.value,
            status=IngestionJobStatus.QUEUED.value,
            idempotency_key=key,
            attempts=0,
            max_attempts=resolved_attempts,
            timeout_seconds=resolved_timeout,
        )
        try:
            with session.begin_nested():
                session.add(job)
                session.flush()
        except IntegrityError:
            # Another enqueue won the unique-key race; reuse its row.
            existing = session.scalar(
                select(IngestionJobRow).where(IngestionJobRow.idempotency_key == key)
            )
            if existing is None:
                raise
            return existing
        return job

    def run_job(self, session: Session, job_id: str) -> IngestionJobRow:
        """Claim and execute one queued job, recording success or failure."""
        now = _utcnow()
        claimed = session.execute(
            update(IngestionJobRow)
            .where(
                IngestionJobRow.id == job_id,
                IngestionJobRow.status == IngestionJobStatus.QUEUED.value,
            )
            .values(
                status=IngestionJobStatus.RUNNING.value,
                attempts=IngestionJobRow.attempts + 1,
                started_at=func.coalesce(IngestionJobRow.started_at, now),
                updated_at=now,
            )
        )
        if claimed.rowcount != 1:
            job = session.get(IngestionJobRow, job_id)
            if job is None:
                raise LookupError(f"Ingestion job {job_id!r} does not exist")
            raise JobStateError(
                f"Ingestion job {job_id!r} is {job.status!r}, not queued"
            )

        job = session.get(IngestionJobRow, job_id, populate_existing=True)
        if job is None:
            raise LookupError(f"Ingestion job {job_id!r} does not exist")

        try:
            stage = IngestionStage(job.stage)
        except ValueError:
            self._record_failure(
                job,
                code="invalid_stage",
                detail=job.stage,
                retryable=False,
                now=_utcnow(),
            )
            session.flush()
            return job

        handler = self._handlers.get(stage)
        if handler is None:
            self._record_failure(
                job,
                code="handler_missing",
                detail=f"No handler registered for {stage.value!r}",
                retryable=False,
                now=_utcnow(),
            )
            session.flush()
            return job

        evidence = session.get(EvidenceRow, job.evidence_id)
        version = session.get(EvidenceVersionRow, job.evidence_version_id)
        if evidence is None or version is None:
            self._record_failure(
                job,
                code="missing_source",
                detail="Evidence or evidence version no longer exists",
                retryable=False,
                now=_utcnow(),
            )
            session.flush()
            return job

        context = JobContext(
            session=session,
            job=job,
            evidence=evidence,
            evidence_version=version,
            deadline=time.monotonic() + job.timeout_seconds,
        )
        started = time.monotonic()
        try:
            with session.begin_nested():
                result = handler.run(context)
                elapsed = time.monotonic() - started
                if elapsed > job.timeout_seconds:
                    raise JobTimeout(
                        f"Handler exceeded {job.timeout_seconds:g}s "
                        f"(elapsed {elapsed:.3f}s)"
                    )
                summary = None if result is None else dict(result)
                if summary is not None:
                    try:
                        json.dumps(summary, sort_keys=True)
                    except (TypeError, ValueError) as exc:
                        raise PermanentJobError(
                            "result_summary must be JSON-serializable",
                            code="invalid_result",
                        ) from exc
        except JobError as exc:
            self._record_failure(
                job,
                code=exc.code,
                detail=exc.detail,
                retryable=exc.retryable,
                now=_utcnow(),
            )
        except Exception as exc:  # noqa: BLE001 - recorded, never propagated
            # Exception text may contain private content; keep only the class.
            self._record_failure(
                job,
                code="unexpected_error",
                detail=type(exc).__name__,
                retryable=True,
                now=_utcnow(),
            )
        else:
            job.status = IngestionJobStatus.SUCCEEDED.value
            job.finished_at = _utcnow()
            job.updated_at = job.finished_at
            job.last_error_code = None
            job.last_error_detail = None
            job.result_summary = summary

        session.flush()
        return job

    def run_pending(self, session: Session, *, limit: int = 10) -> list[IngestionJobRow]:
        """Execute up to ``limit`` queued jobs in creation order."""
        if limit < 1:
            raise ValueError("limit must be >= 1")
        job_ids = session.scalars(
            select(IngestionJobRow.id)
            .where(IngestionJobRow.status == IngestionJobStatus.QUEUED.value)
            .order_by(IngestionJobRow.created_at, IngestionJobRow.id)
            .limit(limit)
        ).all()
        return [self.run_job(session, job_id) for job_id in job_ids]

    @staticmethod
    def _record_failure(
        job: IngestionJobRow,
        *,
        code: str,
        detail: str | None,
        retryable: bool,
        now: datetime,
    ) -> None:
        """Apply the retry policy and persist a bounded, stable error record."""
        cleaned_code = (code or "job_error").strip()[:64] or "job_error"
        cleaned_detail = (detail or "").strip()[:_MAX_ERROR_DETAIL] or None
        job.last_error_code = cleaned_code
        job.last_error_detail = cleaned_detail
        job.result_summary = None
        job.updated_at = now
        if retryable and job.attempts < job.max_attempts:
            job.status = IngestionJobStatus.QUEUED.value
            job.finished_at = None
        else:
            job.status = IngestionJobStatus.FAILED.value
            job.finished_at = now


__all__ = [
    "DEFAULT_MAX_ATTEMPTS",
    "DEFAULT_TIMEOUT_SECONDS",
    "IngestionJobRunner",
    "JobContext",
    "JobError",
    "JobHandler",
    "JobStateError",
    "JobTimeout",
    "PermanentJobError",
    "pipeline_status",
]
