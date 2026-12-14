"""Upload validation, parser limits, and quarantine for evidence files (ING-002).

The validator is deliberately conservative and dependency-free:

- Extension and magic-number allow-list: PDF, UTF-8 text, and PNG/JPEG/WebP/TIFF.
- A bounded read so a lying ``Content-Length`` or endless stream cannot exhaust
  memory; oversized uploads are rejected without being retained.
- PDF structural checks before any parser runs: ``%PDF-`` header, ``%%EOF``
  trailer, no ``/Encrypt``, no active content (JavaScript/launch/embedded files),
  and a conservative page-object count against ``MAX_PDF_PAGES``.
- Rejected files are written to a digest-addressed quarantine with a JSON
  sidecar. Quarantined bytes never create evidence versions, documents, or
  chunks, and are never passed to the original store (INV-12).

PDF page counting is byte-pattern based rather than a full parser. PDFs that
hide page objects inside compressed object streams can under-count; ING-004
must still enforce the page cap after extraction. This limitation is recorded
as ``UNVERIFIED`` rather than pretending the estimate is authoritative.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from yourguilty.case_intelligence.ingest.filestore import (
    FileStore,
    OriginalSource,
    create_evidence_version,
    validate_case_id,
)
from yourguilty.core.config import AppSettings
from yourguilty.store.models.evidence import EvidenceRow, EvidenceVersionRow

DEFAULT_MAX_UPLOAD_BYTES = 25 * 1024 * 1024
DEFAULT_MAX_PDF_PAGES = 500
DEFAULT_PARSER_TIMEOUT_SECONDS = 60
DEFAULT_OCR_MIN_TEXT_CHARS = 20
DEFAULT_QUARANTINE_STORAGE_DIR = Path("var") / "quarantine"

_READ_CHUNK_SIZE = 64 * 1024
_HEADER_BYTES = 16
_MAX_FILENAME_LENGTH = 255
_MAX_PDF_TAIL_BYTES = 2048

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
_WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{index}" for index in range(1, 10)),
    *(f"LPT{index}" for index in range(1, 10)),
}
_PDF_ACTIVE_CONTENT_RE = re.compile(
    rb"/(?:JavaScript|JS|Launch|EmbeddedFile|OpenAction)(?![A-Za-z0-9])"
)
_PDF_ENCRYPT_RE = re.compile(rb"/Encrypt(?![A-Za-z0-9])")
_PDF_PAGE_RE = re.compile(rb"/Type\s*/Page(?![A-Za-z0-9])")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class UploadKind(StrEnum):
    """Supported upload families for the MVP ingestion pipeline."""

    PDF = "pdf"
    TEXT = "text"
    IMAGE = "image"


class RejectionCode(StrEnum):
    """Stable, non-revealing rejection codes returned to callers."""

    UNSUPPORTED_TYPE = "unsupported_type"
    TYPE_MISMATCH = "type_mismatch"
    INVALID_FILENAME = "invalid_filename"
    EMPTY_FILE = "empty_file"
    FILE_TOO_LARGE = "file_too_large"
    CORRUPT_FILE = "corrupt_file"
    ENCRYPTED_FILE = "encrypted_file"
    ACTIVE_CONTENT = "active_content"
    TOO_MANY_PAGES = "too_many_pages"
    INVALID_TEXT_ENCODING = "invalid_text_encoding"


class FileRejected(ValueError):
    """A validation failure with a stable code and optional quarantine id.

    The rendered message intentionally contains only the code: callers must not
    learn filenames, paths, or evidence details from an upload failure.
    """

    def __init__(
        self,
        code: RejectionCode,
        *,
        quarantine_id: str | None = None,
    ) -> None:
        self.code = code
        self.quarantine_id = quarantine_id
        super().__init__(f"Upload rejected: {code.value}")


@dataclass(frozen=True)
class FileTypeRule:
    """Allowed extension, resulting media type, and expected magic family."""

    kind: UploadKind
    media_type: str
    magic: str | None


ALLOWED_FILE_TYPES: dict[str, FileTypeRule] = {
    ".pdf": FileTypeRule(UploadKind.PDF, "application/pdf", "pdf"),
    ".txt": FileTypeRule(UploadKind.TEXT, "text/plain", None),
    ".md": FileTypeRule(UploadKind.TEXT, "text/markdown", None),
    ".png": FileTypeRule(UploadKind.IMAGE, "image/png", "png"),
    ".jpg": FileTypeRule(UploadKind.IMAGE, "image/jpeg", "jpeg"),
    ".jpeg": FileTypeRule(UploadKind.IMAGE, "image/jpeg", "jpeg"),
    ".webp": FileTypeRule(UploadKind.IMAGE, "image/webp", "webp"),
    ".tif": FileTypeRule(UploadKind.IMAGE, "image/tiff", "tiff"),
    ".tiff": FileTypeRule(UploadKind.IMAGE, "image/tiff", "tiff"),
}


@dataclass(frozen=True)
class UploadLimits:
    """Server-side upload and parser limits derived from application settings."""

    max_bytes: int = DEFAULT_MAX_UPLOAD_BYTES
    max_pdf_pages: int = DEFAULT_MAX_PDF_PAGES
    parser_timeout_seconds: int = DEFAULT_PARSER_TIMEOUT_SECONDS
    ocr_min_text_chars: int = DEFAULT_OCR_MIN_TEXT_CHARS

    def __post_init__(self) -> None:
        if self.max_bytes < 1:
            raise ValueError("max_bytes must be >= 1")
        if not 1 <= self.max_pdf_pages <= 100_000:
            raise ValueError("max_pdf_pages must be between 1 and 100000")
        if not 1 <= self.parser_timeout_seconds <= 3_600:
            raise ValueError("parser_timeout_seconds must be between 1 and 3600")
        if not 1 <= self.ocr_min_text_chars <= 10_000:
            raise ValueError("ocr_min_text_chars must be between 1 and 10000")

    @classmethod
    def from_settings(cls, settings: AppSettings) -> UploadLimits:
        """Build limits from application settings without trusting client input."""
        return cls(
            max_bytes=settings.max_upload_bytes,
            max_pdf_pages=settings.max_pdf_pages,
            parser_timeout_seconds=settings.parser_timeout_seconds,
            ocr_min_text_chars=settings.ocr_min_text_chars,
        )


DEFAULT_UPLOAD_LIMITS = UploadLimits()


@dataclass(frozen=True)
class ValidatedFile:
    """Metadata for an upload that passed every validation gate."""

    filename: str
    extension: str
    kind: UploadKind
    media_type: str
    size_bytes: int
    sha256: str
    pdf_page_count: int | None


@dataclass(frozen=True)
class QuarantineRecord:
    """One rejected upload retained for inspection, never for indexing."""

    quarantine_id: str
    case_id: str
    original_filename: str
    sha256: str
    size_bytes: int
    reason: RejectionCode
    detected_magic: str | None
    path: Path
    metadata_path: Path
    quarantined_at: datetime


def sniff_magic(header: bytes) -> str | None:
    """Return the magic-number family for a byte prefix, if recognized."""
    if header.startswith(b"%PDF-"):
        return "pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if header.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    if header.startswith(b"II*\x00") or header.startswith(b"MM\x00*"):
        return "tiff"
    return None


def read_upload_limited(source: OriginalSource, max_bytes: int) -> bytes:
    """Read at most ``max_bytes`` and fail as soon as the cap is exceeded.

    bytes-like inputs are checked directly; streams are read in chunks so an
    oversized or unending stream never materializes beyond the cap.
    """
    if max_bytes < 1:
        raise ValueError("max_bytes must be >= 1")

    if isinstance(source, (bytes, bytearray, memoryview)):
        data = bytes(source)
        if len(data) > max_bytes:
            raise FileRejected(RejectionCode.FILE_TOO_LARGE)
        return data

    read = getattr(source, "read", None)
    if read is None:
        raise TypeError("source must be bytes or a binary file-like object")

    chunks: list[bytes] = []
    total = 0
    while True:
        remaining = max_bytes + 1 - total
        chunk = read(min(_READ_CHUNK_SIZE, remaining))
        if not chunk:
            break
        if isinstance(chunk, str):
            raise TypeError("source must be opened in binary mode")
        data_chunk = bytes(chunk)
        total += len(data_chunk)
        if total > max_bytes:
            raise FileRejected(RejectionCode.FILE_TOO_LARGE)
        chunks.append(data_chunk)
    return b"".join(chunks)


def _validate_filename(filename: str) -> tuple[str, str]:
    """Reject path segments and platform-reserved names; return name + suffix."""
    if not isinstance(filename, str):
        raise FileRejected(RejectionCode.INVALID_FILENAME)
    cleaned = filename.strip()
    if not cleaned or cleaned != filename or len(cleaned) > _MAX_FILENAME_LENGTH:
        raise FileRejected(RejectionCode.INVALID_FILENAME)
    if cleaned in {".", ".."} or "/" in cleaned or "\\" in cleaned:
        raise FileRejected(RejectionCode.INVALID_FILENAME)
    if _CONTROL_CHAR_RE.search(cleaned):
        raise FileRejected(RejectionCode.INVALID_FILENAME)
    if cleaned.endswith((" ", ".")):
        raise FileRejected(RejectionCode.INVALID_FILENAME)
    stem = cleaned.split(".", 1)[0].upper()
    if stem in _WINDOWS_RESERVED_NAMES:
        raise FileRejected(RejectionCode.INVALID_FILENAME)

    dot = cleaned.rfind(".")
    if dot == 0:
        raise FileRejected(RejectionCode.INVALID_FILENAME)
    if dot < 0:
        raise FileRejected(RejectionCode.UNSUPPORTED_TYPE)
    return cleaned, cleaned[dot:].lower()


def _validate_pdf(data: bytes, limits: UploadLimits) -> int:
    """Check PDF structure and return the estimated page-object count."""
    if not data.startswith(b"%PDF-"):
        raise FileRejected(RejectionCode.TYPE_MISMATCH)
    if b"%%EOF" not in data[-_MAX_PDF_TAIL_BYTES:]:
        raise FileRejected(RejectionCode.CORRUPT_FILE)
    if _PDF_ENCRYPT_RE.search(data):
        raise FileRejected(RejectionCode.ENCRYPTED_FILE)
    if _PDF_ACTIVE_CONTENT_RE.search(data):
        raise FileRejected(RejectionCode.ACTIVE_CONTENT)

    page_count = len(_PDF_PAGE_RE.findall(data))
    if page_count > limits.max_pdf_pages:
        raise FileRejected(RejectionCode.TOO_MANY_PAGES)
    return page_count


def _validate_text(data: bytes) -> None:
    """Require UTF-8 text with no NUL bytes and at least one visible character."""
    if sniff_magic(data[:_HEADER_BYTES]) is not None or b"\x00" in data:
        raise FileRejected(RejectionCode.TYPE_MISMATCH)
    try:
        decoded = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise FileRejected(RejectionCode.INVALID_TEXT_ENCODING) from exc
    if not decoded.strip():
        raise FileRejected(RejectionCode.EMPTY_FILE)


def validate_upload(
    filename: str,
    data: bytes,
    *,
    limits: UploadLimits | None = None,
) -> ValidatedFile:
    """Validate one upload and return its trusted metadata.

    Validation never touches the filesystem or database. Callers that use
    :func:`validate_and_store` get quarantine and no-index guarantees.
    """
    active_limits = limits or DEFAULT_UPLOAD_LIMITS
    cleaned_name, extension = _validate_filename(filename)
    rule = ALLOWED_FILE_TYPES.get(extension)
    if rule is None:
        raise FileRejected(RejectionCode.UNSUPPORTED_TYPE)
    if not data:
        raise FileRejected(RejectionCode.EMPTY_FILE)
    if len(data) > active_limits.max_bytes:
        raise FileRejected(RejectionCode.FILE_TOO_LARGE)

    magic = sniff_magic(data[:_HEADER_BYTES])
    page_count: int | None = None
    if rule.kind is UploadKind.PDF:
        page_count = _validate_pdf(data, active_limits)
    elif rule.kind is UploadKind.IMAGE:
        if magic != rule.magic:
            raise FileRejected(RejectionCode.TYPE_MISMATCH)
    else:
        _validate_text(data)

    return ValidatedFile(
        filename=cleaned_name,
        extension=extension,
        kind=rule.kind,
        media_type=rule.media_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        pdf_page_count=page_count,
    )


def _clean_metadata_filename(filename: str) -> str:
    """Render an untrusted filename safely inside quarantine metadata."""
    if not isinstance(filename, str):
        return "<unnamed>"
    cleaned = "".join(
        character if character.isprintable() else "\ufffd" for character in filename
    )
    return cleaned[:_MAX_FILENAME_LENGTH] or "<unnamed>"


class QuarantineStore:
    """Digest-addressed storage for rejected uploads and their JSON sidecars."""

    def __init__(self, root: str | Path = DEFAULT_QUARANTINE_STORAGE_DIR) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self._restrict(self.root, 0o700)

    def case_dir(self, case_id: str) -> Path:
        """Return the per-case quarantine directory without creating it."""
        return self.root / validate_case_id(case_id)

    def path_for(self, case_id: str, sha256: str) -> Path:
        """Return the content-addressed quarantine path for one rejected file."""
        if not _SHA256_RE.match(sha256):
            raise ValueError(f"Invalid SHA-256 digest: {sha256!r}")
        return self.case_dir(case_id) / f"{sha256}.quarantine"

    def metadata_path_for(self, case_id: str, sha256: str) -> Path:
        """Return the JSON sidecar path for one rejected file."""
        if not _SHA256_RE.match(sha256):
            raise ValueError(f"Invalid SHA-256 digest: {sha256!r}")
        return self.case_dir(case_id) / f"{sha256}.json"

    def quarantine(
        self,
        *,
        case_id: str,
        filename: str,
        data: bytes,
        reason: RejectionCode,
        detected_magic: str | None = None,
    ) -> QuarantineRecord:
        """Retain rejected bytes outside the original store and write metadata."""
        validated_case = validate_case_id(case_id)
        digest = hashlib.sha256(data).hexdigest()
        case_dir = self.case_dir(validated_case)
        case_dir.mkdir(parents=True, exist_ok=True)
        self._restrict(case_dir, 0o700)

        target = self.path_for(validated_case, digest)
        self._write_content(target, data)
        self._restrict(target, 0o400)

        quarantined_at = datetime.now(UTC)
        record = QuarantineRecord(
            quarantine_id=f"qtn_{digest[:32]}",
            case_id=validated_case,
            original_filename=_clean_metadata_filename(filename),
            sha256=digest,
            size_bytes=len(data),
            reason=reason,
            detected_magic=detected_magic,
            path=target,
            metadata_path=self.metadata_path_for(validated_case, digest),
            quarantined_at=quarantined_at,
        )
        metadata = {
            "quarantine_id": record.quarantine_id,
            "case_id": record.case_id,
            "original_filename": record.original_filename,
            "sha256": record.sha256,
            "size_bytes": record.size_bytes,
            "reason": record.reason.value,
            "detected_magic": record.detected_magic,
            "quarantined_at": record.quarantined_at.isoformat(),
        }
        self._write_metadata(record.metadata_path, metadata)
        return record

    def _write_content(self, target: Path, data: bytes) -> None:
        """Publish bytes without overwriting a different quarantined original."""
        if target.exists():
            if target.stat().st_size != len(data):
                raise RuntimeError(
                    f"Quarantine entry {target.name} does not match its digest"
                )
            return

        temp_path = target.with_name(f".tmp-{uuid4().hex}")
        try:
            with temp_path.open("wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.link(temp_path, target)
            except FileExistsError:
                return
            except OSError:
                try:
                    with target.open("xb") as handle:
                        handle.write(data)
                        handle.flush()
                        os.fsync(handle.fileno())
                except FileExistsError:
                    return
        finally:
            if temp_path.exists():
                try:
                    os.chmod(temp_path, 0o600)
                except OSError:
                    pass
                temp_path.unlink(missing_ok=True)

    def _write_metadata(self, path: Path, metadata: dict[str, object]) -> None:
        """Atomically write the JSON sidecar, replacing older metadata."""
        temp_path = path.with_name(f".tmp-{uuid4().hex}")
        try:
            with temp_path.open("w", encoding="utf-8") as handle:
                json.dump(metadata, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)
        self._restrict(path, 0o600)

    @staticmethod
    def _restrict(path: Path, mode: int) -> None:
        try:
            os.chmod(path, mode)
        except OSError:
            # Windows may not support POSIX modes; ACLs are the deployment control.
            pass


def validate_and_store(
    session: Session,
    store: FileStore,
    quarantine: QuarantineStore,
    *,
    evidence_id: str,
    filename: str,
    source: OriginalSource,
    limits: UploadLimits | None = None,
    recorded_at: datetime | None = None,
    document_created_at: datetime | None = None,
    clock_offset_note: str | None = None,
) -> tuple[EvidenceVersionRow, ValidatedFile]:
    """Validate an upload, quarantine rejections, and store accepted originals.

    The evidence row is resolved first so quarantine can be filed per case. No
    version, document, or chunk row is written until every validation gate has
    passed. Accepted bytes go through ING-001's content-addressed store, so the
    normal deduplication rules still apply.
    """
    evidence = session.get(EvidenceRow, evidence_id)
    if evidence is None:
        raise LookupError(f"Evidence {evidence_id!r} does not exist")

    active_limits = limits or DEFAULT_UPLOAD_LIMITS
    data = read_upload_limited(source, active_limits.max_bytes)

    try:
        validated = validate_upload(filename, data, limits=active_limits)
    except FileRejected as rejected:
        record = quarantine.quarantine(
            case_id=evidence.case_id,
            filename=filename,
            data=data,
            reason=rejected.code,
            detected_magic=sniff_magic(data[:_HEADER_BYTES]),
        )
        rejected.quarantine_id = record.quarantine_id
        raise

    version, _created = create_evidence_version(
        session,
        store,
        evidence_id=evidence_id,
        source=data,
        recorded_at=recorded_at,
        document_created_at=document_created_at,
        clock_offset_note=clock_offset_note,
    )
    return version, validated
