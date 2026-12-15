"""Evidence upload and ingestion job status endpoints (ING-014)."""

from __future__ import annotations

from datetime import datetime
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from yourguilty.api.auth import require_authenticated_user
from yourguilty.api.dependencies import (
    IngestionRuntime,
    get_db_session,
    get_ingestion_runtime,
    require_owned_case,
)
from yourguilty.api.errors import ProblemException, UnauthorizedAccessError
from yourguilty.case_intelligence.ingest.filestore import DuplicateOriginalError
from yourguilty.case_intelligence.ingest.service import (
    create_evidence_upload,
    get_job_status_for_owner,
)
from yourguilty.case_intelligence.ingest.validate import FileRejected, RejectionCode

router = APIRouter()

_REJECTION_STATUS: dict[RejectionCode, int] = {
    RejectionCode.UNSUPPORTED_TYPE: 415,
    RejectionCode.TYPE_MISMATCH: 415,
    RejectionCode.INVALID_FILENAME: 400,
    RejectionCode.EMPTY_FILE: 400,
    RejectionCode.FILE_TOO_LARGE: 413,
    RejectionCode.CORRUPT_FILE: 422,
    RejectionCode.ENCRYPTED_FILE: 422,
    RejectionCode.ACTIVE_CONTENT: 422,
    RejectionCode.TOO_MANY_PAGES: 422,
    RejectionCode.INVALID_TEXT_ENCODING: 422,
}


class EvidenceUploadResponse(BaseModel):
    """Accepted upload result with evidence/version identifiers and queued job."""

    case_id: str
    evidence_id: str
    evidence_version_id: str
    job_id: str
    status: str
    attempts: int
    pipeline_status: str


class JobStatusResponse(BaseModel):
    """Owner-visible ingestion job status without internal keys or error details."""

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


@router.post(
    "/cases/{case_id}/evidence",
    status_code=202,
    response_model=EvidenceUploadResponse,
    tags=["evidence"],
)
def upload_evidence(
    case_id: str,
    file: Annotated[UploadFile, File()],
    owned_case_id: Annotated[str, Depends(require_owned_case)],
    user_id: Annotated[str, Depends(require_authenticated_user)],
    session: Annotated[Session, Depends(get_db_session)],
    runtime: Annotated[IngestionRuntime, Depends(get_ingestion_runtime)],
    title: Annotated[str | None, Form(max_length=255)] = None,
) -> EvidenceUploadResponse:
    """Validate and store an uploaded original, then enqueue its EXTRACT job."""
    try:
        result = create_evidence_upload(
            session,
            case_id=owned_case_id,
            uploader_user_id=user_id,
            filename=file.filename or "",
            source=file.file,
            title=title,
            runner=runtime.job_runner,
            file_store=runtime.file_store,
            quarantine_store=runtime.quarantine_store,
            limits=runtime.limits,
        )
    except FileRejected as exc:
        status_code = _REJECTION_STATUS.get(exc.code, 422)
        raise ProblemException(
            status_code=status_code,
            title=HTTPStatus(status_code).phrase,
            detail=f"Upload rejected: {exc.code.value}",
        ) from exc
    except DuplicateOriginalError as exc:
        raise ProblemException(
            status_code=409,
            title="Conflict",
            detail="Evidence with identical content already exists in this case.",
        ) from exc

    return EvidenceUploadResponse(
        case_id=result.case_id,
        evidence_id=result.evidence_id,
        evidence_version_id=result.evidence_version_id,
        job_id=result.job_id,
        status=result.job_status,
        attempts=result.attempts,
        pipeline_status=result.pipeline_status,
    )


@router.get("/jobs/{job_id}", response_model=JobStatusResponse, tags=["jobs"])
def get_job_status(
    job_id: str,
    user_id: Annotated[str, Depends(require_authenticated_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> JobStatusResponse:
    """Return ingestion job status for its case owner; missing/foreign share 404."""
    view = get_job_status_for_owner(session, job_id=job_id, owner_user_id=user_id)
    if view is None:
        raise UnauthorizedAccessError()
    return JobStatusResponse(
        job_id=view.job_id,
        case_id=view.case_id,
        evidence_id=view.evidence_id,
        evidence_version_id=view.evidence_version_id,
        stage=view.stage,
        status=view.status,
        attempts=view.attempts,
        max_attempts=view.max_attempts,
        last_error_code=view.last_error_code,
        pipeline_status=view.pipeline_status,
        created_at=view.created_at,
        updated_at=view.updated_at,
        started_at=view.started_at,
        finished_at=view.finished_at,
    )


__all__ = ["JobStatusResponse", "EvidenceUploadResponse", "router"]
