"""Upload validation, quarantine, and no-index guarantees (ING-002)."""

from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from tests.support.fixtures import create_test_session, load_golden_case
from yourguilty.case_intelligence.ingest.filestore import FileStore
from yourguilty.case_intelligence.ingest.validate import (
    DEFAULT_UPLOAD_LIMITS,
    FileRejected,
    QuarantineStore,
    RejectionCode,
    UploadLimits,
    read_upload_limited,
    sniff_magic,
    validate_and_store,
    validate_upload,
)
from yourguilty.core.config import AppSettings
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)


def _pdf(page_count: int = 1, *, extra: bytes = b"", eof: bool = True) -> bytes:
    """Build a small structurally valid PDF with a known page-object count."""
    parts = [
        b"%PDF-1.7\n",
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Count %d >> endobj\n" % page_count,
    ]
    for index in range(page_count):
        parts.append(
            b"%d 0 obj << /Type /Page /Parent 2 0 R >> endobj\n" % (index + 3)
        )
    parts.append(extra)
    parts.append(b"trailer << /Root 1 0 R >>\n")
    if eof:
        parts.append(b"%%EOF\n")
    return b"".join(parts)


def _png() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 24


def _jpeg() -> bytes:
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 24


def _restore_modes(root: Path) -> None:
    """Make read-only artifacts deletable again (Windows requires this)."""
    for path in root.rglob("*"):
        try:
            os.chmod(path, 0o700 if path.is_dir() else 0o600)
        except OSError:
            pass


@pytest.fixture()
def file_store(tmp_path: Path) -> FileStore:
    store = FileStore(tmp_path / "originals")
    yield store
    _restore_modes(store.root)


@pytest.fixture()
def quarantine_store(tmp_path: Path) -> QuarantineStore:
    store = QuarantineStore(tmp_path / "quarantine")
    yield store
    _restore_modes(store.root)


@pytest.mark.parametrize(
    ("filename", "data", "kind", "media_type", "pages"),
    [
        ("report.pdf", _pdf(), "pdf", "application/pdf", 1),
        ("notes.txt", b"Witness arrived at 21:00.", "text", "text/plain", None),
        ("README.md", b"# Case notes\n", "text", "text/markdown", None),
        ("photo.png", _png(), "image", "image/png", None),
        ("photo.JPEG", _jpeg(), "image", "image/jpeg", None),
    ],
)
def test_valid_uploads_are_accepted_with_trusted_metadata(
    filename: str,
    data: bytes,
    kind: str,
    media_type: str,
    pages: int | None,
) -> None:
    """Allowed files pass and report extension-derived type and digest."""
    validated = validate_upload(filename, data)
    assert validated.filename == filename
    assert validated.kind == kind
    assert validated.media_type == media_type
    assert validated.size_bytes == len(data)
    assert validated.sha256 == hashlib.sha256(data).hexdigest()
    assert validated.pdf_page_count == pages


@pytest.mark.parametrize(
    "filename",
    ["malware.exe", "report.docx", "archive.zip", "no_extension", "report.pdf.exe"],
)
def test_disallowed_extensions_are_rejected(filename: str) -> None:
    """Anything outside the MVP allow-list is rejected before content checks."""
    with pytest.raises(FileRejected) as raised:
        validate_upload(filename, _pdf())
    assert raised.value.code is RejectionCode.UNSUPPORTED_TYPE
    assert "report" not in str(raised.value)


def test_extension_and_magic_number_must_agree() -> None:
    """Renaming a file cannot smuggle another format past the allow-list."""
    cases = [
        ("report.pdf", _png()),
        ("photo.png", _pdf()),
        ("photo.jpg", _png()),
        ("notes.txt", _png()),
    ]
    for filename, data in cases:
        with pytest.raises(FileRejected) as raised:
            validate_upload(filename, data)
        assert raised.value.code is RejectionCode.TYPE_MISMATCH, filename


def test_empty_whitespace_and_binary_text_uploads_are_rejected() -> None:
    """Empty files, blank text, NUL bytes, and invalid UTF-8 never validate."""
    with pytest.raises(FileRejected) as raised:
        validate_upload("empty.txt", b"")
    assert raised.value.code is RejectionCode.EMPTY_FILE

    with pytest.raises(FileRejected) as raised:
        validate_upload("blank.txt", b" \r\n\t")
    assert raised.value.code is RejectionCode.EMPTY_FILE

    with pytest.raises(FileRejected) as raised:
        validate_upload("binary.txt", b"hello\x00world")
    assert raised.value.code is RejectionCode.TYPE_MISMATCH

    with pytest.raises(FileRejected) as raised:
        validate_upload("bad.txt", b"\xff\xfe\xff")
    assert raised.value.code is RejectionCode.INVALID_TEXT_ENCODING


