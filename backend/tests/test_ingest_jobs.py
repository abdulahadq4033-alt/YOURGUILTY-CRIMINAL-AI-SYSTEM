"""Ingestion job runner, state machine, retries, timeouts, and idempotency (ING-003)."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import func, select

from tests.support.fixtures import GoldenCase, create_test_session, load_golden_case
from yourguilty.case_intelligence.ingest.jobs import (
    DEFAULT_MAX_ATTEMPTS,
    DEFAULT_TIMEOUT_SECONDS,
    IngestionJobRunner,
    JobContext,
    JobError,
    JobStateError,
    PermanentJobError,
    pipeline_status,
)
from yourguilty.domain.enums import IngestionJobStatus, IngestionStage
from yourguilty.domain.ids import make_id
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceVersionRow,
)
from yourguilty.store.models.ingest import IngestionJobRow


def _seed_version(
    session,
    *,
    payload: bytes = b"evidence original",
    evidence_key: str = "police_report",
) -> tuple[GoldenCase, EvidenceVersionRow]:
    """Create a golden case plus one immutable version to attach jobs to."""
    golden = load_golden_case(session)
    version = EvidenceVersionRow(
        id=make_id("evv_"),
        evidence_id=golden.evidence(evidence_key),
        case_id=golden.case_id,
        sha256=hashlib.sha256(payload).hexdigest(),
        file_uri="file:///restricted/original",
        size_bytes=len(payload),
    )
    session.add(version)
    session.flush()
    return golden, version


class RecordingHandler:
    """Test handler that counts attempts and optionally runs an action."""

    def __init__(
        self,
        *,
        stage: IngestionStage = IngestionStage.EXTRACT,
        name: str = "recording",
        version: str = "1",
        action=None,
    ) -> None:
        self.stage = stage
        self.name = name
        self.version = version
        self.action = action
        self.calls = 0

    def run(self, context: JobContext) -> Mapping[str, Any] | None:
        self.calls += 1
        if self.action is not None:
            return self.action(context)
        return {"attempt": self.calls}


def _add_document(context: JobContext, document_id: str = "doc_job_test") -> DocumentRow:
    """Write a handler-owned row into the current SAVEPOINT."""
    row = DocumentRow(
        id=document_id,
        evidence_version_id=context.evidence_version.id,
        page_count=1,
        parse_status="parsed",
        parser_name="test",
        parser_version="1",
    )
    context.session.add(row)
    context.session.flush()
    return row


def test_enqueue_is_idempotent_and_rerun_is_explicit() -> None:
    """Repeated enqueue returns the same job; rerun creates a new execution."""
    with create_test_session() as session:
        golden, version = _seed_version(session)
        handler = RecordingHandler()
        runner = IngestionJobRunner([handler])

        first = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )
        second = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )
        assert second.id == first.id
        assert first.status == IngestionJobStatus.QUEUED.value
        assert first.attempts == 0
        assert first.max_attempts == DEFAULT_MAX_ATTEMPTS
        assert first.timeout_seconds == DEFAULT_TIMEOUT_SECONDS
        assert session.scalar(select(func.count()).select_from(IngestionJobRow)) == 1

        rerun = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
            rerun=True,
        )
        assert rerun.id != first.id
        assert rerun.idempotency_key.startswith(first.idempotency_key)
        assert session.scalar(select(func.count()).select_from(IngestionJobRow)) == 2


def test_new_handler_version_gets_a_new_idempotency_key() -> None:
    """A parser upgrade is a distinct job rather than a silent deduplication."""
    with create_test_session() as session:
        golden, version = _seed_version(session)
        first_runner = IngestionJobRunner([RecordingHandler(version="1")])
        second_runner = IngestionJobRunner([RecordingHandler(version="2")])

        first = first_runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )
        second = second_runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )
        assert first.id != second.id
        assert first.idempotency_key != second.idempotency_key
        assert session.scalar(select(func.count()).select_from(IngestionJobRow)) == 2


def test_enqueue_validates_handler_evidence_version_and_limits() -> None:
    """Bad associations and invalid retry/timeout settings fail before insert."""
    with create_test_session() as session:
        golden, version = _seed_version(session)
        runner = IngestionJobRunner([RecordingHandler()])

        with pytest.raises(LookupError, match="No handler"):
            runner.enqueue(
                session,
                evidence_id=golden.evidence("police_report"),
                evidence_version_id=version.id,
                stage=IngestionStage.CHUNK,
            )
        with pytest.raises(LookupError, match="Evidence .* does not exist"):
            runner.enqueue(
                session,
                evidence_id="ev_missing",
                evidence_version_id=version.id,
                stage=IngestionStage.EXTRACT,
            )
        with pytest.raises(LookupError, match="Evidence version .* does not exist"):
            runner.enqueue(
                session,
                evidence_id=golden.evidence("police_report"),
                evidence_version_id="evv_missing",
                stage=IngestionStage.EXTRACT,
            )
        with pytest.raises(ValueError, match="does not belong"):
            runner.enqueue(
                session,
                evidence_id=golden.evidence("witness_statement"),
                evidence_version_id=version.id,
                stage=IngestionStage.EXTRACT,
            )
        for kwargs in (
            {"max_attempts": 0},
            {"timeout_seconds": 0},
            {"timeout_seconds": -1.0},
            {"idempotency_key": ""},
            {"rerun": True, "idempotency_key": "explicit"},
        ):
            with pytest.raises(ValueError):
                runner.enqueue(
                    session,
                    evidence_id=golden.evidence("police_report"),
                    evidence_version_id=version.id,
                    stage=IngestionStage.EXTRACT,
                    **kwargs,
                )
        assert session.scalar(select(func.count()).select_from(IngestionJobRow)) == 0


def test_register_rejects_duplicate_stage_and_bad_metadata() -> None:
    """Exactly one handler per stage, with bounded name/version strings."""
    runner = IngestionJobRunner([RecordingHandler()])
    with pytest.raises(ValueError, match="already registered"):
        runner.register(RecordingHandler(name="other"))
    with pytest.raises(ValueError, match="name"):
        runner.register(
            RecordingHandler(stage=IngestionStage.CHUNK, name="", version="1")
        )
    with pytest.raises(ValueError, match="version"):
        runner.register(
            RecordingHandler(stage=IngestionStage.CHUNK, name="chunk", version="")
        )
    with pytest.raises(ValueError, match="Unsupported handler stage"):

        class BadStageHandler:
            stage = "bogus"
            name = "bad"
            version = "1"

            def run(self, context):  # pragma: no cover - never registered
                return None

        runner.register(BadStageHandler())


def test_successful_run_records_state_and_result() -> None:
    """A successful attempt transitions queued -> running -> succeeded."""
    with create_test_session() as session:
        golden, version = _seed_version(session)
        handler = RecordingHandler()
        runner = IngestionJobRunner([handler])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )

        executed = runner.run_job(session, job.id)
        assert executed.status == IngestionJobStatus.SUCCEEDED.value
        assert executed.attempts == 1
        assert executed.started_at is not None
        assert executed.finished_at is not None
        assert executed.result_summary == {"attempt": 1}
        assert executed.last_error_code is None
        assert executed.last_error_detail is None
        assert handler.calls == 1

        with pytest.raises(JobStateError, match="not queued"):
            runner.run_job(session, job.id)
        assert handler.calls == 1


def test_permanent_failure_records_reason_without_retry() -> None:
    """Non-retryable failures become terminal with a stable error record."""
    with create_test_session() as session:
        golden, version = _seed_version(session)

        def fail(_context: JobContext):
            raise PermanentJobError("PDF is encrypted", code="encrypted_pdf")

        handler = RecordingHandler(action=fail)
        runner = IngestionJobRunner([handler])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )

        executed = runner.run_job(session, job.id)
        assert executed.status == IngestionJobStatus.FAILED.value
        assert executed.attempts == 1
        assert executed.last_error_code == "encrypted_pdf"
        assert executed.last_error_detail == "PDF is encrypted"
        assert executed.finished_at is not None
        assert executed.result_summary is None
        assert handler.calls == 1

        with pytest.raises(JobStateError):
            runner.run_job(session, job.id)


def test_retryable_failure_requeues_then_succeeds() -> None:
    """Retryable attempts requeue until one succeeds, then clear the error."""
    with create_test_session() as session:
        golden, version = _seed_version(session)
        outcomes = iter(
            [
                JobError("temporary outage", code="provider_timeout"),
                JobError("temporary outage", code="provider_timeout"),
                {"attempt": 3},
            ]
        )

        def flaky(_context: JobContext):
            outcome = next(outcomes)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        handler = RecordingHandler(action=flaky)
        runner = IngestionJobRunner([handler])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
            max_attempts=3,
        )

        first = runner.run_job(session, job.id)
        assert first.status == IngestionJobStatus.QUEUED.value
        assert first.attempts == 1
        assert first.last_error_code == "provider_timeout"
        assert first.finished_at is None

        second = runner.run_job(session, job.id)
        assert second.status == IngestionJobStatus.QUEUED.value
        assert second.attempts == 2

        third = runner.run_job(session, job.id)
        assert third.status == IngestionJobStatus.SUCCEEDED.value
        assert third.attempts == 3
        assert third.last_error_code is None
        assert third.last_error_detail is None
        assert third.result_summary == {"attempt": 3}
        assert handler.calls == 3


def test_retryable_failure_exhausts_max_attempts() -> None:
    """A repeatedly failing handler ends failed at exactly max_attempts."""
    with create_test_session() as session:
        golden, version = _seed_version(session)

        def fail(_context: JobContext):
            raise JobError("still unavailable", code="temporary")

        handler = RecordingHandler(action=fail)
        runner = IngestionJobRunner([handler])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
            max_attempts=2,
        )

        first = runner.run_job(session, job.id)
        assert first.status == IngestionJobStatus.QUEUED.value
        assert first.attempts == 1

        second = runner.run_job(session, job.id)
        assert second.status == IngestionJobStatus.FAILED.value
        assert second.attempts == 2
        assert second.last_error_code == "temporary"
        assert handler.calls == 2

        with pytest.raises(JobStateError):
            runner.run_job(session, job.id)


def test_unexpected_exception_is_retryable_but_only_class_name_is_stored() -> None:
    """Unexpected exception text may contain private content, so it is not stored."""
    with create_test_session() as session:
        golden, version = _seed_version(session)

        def fail(_context: JobContext):
            raise RuntimeError("secret defendant note")

        handler = RecordingHandler(action=fail)
        runner = IngestionJobRunner([handler])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
            max_attempts=1,
        )

        executed = runner.run_job(session, job.id)
        assert executed.status == IngestionJobStatus.FAILED.value
        assert executed.last_error_code == "unexpected_error"
        assert executed.last_error_detail == "RuntimeError"
        assert "secret" not in (executed.last_error_detail or "")


def test_handler_writes_are_rolled_back_on_failure() -> None:
    """A failing handler leaves no partial documents behind."""
    with create_test_session() as session:
        golden, version = _seed_version(session)

        def fail(context: JobContext):
            _add_document(context)
            raise PermanentJobError("extraction failed", code="parse_failed")

        runner = IngestionJobRunner([RecordingHandler(action=fail)])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )

        executed = runner.run_job(session, job.id)
        assert executed.status == IngestionJobStatus.FAILED.value
        assert session.scalar(select(func.count()).select_from(DocumentRow)) == 0


def test_handler_writes_survive_success() -> None:
    """Successful handler writes are released with the job transaction."""
    with create_test_session() as session:
        golden, version = _seed_version(session)

        def succeed(context: JobContext):
            _add_document(context)
            return {"documents": 1}

        runner = IngestionJobRunner([RecordingHandler(action=succeed)])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )

        executed = runner.run_job(session, job.id)
        assert executed.status == IngestionJobStatus.SUCCEEDED.value
        assert executed.result_summary == {"documents": 1}
        assert session.scalar(select(func.count()).select_from(DocumentRow)) == 1


def test_timeout_fails_the_job_and_rolls_back_its_writes() -> None:
    """A handler over its deadline is failed and its savepoint is rolled back."""
    with create_test_session() as session:
        golden, version = _seed_version(session)

        def slow(context: JobContext):
            _add_document(context)
            time.sleep(0.05)
            return {"documents": 1}

        handler = RecordingHandler(action=slow)
        runner = IngestionJobRunner([handler])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
            max_attempts=1,
            timeout_seconds=0.01,
        )

        executed = runner.run_job(session, job.id)
        assert executed.status == IngestionJobStatus.FAILED.value
        assert executed.attempts == 1
        assert executed.last_error_code == "timeout"
        assert "0.01" in (executed.last_error_detail or "")
        assert session.scalar(select(func.count()).select_from(DocumentRow)) == 0


def test_non_json_result_fails_with_invalid_result() -> None:
    """A handler result must be JSON-safe before it is persisted."""
    with create_test_session() as session:
        golden, version = _seed_version(session)

        def bad_result(_context: JobContext):
            return {"row": object()}

        runner = IngestionJobRunner([RecordingHandler(action=bad_result)])
        job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
            max_attempts=1,
        )

        executed = runner.run_job(session, job.id)
        assert executed.status == IngestionJobStatus.FAILED.value
        assert executed.last_error_code == "invalid_result"


def test_run_pending_executes_in_creation_order_with_a_limit() -> None:
    """The worker loop claims only queued rows and honors its batch limit."""
    with create_test_session() as session:
        golden, version = _seed_version(session)
        extract = RecordingHandler(stage=IngestionStage.EXTRACT, name="extract")
        chunk = RecordingHandler(stage=IngestionStage.CHUNK, name="chunk")
        runner = IngestionJobRunner([extract, chunk])

        extract_job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )
        chunk_job = runner.enqueue(
            session,
            evidence_id=golden.evidence("police_report"),
            evidence_version_id=version.id,
            stage=IngestionStage.CHUNK,
        )
        extract_job.created_at = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
        chunk_job.created_at = datetime(2026, 1, 1, 12, 0, 1, tzinfo=UTC)
        session.flush()

        first_batch = runner.run_pending(session, limit=1)
        assert [job.id for job in first_batch] == [extract_job.id]
        assert first_batch[0].status == IngestionJobStatus.SUCCEEDED.value
        assert extract.calls == 1
        assert chunk.calls == 0

        second_batch = runner.run_pending(session, limit=10)
        assert [job.id for job in second_batch] == [chunk_job.id]
        assert second_batch[0].status == IngestionJobStatus.SUCCEEDED.value
        assert chunk.calls == 1
        assert runner.run_pending(session) == []


def test_pipeline_status_follows_latest_stage_outcome() -> None:
    """Pipeline status advances by stage, reports failures, and clears on rerun."""
    with create_test_session() as session:
        golden, version = _seed_version(session)
        failing = {"value": False}

        def maybe_fail(_context: JobContext):
            if failing["value"]:
                raise PermanentJobError("chunking failed", code="chunk_failed")
            return {"ok": True}

        extract = RecordingHandler(stage=IngestionStage.EXTRACT, name="extract")
        chunk = RecordingHandler(
            stage=IngestionStage.CHUNK,
            name="chunk",
            action=maybe_fail,
        )
        index = RecordingHandler(stage=IngestionStage.INDEX, name="index")
        runner = IngestionJobRunner([extract, chunk, index])
        evidence_id = golden.evidence("police_report")

        assert pipeline_status(session, version.id) == "registered"

        extract_job = runner.enqueue(
            session,
            evidence_id=evidence_id,
            evidence_version_id=version.id,
            stage=IngestionStage.EXTRACT,
        )
        runner.run_job(session, extract_job.id)
        assert pipeline_status(session, version.id) == "extracted"

        chunk_job = runner.enqueue(
            session,
            evidence_id=evidence_id,
            evidence_version_id=version.id,
            stage=IngestionStage.CHUNK,
        )
        assert pipeline_status(session, version.id) == "extracted"
        runner.run_job(session, chunk_job.id)
        assert pipeline_status(session, version.id) == "chunked"

        failing["value"] = True
        failed_rerun = runner.enqueue(
            session,
            evidence_id=evidence_id,
            evidence_version_id=version.id,
            stage=IngestionStage.CHUNK,
            rerun=True,
            max_attempts=1,
        )
        runner.run_job(session, failed_rerun.id)
        assert pipeline_status(session, version.id) == "failed"

        failing["value"] = False
        successful_rerun = runner.enqueue(
            session,
            evidence_id=evidence_id,
            evidence_version_id=version.id,
            stage=IngestionStage.CHUNK,
            rerun=True,
        )
        runner.run_job(session, successful_rerun.id)
        assert pipeline_status(session, version.id) == "chunked"

        index_job = runner.enqueue(
            session,
            evidence_id=evidence_id,
            evidence_version_id=version.id,
            stage=IngestionStage.INDEX,
        )
        runner.run_job(session, index_job.id)
        assert pipeline_status(session, version.id) == "indexed"


def test_job_model_rejects_invalid_state() -> None:
    """The model validates stages, statuses, retry counts, and timeouts."""
    base = {
        "id": "job_invalid",
        "case_id": "case_x",
        "evidence_id": "ev_x",
        "evidence_version_id": "evv_x",
        "handler_name": "handler",
        "handler_version": "1",
        "stage": "extract",
        "status": "queued",
        "idempotency_key": "key_invalid",
        "attempts": 0,
        "max_attempts": 3,
        "timeout_seconds": 60.0,
    }
    for override in (
        {"stage": "bogus"},
        {"status": "paused"},
        {"attempts": -1},
        {"max_attempts": 0},
        {"timeout_seconds": 0},
        {"idempotency_key": ""},
        {"handler_name": " "},
    ):
        with pytest.raises(ValueError):
            IngestionJobRow(**{**base, **override})  # type: ignore[arg-type]
