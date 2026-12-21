"""OCR fallback pipeline, TSV parsing and confidence-flag tests (ING-005)."""

from __future__ import annotations

import subprocess

import pytest

from yourguilty.case_intelligence.ingest.ocr import (
    OcrEngine,
    OcrEngineUnavailableError,
    OcrExecutionError,
    OcrResult,
    PaddleOcrEngine,
    TesseractOcrEngine,
    parse_tesseract_tsv,
    run_ocr_fallback,
    validate_ocr_language,
)
from yourguilty.case_intelligence.ingest.pdf import ParsedDocument, ParsedPage
from yourguilty.domain.enums import ExtractionStatus, SourceKind

_HIGH_CONF_TSV = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
    "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t95.0\tExhibit\n"
    "5\t1\t1\t1\t1\t2\t12\t0\t10\t10\t92.0\tP-4\n"
    "5\t1\t1\t1\t2\t1\t0\t15\t10\t10\t88.0\t21:30\n"
)

_LOW_CONF_TSV = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
    "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t42.0\tblurry\n"
    "5\t1\t1\t1\t1\t2\t12\t0\t10\t10\t38.0\tscan\n"
)


class _StubOcrEngine(OcrEngine):
    def __init__(self, responses: dict[bytes, OcrResult]) -> None:
        self._responses = responses
        self.calls = 0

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
        self.calls += 1
        return self._responses[image_bytes]


def test_parse_tesseract_tsv_high_and_low_confidence() -> None:
    high = parse_tesseract_tsv(_HIGH_CONF_TSV, engine_version="5.5.5")
    assert high.text == "Exhibit P-4\n21:30"
    assert high.confidence == pytest.approx((0.95 + 0.92 + 0.88) / 3, abs=1e-3)
    assert high.low_confidence is False
    assert high.status is ExtractionStatus.OK
    assert len(high.words) == 3

    low = parse_tesseract_tsv(_LOW_CONF_TSV, engine_version="5.5.5")
    assert low.text == "blurry scan"
    assert low.confidence == pytest.approx(0.40, abs=1e-3)
    assert low.low_confidence is True
    assert low.status is ExtractionStatus.LOW_CONFIDENCE


def test_run_ocr_fallback_processes_scanned_and_flags_low_confidence() -> None:
    parsed = ParsedDocument(
        pages=(
            ParsedPage(
                page_number=1,
                text="Clear native text layer.",
                char_count=24,
                needs_ocr=False,
            ),
            ParsedPage(page_number=2, text="", char_count=0, needs_ocr=True),
            ParsedPage(page_number=3, text="", char_count=0, needs_ocr=True),
            ParsedPage(page_number=4, text="", char_count=0, needs_ocr=True),
        ),
        parser_name="stdlib-pdf-text",
        parser_version="0.1",
    )
    engine = _StubOcrEngine(
        {
            b"img_p2": parse_tesseract_tsv(_HIGH_CONF_TSV),
            b"img_p3": parse_tesseract_tsv(_LOW_CONF_TSV),
        }
    )

    result = run_ocr_fallback(parsed, {2: b"img_p2", 3: b"img_p3"}, engine)

    assert engine.calls == 2
    assert result.ocr_page_numbers == (2, 3)
    # Page 1 native text passes through untouched.
    assert result.pages[0].source_kind is SourceKind.ORIGINAL
    assert result.pages[0].ocr_applied is False
    # Page 2 derived OK.
    assert result.pages[1].source_kind is SourceKind.DERIVED
    assert result.pages[1].status is ExtractionStatus.OK
    assert "Exhibit P-4" in result.pages[1].text
    # Page 3 low-confidence flagged.
    assert result.pages[2].low_confidence is True
    assert result.pages[2].status is ExtractionStatus.LOW_CONFIDENCE
    # Page 4 missing image marked FAILED without inventing text.
    assert result.pages[3].status is ExtractionStatus.FAILED
    assert result.pages[3].low_confidence is True
    assert result.low_confidence_pages == (3, 4)


def test_tesseract_engine_invokes_subprocess_safely(monkeypatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/tesseract")

    def _fake_run(cmd, **kwargs):
        assert cmd[0] == "/usr/bin/tesseract"
        assert "tsv" in cmd
        assert kwargs.get("shell", False) is False
        return subprocess.CompletedProcess(cmd, 0, stdout=_HIGH_CONF_TSV, stderr="")

    monkeypatch.setattr("subprocess.run", _fake_run)
    engine = TesseractOcrEngine(engine_version="5.5.5")
    res = engine.extract_text(b"fake-png-bytes", language="eng")
    assert res.text == "Exhibit P-4\n21:30"
    assert res.status is ExtractionStatus.OK


def test_tesseract_missing_binary_and_timeout(monkeypatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _: None)
    engine = TesseractOcrEngine()
    with pytest.raises(OcrEngineUnavailableError):
        engine.extract_text(b"fake-png")

    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/tesseract")

    def _timeout(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, timeout=1)

    monkeypatch.setattr("subprocess.run", _timeout)
    with pytest.raises(OcrExecutionError) as exc_info:
        engine.extract_text(b"fake-png", timeout_seconds=1.0)
    assert exc_info.value.retryable is True


@pytest.mark.parametrize("bad_lang", ["", "-c foo=bar", "eng;ls", "ENGLISH", "eng+"])
def test_validate_ocr_language_rejects_injection(bad_lang: str) -> None:
    with pytest.raises(OcrExecutionError):
        validate_ocr_language(bad_lang)


def test_paddle_engine_unavailable_raises_actionable_error() -> None:
    with pytest.raises(OcrEngineUnavailableError):
        PaddleOcrEngine().extract_text(b"fake-png")