def test_oversized_uploads_are_rejected_with_a_bounded_read() -> None:
    """The size cap is enforced before validation and without over-reading."""

    class TrackingStream(io.BytesIO):
        total_read = 0

        def read(self, size: int = -1) -> bytes:
            chunk = super().read(size)
            self.total_read += len(chunk)
            return chunk

    limits = UploadLimits(max_bytes=16)
    with pytest.raises(FileRejected) as raised:
        validate_upload("big.txt", b"a" * 17, limits=limits)
    assert raised.value.code is RejectionCode.FILE_TOO_LARGE

    stream = TrackingStream(b"a" * 10_000)
    with pytest.raises(FileRejected) as raised:
        read_upload_limited(stream, 16)
    assert raised.value.code is RejectionCode.FILE_TOO_LARGE
    assert stream.total_read == 17  # cap + one byte, never the whole stream


def test_pdf_structural_failures_are_rejected() -> None:
    """Corrupt, encrypted, active-content, and page-capped PDFs are rejected."""
    with pytest.raises(FileRejected) as raised:
        validate_upload("truncated.pdf", _pdf(eof=False))
    assert raised.value.code is RejectionCode.CORRUPT_FILE

    with pytest.raises(FileRejected) as raised:
        validate_upload("locked.pdf", _pdf(extra=b"4 0 obj << /Encrypt 5 0 R >> endobj\n"))
    assert raised.value.code is RejectionCode.ENCRYPTED_FILE

    active = _pdf(
        extra=(
            b"4 0 obj << /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >> endobj\n"
        )
    )
    with pytest.raises(FileRejected) as raised:
        validate_upload("scripted.pdf", active)
    assert raised.value.code is RejectionCode.ACTIVE_CONTENT

    with pytest.raises(FileRejected) as raised:
        validate_upload("long.pdf", _pdf(page_count=3), limits=UploadLimits(max_pdf_pages=2))
    assert raised.value.code is RejectionCode.TOO_MANY_PAGES


@pytest.mark.parametrize(
    "filename",
    [
        "../escape.pdf",
        "..\\escape.pdf",
        "docs/report.pdf",
        "report\x00.pdf",
        "report.pdf ",
        "CON.txt",
        "LPT1.pdf",
        ".pdf",
        ".bashrc",
        "a" * 300 + ".pdf",
    ],
)
def test_unsafe_filenames_are_rejected(filename: str) -> None:
    """Traversal, control characters, reserved names, and overlong names fail."""
    with pytest.raises(FileRejected) as raised:
        validate_upload(filename, _pdf())
    assert raised.value.code is RejectionCode.INVALID_FILENAME


def test_magic_sniffer_matches_supported_families_only() -> None:
    """The sniffer recognizes each allowed container and ignores text."""
    assert sniff_magic(_pdf()) == "pdf"
    assert sniff_magic(_png()) == "png"
    assert sniff_magic(_jpeg()) == "jpeg"
    assert sniff_magic(b"RIFF\x00\x00\x00\x00WEBPdata") == "webp"
    assert sniff_magic(b"II*\x00data") == "tiff"
    assert sniff_magic(b"plain text") is None
    assert sniff_magic(b"RIFF\x00\x00\x00\x00WAVE") is None


def test_quarantine_is_digest_addressed_and_documented(
    quarantine_store: QuarantineStore,
) -> None:
    """Rejected bytes land once in quarantine with a JSON reason sidecar."""
    payload = b"not actually a pdf"
    digest = hashlib.sha256(payload).hexdigest()

    record = quarantine_store.quarantine(
        case_id="case_reject",
        filename="../../evil.pdf",
        data=payload,
        reason=RejectionCode.TYPE_MISMATCH,
        detected_magic=None,
    )
    assert record.path == quarantine_store.root / "case_reject" / f"{digest}.quarantine"
    assert record.path.read_bytes() == payload
    assert record.quarantine_id == f"qtn_{digest[:32]}"

    metadata = json.loads(record.metadata_path.read_text(encoding="utf-8"))
    assert metadata["reason"] == "type_mismatch"
    assert metadata["sha256"] == digest
    assert metadata["size_bytes"] == len(payload)
    assert metadata["original_filename"] == "../../evil.pdf"
    assert metadata["detected_magic"] is None

    again = quarantine_store.quarantine(
        case_id="case_reject",
        filename="evil.pdf",
        data=payload,
        reason=RejectionCode.CORRUPT_FILE,
    )
    assert again.path == record.path
    case_files = sorted(path.name for path in record.path.parent.iterdir())
    assert case_files == [f"{digest}.json", f"{digest}.quarantine"]


