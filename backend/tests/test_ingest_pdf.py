"""PDF text extraction, page locators, OCR flags, and parser safety (ING-004)."""

from __future__ import annotations

import hashlib
import os
import stat
import time
import zlib
from pathlib import Path

import pytest

from tests.support.fixtures import create_test_session, load_golden_case
from yourguilty.case_intelligence.ingest.filestore import (
    FileStore,
    OriginalStoreCorruption,
    create_evidence_version,
)
from yourguilty.case_intelligence.ingest.pdf import (
    DEFAULT_PARSER_NAME,
    DEFAULT_PARSER_VERSION,
    DocumentParser,
    ParsedDocument,
    PdfParseError,
    PdfTextParser,
    PdfTimeout,
    parse_evidence_version,
    parse_pdf,
)
from yourguilty.case_intelligence.ingest.validate import UploadLimits, validate_upload
from yourguilty.domain.models import Locator


def _escape(text: str) -> bytes:
    """Escape a Latin-1 string for a PDF literal string."""
    raw = text.encode("latin-1")
    return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _show(text: str) -> bytes:
    """Return a ``Tj`` text-showing operation."""
    return b"(" + _escape(text) + b") Tj"


def _text_page(*lines: str) -> bytes:
    """Build a content stream that draws each line on its own text line."""
    operations = b"BT /F1 12 Tf 72 720 Td " + b" ".join(
        _show(line) + b" T*" for line in lines
    )
    return operations + b" ET"


def _stream_object(
    operations: bytes,
    *,
    compress: bool = False,
    predictor: bool = False,
    filter_name: bytes | None = None,
) -> bytes:
    """Wrap content bytes in a stream object with optional filters."""
    payload = operations
    if predictor:
        payload = b"".join(b"\x00" + bytes([byte]) for byte in payload)
    if compress or predictor:
        payload = zlib.compress(payload)

    header = b"<< /Length %d" % len(payload)
    if filter_name is not None:
        header += b" /Filter /" + filter_name
    elif compress or predictor:
        header += b" /Filter /FlateDecode"
    if predictor:
        header += b" /DecodeParms << /Predictor 12 /Columns 1 >>"
    header += b" >>"
    return header + b"\nstream\n" + payload + b"\nendstream"


def _serialize(objects: dict[int, bytes]) -> bytes:
    """Serialize objects without an xref; the parser scans objects directly."""
    body = b"%PDF-1.7\n"
    for number in sorted(objects):
        body += b"%d 0 obj\n" % number + objects[number] + b"\nendobj\n"
    body += b"trailer << /Root 1 0 R >>\n%%EOF\n"
    return body


def _build_pdf(
    pages: list[bytes],
    *,
    compress: bool = False,
    predictor: bool = False,
    filter_name: bytes | None = None,
    kid_indices: list[int] | None = None,
) -> bytes:
    """Build a small PDF with one content stream per page."""
    objects: dict[int, bytes] = {}
    page_numbers: list[int] = []
    for index, operations in enumerate(pages):
        page_number = 10 + 2 * index
        content_number = page_number + 1
        objects[content_number] = _stream_object(
            operations,
            compress=compress,
            predictor=predictor,
            filter_name=filter_name,
        )
        objects[page_number] = (
            b"<< /Type /Page /Parent 2 0 R /Contents %d 0 R >>" % content_number
        )
        page_numbers.append(page_number)

    order = page_numbers if kid_indices is None else [page_numbers[i] for i in kid_indices]
    kids = b" ".join(b"%d 0 R" % number for number in order)
    objects[2] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(pages), kids)
    objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    return _serialize(objects)


def _build_object_stream_pdf(
    pages: list[bytes],
    *,
    compress: bool = True,
    predictor: bool = False,
) -> bytes:
    """Build a PDF whose page tree lives inside a compressed object stream."""
    objects: dict[int, bytes] = {}
    entries: list[tuple[int, bytes]] = []
    for index, operations in enumerate(pages):
        page_number = 3 + index
        content_number = 50 + index
        objects[content_number] = _stream_object(operations, compress=compress)
        entries.append(
            (
                page_number,
                b"<< /Type /Page /Parent 2 0 R /Contents %d 0 R >>" % content_number,
            )
        )

    kids = b" ".join(b"%d 0 R" % number for number, _body in entries)
    pages_body = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(entries), kids)
    entries.insert(0, (2, pages_body))

    payload = b""
    offsets: list[tuple[int, int]] = []
    for number, body in entries:
        offsets.append((number, len(payload)))
        payload += body + b"\n"
    header = b" ".join(b"%d %010d" % (number, offset) for number, offset in offsets) + b" "
    decoded = header + payload
    if predictor:
        decoded = b"".join(b"\x00" + bytes([byte]) for byte in decoded)
    compressed = zlib.compress(decoded)

    stream_header = (
        b"<< /Type /ObjStm /N %d /First %d /Filter /FlateDecode /Length %d"
        % (len(entries), len(header), len(compressed))
    )
    if predictor:
        stream_header += b" /DecodeParms << /Predictor 12 /Columns 1 >>"
    stream_header += b" >>"
    objects[100] = stream_header + b"\nstream\n" + compressed + b"\nendstream"
    objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    return _serialize(objects)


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


