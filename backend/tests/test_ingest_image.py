"""Image processing tests: EXIF extraction, OCR, caption port and provenance (ING-007)."""

from __future__ import annotations

import hashlib
import struct
from datetime import UTC, datetime

import pytest

from yourguilty.case_intelligence.ingest.image import (
    CaptionError,
    StubVisionCaptioner,
    UnavailableVisionCaptioner,
    extract_exif_metadata,
    process_image_evidence,
)
from yourguilty.case_intelligence.ingest.ocr import OcrEngine, OcrResult
from yourguilty.domain.enums import AccessScopeKind, ExtractionStatus
from yourguilty.domain.models import AccessLabel


def _build_exif_jpeg(
    *,
    endian: str = "<",
    make: str = "TestCam",
    model: str = "TC-100",
    dt_original: str = "2026:12:16 21:30:00",
    offset_original: str = "+05:30",
) -> bytes:
    """Build a minimal valid JPEG containing an APP1 Exif TIFF block."""
    order = b"II" if endian == "<" else b"MM"
    # Reserve IFD0 (3 entries: Make, Model, ExifIFD) -> header(8) + 2 + 3*12 + 4 = 50
    ifd0_off = 8
    after_ifd0 = ifd0_off + 2 + 3 * 12 + 4
    make_b = make.encode("ascii") + b"\x00"
    model_b = model.encode("ascii") + b"\x00"
    make_off = after_ifd0
    model_off = make_off + len(make_b)
    exif_ifd_off = model_off + len(model_b)
    # ExifIFD has 2 entries: DateTimeOriginal, OffsetTimeOriginal
    after_exif = exif_ifd_off + 2 + 2 * 12 + 4
    dt_b = dt_original.encode("ascii") + b"\x00"
    off_b = offset_original.encode("ascii") + b"\x00"
    dt_off = after_exif
    off_off = dt_off + len(dt_b)

    def _entry(tag: int, ftype: int, count: int, val_bytes: bytes) -> bytes:
        return struct.pack(f"{endian}HHI", tag, ftype, count) + val_bytes

    def _u32(n: int) -> bytes:
        return struct.pack(f"{endian}I", n)

    ifd0 = (
        struct.pack(f"{endian}H", 3)
        + _entry(0x010F, 2, len(make_b), _u32(make_off))
        + _entry(0x0110, 2, len(model_b), _u32(model_off))
        + _entry(0x8769, 4, 1, _u32(exif_ifd_off))
        + _u32(0)
    )
    exif_ifd = (
        struct.pack(f"{endian}H", 2)
        + _entry(0x9003, 2, len(dt_b), _u32(dt_off))
        + _entry(0x9011, 2, len(off_b), _u32(off_off))
        + _u32(0)
    )
    tiff = (
        order
        + struct.pack(f"{endian}HI", 42, ifd0_off)
        + ifd0
        + make_b
        + model_b
        + exif_ifd
        + dt_b
        + off_b
    )
    payload = b"Exif\x00\x00" + tiff
    app1 = b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
    return b"\xff\xd8" + app1 + b"\xff\xd9"


class _StubOcr(OcrEngine):
    @property
    def name(self) -> str:
        return "stub-ocr"

    @property
    def version(self) -> str:
        return "1.0"

    def extract_text(
        self,
        image_bytes: bytes,
        *,
        language: str = "eng",
        timeout_seconds: float = 30.0,
        low_confidence_threshold: float = 0.60,
    ) -> OcrResult:
        return OcrResult(
            text="Exhibit P-4 badge #441",
            confidence=0.88,
            low_confidence=False,
            status=ExtractionStatus.OK,
            engine_name=self.name,
            engine_version=self.version,
            language=language,
        )


@pytest.mark.parametrize("endian", ["<", ">"])
def test_extract_exif_metadata_little_and_big_endian(endian: str) -> None:
    jpeg = _build_exif_jpeg(endian=endian)
    meta = extract_exif_metadata(jpeg)

    assert meta.make == "TestCam"
    assert meta.model == "TC-100"
    assert meta.raw_datetime == "2026:12:16 21:30:00"
    assert meta.offset_text == "+05:30"
    # 21:30+05:30 == 16:00Z
    assert meta.recorded_at == datetime(2026, 12, 16, 16, 0, tzinfo=UTC)


def test_extract_exif_handles_non_jpeg_and_corrupt_bytes() -> None:
    assert extract_exif_metadata(b"\x89PNG\r\n\x1a\n").recorded_at is None
    assert extract_exif_metadata(b"\xff\xd8\xff\xe1\x00\x04xx").recorded_at is None
    assert extract_exif_metadata(b"").recorded_at is None


def test_process_image_preserves_original_and_separates_exif_from_event_time() -> None:
    jpeg = _build_exif_jpeg()
    original_copy = bytes(jpeg)
    uploaded = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
    label = AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_pros"}),
    )

    result = process_image_evidence(
        jpeg,
        evidence_version_id="evv_img_1",
        uploaded_at=uploaded,
        source_labels=[label],
        ocr_engine=_StubOcr(),
        captioner=StubVisionCaptioner("Metal gate photographed at dusk.", confidence=0.72),
    )

    assert jpeg == original_copy
    assert result.original_sha256 == hashlib.sha256(original_copy).hexdigest()
    # EXIF stored in recorded_at; event_time stays strictly None.
    assert result.timestamps.recorded_at == datetime(2026, 12, 16, 16, 0, tzinfo=UTC)
    assert result.timestamps.event_time is None
    assert result.timestamps.uploaded_at == uploaded

    assert len(result.observations) == 2
    by_kind = {obs.kind: obs for obs in result.observations}
    assert by_kind["ocr"].text == "Exhibit P-4 badge #441"
    assert by_kind["ocr"].confidence == pytest.approx(0.88)
    assert by_kind["ocr"].label == label
    assert by_kind["ocr"].provenance.source_evidence_version_id == "evv_img_1"
    assert by_kind["caption"].text == "Metal gate photographed at dusk."
    assert by_kind["caption"].confidence == pytest.approx(0.72)
    assert by_kind["caption"].label == label


def test_unavailable_captioner_fails_explicitly() -> None:
    with pytest.raises(CaptionError):
        UnavailableVisionCaptioner().caption(b"bytes")
