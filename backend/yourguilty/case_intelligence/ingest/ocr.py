"""OCR fallback pipeline with pluggable engines and confidence tracking (ING-005).

Provides the :class:`OcrEngine` interface, a subprocess-bounded
:class:`TesseractOcrEngine` (using TSV output for real per-word confidence), an
optional lazy :class:`PaddleOcrEngine` stub/adapter (model-weight licenses remain
``UNVERIFIED`` per ``docs/OPEN_SOURCE_REPOSITORIES.md``), and
:func:`run_ocr_fallback` for augmenting scanned PDF pages flagged by ING-004.

Originals are never mutated; OCR output is always marked ``derived`` with its
extractor name, version, confidence, and low-confidence flag (INV-05).
"""

from __future__ import annotations

import csv
import io
import os
import re
import shutil
import subprocess
import tempfile
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass

from yourguilty.case_intelligence.ingest.pdf import ParsedDocument, ParsedPage
from yourguilty.domain.enums import ExtractionStatus, SourceKind
from yourguilty.domain.models import Locator

DEFAULT_OCR_LANG = "eng"
DEFAULT_LOW_CONFIDENCE_THRESHOLD = 0.60
DEFAULT_OCR_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_OCR_IMAGE_BYTES = 25 * 1024 * 1024

_LANG_RE = re.compile(r"^[a-z]{3}(?:_[a-z]+)?(?:\+[a-z]{3}(?:_[a-z]+)?)*$")


class OcrError(Exception):
    """Base failure raised by OCR engines and fallback orchestration."""


class OcrEngineUnavailableError(OcrError, RuntimeError):
    """Required OCR binary or optional package is not installed."""