def test_parser_contract_and_simple_text_pages() -> None:
    """Two text pages keep 1-based document numbers and page locators."""
    pdf = _build_pdf(
        [
            _text_page("Witness arrived at the scene at 21:00."),
            _text_page("The second page contains enough text to skip OCR."),
        ]
    )
    engine: DocumentParser = PdfTextParser()
    document: ParsedDocument = engine.parse(pdf)

    assert document.parser_name == DEFAULT_PARSER_NAME
    assert document.parser_version == DEFAULT_PARSER_VERSION
    assert "application/pdf" in engine.supported_media_types
    assert document.page_count == 2
    assert [page.page_number for page in document.pages] == [1, 2]
    assert [page.locator for page in document.pages] == [Locator(page=1), Locator(page=2)]
    assert document.pages[0].text == "Witness arrived at the scene at 21:00."
    assert document.pages[1].text == "The second page contains enough text to skip OCR."
    assert document.text == (
        "Witness arrived at the scene at 21:00.\n\n"
        "The second page contains enough text to skip OCR."
    )
    assert document.needs_ocr_pages == ()


def test_page_tree_order_is_preserved_not_object_order() -> None:
    """Page numbers follow the catalog tree, not the order objects appear in."""
    pdf = _build_pdf(
        [
            _text_page("First logical page."),
            _text_page("Second logical page."),
            _text_page("Third logical page."),
        ],
        kid_indices=[2, 0, 1],
    )
    document = parse_pdf(pdf)

    assert [page.page_number for page in document.pages] == [1, 2, 3]
    assert [page.text for page in document.pages] == [
        "Third logical page.",
        "First logical page.",
        "Second logical page.",
    ]


@pytest.mark.parametrize(("compress", "predictor"), [(True, False), (True, True)])
def test_flate_and_png_predictor_content_streams(compress: bool, predictor: bool) -> None:
    """Compressed content streams decode, including PNG predictor rows."""
    pdf = _build_pdf(
        [_text_page("Compressed text layer.")],
        compress=compress,
        predictor=predictor,
    )
    document = parse_pdf(pdf)

    assert document.page_count == 1
    assert document.pages[0].text == "Compressed text layer."
    assert document.pages[0].needs_ocr is False


def test_text_operators_escapes_and_encodings() -> None:
    """Tj/TJ/Td/T*/hex/UTF-16 strings produce readable, correctly spaced text."""
    operations = b"".join(
        [
            b"BT /F1 12 Tf 72 720 Td ",
            b"(Hello) Tj ( world) Tj 0 -14 Td (Second) Tj T* (Third) Tj ",
            b"[(Ker) -50 (ned)] TJ [(Word) -250 (gap)] TJ ",
            b"<48656C6C6F> Tj <FEFF00480069> Tj ",
            b"(Escaped \\(paren\\) \\\\ slash) Tj ",
            b"(Latin caf\xe9) Tj ET",
        ]
    )
    document = parse_pdf(_build_pdf([operations]))
    text = document.pages[0].text

    assert "Hello world" in text
    assert "Second" in text
    assert "Third" in text
    assert "KernedWord gap" in text
    assert "KernedWord" in text and "Ker ned" not in text
    assert "HelloHi" in text
    assert "Escaped (paren) \\ slash" in text
    assert "Latin café" in text


def test_quote_operators_start_new_lines() -> None:
    """``'`` and ``"`` move to the next line before showing their string."""
    operations = b'BT (One) \' (Two) \' 1 2 (Quoted) " ET'
    document = parse_pdf(_build_pdf([operations]))

    assert document.pages[0].text == "One\nTwo\nQuoted"


