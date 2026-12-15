"""Baseline extraction handlers for the in-process ingestion job runner (ING-014).

Only the PDF text-layer and UTF-8 plain-text paths are implemented. OCR for
images remains blocked on ING-005/ING-007, so image jobs fail permanently with a
stable code instead of silently producing an empty document. Handlers never
commit; the job runner wraps each attempt in a SAVEPOINT.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Mapping
from typing import Any

from yourguilty.case_intelligence.ingest.chunk import persist_document
from yourguilty.case_intelligence.ingest.filestore import (
    FileStore,
    OriginalStoreCorruption,
)
from yourguilty.case_intelligence.ingest.jobs import (
    DEFAULT_TIMEOUT_SECONDS,
    IngestionJobRunner,
    JobContext,
    JobTimeout,
    PermanentJobError,
)
from yourguilty.case_intelligence.ingest.pdf import (
    DocumentParser,
    ParsedDocument,
    ParsedPage,
    PdfParseError,
    parse_evidence_version,
)
from yourguilty.case_intelligence.ingest.validate import UploadLimits
from yourguilty.domain.enums import IngestionStage

DEFAULT_EXTRACT_HANDLER_NAME = "default-extract"
DEFAULT_EXTRACT_HANDLER_VERSION = "1"
TEXT_PARSER_NAME = "stdlib-utf8-text"
TEXT_PARSER_VERSION = "0.1"


class DefaultExtractHandler:
    """Extract text from PDFs or UTF-8 text and persist the document row."""

    stage = IngestionStage.EXTRACT
    name = DEFAULT_EXTRACT_HANDLER_NAME
    version = DEFAULT_EXTRACT_HANDLER_VERSION

    def __init__(
        self,
        store: FileStore,
        *,
        limits: UploadLimits | None = None,
        parser: DocumentParser | None = None,
    ) -> None:
        self._store = store
        self._limits = limits
        self._parser = parser

    def run(self, context: JobContext) -> Mapping[str, Any] | None:
        limits = self._limits or UploadLimits()
        media_type = (
            (context.evidence.media_type or "").split(";", 1)[0].strip().lower()
        )
        if media_type == "application/pdf":
            parsed = self._parse_pdf(context, limits)
        elif media_type in {"text/plain", "text/markdown"}:
            parsed = self._parse_text(context, limits)
        elif media_type.startswith("image/"):
            raise PermanentJobError(
                "OCR extraction for image evidence is not implemented",
                code="ocr_not_implemented",
            )
        else:
            raise PermanentJobError(
                "No extractor is available for this media type",
                code="unsupported_media_type",
            )

        document = persist_document(
            context.session,
            evidence_version=context.evidence_version,
            parsed=parsed,
        )
        return {
            "page_count": document.page_count,
            "parser_name": document.parser_name,
            "parser_version": document.parser_version,
        }

    def _parse_pdf(self, context: JobContext, limits: UploadLimits) -> ParsedDocument:
        deadline = time.monotonic() + context.remaining_seconds
        try:
            return parse_evidence_version(
                self._store,
                context.evidence_version,
                parser=self._parser,
                limits=limits,
                deadline=deadline,
            )
        except PdfParseError as exc:
            if exc.retryable:
                raise JobTimeout(exc.detail, code=exc.code) from exc
            raise PermanentJobError(exc.detail, code=exc.code) from exc
        except OriginalStoreCorruption as exc:
            raise PermanentJobError(
                "Original file failed digest verification",
                code="original_corruption",
            ) from exc

    def _parse_text(self, context: JobContext, limits: UploadLimits) -> ParsedDocument:
        data = self._read_original(context)
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise PermanentJobError(
                "Text evidence is not valid UTF-8",
                code="invalid_text_encoding",
            ) from exc

        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        char_count = sum(1 for character in normalized if not character.isspace())
        page = ParsedPage(
            page_number=1,
            text=normalized,
            char_count=char_count,
            needs_ocr=char_count < limits.ocr_min_text_chars,
        )
        return ParsedDocument(
            pages=(page,),
            parser_name=TEXT_PARSER_NAME,
            parser_version=TEXT_PARSER_VERSION,
        )

    def _read_original(self, context: JobContext) -> bytes:
        version = context.evidence_version
        try:
            data = self._store.read_bytes(version.case_id, version.sha256)
        except OSError as exc:
            raise PermanentJobError(
                "Original file is unavailable",
                code="original_missing",
            ) from exc
        digest = hashlib.sha256(data).hexdigest()
        if digest != version.sha256:
            raise PermanentJobError(
                "Original file failed digest verification",
                code="original_corruption",
            )
        return data


def build_default_job_runner(
    store: FileStore,
    *,
    limits: UploadLimits | None = None,
    parser: DocumentParser | None = None,
    default_timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> IngestionJobRunner:
    """Create a runner with the baseline EXTRACT handler registered."""
    handler = DefaultExtractHandler(store, limits=limits, parser=parser)
    return IngestionJobRunner(
        [handler],
        default_timeout_seconds=default_timeout_seconds,
    )


__all__ = [
    "DEFAULT_EXTRACT_HANDLER_NAME",
    "DEFAULT_EXTRACT_HANDLER_VERSION",
    "DefaultExtractHandler",
    "TEXT_PARSER_NAME",
    "TEXT_PARSER_VERSION",
    "build_default_job_runner",
]
