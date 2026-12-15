"""Owner-scoped upload provisioning and job-status queries for the HTTP API (ING-014).

Routes never touch raw evidence or job ORM rows directly (DB-009). This module
sits inside the allowed ingestion layer, provisions a provisional evidence item,
runs ING-002 validation/storage inside a savepoint, enqueues the EXTRACT job,
and exposes plain dataclass views for job status. It never commits; the request
session dependency owns commit/rollback.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from yourguilty.case_intelligence.ingest.filestore import FileStore, OriginalSource
from yourguilty.case_intelligence.ingest.jobs import IngestionJobRunner, pipeline_status
from yourguilty.case_intelligence.ingest.validate import (
    QuarantineStore,
    UploadLimits,
    validate_and_store,
)
from yourguilty.domain.enums import IngestionStage
from yourguilty.domain.ids import make_id
from yourguilty.permissions import SYSTEM_PRINCIPAL_ID
from yourguilty.store.models.evidence import EvidenceRow
from yourguilty.store.models.ingest import IngestionJobRow
from yourguilty.store.repositories.core import CoreRepository


@dataclass(frozen=True)
class UploadEvidenceResult:
    """Identifiers and queued job state returned by an accepted upload."""

    case_id: str
    evidence_id: str
    evidence_version_id: str
    job_id: str
    job_status: str
    attempts: int
    pipeline_status: str
    title: str
    media_type: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class JobStatusView:
    """Safe, non-sensitive view of one ingestion job for its case owner."""

    job_id: str
    case_id: str
    evidence_id: str
    evidence_version_id: str
    stage: str
    status: str
    attempts: int
    max_attempts: int
    last_error_code: str | None
    pipeline_status: str
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


def is_case_owned_by(session: Session, *, case_id: str, owner_user_id: str) -> bool:
    """Return whether the case exists and belongs to the authenticated user."""
    case = CoreRepository(session).get_case(case_id)
    return case is not None and case.owner_id == owner_user_id


def create_evidence_upload(
    session: Session,
    *,
    case_id: str,
    uploader_user_id: str,
    filename: str,
    source: OriginalSource,
    title: str | None,
    runner: IngestionJobRunner,
    file_store: FileStore,
    quarantine_store: QuarantineStore,
    limits: UploadLimits | None = None,
) -> UploadEvidenceResult:
    """Validate, store, and enqueue one upload for an existing case.

    A provisional evidence row is created inside a SAVEPOINT so ING-002 can
    quarantine rejected bytes per case. Any rejection, duplicate-content
    conflict, or enqueue failure rolls the savepoint back, leaving no evidence,
    version, document, or job rows behind while quarantined bytes stay retained.
    ``DuplicateOriginalError`` is re-raised for the caller to map to 409.
    """
    cleaned_title = title.strip() if isinstance(title, str) else ""
    if cleaned_title and len(cleaned_title) > 255:
        raise ValueError("title must contain at most 255 characters")
    active_limits = limits or UploadLimits()
    evidence_id = make_id("ev_")

    with session.begin_nested():
        evidence = EvidenceRow(
            id=evidence_id,
            case_id=case_id,
            kind="pending",
            title="Pending upload",
            media_type="application/octet-stream",
            owner_principal_id=SYSTEM_PRINCIPAL_ID,
            created_by=uploader_user_id,
        )
        session.add(evidence)
        session.flush()

        version, validated = validate_and_store(
            session,
            file_store,
            quarantine_store,
            evidence_id=evidence_id,
            filename=filename,
            source=source,
            limits=active_limits,
        )

        resolved_title = cleaned_title or validated.filename
        evidence.kind = validated.kind.value
        evidence.media_type = validated.media_type
        evidence.title = resolved_title

        job = runner.enqueue(
            session,
            evidence_id=evidence.id,
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )
        session.flush()
        return UploadEvidenceResult(
            case_id=case_id,
            evidence_id=evidence.id,
            evidence_version_id=version.id,
            job_id=job.id,
            job_status=job.status,
            attempts=job.attempts,
            pipeline_status=pipeline_status(session, version.id),
            title=resolved_title,
            media_type=validated.media_type,
            sha256=validated.sha256,
            size_bytes=validated.size_bytes,
        )


def get_job_status_for_owner(
    session: Session,
    *,
    job_id: str,
    owner_user_id: str,
) -> JobStatusView | None:
    """Return a safe job view for its case owner, or None for missing/foreign jobs."""
    job = session.get(IngestionJobRow, job_id)
    if job is None:
        return None
    if not is_case_owned_by(session, case_id=job.case_id, owner_user_id=owner_user_id):
        return None
    return JobStatusView(
        job_id=job.id,
        case_id=job.case_id,
        evidence_id=job.evidence_id,
        evidence_version_id=job.evidence_version_id,
        stage=job.stage,
        status=job.status,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        last_error_code=job.last_error_code,
        pipeline_status=pipeline_status(session, job.evidence_version_id),
        created_at=job.created_at,
        updated_at=job.updated_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


__all__ = [
    "JobStatusView",
    "UploadEvidenceResult",
    "create_evidence_upload",
    "get_job_status_for_owner",
    "is_case_owned_by",
]