def test_rejected_upload_is_quarantined_and_never_indexed(
    file_store: FileStore,
    quarantine_store: QuarantineStore,
) -> None:
    """A quarantined upload creates no version, document, or chunk rows."""
    disguised = _png()

    with create_test_session() as session:
        golden = load_golden_case(session)
        with pytest.raises(FileRejected) as raised:
            validate_and_store(
                session,
                file_store,
                quarantine_store,
                evidence_id=golden.evidence("police_report"),
                filename="report.pdf",
                source=disguised,
            )

        rejected = raised.value
        assert rejected.code is RejectionCode.TYPE_MISMATCH
        assert rejected.quarantine_id is not None
        digest = hashlib.sha256(disguised).hexdigest()
        record_path = quarantine_store.root / golden.case_id / f"{digest}.quarantine"
        assert record_path.read_bytes() == disguised
        assert not (file_store.root / golden.case_id / digest).exists()
        assert list(file_store.root.rglob("*")) == []

        for model in (EvidenceVersionRow, DocumentRow, ExtractedChunkRow):
            assert session.scalar(select(func.count()).select_from(model)) == 0
        evidence = session.get(EvidenceRow, golden.evidence("police_report"))
        assert evidence is not None
        assert evidence.current_version_id is None


def test_oversized_upload_is_rejected_without_retention(
    file_store: FileStore,
    quarantine_store: QuarantineStore,
) -> None:
    """Hitting the size cap rejects before validation and writes nothing."""
    with create_test_session() as session:
        golden = load_golden_case(session)
        limits = UploadLimits(max_bytes=8)
        with pytest.raises(FileRejected) as raised:
            validate_and_store(
                session,
                file_store,
                quarantine_store,
                evidence_id=golden.evidence("police_report"),
                filename="report.txt",
                source=b"more than eight bytes",
                limits=limits,
            )

        assert raised.value.code is RejectionCode.FILE_TOO_LARGE
        assert raised.value.quarantine_id is None
        assert list(quarantine_store.root.rglob("*.quarantine")) == []
        assert session.scalar(select(func.count()).select_from(EvidenceVersionRow)) == 0


def test_accepted_uploads_still_deduplicate_through_filestore(
    file_store: FileStore,
    quarantine_store: QuarantineStore,
) -> None:
    """Validation composes with ING-001: identical accepted bytes yield one version."""
    payload = b"Witness statement: I saw the car leave at 23:10."

    with create_test_session() as session:
        golden = load_golden_case(session)
        evidence_id = golden.evidence("witness_statement")

        first, first_meta = validate_and_store(
            session,
            file_store,
            quarantine_store,
            evidence_id=evidence_id,
            filename="statement.txt",
            source=payload,
        )
        second, second_meta = validate_and_store(
            session,
            file_store,
            quarantine_store,
            evidence_id=evidence_id,
            filename="statement.txt",
            source=io.BytesIO(payload),
        )

        assert first.id == second.id
        assert first_meta.sha256 == second_meta.sha256 == hashlib.sha256(payload).hexdigest()
        assert first_meta.media_type == "text/plain"
        assert file_store.exists(golden.case_id, first_meta.sha256)
        assert (
            session.scalar(
                select(func.count())
                .select_from(EvidenceVersionRow)
                .where(EvidenceVersionRow.evidence_id == evidence_id)
            )
            == 1
        )
        evidence = session.get(EvidenceRow, evidence_id)
        assert evidence is not None
        assert evidence.current_version_id == first.id
        assert list(quarantine_store.root.rglob("*.quarantine")) == []


def test_upload_limits_come_from_server_settings() -> None:
    """Upload limits are settings-backed, validated, and never client-supplied."""
    settings = AppSettings(
        _env_file=None,
        database_url="postgresql://app:pw@localhost/yg",  # type: ignore[arg-type]
        qdrant_url="http://localhost:6333",
    )
    assert DEFAULT_UPLOAD_LIMITS == UploadLimits()
    limits = UploadLimits.from_settings(settings)
    assert limits.max_bytes == 25 * 1024 * 1024
    assert limits.max_pdf_pages == 500
    assert limits.parser_timeout_seconds == 60
    assert settings.quarantine_storage_dir == "./var/quarantine"

    custom = AppSettings(
        _env_file=None,
        database_url="postgresql://app:pw@localhost/yg",  # type: ignore[arg-type]
        qdrant_url="http://localhost:6333",
        max_upload_bytes=1024,
        max_pdf_pages=10,
        parser_timeout_seconds=5,
        quarantine_storage_dir="D:/restricted/quarantine",
    )
    custom_limits = UploadLimits.from_settings(custom)
    assert custom_limits.max_bytes == 1024
    assert custom_limits.max_pdf_pages == 10
    assert custom_limits.parser_timeout_seconds == 5
    assert custom.safe_summary()["max_upload_bytes"] == 1024

    for overrides in (
        {"max_upload_bytes": 0},
        {"max_upload_bytes": 2 * 1024 * 1024 * 1024},
        {"max_pdf_pages": 0},
        {"parser_timeout_seconds": 0},
        {"quarantine_storage_dir": ""},
        {"quarantine_storage_dir": "https://example.test/quarantine"},
    ):
        with pytest.raises(ValidationError):
            AppSettings(
                _env_file=None,
                database_url="postgresql://app:pw@localhost/yg",  # type: ignore[arg-type]
                qdrant_url="http://localhost:6333",
                **overrides,
            )
