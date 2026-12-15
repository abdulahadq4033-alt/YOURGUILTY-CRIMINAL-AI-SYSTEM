"""ING-014 API tests: owner-scoped upload, job status, uniform 404s, and lazy wiring."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from tests.support.fixtures import create_case, create_test_engine
from yourguilty.api.app import create_app
from yourguilty.api.auth import authenticate_bearer_token, extract_bearer_token
from yourguilty.api.dependencies import IngestionRuntime
from yourguilty.api.errors import PROBLEM_JSON_MEDIA_TYPE
from yourguilty.case_intelligence.ingest.filestore import FileStore
from yourguilty.case_intelligence.ingest.handlers import (
    DEFAULT_EXTRACT_HANDLER_NAME,
    TEXT_PARSER_NAME,
    TEXT_PARSER_VERSION,
    DefaultExtractHandler,
    build_default_job_runner,
)
from yourguilty.case_intelligence.ingest.jobs import IngestionJobRunner
from yourguilty.case_intelligence.ingest.validate import QuarantineStore, UploadLimits
from yourguilty.core.config import AppSettings
from yourguilty.domain.enums import IngestionStage
from yourguilty.store.db import create_session_factory
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
)
from yourguilty.store.models.ingest import IngestionJobRow

OWNER_ID = "usr_owner"
OTHER_ID = "usr_other"
OWNER_TOKEN = "owner-token-0123456789abcdef"
OTHER_TOKEN = "other-token-0123456789abcdef"
API_AUTH_TOKENS = json.dumps({OWNER_TOKEN: OWNER_ID, OTHER_TOKEN: OTHER_ID})
OWNER_HEADERS = {"Authorization": f"Bearer {OWNER_TOKEN}"}
OTHER_HEADERS = {"Authorization": f"Bearer {OTHER_TOKEN}"}


@dataclass
class ApiContext:
    """Test application plus the components wired into it."""

    client: TestClient
    app: Any
    engine: Any
    session_factory: sessionmaker[Session]
    file_store: FileStore
    quarantine_store: QuarantineStore
    runner: IngestionJobRunner
    settings: AppSettings
    owner_case_id: str
    other_case_id: str


def _restore_modes(root: Path) -> None:
    """Make read-only artifacts deletable again (Windows requires this)."""
    if not root.exists():
        return
    for path in root.rglob("*"):
        try:
            os.chmod(path, 0o700 if path.is_dir() else 0o600)
        except OSError:
            pass


def _escape(text: str) -> bytes:
    """Escape a Latin-1 string for a PDF literal string."""
    raw = text.encode("latin-1")
    return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _pdf(*lines: str) -> bytes:
    """Build a minimal structurally valid one-page PDF with a text layer."""
    show = b" ".join(b"(" + _escape(line) + b") Tj T*" for line in lines)
    operations = b"BT /F1 12 Tf 72 720 Td " + show + b" ET"
    content = (
        b"<< /Length %d >>\nstream\n" % len(operations)
        + operations
        + b"\nendstream"
    )
    return (
        b"%PDF-1.7\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Count 1 /Kids [3 0 R] >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>\nendobj\n"
        b"4 0 obj\n"
        + content
        + b"\nendobj\n"
        b"trailer << /Root 1 0 R >>\n%%EOF\n"
    )


def _truncated_pdf() -> bytes:
    """Return a PDF cut off before its %%EOF trailer."""
    full = _pdf("This PDF trailer is deliberately truncated.")
    return full[: full.rfind(b"%%EOF")]


def _settings(
    tmp_path: Path,
    *,
    api_auth_tokens: str | None,
    overrides: dict[str, Any],
) -> AppSettings:
    values: dict[str, Any] = {
        "_env_file": None,
        "environment": "test",
        "database_url": "postgresql://app:testpw@localhost:5432/yourguilty",
        "qdrant_url": "http://localhost:6333",
        "api_auth_tokens": api_auth_tokens,
        "original_storage_dir": str(tmp_path / "originals"),
        "quarantine_storage_dir": str(tmp_path / "quarantine"),
    }
    values.update(overrides)
    return AppSettings(**values)


@contextmanager
def _api_client(
    tmp_path: Path,
    *,
    api_auth_tokens: str | None = API_AUTH_TOKENS,
    **overrides: Any,
) -> Iterator[ApiContext]:
    """Build a file-backed SQLite app wired with injected ingestion components."""
    db_path = tmp_path / "api.db"
    engine = create_test_engine(f"sqlite+pysqlite:///{db_path.as_posix()}")
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        create_case(session, case_id="case_owner", owner_id=OWNER_ID)
        create_case(session, case_id="case_other", owner_id=OTHER_ID)
        session.commit()

    settings = _settings(
        tmp_path,
        api_auth_tokens=api_auth_tokens,
        overrides=overrides,
    )
    file_store = FileStore(tmp_path / "originals")
    quarantine_store = QuarantineStore(tmp_path / "quarantine")
    runner = IngestionJobRunner(
        [
            DefaultExtractHandler(
                file_store,
                limits=UploadLimits.from_settings(settings),
            )
        ],
        default_timeout_seconds=float(settings.parser_timeout_seconds),
    )
    app = create_app(
        settings=settings,
        session_factory=session_factory,
        file_store=file_store,
        quarantine_store=quarantine_store,
        job_runner=runner,
    )
    try:
        with TestClient(app) as client:
            yield ApiContext(
                client=client,
                app=app,
                engine=engine,
                session_factory=session_factory,
                file_store=file_store,
                quarantine_store=quarantine_store,
                runner=runner,
                settings=settings,
                owner_case_id="case_owner",
                other_case_id="case_other",
            )
    finally:
        engine.dispose()
        _restore_modes(file_store.root)
        _restore_modes(quarantine_store.root)


@pytest.fixture()
def api(tmp_path: Path) -> Iterator[ApiContext]:
    """Provide a standard authenticated API test client."""
    with _api_client(tmp_path) as context:
        yield context


def _counts(context: ApiContext) -> dict[str, int]:
    """Count evidence, version, document, and job rows in the test DB."""
    with context.session_factory() as session:
        tables = {
            "evidence": EvidenceRow,
            "versions": EvidenceVersionRow,
            "documents": DocumentRow,
            "jobs": IngestionJobRow,
        }
        return {
            name: int(session.scalar(select(func.count()).select_from(model)) or 0)
            for name, model in tables.items()
        }


def _quarantine_files(context: ApiContext) -> list[Path]:
    """List non-directory files retained in the quarantine store."""
    if not context.quarantine_store.root.exists():
        return []
    return [
        path for path in context.quarantine_store.root.rglob("*") if path.is_file()
    ]


def _assert_uniform_404(response: Any) -> None:
    """Assert the standard uniform RFC 7807 unauthorized/missing response."""
    assert response.status_code == 404
    assert response.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    assert response.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "detail": "Resource not found.",
        "instance": response.request.url.path,
    }


def _post_upload(
    context: ApiContext,
    *,
    case_id: str,
    headers: dict[str, str] | None,
    filename: str = "report.pdf",
    content: bytes | None = None,
    content_type: str = "application/pdf",
    title: str | None = None,
) -> Any:
    """Post one multipart upload with optional title and headers."""
    data = {"title": title} if title is not None else None
    return context.client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=headers,
        files={"file": (filename, content if content is not None else _pdf("hello"), content_type)},
        data=data,
    )


def test_extract_and_authenticate_bearer_token_edges() -> None:
    """Header parsing rejects malformed schemes and auth fails closed without tokens."""
    token_map = {OWNER_TOKEN: OWNER_ID, OTHER_TOKEN: OTHER_ID}
    assert extract_bearer_token(f"Bearer {OWNER_TOKEN}") == OWNER_TOKEN
    assert extract_bearer_token(f"bearer {OTHER_TOKEN}") == OTHER_TOKEN
    for malformed in (
        None,
        "",
        "Bearer",
        "Bearer ",
        "Basic abc",
        f"Bearer {OWNER_TOKEN} extra",
    ):
        assert extract_bearer_token(malformed) is None
    assert authenticate_bearer_token(f"Bearer {OWNER_TOKEN}", token_map) == OWNER_ID
    assert authenticate_bearer_token(f"Bearer {OTHER_TOKEN}", token_map) == OTHER_ID
    assert authenticate_bearer_token("Bearer unknown-token-0000000000", token_map) is None
    assert authenticate_bearer_token("Bearer tökén-0123456789abcdef", token_map) is None
    assert authenticate_bearer_token(f"Bearer {OWNER_TOKEN}", {}) is None


def test_health_only_app_is_lazy_and_creates_no_storage_dirs(tmp_path: Path) -> None:
    """Creating the production app and calling health must not touch storage."""
    settings = _settings(tmp_path, api_auth_tokens=None, overrides={})
    app = create_app(settings=settings)
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert not (tmp_path / "originals").exists()
    assert not (tmp_path / "quarantine").exists()


def test_lazy_ingestion_runtime_builds_default_components(tmp_path: Path) -> None:
    """Runtime properties create stores/session factory/runner only on demand."""
    db_path = tmp_path / "runtime.db"
    settings = _settings(
        tmp_path,
        api_auth_tokens=API_AUTH_TOKENS,
        overrides={"database_url": f"sqlite+pysqlite:///{db_path.as_posix()}"},
    )
    runtime = IngestionRuntime(settings)
    assert runtime.limits.max_bytes == settings.max_upload_bytes
    assert not (tmp_path / "originals").exists()
    assert not (tmp_path / "quarantine").exists()
    assert runtime.session_factory is runtime.session_factory
    assert runtime.file_store is runtime.file_store
    assert runtime.quarantine_store is runtime.quarantine_store
    runner = runtime.job_runner
    assert (tmp_path / "originals").is_dir()
    assert (tmp_path / "quarantine").is_dir()
    assert set(runner.handlers) == {IngestionStage.EXTRACT}
    handler = runner.handlers[IngestionStage.EXTRACT]
    assert handler.name == DEFAULT_EXTRACT_HANDLER_NAME
    assert isinstance(build_default_job_runner(runtime.file_store), IngestionJobRunner)


def test_upload_pdf_creates_evidence_version_and_queued_job(api: ApiContext) -> None:
    """Accepted upload stores an immutable original, queues EXTRACT, and exposes status."""
    pdf = _pdf("Witness saw the blue car at 21:30 near the east gate.")
    response = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        content=pdf,
        title="  Police report  ",
    )
    assert response.status_code == 202
    body = response.json()
    assert set(body) == {
        "case_id",
        "evidence_id",
        "evidence_version_id",
        "job_id",
        "status",
        "attempts",
        "pipeline_status",
    }
    assert body["case_id"] == api.owner_case_id
    assert body["evidence_id"].startswith("ev_")
    assert body["evidence_version_id"].startswith("evv_")
    assert body["job_id"].startswith("job_")
    assert body["status"] == "queued"
    assert body["attempts"] == 0
    assert body["pipeline_status"] == "registered"
    assert "idempotency_key" not in response.text
    assert "file_uri" not in response.text

    digest = hashlib.sha256(pdf).hexdigest()
    with api.session_factory() as session:
        evidence = session.get(EvidenceRow, body["evidence_id"])
        assert evidence is not None
        assert evidence.case_id == api.owner_case_id
        assert evidence.kind == "pdf"
        assert evidence.media_type == "application/pdf"
        assert evidence.title == "Police report"
        assert evidence.owner_principal_id == "system"
        assert evidence.created_by == OWNER_ID
        assert evidence.current_version_id == body["evidence_version_id"]

        version = session.get(EvidenceVersionRow, body["evidence_version_id"])
        assert version is not None
        assert version.evidence_id == evidence.id
        assert version.case_id == api.owner_case_id
        assert version.sha256 == digest
        assert version.size_bytes == len(pdf)
        assert version.file_uri.startswith("file://")

        job = session.get(IngestionJobRow, body["job_id"])
        assert job is not None
        assert job.case_id == api.owner_case_id
        assert job.evidence_id == evidence.id
        assert job.evidence_version_id == version.id
        assert job.stage == "extract"
        assert job.status == "queued"
        assert job.handler_name == DEFAULT_EXTRACT_HANDLER_NAME
        assert session.scalar(select(func.count()).select_from(DocumentRow)) == 0

    assert api.file_store.read_bytes(api.owner_case_id, digest) == pdf

    status_response = api.client.get(
        f"/api/v1/jobs/{body['job_id']}",
        headers=OWNER_HEADERS,
    )
    assert status_response.status_code == 200
    status = status_response.json()
    assert status["job_id"] == body["job_id"]
    assert status["case_id"] == api.owner_case_id
    assert status["evidence_id"] == body["evidence_id"]
    assert status["evidence_version_id"] == body["evidence_version_id"]
    assert status["stage"] == "extract"
    assert status["status"] == "queued"
    assert status["attempts"] == 0
    assert status["max_attempts"] == 3
    assert status["last_error_code"] is None
    assert status["pipeline_status"] == "registered"
    assert status["started_at"] is None
    assert status["finished_at"] is None
    assert "idempotency_key" not in status_response.text
    assert "file_uri" not in status_response.text
    assert "last_error_detail" not in status_response.text
    assert "result_summary" not in status_response.text

    with api.session_factory() as session:
        job = api.runner.run_job(session, body["job_id"])
        session.commit()
        assert job.status == "succeeded"
        assert job.attempts == 1
        assert job.result_summary == {
            "page_count": 1,
            "parser_name": "stdlib-pdf-text",
            "parser_version": "0.1",
        }
        document = session.scalar(
            select(DocumentRow).where(
                DocumentRow.evidence_version_id == body["evidence_version_id"]
            )
        )
        assert document is not None
        assert document.page_count == 1
        assert document.parse_status == "parsed"
        assert document.parser_name == "stdlib-pdf-text"

    done = api.client.get(
        f"/api/v1/jobs/{body['job_id']}",
        headers=OWNER_HEADERS,
    )
    assert done.status_code == 200
    done_body = done.json()
    assert done_body["status"] == "succeeded"
    assert done_body["attempts"] == 1
    assert done_body["last_error_code"] is None
    assert done_body["pipeline_status"] == "extracted"
    assert done_body["started_at"] is not None
    assert done_body["finished_at"] is not None


def test_upload_text_defaults_title_and_extracts_document(api: ApiContext) -> None:
    """UTF-8 text uploads default their title to the filename and extract cleanly."""
    text = b"# Statement\n\nThe witness stayed home all evening.\n"
    response = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        filename="statement.md",
        content=text,
        content_type="text/markdown",
    )
    assert response.status_code == 202
    body = response.json()
    with api.session_factory() as session:
        evidence = session.get(EvidenceRow, body["evidence_id"])
        assert evidence is not None
        assert evidence.kind == "text"
        assert evidence.media_type == "text/markdown"
        assert evidence.title == "statement.md"
        job = api.runner.run_job(session, body["job_id"])
        session.commit()
        assert job.status == "succeeded"
        document = session.scalar(
            select(DocumentRow).where(
                DocumentRow.evidence_version_id == body["evidence_version_id"]
            )
        )
        assert document is not None
        assert document.page_count == 1
        assert document.parser_name == TEXT_PARSER_NAME
        assert document.parser_version == TEXT_PARSER_VERSION


def test_image_upload_job_fails_permanently_without_document(api: ApiContext) -> None:
    """Images are accepted by the upload gate but OCR is not implemented yet."""
    png = b"\x89PNG\r\n\x1a\n" + b"magic-only-image-bytes"
    response = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        filename="scene.png",
        content=png,
        content_type="image/png",
    )
    assert response.status_code == 202
    body = response.json()
    with api.session_factory() as session:
        job = api.runner.run_job(session, body["job_id"])
        session.commit()
        assert job.status == "failed"
        assert job.attempts == 1
        assert job.last_error_code == "ocr_not_implemented"
        assert job.result_summary is None
        assert session.scalar(select(func.count()).select_from(DocumentRow)) == 0
    status_response = api.client.get(
        f"/api/v1/jobs/{body['job_id']}",
        headers=OWNER_HEADERS,
    )
    assert status_response.status_code == 200
    status = status_response.json()
    assert status["status"] == "failed"
    assert status["attempts"] == 1
    assert status["last_error_code"] == "ocr_not_implemented"
    assert status["pipeline_status"] == "failed"
    assert status["finished_at"] is not None
    assert "last_error_detail" not in status_response.text
    assert "OCR extraction" not in status_response.text


def test_corrupt_pdf_fails_extract_job_without_partial_rows(api: ApiContext) -> None:
    """A PDF that passes byte-level validation but fails parsing leaves no document."""
    corrupt = b"%PDF-1.7\n%%EOF\n"
    response = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        content=corrupt,
    )
    assert response.status_code == 202
    body = response.json()
    with api.session_factory() as session:
        job = api.runner.run_job(session, body["job_id"])
        session.commit()
        assert job.status == "failed"
        assert job.attempts == 1
        assert job.last_error_code == "corrupt_pdf"
        assert session.scalar(select(func.count()).select_from(DocumentRow)) == 0
    status = api.client.get(
        f"/api/v1/jobs/{body['job_id']}",
        headers=OWNER_HEADERS,
    ).json()
    assert status["status"] == "failed"
    assert status["last_error_code"] == "corrupt_pdf"
    assert status["pipeline_status"] == "failed"


def test_rejected_upload_quarantines_and_rolls_back_provisional_evidence(
    api: ApiContext,
) -> None:
    """Truncated PDFs return 422, are quarantined, and leave zero DB rows."""
    truncated = _truncated_pdf()
    response = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        content=truncated,
    )
    assert response.status_code == 422
    assert response.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    body = response.json()
    assert body["status"] == 422
    assert body["title"] == "Unprocessable Content" or body["title"] == "Unprocessable Entity"
    assert body["detail"] == "Upload rejected: corrupt_file"
    assert body["instance"] == f"/api/v1/cases/{api.owner_case_id}/evidence"
    assert _counts(api) == {
        "evidence": 0,
        "versions": 0,
        "documents": 0,
        "jobs": 0,
    }
    digest = hashlib.sha256(truncated).hexdigest()
    assert not api.file_store.exists(api.owner_case_id, digest)
    quarantine_path = (
        api.quarantine_store.root / api.owner_case_id / f"{digest}.quarantine"
    )
    assert quarantine_path.read_bytes() == truncated
    sidecar = json.loads(
        (api.quarantine_store.root / api.owner_case_id / f"{digest}.json").read_text(
            encoding="utf-8"
        )
    )
    assert sidecar["reason"] == "corrupt_file"
    assert sidecar["sha256"] == digest

    # The rolled-back session remains usable for a subsequent accepted upload.
    accepted = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
    )
    assert accepted.status_code == 202
    assert _counts(api)["jobs"] == 1


def test_unsupported_upload_type_returns_415(api: ApiContext) -> None:
    """Disallowed extensions fail validation with a stable, non-revealing code."""
    response = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        filename="payload.exe",
        content=b"MZ\x00\x00not-allowed",
        content_type="application/octet-stream",
    )
    assert response.status_code == 415
    assert response.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    assert response.json()["detail"] == "Upload rejected: unsupported_type"
    assert _counts(api) == {
        "evidence": 0,
        "versions": 0,
        "documents": 0,
        "jobs": 0,
    }


def test_oversized_upload_returns_413_without_quarantine_or_rows(tmp_path: Path) -> None:
    """Oversized uploads are rejected during the bounded read and not retained."""
    with _api_client(tmp_path, max_upload_bytes=32) as api:
        response = _post_upload(
            api,
            case_id=api.owner_case_id,
            headers=OWNER_HEADERS,
            content=_pdf("This PDF is longer than thirty-two bytes."),
        )
        assert response.status_code == 413
        assert response.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
        assert response.json()["detail"] == "Upload rejected: file_too_large"
        assert _counts(api) == {
            "evidence": 0,
            "versions": 0,
            "documents": 0,
            "jobs": 0,
        }
        assert _quarantine_files(api) == []


def test_duplicate_bytes_return_conflict_and_roll_back_second_upload(
    api: ApiContext,
) -> None:
    """The same bytes cannot be attributed to a second evidence item in the case."""
    pdf = _pdf("Unique exhibit content for duplicate detection.")
    first = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        content=pdf,
        title="First copy",
    )
    assert first.status_code == 202
    second = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        content=pdf,
        title="Second copy",
    )
    assert second.status_code == 409
    assert second.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    body = second.json()
    assert body["status"] == 409
    assert body["title"] == "Conflict"
    assert body["detail"] == "Evidence with identical content already exists in this case."
    assert _counts(api) == {
        "evidence": 1,
        "versions": 1,
        "documents": 0,
        "jobs": 1,
    }
    with api.session_factory() as session:
        evidence = session.get(EvidenceRow, first.json()["evidence_id"])
        assert evidence is not None
        assert evidence.title == "First copy"


def test_unauthorized_uploads_get_uniform_404_and_create_nothing(
    api: ApiContext,
) -> None:
    """Missing/invalid/foreign credentials and foreign cases share the uniform response."""
    upload_url = f"/api/v1/cases/{api.owner_case_id}/evidence"
    responses = [
        _post_upload(
            api,
            case_id=api.owner_case_id,
            headers=None,
            content=_pdf("Unauthorized payload one."),
        ),
        _post_upload(
            api,
            case_id=api.owner_case_id,
            headers={"Authorization": "Bearer not-configured-0123456789"},
            content=_pdf("Unauthorized payload two."),
        ),
        _post_upload(
            api,
            case_id=api.owner_case_id,
            headers={"Authorization": "Basic dXNlcjpwYXNz"},
            content=_pdf("Unauthorized payload three."),
        ),
        _post_upload(
            api,
            case_id=api.owner_case_id,
            headers={"Authorization": "Bearer"},
            content=_pdf("Unauthorized payload four."),
        ),
        _post_upload(
            api,
            case_id=api.owner_case_id,
            headers=OTHER_HEADERS,
            content=_pdf("Foreign user payload."),
        ),
        _post_upload(
            api,
            case_id=api.other_case_id,
            headers=OWNER_HEADERS,
            content=_pdf("Wrong case owner payload."),
        ),
    ]
    for response in responses:
        _assert_uniform_404(response)
    first_body = responses[0].json()
    first_shape = {
        key: value for key, value in first_body.items() if key != "instance"
    }
    for response in responses[1:]:
        assert {
            key: value for key, value in response.json().items() if key != "instance"
        } == first_shape
    assert responses[0].request.url.path == upload_url

    missing_case = _post_upload(
        api,
        case_id="case_missing",
        headers=OWNER_HEADERS,
        content=_pdf("Missing case payload."),
    )
    _assert_uniform_404(missing_case)
    assert {
        key: value for key, value in missing_case.json().items() if key != "instance"
    } == first_shape

    assert _counts(api) == {
        "evidence": 0,
        "versions": 0,
        "documents": 0,
        "jobs": 0,
    }
    assert _quarantine_files(api) == []
    assert not (api.file_store.root / api.owner_case_id).exists()


def test_job_status_unauthorized_and_missing_share_uniform_404(
    api: ApiContext,
) -> None:
    """Job status rejects missing/invalid/foreign tokens and unknown ids identically."""
    upload = _post_upload(
        api,
        case_id=api.owner_case_id,
        headers=OWNER_HEADERS,
        content=_pdf("Job authorization payload."),
    )
    assert upload.status_code == 202
    job_id = upload.json()["job_id"]
    job_url = f"/api/v1/jobs/{job_id}"

    denied = [
        api.client.get(job_url),
        api.client.get(job_url, headers={"Authorization": "Bearer wrong-0123456789abcdef"}),
        api.client.get(job_url, headers={"Authorization": "Bearer"}),
        api.client.get(job_url, headers=OTHER_HEADERS),
    ]
    for response in denied:
        _assert_uniform_404(response)
    first_body = denied[0].json()
    for response in denied[1:]:
        assert response.json() == first_body
    assert "evidence_id" not in json.dumps(first_body)

    missing_job = api.client.get(
        "/api/v1/jobs/job_missing",
        headers=OWNER_HEADERS,
    )
    _assert_uniform_404(missing_job)
    assert {
        key: value for key, value in missing_job.json().items() if key != "instance"
    } == {key: value for key, value in first_body.items() if key != "instance"}

    assert _counts(api) == {
        "evidence": 1,
        "versions": 1,
        "documents": 0,
        "jobs": 1,
    }


def test_protected_routes_fail_closed_without_configured_tokens(tmp_path: Path) -> None:
    """An absent token map denies every attempt with the uniform response."""
    with _api_client(tmp_path, api_auth_tokens=None) as api:
        upload = _post_upload(
            api,
            case_id=api.owner_case_id,
            headers=OWNER_HEADERS,
            content=_pdf("Fail closed payload."),
        )
        _assert_uniform_404(upload)
        job_status = api.client.get(
            "/api/v1/jobs/job_anything",
            headers=OWNER_HEADERS,
        )
        _assert_uniform_404(job_status)
        assert _counts(api) == {
            "evidence": 0,
            "versions": 0,
            "documents": 0,
            "jobs": 0,
        }