def test_scanned_and_near_empty_pages_are_flagged_for_ocr() -> None:
    """Empty, image-only, and very short text pages are marked for OCR."""
    pdf = _build_pdf(
        [
            b"",
            b"q 100 0 0 100 0 0 cm /Im1 Do Q",
            _text_page("12"),
        ]
    )
    document = parse_pdf(pdf)

    assert [page.text for page in document.pages] == ["", "", "12"]
    assert [page.char_count for page in document.pages] == [0, 0, 2]
    assert [page.needs_ocr for page in document.pages] == [True, True, True]
    assert document.needs_ocr_pages == (1, 2, 3)

    relaxed = parse_pdf(pdf, limits=UploadLimits(ocr_min_text_chars=2))
    assert [page.needs_ocr for page in relaxed.pages] == [True, True, False]


def test_object_streams_are_expanded_and_page_cap_is_rechecked() -> None:
    """Pages hidden in an object stream are found, so the real cap is enforced."""
    pdf = _build_object_stream_pdf(
        [
            _text_page("Object stream page one."),
            _text_page("Object stream page two."),
            _text_page("Object stream page three."),
        ]
    )

    # ING-002's byte scan cannot see pages inside the compressed object stream.
    assert (validate_upload("report.pdf", pdf).pdf_page_count or 0) < 3

    document = parse_pdf(pdf, limits=UploadLimits(max_pdf_pages=3))
    assert document.page_count == 3
    assert [page.text for page in document.pages] == [
        "Object stream page one.",
        "Object stream page two.",
        "Object stream page three.",
    ]

    with pytest.raises(PdfParseError) as raised:
        parse_pdf(pdf, limits=UploadLimits(max_pdf_pages=2))
    assert raised.value.code == "too_many_pages"


def test_object_stream_with_predictor_is_supported() -> None:
    """Object streams using the PNG predictor are still indexed."""
    pdf = _build_object_stream_pdf(
        [_text_page("Predicted object stream.")],
        predictor=True,
    )
    document = parse_pdf(pdf)

    assert document.pages[0].text == "Predicted object stream."


def test_encrypted_corrupt_and_page_less_pdfs_are_rejected() -> None:
    """The parser defensively rejects inputs that never reach a valid page tree."""
    good = _build_pdf([_text_page("Locked page.")])
    encrypted = good.replace(
        b"trailer << /Root 1 0 R >>",
        b"trailer << /Root 1 0 R /Encrypt 99 0 R >>",
    )
    with pytest.raises(PdfParseError) as raised:
        parse_pdf(encrypted)
    assert raised.value.code == "encrypted_pdf"

    with pytest.raises(PdfParseError) as raised:
        parse_pdf(good[: good.rfind(b"%%EOF")])
    assert raised.value.code == "corrupt_pdf"

    with pytest.raises(PdfParseError) as raised:
        parse_pdf(b"not a PDF at all")
    assert raised.value.code == "not_pdf"

    with pytest.raises(PdfParseError) as raised:
        parse_pdf(_build_pdf([]))
    assert raised.value.code == "no_pages"


def test_unsupported_content_filter_flags_page_instead_of_crashing() -> None:
    """A page whose text stream uses an unsupported filter is marked for OCR."""
    pdf = _build_pdf([_text_page("Hidden by LZW.")], filter_name=b"LZWDecode")
    document = parse_pdf(pdf)

    assert document.pages[0].text == ""
    assert document.pages[0].needs_ocr is True


def test_deadline_is_cooperative_and_reports_a_retryable_timeout() -> None:
    """The parser checks its deadline before doing any work."""
    pdf = _build_pdf([_text_page("Too late.")])

    with pytest.raises(PdfTimeout) as raised:
        parse_pdf(pdf, deadline=time.monotonic() - 1)
    assert raised.value.code == "timeout"
    assert raised.value.retryable is True


def test_parse_evidence_version_verifies_the_stored_digest(file_store: FileStore) -> None:
    """Parsing an evidence version reads the immutable original and checks sha256."""
    pdf = _build_pdf([_text_page("Stored evidence text.")])

    with create_test_session() as session:
        golden = load_golden_case(session)
        version, _created = create_evidence_version(
            session,
            file_store,
            evidence_id=golden.evidence("police_report"),
            source=pdf,
        )
        document = parse_evidence_version(file_store, version)
        assert document.page_count == 1
        assert document.pages[0].text == "Stored evidence text."

        path = file_store.path_for(version.case_id, version.sha256)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == version.sha256

    os.chmod(path, stat.S_IWRITE)
    path.write_bytes(pdf + b"tampered")
    with pytest.raises(OriginalStoreCorruption, match="expected"):
        parse_evidence_version(file_store, version)


def test_upload_limits_validate_the_ocr_threshold() -> None:
    """The OCR threshold is settings-backed, bounded, and usable by the parser."""
    for value in (0, -1, 10_001):
        with pytest.raises(ValueError):
            UploadLimits(ocr_min_text_chars=value)
    assert UploadLimits().ocr_min_text_chars == 20