class OcrExecutionError(OcrError, RuntimeError):
    """OCR engine failed, timed out, or received invalid input."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        self.retryable = retryable
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class OcrWord:
    """One recognized word token and its normalized confidence (0.0..1.0)."""

    text: str
    confidence: float


@dataclass(frozen=True, slots=True)
class OcrResult:
    """Structured OCR output with normalized confidence and status flag."""

    text: str
    confidence: float
    low_confidence: bool
    status: ExtractionStatus
    engine_name: str
    engine_version: str
    language: str
    words: tuple[OcrWord, ...] = ()


@dataclass(frozen=True, slots=True)
class OcrAugmentedPage:
    """One PDF page after optional OCR fallback, preserving locator & provenance."""

    page_number: int
    text: str
    char_count: int
    ocr_applied: bool
    source_kind: SourceKind
    confidence: float | None
    low_confidence: bool
    status: ExtractionStatus
    engine_name: str | None
    engine_version: str | None

    @property
    def locator(self) -> Locator:
        return Locator(page=self.page_number)


@dataclass(frozen=True, slots=True)
class OcrFallbackDocument:
    """Document combining native text-layer pages and OCR-derived pages."""

    pages: tuple[OcrAugmentedPage, ...]
    parser_name: str
    parser_version: str

    @property
    def low_confidence_pages(self) -> tuple[int, ...]:
        return tuple(p.page_number for p in self.pages if p.low_confidence)

    @property
    def ocr_page_numbers(self) -> tuple[int, ...]:
        return tuple(p.page_number for p in self.pages if p.ocr_applied)


def validate_ocr_language(language: str) -> str:
    """Validate Tesseract-style language codes to prevent CLI argument injection."""
    if not isinstance(language, str) or not _LANG_RE.fullmatch(language):
        raise OcrExecutionError(f"Invalid OCR language code: {language!r}")
    return language


def _validate_threshold(threshold: float) -> float:
    if (
        isinstance(threshold, bool)
        or not isinstance(threshold, (int, float))
        or not 0.0 <= float(threshold) <= 1.0
    ):
        raise ValueError("low_confidence_threshold must be between 0.0 and 1.0")
    return float(threshold)


def parse_tesseract_tsv(
    tsv_text: str,
    *,
    engine_name: str = "tesseract",
    engine_version: str = "unknown",
    language: str = DEFAULT_OCR_LANG,
    low_confidence_threshold: float = DEFAULT_LOW_CONFIDENCE_THRESHOLD,
) -> OcrResult:
    """Parse Tesseract TSV output into text plus mean word confidence (0.0..1.0)."""
    threshold = _validate_threshold(low_confidence_threshold)
    reader = csv.DictReader(io.StringIO(tsv_text), delimiter="\t")
    words: list[OcrWord] = []
    lines: dict[tuple[str, str, str, str], list[str]] = {}

    for row in reader:
        raw_text = (row.get("text") or "").strip()
        if not raw_text:
            continue
        raw_conf = (row.get("conf") or "").strip()
        try:
            conf_pct = float(raw_conf)
        except ValueError:
            continue
        if conf_pct < 0.0:
            continue
        conf = max(0.0, min(1.0, conf_pct / 100.0))
        words.append(OcrWord(text=raw_text, confidence=conf))
        key = (
            row.get("page_num", "1"),
            row.get("block_num", "0"),
            row.get("par_num", "0"),
            row.get("line_num", "0"),
        )
        lines.setdefault(key, []).append(raw_text)

    text = "\n".join(" ".join(parts) for parts in lines.values())
    mean_conf = sum(w.confidence for w in words) / len(words) if words else 0.0
    low = (not words) or (mean_conf < threshold)
    status = ExtractionStatus.LOW_CONFIDENCE if low else ExtractionStatus.OK
    return OcrResult(
        text=text,
        confidence=round(mean_conf, 4),
        low_confidence=low,
        status=status,
        engine_name=engine_name,
        engine_version=engine_version,
        language=language,
        words=tuple(words),
    )


class OcrEngine(ABC):
    """Pluggable OCR backend interface (Tesseract first, PaddleOCR pluggable)."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable engine identifier for provenance."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Reported engine version string."""

    @abstractmethod
    def extract_text(
        self,
        image_bytes: bytes,
        *,
        language: str = DEFAULT_OCR_LANG,
        timeout_seconds: float = DEFAULT_OCR_TIMEOUT_SECONDS,
        low_confidence_threshold: float = DEFAULT_LOW_CONFIDENCE_THRESHOLD,
    ) -> OcrResult:
        """Run OCR over raw image bytes and return normalized confidence."""


class TesseractOcrEngine(OcrEngine):
    """Subprocess wrapper around the Tesseract CLI using TSV confidence output."""

    def __init__(
        self,
        *,
        binary: str = "tesseract",
        engine_version: str = "5.x",
        max_image_bytes: int = DEFAULT_MAX_OCR_IMAGE_BYTES,
    ) -> None:
        self._binary = binary
        self._version = engine_version
        self._max_image_bytes = max_image_bytes

    @property
    def name(self) -> str:
        return "tesseract"

    @property
    def version(self) -> str:
        return self._version

    def _resolve_binary(self) -> str:
        resolved = shutil.which(self._binary)
        if resolved is None:
            raise OcrEngineUnavailableError(
                "Tesseract OCR binary not found on PATH. Install Tesseract 5.x "
                "(Windows: UB Mannheim installer) or inject a custom OcrEngine."
            )
        return resolved

    def extract_text(
        self,
        image_bytes: bytes,
        *,
        language: str = DEFAULT_OCR_LANG,
        timeout_seconds: float = DEFAULT_OCR_TIMEOUT_SECONDS,
        low_confidence_threshold: float = DEFAULT_LOW_CONFIDENCE_THRESHOLD,
    ) -> OcrResult:
        if not isinstance(image_bytes, (bytes, bytearray)) or not image_bytes:
            raise OcrExecutionError("image_bytes must be non-empty bytes")
        if len(image_bytes) > self._max_image_bytes:
            raise OcrExecutionError("image exceeds maximum OCR byte limit")
        lang = validate_ocr_language(language)
        if timeout_seconds <= 0:
            raise OcrExecutionError("timeout_seconds must be positive")
        threshold = _validate_threshold(low_confidence_threshold)

        binary = self._resolve_binary()
        temp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".img") as tmp:
                tmp.write(image_bytes)
                temp_path = tmp.name
            proc = subprocess.run(
                [binary, temp_path, "stdout", "-l", lang, "--psm", "3", "tsv"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise OcrExecutionError("Tesseract OCR timed out", retryable=True) from exc
        except OSError as exc:
            raise OcrExecutionError(f"Failed to invoke Tesseract OCR: {exc}") from exc
        finally:
            if temp_path is not None:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

        if proc.returncode != 0:
            raise OcrExecutionError(
                f"Tesseract OCR exited with code {proc.returncode}: {proc.stderr.strip()}"
            )
        return parse_tesseract_tsv(
            proc.stdout,
            engine_name=self.name,
            engine_version=self.version,
            language=lang,
            low_confidence_threshold=threshold,
        )


class PaddleOcrEngine(OcrEngine):
    """Lazy placeholder adapter for optional PaddleOCR (weights license UNVERIFIED)."""

    def __init__(self, *, engine_version: str = "3.x") -> None:
        self._version = engine_version

    @property
    def name(self) -> str:
        return "paddleocr"

    @property
    def version(self) -> str:
        return self._version

    def extract_text(
        self,
        image_bytes: bytes,
        *,
        language: str = DEFAULT_OCR_LANG,
        timeout_seconds: float = DEFAULT_OCR_TIMEOUT_SECONDS,
        low_confidence_threshold: float = DEFAULT_LOW_CONFIDENCE_THRESHOLD,
    ) -> OcrResult:
        try:
            import paddleocr  # noqa: F401
        except ImportError as exc:
            raise OcrEngineUnavailableError(
                "PaddleOCR is not installed. Use TesseractOcrEngine for MVP or install "
                "paddleocr after reviewing model-weight licenses."
            ) from exc
        raise OcrEngineUnavailableError(
            "PaddleOCR runtime invocation is not enabled in MVP; use TesseractOcrEngine."
        )


def _passthrough_page(page: ParsedPage) -> OcrAugmentedPage:
    return OcrAugmentedPage(
        page_number=page.page_number,
        text=page.text,
        char_count=page.char_count,
        ocr_applied=False,
        source_kind=SourceKind.ORIGINAL,
        confidence=None,
        low_confidence=False,
        status=ExtractionStatus.OK,
        engine_name=None,
        engine_version=None,
    )


def run_ocr_fallback(
    parsed: ParsedDocument,
    page_images: Mapping[int, bytes],
    engine: OcrEngine,
    *,
    language: str = DEFAULT_OCR_LANG,
    low_confidence_threshold: float = DEFAULT_LOW_CONFIDENCE_THRESHOLD,
    timeout_seconds: float = DEFAULT_OCR_TIMEOUT_SECONDS,
) -> OcrFallbackDocument:
    """Apply *engine* only to pages flagged ``needs_ocr=True`` in *parsed*."""
    threshold = _validate_threshold(low_confidence_threshold)
    augmented: list[OcrAugmentedPage] = []

    for page in parsed.pages:
        if not page.needs_ocr:
            augmented.append(_passthrough_page(page))
            continue

        image_bytes = page_images.get(page.page_number)
        if not image_bytes:
            augmented.append(
                OcrAugmentedPage(
                    page_number=page.page_number,
                    text=page.text,
                    char_count=page.char_count,
                    ocr_applied=False,
                    source_kind=SourceKind.DERIVED,
                    confidence=0.0,
                    low_confidence=True,
                    status=ExtractionStatus.FAILED,
                    engine_name=engine.name,
                    engine_version=engine.version,
                )
            )
            continue

        result = engine.extract_text(
            image_bytes,
            language=language,
            timeout_seconds=timeout_seconds,
            low_confidence_threshold=threshold,
        )
        augmented.append(
            OcrAugmentedPage(
                page_number=page.page_number,
                text=result.text,
                char_count=len(result.text),
                ocr_applied=True,
                source_kind=SourceKind.DERIVED,
                confidence=result.confidence,
                low_confidence=result.low_confidence,
                status=result.status,
                engine_name=result.engine_name,
                engine_version=result.engine_version,
            )
        )

    return OcrFallbackDocument(
        pages=tuple(augmented),
        parser_name=parsed.parser_name,
        parser_version=parsed.parser_version,
    )


__all__ = [
    "DEFAULT_LOW_CONFIDENCE_THRESHOLD",
    "DEFAULT_MAX_OCR_IMAGE_BYTES",
    "DEFAULT_OCR_LANG",
    "DEFAULT_OCR_TIMEOUT_SECONDS",
    "OcrAugmentedPage",
    "OcrEngine",
    "OcrEngineUnavailableError",
    "OcrError",
    "OcrExecutionError",
    "OcrFallbackDocument",
    "OcrResult",
    "OcrWord",
    "PaddleOcrEngine",
    "TesseractOcrEngine",
    "parse_tesseract_tsv",
    "run_ocr_fallback",
    "validate_ocr_language",
]
