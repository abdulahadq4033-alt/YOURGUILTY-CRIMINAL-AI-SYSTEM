"""Immutable original store, deduplication, and evidence-version creation (ING-001)."""

from __future__ import annotations

import hashlib
import io
import os
import stat
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from tests.support.fixtures import create_test_session, load_golden_case
from yourguilty.case_intelligence.ingest.filestore import (
    DuplicateOriginalError,
    FileStore,
    OriginalStoreCorruption,
    create_evidence_version,
)
from yourguilty.core.config import AppSettings
from yourguilty.store.models.evidence import EvidenceRow, EvidenceVersionRow


@pytest.fixture()
def store(tmp_path) -> FileStore:
    """Create a store under tmp_path and restore write modes before cleanup."""
    file_store = FileStore(tmp_path / "originals")
    yield file_store
    for path in sorted(file_store.root.rglob("*"), reverse=True):
        try:
            os.chmod(path, 0o700 if path.is_dir() else 0o600)
        except OSError:
            pass


def test_original_store_creates_a_private_content_addressed_root(store: FileStore) -> None:
    """The root exists and POSIX deployments keep it owner-only."""
    assert store.root.is_dir()
    if os.name == "posix":
        assert stat.S_IMODE(store.root.stat().st_mode) == 0o700


def test_same_bytes_are_stored_once(store: FileStore) -> None:
    """Re-storing identical bytes deduplicates to one content-addressed file."""
    data = b"identical evidence bytes"
    digest = hashlib.sha256(data).hexdigest()

    first = store.store("case_dedup", data)
    second = store.store("case_dedup", data)

    assert first.deduplicated is False
    assert second.deduplicated is True
    assert first.path == second.path == store.root / "case_dedup" / digest
    assert first.sha256 == second.sha256 == digest
    assert first.size_bytes == second.size_bytes == len(data)
    assert first.path.read_bytes() == data

    case_files = list((store.root / "case_dedup").iterdir())
    assert [path.name for path in case_files] == [digest]
    assert not any(path.name.startswith(".tmp-") for path in case_files)


def test_streams_and_bytes_produce_the_same_original(store: FileStore) -> None:
    """Streaming writes hash exactly like in-memory bytes and deduplicate together."""
    payload = b"chunked stream payload" * 1000

    bytes_store = store.store("case_stream", payload)
    stream_store = store.store("case_stream", io.BytesIO(payload))

    assert stream_store.path == bytes_store.path
    assert stream_store.sha256 == bytes_store.sha256
    assert stream_store.size_bytes == len(payload)
    assert stream_store.deduplicated is True


def test_originals_are_read_only_on_disk(store: FileStore) -> None:
    """Published originals lose every write bit and reject normal writes."""
    stored = store.store("case_readonly", b"cannot change me")

    mode = stored.path.stat().st_mode
    assert mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH) == 0
    assert os.access(stored.path, os.W_OK) is False
    with pytest.raises(PermissionError):
        stored.path.open("wb")


def test_existing_corrupt_original_is_never_overwritten(store: FileStore) -> None:
    """A size mismatch at the content-addressed path fails instead of replacing bytes."""
    expected = b"expected payload"
    digest = hashlib.sha256(expected).hexdigest()
    case_dir = store.case_dir("case_corrupt")
    case_dir.mkdir(parents=True, exist_ok=True)
    target = case_dir / digest
    target.write_bytes(b"shorter")

    with pytest.raises(OriginalStoreCorruption, match="expected"):
        store.store("case_corrupt", expected)

    assert target.read_bytes() == b"shorter"


@pytest.mark.parametrize(
    "case_id",
    ["", "../escape", "..\\escape", "case/../../escape", "/absolute", "case id"],
)
def test_case_ids_reject_path_traversal(store: FileStore, case_id: str) -> None:
    """Case identifiers can never escape the original-store root."""
    with pytest.raises(ValueError, match="Invalid case id"):
        store.store(case_id, b"data")
    with pytest.raises(ValueError, match="Invalid case id"):
        store.path_for(case_id, "a" * 64)


def test_sha256_keys_are_validated(store: FileStore) -> None:
    """Only lowercase 64-character digests are accepted as storage keys."""
    with pytest.raises(ValueError, match="SHA-256"):
        store.path_for("case_valid", "../../etc/passwd")
    with pytest.raises(ValueError, match="SHA-256"):
        store.path_for("case_valid", "A" * 64)


def test_create_evidence_version_persists_sha_uri_and_current_pointer(tmp_path) -> None:
    """A stored original yields one immutable version row and updates the pointer."""
    payload = b"police report bytes"
    digest = hashlib.sha256(payload).hexdigest()
    recorded_at = datetime(2026, 12, 14, 9, 30, tzinfo=UTC)

    with create_test_session() as session:
        golden = load_golden_case(session)
        file_store = FileStore(tmp_path / "originals")
        police_report = golden.evidence("police_report")

        version, created = create_evidence_version(
            session,
            file_store,
            evidence_id=police_report,
            source=payload,
            recorded_at=recorded_at,
            clock_offset_note="bodycam clock +2m",
        )
        assert created is True
        assert version.sha256 == digest
        assert version.size_bytes == len(payload)
        assert version.file_uri == file_store.path_for(golden.case_id, digest).as_uri()
        assert version.recorded_at == recorded_at
        assert version.clock_offset_note == "bodycam clock +2m"

        evidence = session.get(EvidenceRow, police_report)
        assert evidence is not None
        assert evidence.current_version_id == version.id

        reused, created_again = create_evidence_version(
            session,
            file_store,
            evidence_id=police_report,
            source=payload,
        )
        assert created_again is False
        assert reused.id == version.id
        assert (
            session.scalar(
                select(func.count())
                .select_from(EvidenceVersionRow)
                .where(EvidenceVersionRow.evidence_id == police_report)
            )
            == 1
        )


def test_same_bytes_attached_to_another_evidence_item_fail_loudly(tmp_path) -> None:
    """Deduplication never reattributes provenance to a different evidence item."""
    payload = b"shared bytes"

    with create_test_session() as session:
        golden = load_golden_case(session)
        file_store = FileStore(tmp_path / "originals")
        create_evidence_version(
            session,
            file_store,
            evidence_id=golden.evidence("police_report"),
            source=payload,
        )

        with pytest.raises(DuplicateOriginalError, match="already belongs to evidence"):
            create_evidence_version(
                session,
                file_store,
                evidence_id=golden.evidence("witness_statement"),
                source=payload,
            )
        assert session.scalar(select(func.count()).select_from(EvidenceVersionRow)) == 1


def test_create_evidence_version_requires_an_existing_evidence_row(tmp_path) -> None:
    """Missing evidence fails before any row is written."""
    with create_test_session() as session:
        file_store = FileStore(tmp_path / "originals")
        with pytest.raises(LookupError, match="does not exist"):
            create_evidence_version(
                session,
                file_store,
                evidence_id="ev_missing",
                source=b"data",
            )


def test_original_storage_setting_defaults_and_validation() -> None:
    """The server-side original root is configurable and never a public URL."""
    settings = AppSettings(
        _env_file=None,
        database_url="postgresql://app:pw@localhost/yg",  # type: ignore[arg-type]
        qdrant_url="http://localhost:6333",
    )
    assert settings.original_storage_dir == "./data/originals"

    with pytest.raises(ValidationError):
        AppSettings(
            _env_file=None,
            database_url="postgresql://app:pw@localhost/yg",  # type: ignore[arg-type]
            qdrant_url="http://localhost:6333",
            original_storage_dir="https://example.test/originals",
        )
