"""PDF text-layer extraction with page locators (ING-004).

ADR-020 (PyMuPDF vs alternatives) is still ``UNDER EVALUATION``, so this module
defines the stable :class:`DocumentParser` interface and ships a dependency-free
baseline implementation. It is intentionally conservative and bounded:

- Follows the page tree so page numbers are document order, not object order.
- Decodes uncompressed, FlateDecode, ASCIIHexDecode, and ASCII85Decode content
  streams, including PNG predictors and page objects kept in object streams.
- Interprets the text operators ``Tj``, ``TJ``, ``'``, ``"``, ``Td``/``TD``,
  ``Tm``, and ``T*`` and preserves a readable line structure per page.
- Flags pages whose extractable text is below ``OCR_MIN_TEXT_CHARS`` so ING-005
  can run OCR; an image-only page is therefore flagged rather than silently lost.
- Re-checks the real page count after parsing (ING-002 counts bytes and can
  under-count pages hidden inside compressed object streams).

Known baseline limits, documented rather than hidden: Type0/CID fonts and
``/ToUnicode`` CMaps are not decoded (simple Latin-1 and UTF-16BE strings are);
text inside Form XObjects is not traversed; the deadline is cooperative, though
decompression is bounded by a hard output cap. ADR-020 will replace this parser
with a full engine behind the same interface.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
import time
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

from yourguilty.case_intelligence.ingest.filestore import (
    FileStore,
    OriginalStoreCorruption,
)
from yourguilty.case_intelligence.ingest.validate import DEFAULT_UPLOAD_LIMITS, UploadLimits
from yourguilty.domain.models import Locator
from yourguilty.store.models.evidence import EvidenceVersionRow

DEFAULT_PARSER_NAME = "stdlib-pdf-text"
DEFAULT_PARSER_VERSION = "0.1"

_MAX_DECOMPRESSED_BYTES = 64 * 1024 * 1024
_MAX_TOTAL_DECOMPRESSED_BYTES = 128 * 1024 * 1024
_MAX_OBJECTS = 200_000
_MAX_OBJECT_DICT_BYTES = 64 * 1024
_MAX_PAGE_TREE_DEPTH = 64
_MAX_TJ_GAP = -180.0

_OBJ_RE = re.compile(rb"(?<![0-9])(\d{1,10})\s+(\d{1,5})\s+obj\b")
_STREAM_RE = re.compile(rb"(?<![A-Za-z])stream(?:\r\n|\r|\n)")
_ENCRYPT_RE = re.compile(rb"/Encrypt\b")
_TYPE_RE = re.compile(rb"/Type\s*/([A-Za-z0-9]+)")
_REF_RE = re.compile(rb"(\d+)\s+(\d+)\s+R")
_OBJSTM_PAIR_RE = re.compile(rb"(\d+)\s+(\d+)")
_NUMBER_RE = re.compile(rb"[+-]?(?:\d+\.\d*|\.\d+|\d+)")
_INDIRECT_LENGTH_RE = re.compile(rb"/Length\s+(\d+)\s+(\d+)\s+R")
_DIRECT_LENGTH_RE = re.compile(rb"/Length\s+(\d+)(?!\s+\d+\s+R)")
_FILTER_RE = re.compile(rb"/Filter\s*(\[[^\]]*\]|/[A-Za-z0-9]+)")
_FILTER_NAME_RE = re.compile(rb"/([A-Za-z0-9]+)")

_WHITESPACE = b" \t\r\n\f\x00"
_DELIMITERS = b"()<>[]{}/%"
_ESCAPES = {
    ord("n"): 0x0A,
    ord("r"): 0x0D,
    ord("t"): 0x09,
    ord("b"): 0x08,
    ord("f"): 0x0C,
    ord("("): 0x28,
    ord(")"): 0x29,
    ord("\\"): 0x5C,
}


class PdfParseError(ValueError):
    """A structurally invalid, unsupported, or unsafe PDF input."""

    def __init__(self, code: str, detail: str = "", *, retryable: bool = False) -> None:
        self.code = code
        self.detail = detail
        self.retryable = retryable
        super().__init__(detail or code)


class PdfTimeout(PdfParseError):
    """The parser exceeded its cooperative deadline."""

    def __init__(self, detail: str = "PDF parsing exceeded its deadline") -> None:
        super().__init__("timeout", detail, retryable=True)


@dataclass(frozen=True)
class ParsedPage:
    """One page of extracted text with its 1-based document locator."""

    page_number: int
    text: str
    char_count: int
    needs_ocr: bool

    @property
    def locator(self) -> Locator:
        """Return the domain locator used by chunks and citations."""
        return Locator(page=self.page_number)


@dataclass(frozen=True)
class ParsedDocument:
    """Parsed text for one evidence version, page-addressable and OCR-aware."""

    pages: tuple[ParsedPage, ...]
    parser_name: str
    parser_version: str

    @property
    def page_count(self) -> int:
        """Return the number of pages actually parsed."""
        return len(self.pages)

    @property
    def needs_ocr_pages(self) -> tuple[int, ...]:
        """Return page numbers whose text layer is too thin to trust."""
        return tuple(page.page_number for page in self.pages if page.needs_ocr)

    @property
    def text(self) -> str:
        """Return all page text joined with blank lines for simple consumers."""
        return "\n\n".join(page.text for page in self.pages if page.text)


class DocumentParser(Protocol):
    """Swappable parser contract (RAG_COMPONENT_MIGRATION.md)."""

    name: str
    version: str
    supported_media_types: frozenset[str]

    def parse(
        self,
        data: bytes,
        *,
        limits: UploadLimits | None = None,
        deadline: float | None = None,
    ) -> ParsedDocument:
        """Parse bytes into page-addressable text or raise ``PdfParseError``."""
        ...


@dataclass
class _PdfObject:
    """One indirect object, optionally carrying a decoded-on-demand stream."""

    number: int
    generation: int
    header: bytes
    stream: bytes | None
    stream_start: int | None = None
    length_ref: tuple[int, int] | None = None


@dataclass(frozen=True)
class _PageSource:
    """A page object and the content streams that belong to it."""

    object_number: int
    content_refs: tuple[tuple[int, int], ...]


def _check_deadline(deadline: float | None) -> None:
    """Raise when the cooperative deadline has passed."""
    if deadline is not None and time.monotonic() > deadline:
        raise PdfTimeout


class _DecodeBudget:
    """Bound the total bytes decoded from one input document."""

    def __init__(self, limit: int = _MAX_TOTAL_DECOMPRESSED_BYTES) -> None:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        self._remaining = limit

    def consume(self, size: int) -> None:
        """Charge decoded bytes and fail once the document budget is exhausted."""
        self._remaining -= max(0, size)
        if self._remaining < 0:
            raise PdfParseError(
                "decompression_limit",
                "Decoded content exceeds the per-document limit",
            )


def _parse_int(data: bytes) -> int | None:
    """Parse a leading PDF integer, returning ``None`` for non-integers."""
    match = _NUMBER_RE.match(data.lstrip())
    if match is None:
        return None
    raw = match.group(0)
    try:
        return int(raw)
    except ValueError:
        return None


def _dict_type(header: bytes) -> bytes | None:
    """Return the value of a leading ``/Type`` entry."""
    match = _TYPE_RE.search(header)
    return match.group(1) if match is not None else None


def _refs_after(header: bytes, key: bytes) -> tuple[tuple[int, int], ...]:
    """Return every indirect reference following ``/key`` (scalar or array)."""
    pattern = rb"/" + re.escape(key) + rb"\s*(\[[^\]]*\]|\d+\s+\d+\s+R)"
    match = re.search(pattern, header, re.DOTALL)
    if match is None:
        return ()
    return tuple(
        (int(number), int(generation))
        for number, generation in _REF_RE.findall(match.group(1))
    )


def _stream_length(header: bytes) -> tuple[int | None, tuple[int, int] | None]:
    """Return a direct stream length or the reference that holds it."""
    indirect = _INDIRECT_LENGTH_RE.search(header)
    if indirect is not None:
        return None, (int(indirect.group(1)), int(indirect.group(2)))
    direct = _DIRECT_LENGTH_RE.search(header)
    if direct is None:
        return None, None
    return int(direct.group(1)), None


def _find_objects(data: bytes, deadline: float | None) -> dict[int, _PdfObject]:
    """Scan indirect objects without re-reading inside stream payloads."""
    objects: dict[int, _PdfObject] = {}
    position = 0
    scanned = 0
    while True:
        match = _OBJ_RE.search(data, position)
        if match is None:
            break
        scanned += 1
        if scanned > _MAX_OBJECTS:
            raise PdfParseError("too_many_objects", "PDF contains too many indirect objects")
        if scanned % 256 == 0:
            _check_deadline(deadline)

        number = int(match.group(1))
        generation = int(match.group(2))
        body_start = match.end()
        stream_match = _STREAM_RE.search(
            data,
            body_start,
            min(len(data), body_start + _MAX_OBJECT_DICT_BYTES),
        )
        endobj_index = data.find(b"endobj", body_start)
        if stream_match is not None and (
            endobj_index == -1 or stream_match.start() < endobj_index
        ):
            header = data[body_start : stream_match.start()].rstrip()
            stream_start = stream_match.end()
            length, length_ref = _stream_length(header)
            if length is not None:
                stream_end = min(len(data), stream_start + max(0, length))
                stream = data[stream_start:stream_end]
                endstream_index = data.find(b"endstream", stream_end)
            else:
                endstream_index = data.find(b"endstream", stream_start)
                if endstream_index == -1:
                    raise PdfParseError("corrupt_pdf", "Unterminated stream")
                stream = data[stream_start:endstream_index].rstrip(b"\r\n")
            endobj_index = data.find(
                b"endobj",
                max(endstream_index, stream_end) if endstream_index != -1 else stream_end,
            )
            if endobj_index == -1:
                endobj_index = len(data)
            objects[number] = _PdfObject(
                number=number,
                generation=generation,
                header=header,
                stream=stream,
                stream_start=stream_start,
                length_ref=length_ref,
            )
            position = endobj_index + len(b"endobj")
        else:
            if endobj_index == -1:
                break
            objects[number] = _PdfObject(
                number=number,
                generation=generation,
                header=data[body_start:endobj_index].strip(),
                stream=None,
            )
            position = endobj_index + len(b"endobj")

    if not objects:
        raise PdfParseError("corrupt_pdf", "No indirect objects found")
    return objects


def _resolve_indirect_lengths(objects: dict[int, _PdfObject], data: bytes) -> None:
    """Apply lengths held in a separate integer object to already-scanned streams."""
    for pdf_object in objects.values():
        if pdf_object.length_ref is None or pdf_object.stream_start is None:
            continue
        length_object = objects.get(pdf_object.length_ref[0])
        if length_object is None:
            continue
        length = _parse_int(length_object.header)
        if length is None or length < 0:
            continue
        end = pdf_object.stream_start + length
        if end <= len(data):
            pdf_object.stream = data[pdf_object.stream_start:end]
            pdf_object.length_ref = None


def _inflate(data: bytes) -> bytes:
    """Decompress zlib data with a hard output cap to stop decompression bombs."""
    decompressor = zlib.decompressobj()
    try:
        output = decompressor.decompress(data, _MAX_DECOMPRESSED_BYTES + 1)
    except zlib.error as exc:
        raise PdfParseError("corrupt_pdf", "Invalid Flate stream") from exc
    if len(output) > _MAX_DECOMPRESSED_BYTES or decompressor.unconsumed_tail:
        raise PdfParseError("decompression_limit", "Flate stream exceeds the output cap")
    if not decompressor.eof:
        raise PdfParseError("corrupt_pdf", "Truncated Flate stream")
    return output


def _ascii_hex_decode(data: bytes) -> bytes:
    """Decode an ASCIIHex stream, padding an odd final nibble as PDF requires."""
    cleaned = re.sub(rb"\s+", b"", data).rstrip(b">")
    if len(cleaned) % 2:
        cleaned += b"0"
    try:
        output = binascii.unhexlify(cleaned)
    except (binascii.Error, ValueError) as exc:
        raise PdfParseError("corrupt_pdf", "Invalid ASCIIHex stream") from exc
    if len(output) > _MAX_DECOMPRESSED_BYTES:
        raise PdfParseError("decompression_limit", "ASCIIHex stream exceeds the output cap")
    return output


def _ascii85_decode(data: bytes) -> bytes:
    """Decode an ASCII85 stream, tolerating the usual ``<~``/``~>`` wrapper."""
    cleaned = re.sub(rb"\s+", b"", data)
    if cleaned.startswith(b"<~"):
        cleaned = cleaned[2:]
    if cleaned.endswith(b"~>"):
        cleaned = cleaned[:-2]
    try:
        output = base64.a85decode(cleaned, ignorechars=b" \t\n\r\v")
    except (ValueError, binascii.Error) as exc:
        raise PdfParseError("corrupt_pdf", "Invalid ASCII85 stream") from exc
    if len(output) > _MAX_DECOMPRESSED_BYTES:
        raise PdfParseError("decompression_limit", "ASCII85 stream exceeds the output cap")
    return output


def _paeth_predictor(left: int, above: int, upper_left: int) -> int:
    """Return the PNG Paeth predictor byte."""
    estimate = left + above - upper_left
    distance_left = abs(estimate - left)
    distance_above = abs(estimate - above)
    distance_upper_left = abs(estimate - upper_left)
    if distance_left <= distance_above and distance_left <= distance_upper_left:
        return left
    if distance_above <= distance_upper_left:
        return above
    return upper_left


def _png_unpredict(data: bytes, columns: int, colors: int, bits_per_component: int) -> bytes:
    """Reverse a PNG row predictor (Predictor >= 10)."""
    bytes_per_pixel = max(1, (colors * bits_per_component + 7) // 8)
    row_length = (columns * colors * bits_per_component + 7) // 8
    if row_length < 1:
        raise PdfParseError("corrupt_pdf", "Invalid predictor row width")

    output = bytearray()
    previous = bytearray(row_length)
    position = 0
    while position < len(data):
        if position + 1 + row_length > len(data):
            raise PdfParseError("corrupt_pdf", "Truncated predictor row")
        filter_type = data[position]
        row = bytearray(data[position + 1 : position + 1 + row_length])
        position += 1 + row_length
        for index in range(row_length):
            left = row[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
            above = previous[index]
            upper_left = previous[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
            if filter_type == 1:
                row[index] = (row[index] + left) & 0xFF
            elif filter_type == 2:
                row[index] = (row[index] + above) & 0xFF
            elif filter_type == 3:
                row[index] = (row[index] + ((left + above) // 2)) & 0xFF
            elif filter_type == 4:
                row[index] = (row[index] + _paeth_predictor(left, above, upper_left)) & 0xFF
            elif filter_type != 0:
                raise PdfParseError("corrupt_pdf", f"Unknown PNG predictor {filter_type}")
        output.extend(row)
        previous = row
        if len(output) > _MAX_DECOMPRESSED_BYTES:
            raise PdfParseError("decompression_limit", "Predictor output exceeds the cap")
    return bytes(output)


def _filters(header: bytes) -> tuple[bytes, ...]:
    """Return the filter chain declared in a stream dictionary."""
    match = _FILTER_RE.search(header)
    if match is None:
        return ()
    return tuple(_FILTER_NAME_RE.findall(match.group(1)))


def _predictor(header: bytes) -> tuple[int, int, int, int] | None:
    """Return PNG predictor parameters when ``/DecodeParms`` declares one."""
    match = re.search(rb"/Predictor\s+(\d+)", header)
    if match is None:
        return None
    predictor = int(match.group(1))
    if predictor < 10:
        # TIFF predictor 2 is a different algorithm; defer it to the full engine.
        return None

    def parameter(name: bytes, default: int) -> int:
        found = re.search(rb"/" + name + rb"\s+(\d+)", header)
        return int(found.group(1)) if found is not None else default

    return (
        predictor,
        parameter(b"Columns", 1),
        parameter(b"Colors", 1),
        parameter(b"BitsPerComponent", 8),
    )


def _decode_stream(
    pdf_object: _PdfObject,
    deadline: float | None,
    *,
    strict: bool,
) -> bytes | None:
    """Apply the declared filter chain; ``None`` means unsupported for content."""
    if pdf_object.stream is None:
        return None

    data = pdf_object.stream
    filters = _filters(pdf_object.header)
    for name in filters:
        _check_deadline(deadline)
        if name == b"FlateDecode":
            data = _inflate(data)
        elif name == b"ASCIIHexDecode":
            data = _ascii_hex_decode(data)
        elif name == b"ASCII85Decode":
            data = _ascii85_decode(data)
        else:
            if strict:
                raise PdfParseError(
                    "unsupported_filter",
                    f"Unsupported stream filter {name.decode('ascii', 'replace')}",
                )
            return None

    predictor = _predictor(pdf_object.header)
    if predictor is not None and b"FlateDecode" in filters:
        _predictor_value, columns, colors, bits = predictor
        data = _png_unpredict(data, columns, colors, bits)
    return data


def _expand_object_streams(
    objects: dict[int, _PdfObject],
    deadline: float | None,
    budget: _DecodeBudget,
) -> None:
    """Index objects that a PDF keeps inside compressed ``/ObjStm`` streams."""
    for pdf_object in list(objects.values()):
        if pdf_object.stream is None or _dict_type(pdf_object.header) != b"ObjStm":
            continue
        decoded = _decode_stream(pdf_object, deadline, strict=True)
        if decoded is None:
            continue
        budget.consume(len(decoded))
        header_match = re.search(rb"/N\s+(\d+)", pdf_object.header)
        first_match = re.search(rb"/First\s+(\d+)", pdf_object.header)
        if header_match is None or first_match is None:
            raise PdfParseError("corrupt_pdf", "Object stream lacks /N or /First")
        count = int(header_match.group(1))
        first = int(first_match.group(1))
        if first < 0 or first > len(decoded):
            raise PdfParseError("corrupt_pdf", "Object stream /First is out of range")

        pairs = _OBJSTM_PAIR_RE.findall(decoded[:first])
        if len(pairs) < count:
            raise PdfParseError("corrupt_pdf", "Object stream header is truncated")
        entries = [(int(number), int(offset)) for number, offset in pairs[:count]]
        for index, (number, offset) in enumerate(entries):
            start = first + offset
            end = first + entries[index + 1][1] if index + 1 < len(entries) else len(decoded)
            if not 0 <= start < end <= len(decoded):
                raise PdfParseError("corrupt_pdf", "Object stream entry is out of range")
            objects.setdefault(
                number,
                _PdfObject(
                    number=number,
                    generation=0,
                    header=decoded[start:end].strip(),
                    stream=None,
                ),
            )


def _collect_pages(
    objects: dict[int, _PdfObject],
    *,
    max_pages: int,
) -> tuple[_PageSource, ...]:
    """Walk the catalog page tree, preserving document page order."""
    catalog = next(
        (
            pdf_object
            for pdf_object in objects.values()
            if _dict_type(pdf_object.header) == b"Catalog"
        ),
        None,
    )
    pages: list[_PageSource] = []
    visited: set[int] = set()

    def append_page(number: int) -> None:
        if len(pages) >= max_pages:
            raise PdfParseError(
                "too_many_pages",
                f"PDF has more than {max_pages} pages",
            )
        pages.append(
            _PageSource(
                object_number=number,
                content_refs=_refs_after(objects[number].header, b"Contents"),
            )
        )

    def walk(number: int, depth: int) -> None:
        if depth > _MAX_PAGE_TREE_DEPTH:
            raise PdfParseError("corrupt_pdf", "Page tree is too deep")
        if number in visited:
            return
        visited.add(number)
        pdf_object = objects.get(number)
        if pdf_object is None:
            return

        object_type = _dict_type(pdf_object.header)
        if object_type == b"Pages":
            for child, _generation in _refs_after(pdf_object.header, b"Kids"):
                walk(child, depth + 1)
            return
        if object_type == b"Page":
            append_page(number)

    if catalog is not None:
        roots = _refs_after(catalog.header, b"Pages")
        if roots:
            walk(roots[0][0], 0)

    if not pages:
        for number in sorted(objects):
            if _dict_type(objects[number].header) == b"Page":
                append_page(number)
    return tuple(pages)


def _read_literal_string(data: bytes, position: int) -> tuple[bytes, int]:
    """Read a balanced PDF literal string, decoding escapes and nested parens."""
    position += 1
    depth = 1
    output = bytearray()
    while position < len(data):
        byte = data[position]
        if byte == 0x5C:  # backslash
            position += 1
            if position >= len(data):
                break
            escaped = data[position]
            if escaped in _ESCAPES:
                output.append(_ESCAPES[escaped])
                position += 1
            elif 0x30 <= escaped <= 0x37:
                digits = bytes([escaped])
                position += 1
                for _ in range(2):
                    if position < len(data) and 0x30 <= data[position] <= 0x37:
                        digits += bytes([data[position]])
                        position += 1
                    else:
                        break
                output.append(int(digits, 8) & 0xFF)
            elif escaped in (0x0A, 0x0D):
                position += 1
                if escaped == 0x0D and position < len(data) and data[position] == 0x0A:
                    position += 1
            else:
                output.append(escaped)
                position += 1
        elif byte == 0x28:  # (
            depth += 1
            output.append(byte)
            position += 1
        elif byte == 0x29:  # )
            depth -= 1
            position += 1
            if depth == 0:
                break
            output.append(byte)
        else:
            output.append(byte)
            position += 1
    return bytes(output), position


def _read_hex_string(data: bytes, position: int) -> tuple[bytes, int]:
    """Read a PDF hex string and decode its bytes."""
    end = data.find(b">", position + 1)
    if end == -1:
        end = len(data)
    raw = re.sub(rb"\s+", b"", data[position + 1 : end])
    if len(raw) % 2:
        raw += b"0"
    try:
        return binascii.unhexlify(raw), end + 1
    except (binascii.Error, ValueError):
        return b"", end + 1


def _iter_tokens(data: bytes, deadline: float | None) -> Iterator[tuple[str, object]]:
    """Yield PDF content tokens: numbers, strings, names, arrays, operators."""
    position = 0
    emitted = 0
    while position < len(data):
        emitted += 1
        if emitted % 4096 == 0:
            _check_deadline(deadline)
        byte = data[position]
        if byte in _WHITESPACE:
            position += 1
            continue
        if byte == 0x25:  # %
            newline = data.find(b"\n", position)
            position = len(data) if newline == -1 else newline + 1
            continue
        if byte == 0x28:  # (
            raw, position = _read_literal_string(data, position)
            yield "string", raw
            continue
        if byte == 0x3C:  # <
            if data[position : position + 2] == b"<<":
                depth = 2
                position += 2
                while position < len(data) and depth > 0:
                    if data[position : position + 2] == b"<<":
                        depth += 2
                        position += 2
                    elif data[position : position + 2] == b">>":
                        depth -= 2
                        position += 2
                    else:
                        position += 1
                continue
            raw, position = _read_hex_string(data, position)
            yield "string", raw
            continue
        if byte == 0x3E:  # >
            position += 2 if data[position : position + 2] == b">>" else 1
            continue
        if byte == 0x5B:  # [
            yield "array_start", None
            position += 1
            continue
        if byte == 0x5D:  # ]
            yield "array_end", None
            position += 1
            continue
        if byte == 0x2F:  # /
            end = position + 1
            while end < len(data) and data[end] not in _WHITESPACE + _DELIMITERS:
                end += 1
            yield "name", data[position + 1 : end]
            position = end
            continue
        if byte in b"+-.0123456789":
            number = _NUMBER_RE.match(data, position)
            if number is not None:
                token = number.group(0)
                value: int | float
                if b"." in token:
                    value = float(token)
                else:
                    value = int(token)
                yield "number", value
                position = number.end()
                continue
        end = position
        while end < len(data) and data[end] not in _WHITESPACE + _DELIMITERS:
            end += 1
        if end == position:
            end += 1
        yield "op", data[position:end]
        position = end


def _decode_text_string(raw: bytes) -> str:
    """Decode a PDF text string (Unicode BOM, UTF-8 BOM, or simple Latin-1)."""
    if raw.startswith(b"\xfe\xff"):
        text = raw[2:].decode("utf-16-be", errors="replace")
    elif raw.startswith(b"\xef\xbb\xbf"):
        text = raw[3:].decode("utf-8", errors="replace")
    else:
        text = raw.decode("latin-1")
    return text.replace("\x00", "").replace("\r", " ").replace("\n", " ").replace("\t", " ")


class _TextSink:
    """Collect visible text into readable lines."""

    def __init__(self) -> None:
        self._lines: list[str] = []
        self._current: list[str] = []

    def show(self, text: str) -> None:
        """Append visible text, avoiding duplicated word gaps."""
        if not text:
            return
        if self._current and text.startswith(" ") and self._current[-1].endswith(" "):
            text = text.lstrip()
        if text:
            self._current.append(text)

    def space(self) -> None:
        """Insert a single word gap on the current line."""
        if self._current and not self._current[-1].endswith(" "):
            self._current.append(" ")

    def newline(self) -> None:
        """Finish the current line when it contains visible text."""
        line = "".join(self._current).strip()
        if line:
            self._lines.append(line)
        self._current = []

    def finish(self) -> str:
        """Return normalized text with single blank lines between paragraphs."""
        self.newline()
        text = "\n".join(line.rstrip() for line in self._lines)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def _extract_content_text(data: bytes, deadline: float | None) -> str:
    """Interpret the text-showing subset of a PDF content stream."""
    sink = _TextSink()
    operands: list[object] = []
    array: list[object] | None = None
    last_matrix_y: float | None = None

    def take_string() -> bytes | None:
        if operands and isinstance(operands[-1], bytes):
            return operands[-1]
        return None

    for kind, value in _iter_tokens(data, deadline):
        if kind == "number":
            (array if array is not None else operands).append(value)
            continue
        if kind == "string":
            (array if array is not None else operands).append(value)
            continue
        if kind == "name":
            (array if array is not None else operands).append(value)
            continue
        if kind == "array_start":
            array = []
            continue
        if kind == "array_end":
            if array is not None:
                operands.append(array)
                array = None
            continue

        operator = value
        if operator == b"Tj":
            raw = take_string()
            if raw is not None:
                sink.show(_decode_text_string(raw))
        elif operator == b"TJ":
            if operands and isinstance(operands[-1], list):
                for item in operands[-1]:
                    if isinstance(item, bytes):
                        sink.show(_decode_text_string(item))
                    elif isinstance(item, (int, float)) and item <= _MAX_TJ_GAP:
                        sink.space()
        elif operator in (b"'", b'"'):
            raw = take_string()
            if raw is not None:
                sink.newline()
                sink.show(_decode_text_string(raw))
        elif operator in (b"Td", b"TD"):
            if len(operands) >= 2 and all(
                isinstance(item, (int, float)) for item in operands[-2:]
            ):
                horizontal = float(operands[-2])  # type: ignore[arg-type]
                vertical = float(operands[-1])  # type: ignore[arg-type]
                if abs(vertical) > 0.5:
                    sink.newline()
                elif horizontal > 0.5:
                    sink.space()
        elif operator == b"T*":
            sink.newline()
        elif operator == b"Tm":
            if len(operands) >= 6 and isinstance(operands[-1], (int, float)):
                matrix_y = float(operands[-1])  # type: ignore[arg-type]
                if last_matrix_y is not None:
                    if abs(matrix_y - last_matrix_y) > 0.5:
                        sink.newline()
                    else:
                        sink.space()
                last_matrix_y = matrix_y
        elif operator == b"BT":
            sink.newline()
            last_matrix_y = None
        operands = []
        array = None
    return sink.finish()


def _text_char_count(text: str) -> int:
    """Count non-whitespace visible characters for the OCR threshold."""
    return sum(1 for character in text if not character.isspace())


class PdfTextParser:
    """Dependency-free baseline text-layer parser for text-based PDFs."""

    name = DEFAULT_PARSER_NAME
    version = DEFAULT_PARSER_VERSION
    supported_media_types = frozenset({"application/pdf"})

    def parse(
        self,
        data: bytes,
        *,
        limits: UploadLimits | None = None,
        deadline: float | None = None,
    ) -> ParsedDocument:
        """Extract per-page text and flag pages that need OCR."""
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("data must be bytes-like")
        payload = bytes(data)
        limits = limits or DEFAULT_UPLOAD_LIMITS
        _check_deadline(deadline)

        if len(payload) < 8 or not payload.startswith(b"%PDF-"):
            raise PdfParseError("not_pdf", "Input does not start with a PDF header")
        if b"%%EOF" not in payload[-2048:]:
            raise PdfParseError("corrupt_pdf", "PDF trailer is missing %%EOF")
        if _ENCRYPT_RE.search(payload):
            raise PdfParseError("encrypted_pdf", "Encrypted PDFs are not parsed")

        budget = _DecodeBudget()
        objects = _find_objects(payload, deadline)
        _resolve_indirect_lengths(objects, payload)
        _expand_object_streams(objects, deadline, budget)
        page_sources = _collect_pages(objects, max_pages=limits.max_pdf_pages)
        if not page_sources:
            raise PdfParseError("no_pages", "PDF contains no page objects")
        if len(page_sources) > limits.max_pdf_pages:
            raise PdfParseError(
                "too_many_pages",
                f"PDF has {len(page_sources)} pages, limit is {limits.max_pdf_pages}",
            )

        pages: list[ParsedPage] = []
        for page_number, page_source in enumerate(page_sources, start=1):
            _check_deadline(deadline)
            chunks: list[bytes] = []
            for number, _generation in page_source.content_refs:
                pdf_object = objects.get(number)
                if pdf_object is None or pdf_object.stream is None:
                    continue
                if _dict_type(pdf_object.header) == b"Image":
                    continue
                decoded = _decode_stream(pdf_object, deadline, strict=False)
                if decoded is not None:
                    budget.consume(len(decoded))
                    chunks.append(decoded)
            text = _extract_content_text(b"\n".join(chunks), deadline)
            char_count = _text_char_count(text)
            pages.append(
                ParsedPage(
                    page_number=page_number,
                    text=text,
                    char_count=char_count,
                    needs_ocr=char_count < limits.ocr_min_text_chars,
                )
            )

        return ParsedDocument(
            pages=tuple(pages),
            parser_name=self.name,
            parser_version=self.version,
        )


def parse_pdf(
    data: bytes,
    *,
    parser: DocumentParser | None = None,
    limits: UploadLimits | None = None,
    deadline: float | None = None,
) -> ParsedDocument:
    """Parse PDF bytes with the default parser unless another engine is injected."""
    engine = parser or PdfTextParser()
    return engine.parse(data, limits=limits, deadline=deadline)


def parse_evidence_version(
    store: FileStore,
    version: EvidenceVersionRow,
    *,
    parser: DocumentParser | None = None,
    limits: UploadLimits | None = None,
    deadline: float | None = None,
) -> ParsedDocument:
    """Read an immutable original, verify its digest, and parse it as a PDF."""
    data = store.read_bytes(version.case_id, version.sha256)
    digest = hashlib.sha256(data).hexdigest()
    if digest != version.sha256:
        raise OriginalStoreCorruption(
            f"Original for version {version.id!r} has digest {digest}, "
            f"expected {version.sha256}"
        )
    return parse_pdf(data, parser=parser, limits=limits, deadline=deadline)


__all__ = [
    "DEFAULT_PARSER_NAME",
    "DEFAULT_PARSER_VERSION",
    "DocumentParser",
    "ParsedDocument",
    "ParsedPage",
    "PdfParseError",
    "PdfTextParser",
    "PdfTimeout",
    "parse_evidence_version",
    "parse_pdf",
]
