"""Image processing: OCR, pure-stdlib EXIF timestamps, and caption port (ING-007).

Preserves immutable originals untouched and produces **derived**
:class:`Observation` records carrying extractor provenance, confidence, and
inherited least-permissive labels (INV-05). EXIF timestamps populate
``TimeSet.recorded_at`` and are strictly kept separate from ``TimeSet.event_time``.
"""

from __future__ import annotations

import hashlib
import re
import struct
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

from yourguilty.case_intelligence.ingest.ocr import (
    DEFAULT_LOW_CONFIDENCE_THRESHOLD,
    DEFAULT_OCR_LANG,
    DEFAULT_OCR_TIMEOUT_SECONDS,
    OcrEngine,
    OcrResult,
)
from yourguilty.case_intelligence.provenance.observations import (
    build_observation_provenance,
    create_observation,
)
from yourguilty.domain.enums import ProvenanceProducer
from yourguilty.domain.models import AccessLabel, Locator, Observation, TimeSet

# JPEG / TIFF / EXIF constants
_JPEG_SOI = b"\xff\xd8"
_JPEG_APP1 = 0xE1
_EXIF_HEADER = b"Exif\x00\x00"
_TAG_MAKE = 0x010F
_TAG_MODEL = 0x0110
_TAG_ORIENTATION = 0x0112
_TAG_DATETIME = 0x0132
_TAG_EXIF_IFD = 0x8769
_TAG_DATETIME_ORIGINAL = 0x9003
_TAG_DATETIME_DIGITIZED = 0x9004
_TAG_OFFSET_ORIGINAL = 0x9011

_EXIF_DT_RE = re.compile(
    r"^(?P<y>\d{4}):(?P<m>\d{2}):(?P<d>\d{2}) (?P<H>\d{2}):(?P<M>\d{2}):(?P<S>\d{2})$"
)
_EXIF_OFFSET_RE = re.compile(r"^(?P<sign>[+-])(?P<H>\d{2}):(?P<M>\d{2})$")
_MAX_IFD_ENTRIES = 512


class CaptionError(RuntimeError):
    """Raised when a vision captioner is unavailable or fails."""


@dataclass(frozen=True, slots=True)
class ExifMetadata:
    """Safe subset of EXIF metadata extracted without external dependencies."""

    recorded_at: datetime | None = None
    make: str | None = None
    model: str | None = None
    orientation: int | None = None
    raw_datetime: str | None = None
    offset_text: str | None = None


@dataclass(frozen=True, slots=True)
class CaptionResult:
    """Structured caption output from a VisionCaptioner implementation."""

    text: str
    confidence: float | None
    model_name: str
    model_version: str


@dataclass(frozen=True, slots=True)
class ImageProcessingResult:
    """Derived observations and separate time metadata for one image version."""

    evidence_version_id: str
    original_sha256: str
    exif: ExifMetadata
    timestamps: TimeSet
    ocr_result: OcrResult | None
    caption_result: CaptionResult | None
    observations: tuple[Observation, ...]


