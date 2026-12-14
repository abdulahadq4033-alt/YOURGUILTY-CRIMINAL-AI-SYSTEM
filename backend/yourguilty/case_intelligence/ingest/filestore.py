"""Immutable, content-addressed original-file store (ING-001).

Originals are written once under ``<root>/<case_id>/<sha256>`` and marked
read-only. Re-storing identical bytes deduplicates to the same inode rather than
appending another copy. Publication is atomic and never overwrites an existing
original: the target name is the SHA-256 of the bytes, so a collision with
different content is treated as storage corruption, not a replacement.

This module is inside ``case_intelligence/ingest`` -- one of the few layers
allowed to create evidence/version rows directly (DB-009 boundary).
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.domain.ids import make_id
from yourguilty.store.models.evidence import EvidenceRow, EvidenceVersionRow

DEFAULT_ORIGINAL_STORAGE_DIR = Path("data") / "originals"
DEFAULT_CHUNK_SIZE = 1024 * 1024

_CASE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

OriginalSource = bytes | bytearray | memoryview | BinaryIO


class OriginalStoreError(RuntimeError):
    """Base error for original-file storage failures."""


class OriginalStoreCorruption(OriginalStoreError):
    """An existing content-addressed original does not match its name."""


class DuplicateOriginalError(OriginalStoreError):
    """The same bytes already belong to a different evidence item in the case."""


@dataclass(frozen=True)
class StoredOriginal:
    """Result of storing one immutable original file."""

    case_id: str
    sha256: str
    size_bytes: int
    path: Path
    deduplicated: bool

    @property
    def file_uri(self) -> str:
        """Return a file:// URI suitable for ``evidence_versions.file_uri``."""
        return self.path.as_uri()


def validate_case_id(case_id: str) -> str:
    """Reject path separators and traversal in a case identifier."""
    if not isinstance(case_id, str) or not _CASE_ID_RE.match(case_id):
        raise ValueError(f"Invalid case id for the original store: {case_id!r}")
    return case_id


def validate_sha256(sha256: str) -> str:
    """Validate a lowercase SHA-256 digest used as a storage key."""
    if not isinstance(sha256, str) or not _SHA256_RE.match(sha256):
        raise ValueError(f"Invalid SHA-256 digest: {sha256!r}")
    return sha256