class VisionCaptioner(ABC):
    """Pluggable image-captioning port (stub or optional provider-backed VLM)."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Stable caption model identifier for provenance."""

    @property
    @abstractmethod
    def model_version(self) -> str:
        """Model version or snapshot identifier."""

    @abstractmethod
    def caption(
        self,
        image_bytes: bytes,
        *,
        prompt: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> CaptionResult:
        """Generate a derived caption with extractor confidence."""


class StubVisionCaptioner(VisionCaptioner):
    """Deterministic offline captioner stub for tests and non-VLM environments."""

    def __init__(
        self,
        text: str = "Image content pending vision-model captioning.",
        *,
        confidence: float | None = 0.0,
        model_name: str = "stub-vision-captioner",
        model_version: str = "1.0",
    ) -> None:
        self._text = text
        self._confidence = confidence
        self._model_name = model_name
        self._model_version = model_version

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def model_version(self) -> str:
        return self._model_version

    def caption(
        self,
        image_bytes: bytes,
        *,
        prompt: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> CaptionResult:
        if not image_bytes:
            raise CaptionError("image_bytes must not be empty")
        return CaptionResult(
            text=self._text,
            confidence=self._confidence,
            model_name=self._model_name,
            model_version=self._model_version,
        )


class UnavailableVisionCaptioner(VisionCaptioner):
    """Fail-closed placeholder when no vision provider is configured."""

    @property
    def model_name(self) -> str:
        return "unconfigured-vision-captioner"

    @property
    def model_version(self) -> str:
        return "0.0"

    def caption(
        self,
        image_bytes: bytes,
        *,
        prompt: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> CaptionResult:
        raise CaptionError("No vision captioner provider is configured.")


def _parse_exif_datetime(raw: str | None, offset_text: str | None) -> datetime | None:
    if not raw:
        return None
    match = _EXIF_DT_RE.fullmatch(raw.strip())
    if match is None:
        return None
    tz = UTC
    if offset_text:
        off_match = _EXIF_OFFSET_RE.fullmatch(offset_text.strip())
        if off_match is not None:
            sign = 1 if off_match.group("sign") == "+" else -1
            delta = timedelta(
                hours=int(off_match.group("H")),
                minutes=int(off_match.group("M")),
            )
            tz = timezone(sign * delta)
    try:
        dt = datetime(
            int(match.group("y")),
            int(match.group("m")),
            int(match.group("d")),
            int(match.group("H")),
            int(match.group("M")),
            int(match.group("S")),
            tzinfo=tz,
        )
    except ValueError:
        return None
    return dt.astimezone(UTC)


def _read_ascii(tiff: bytes, count: int, value_bytes: bytes, endian: str) -> str | None:
    if count <= 0:
        return None
    if count <= 4:
        raw = value_bytes[:count]
    else:
        offset = struct.unpack(f"{endian}I", value_bytes)[0]
        if offset + count > len(tiff):
            return None
        raw = tiff[offset : offset + count]
    text = raw.split(b"\x00", 1)[0].decode("ascii", errors="ignore").strip()
    return text or None


def _read_ifd(tiff: bytes, offset: int, endian: str) -> dict[int, tuple[int, int, bytes]]:
    if offset < 0 or offset + 2 > len(tiff):
        return {}
    entry_count = struct.unpack(f"{endian}H", tiff[offset : offset + 2])[0]
    if entry_count > _MAX_IFD_ENTRIES:
        return {}
    entries: dict[int, tuple[int, int, bytes]] = {}
    pos = offset + 2
    for _ in range(entry_count):
        if pos + 12 > len(tiff):
            break
        tag, field_type, count = struct.unpack(f"{endian}HHI", tiff[pos : pos + 8])
        value_bytes = tiff[pos + 8 : pos + 12]
        entries[tag] = (field_type, count, value_bytes)
        pos += 12
    return entries


def extract_exif_metadata(image_bytes: bytes) -> ExifMetadata:
    """Safely extract EXIF timestamps and camera info from JPEG bytes (no Pillow)."""
    if not isinstance(image_bytes, (bytes, bytearray)) or not image_bytes.startswith(_JPEG_SOI):
        return ExifMetadata()

    data = bytes(image_bytes)
    pos = 2
    tiff: bytes | None = None
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            break
        marker = data[pos + 1]
        pos += 2
        if marker in (0xD9, 0xDA):  # EOI or SOS
            break
        if marker == 0xD8 or 0xD0 <= marker <= 0xD7:
            continue
        if pos + 2 > len(data):
            break
        seg_len = struct.unpack(">H", data[pos : pos + 2])[0]
        if seg_len < 2 or pos + seg_len > len(data):
            break
        payload = data[pos + 2 : pos + seg_len]
        if marker == _JPEG_APP1 and payload.startswith(_EXIF_HEADER):
            tiff = payload[len(_EXIF_HEADER) :]
            break
        pos += seg_len

    if tiff is None or len(tiff) < 8:
        return ExifMetadata()

    order = tiff[:2]
    if order == b"II":
        endian = "<"
    elif order == b"MM":
        endian = ">"
    else:
        return ExifMetadata()

    magic = struct.unpack(f"{endian}H", tiff[2:4])[0]
    if magic != 42:
        return ExifMetadata()
    ifd0_offset = struct.unpack(f"{endian}I", tiff[4:8])[0]
    ifd0 = _read_ifd(tiff, ifd0_offset, endian)
    if not ifd0:
        return ExifMetadata()

    make = None
    if _TAG_MAKE in ifd0 and ifd0[_TAG_MAKE][0] == 2:
        make = _read_ascii(tiff, ifd0[_TAG_MAKE][1], ifd0[_TAG_MAKE][2], endian)
    model = None
    if _TAG_MODEL in ifd0 and ifd0[_TAG_MODEL][0] == 2:
        model = _read_ascii(tiff, ifd0[_TAG_MODEL][1], ifd0[_TAG_MODEL][2], endian)
    orientation = None
    if _TAG_ORIENTATION in ifd0 and ifd0[_TAG_ORIENTATION][0] == 3:
        orientation = struct.unpack(f"{endian}H", ifd0[_TAG_ORIENTATION][2][:2])[0]

    raw_dt = None
    offset_text = None
    if _TAG_EXIF_IFD in ifd0:
        sub_offset = struct.unpack(f"{endian}I", ifd0[_TAG_EXIF_IFD][2])[0]
        exif_ifd = _read_ifd(tiff, sub_offset, endian)
        for tag in (_TAG_DATETIME_ORIGINAL, _TAG_DATETIME_DIGITIZED):
            if tag in exif_ifd and exif_ifd[tag][0] == 2:
                raw_dt = _read_ascii(tiff, exif_ifd[tag][1], exif_ifd[tag][2], endian)
                if raw_dt:
                    break
        if _TAG_OFFSET_ORIGINAL in exif_ifd and exif_ifd[_TAG_OFFSET_ORIGINAL][0] == 2:
            offset_text = _read_ascii(
                tiff,
                exif_ifd[_TAG_OFFSET_ORIGINAL][1],
                exif_ifd[_TAG_OFFSET_ORIGINAL][2],
                endian,
            )

    if raw_dt is None and _TAG_DATETIME in ifd0 and ifd0[_TAG_DATETIME][0] == 2:
        raw_dt = _read_ascii(tiff, ifd0[_TAG_DATETIME][1], ifd0[_TAG_DATETIME][2], endian)

    recorded_at = _parse_exif_datetime(raw_dt, offset_text)
    return ExifMetadata(
        recorded_at=recorded_at,
        make=make,
        model=model,
        orientation=orientation,
        raw_datetime=raw_dt,
        offset_text=offset_text,
    )


def process_image_evidence(
    image_bytes: bytes,
    *,
    evidence_version_id: str,
    uploaded_at: datetime,
    source_labels: Sequence[AccessLabel | Mapping[str, Any]],
    ocr_engine: OcrEngine | None = None,
    captioner: VisionCaptioner | None = None,
    ocr_language: str = DEFAULT_OCR_LANG,
    low_confidence_threshold: float = DEFAULT_LOW_CONFIDENCE_THRESHOLD,
    timeout_seconds: float = DEFAULT_OCR_TIMEOUT_SECONDS,
    extracted_ts: datetime | None = None,
) -> ImageProcessingResult:
    """Extract EXIF, optional OCR, and optional caption as derived observations.

    Original bytes are never modified; EXIF populates ``TimeSet.recorded_at``
    and leaves ``TimeSet.event_time`` unset so camera metadata is never
    conflated with the true event time.
    """
    if not isinstance(image_bytes, (bytes, bytearray)) or not image_bytes:
        raise ValueError("image_bytes must be non-empty bytes")
    if uploaded_at.tzinfo is None or uploaded_at.utcoffset() is None:
        raise ValueError("uploaded_at must be timezone-aware")

    raw = bytes(image_bytes)
    sha256 = hashlib.sha256(raw).hexdigest()
    exif = extract_exif_metadata(raw)
    timestamps = TimeSet(
        uploaded_at=uploaded_at.astimezone(UTC),
        recorded_at=exif.recorded_at,
        event_time=None,
    )
    now_ts = (extracted_ts or datetime.now(UTC)).astimezone(UTC)
    observations: list[Observation] = []

    ocr_result: OcrResult | None = None
    if ocr_engine is not None:
        ocr_result = ocr_engine.extract_text(
            raw,
            language=ocr_language,
            timeout_seconds=timeout_seconds,
            low_confidence_threshold=low_confidence_threshold,
        )
        if ocr_result.text.strip():
            prov = build_observation_provenance(
                source_evidence_version_id=evidence_version_id,
                produced_by=ProvenanceProducer.EXTRACTOR,
                tool=ocr_result.engine_name,
                tool_version=ocr_result.engine_version,
                locator=Locator(frame_ts=0.0),
                created_at=now_ts,
            )
            observations.append(
                create_observation(
                    evidence_version_id=evidence_version_id,
                    kind="ocr",
                    text=ocr_result.text,
                    locator=Locator(frame_ts=0.0),
                    source_labels=source_labels,
                    provenance=prov,
                    confidence=ocr_result.confidence,
                    extracted_ts=now_ts,
                )
            )

    caption_result: CaptionResult | None = None
    if captioner is not None:
        caption_result = captioner.caption(raw, timeout_seconds=timeout_seconds)
        if caption_result.text.strip():
            prov = build_observation_provenance(
                source_evidence_version_id=evidence_version_id,
                produced_by=ProvenanceProducer.EXTRACTOR,
                tool=caption_result.model_name,
                tool_version=caption_result.model_version,
                model=caption_result.model_name,
                locator=Locator(frame_ts=0.0),
                created_at=now_ts,
            )
            observations.append(
                create_observation(
                    evidence_version_id=evidence_version_id,
                    kind="caption",
                    text=caption_result.text,
                    locator=Locator(frame_ts=0.0),
                    source_labels=source_labels,
                    provenance=prov,
                    confidence=caption_result.confidence,
                    extracted_ts=now_ts,
                )
            )

    return ImageProcessingResult(
        evidence_version_id=evidence_version_id,
        original_sha256=sha256,
        exif=exif,
        timestamps=timestamps,
        ocr_result=ocr_result,
        caption_result=caption_result,
        observations=tuple(observations),
    )


__all__ = [
    "CaptionError",
    "CaptionResult",
    "ExifMetadata",
    "ImageProcessingResult",
    "StubVisionCaptioner",
    "UnavailableVisionCaptioner",
    "VisionCaptioner",
    "extract_exif_metadata",
    "process_image_evidence",
]