class FileStore:
    """Local content-addressed store for immutable evidence originals."""

    def __init__(
        self,
        root: str | Path = DEFAULT_ORIGINAL_STORAGE_DIR,
        *,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
    ) -> None:
        if chunk_size < 1:
            raise ValueError("chunk_size must be >= 1")
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self._chunk_size = chunk_size
        self._restrict_directory(self.root, 0o700)

    # ------------------------------------------------------------------ paths

    def case_dir(self, case_id: str) -> Path:
        """Return the per-case directory without creating it."""
        return self.root / validate_case_id(case_id)

    def path_for(self, case_id: str, sha256: str) -> Path:
        """Return the content-addressed path for one original."""
        return self.case_dir(case_id) / validate_sha256(sha256)

    def exists(self, case_id: str, sha256: str) -> bool:
        """Return whether an original with this digest is stored for the case."""
        return self.path_for(case_id, sha256).is_file()

    # ------------------------------------------------------------------ writes

    def store(self, case_id: str, source: OriginalSource) -> StoredOriginal:
        """Store bytes/stream once and return the immutable original reference."""
        validated_case = validate_case_id(case_id)
        case_dir = self.case_dir(validated_case)
        case_dir.mkdir(parents=True, exist_ok=True)
        self._restrict_directory(case_dir, 0o700)

        temp_path = case_dir / f".tmp-{uuid4().hex}"
        try:
            digest, size = self._write_temp(temp_path, source)
            target = case_dir / digest
            created = self._publish(temp_path, target)
            # Remove the temporary link before making the shared inode read-only;
            # Windows cannot unlink a read-only file.
            temp_path.unlink(missing_ok=True)
            self._restrict_file(target)
            stored_size = target.stat().st_size
            if stored_size != size:
                raise OriginalStoreCorruption(
                    f"Stored original {target} has {stored_size} bytes, expected {size}"
                )
            return StoredOriginal(
                case_id=validated_case,
                sha256=digest,
                size_bytes=size,
                path=target,
                deduplicated=not created,
            )
        finally:
            if temp_path.exists():
                try:
                    os.chmod(temp_path, 0o600)
                except OSError:
                    pass
                temp_path.unlink(missing_ok=True)

    def _write_temp(self, temp_path: Path, source: OriginalSource) -> tuple[str, int]:
        hasher = hashlib.sha256()
        size = 0
        with temp_path.open("wb") as handle:
            if isinstance(source, (bytes, bytearray, memoryview)):
                data = bytes(source)
                handle.write(data)
                hasher.update(data)
                size = len(data)
            else:
                read = getattr(source, "read", None)
                if read is None:
                    raise TypeError("source must be bytes or a binary file-like object")
                while True:
                    chunk = read(self._chunk_size)
                    if not chunk:
                        break
                    if isinstance(chunk, str):
                        raise TypeError("source must be opened in binary mode")
                    handle.write(chunk)
                    hasher.update(chunk)
                    size += len(chunk)
            handle.flush()
            os.fsync(handle.fileno())
        return hasher.hexdigest(), size

    def _publish(self, temp_path: Path, target: Path) -> bool:
        """Atomically publish without overwriting; return True when newly created."""
        try:
            os.link(temp_path, target)
            return True
        except FileExistsError:
            return False
        except OSError:
            # Filesystems without hard links: create the target exclusively and copy.
            try:
                descriptor = os.open(
                    target,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                    0o400,
                )
            except FileExistsError:
                return False
            try:
                with os.fdopen(descriptor, "wb") as destination, temp_path.open(
                    "rb"
                ) as source:
                    shutil.copyfileobj(source, destination, self._chunk_size)
            except BaseException:
                target.unlink(missing_ok=True)
                raise
            return True

    # ------------------------------------------------------------------ reads

    def read_bytes(self, case_id: str, sha256: str) -> bytes:
        """Read an original after validating its digest and existence."""
        path = self.path_for(case_id, sha256)
        return path.read_bytes()

    def open_original(self, case_id: str, sha256: str) -> BinaryIO:
        """Open an original read-only."""
        path = self.path_for(case_id, sha256)
        return path.open("rb")

    # ------------------------------------------------------------------ modes

    @staticmethod
    def _restrict_directory(path: Path, mode: int) -> None:
        try:
            os.chmod(path, mode)
        except OSError:
            # Windows may not support POSIX modes; ACLs are the deployment control.
            pass

    @staticmethod
    def _restrict_file(path: Path) -> None:
        try:
            os.chmod(path, 0o444)
        except OSError:
            pass


def create_evidence_version(
    session: Session,
    store: FileStore,
    *,
    evidence_id: str,
    source: OriginalSource,
    recorded_at: datetime | None = None,
    document_created_at: datetime | None = None,
    clock_offset_note: str | None = None,
) -> tuple[EvidenceVersionRow, bool]:
    """Store an original and create (or reuse) its immutable evidence version.

    Returns ``(version_row, created)``. Re-storing the same bytes for the same
    evidence reuses the existing row. The same bytes already attached to another
    evidence item raise :class:`DuplicateOriginalError` instead of silently
    reattributing provenance.
    """
    evidence = session.get(EvidenceRow, evidence_id)
    if evidence is None:
        raise LookupError(f"Evidence {evidence_id!r} does not exist")

    stored = store.store(evidence.case_id, source)

    existing = session.scalar(
        select(EvidenceVersionRow).where(
            EvidenceVersionRow.case_id == evidence.case_id,
            EvidenceVersionRow.sha256 == stored.sha256,
        )
    )
    if existing is not None:
        if existing.evidence_id != evidence_id:
            raise DuplicateOriginalError(
                f"SHA-256 {stored.sha256} already belongs to evidence "
                f"{existing.evidence_id!r} in case {evidence.case_id!r}"
            )
        return existing, False

    version = EvidenceVersionRow(
        id=make_id("evv_"),
        evidence_id=evidence_id,
        case_id=evidence.case_id,
        sha256=stored.sha256,
        file_uri=stored.file_uri,
        size_bytes=stored.size_bytes,
        recorded_at=recorded_at,
        document_created_at=document_created_at,
        clock_offset_note=clock_offset_note,
    )
    session.add(version)
    evidence.current_version_id = version.id
    session.flush()
    return version, True
