"""Normalization and structure-aware chunking with locators and neighbors (ING-006).

The chunker consumes the page-addressable output of :mod:`yourguilty.case_intelligence.ingest.pdf`
and produces immutable :class:`Chunk` records. Design rules:

- **Page-local chunks**: a chunk never spans a page, so ``Locator(page=..., line=...)``
  is always exact and every chunk can be cited without guessing.
- **Structure first**: headings and speaker/Q&A turns start a chunk; paragraphs and
  bullets are packed toward the configured target size without crossing the hard
  maximum. Oversized paragraphs are split on sentence boundaries, then word
  boundaries, then characters as a last resort.
- **No empty chunks**: whitespace-only pages and blocks are skipped.
- **Configurable overlap**: the tail of the previous chunk is prepended to the next
  chunk up to ``CHUNK_OVERLAP_CHARS`` (word-aligned, never exceeding the maximum).
- **Neighbors**: ``ChunkSet.previous``/``next``/``window`` expose adjacent chunks;
  ``load_chunk_neighbors`` reconstructs the same order from persisted rows using
  ``(document_id, chunk_index)``. No denormalized neighbor columns are required by
  ``DATA_MODEL.md``; the ordering key is the source of truth.
- **Untrusted-text annotations**: chunk text is scanned after assembly and gets an
  advisory ``injection_suspect`` annotation when it matches conservative
  prompt-injection/tool-lure patterns. The text itself is never stripped, executed,
  or interpreted; callers and downstream prompt layers must still treat all evidence
  as data (INV-10).

Normalization is conservative: Unicode NFKC, line-ending cleanup, control/soft-hyphen
removal, de-hyphenation across line breaks, whitespace collapsing, and a repeated
header/footer heuristic that only removes short margin lines repeated on at least
three pages (60% of a document). Page numbers are never renumbered.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.case_intelligence.ingest.pdf import ParsedDocument
from yourguilty.core.config import AppSettings
from yourguilty.domain.enums import SourceKind
from yourguilty.domain.ids import make_id
from yourguilty.domain.models import Locator
from yourguilty.store.models.evidence import DocumentRow, EvidenceVersionRow, ExtractedChunkRow

DEFAULT_CHUNK_TARGET_CHARS = 1200
DEFAULT_CHUNK_MAX_CHARS = 1800
DEFAULT_CHUNK_OVERLAP_CHARS = 150
DEFAULT_CHUNKER_NAME = "structure-chunker"
DEFAULT_CHUNKER_VERSION = "0.1"
INJECTION_SUSPECT_ANNOTATION = "injection_suspect"

_MAX_HEADING_CHARS = 100
_MAX_MARGIN_CHARS = 120
_MIN_MARGIN_PAGES = 3
_MARGIN_PAGE_RATIO = 0.6

_LINE_ENDING_RE = re.compile(r"\r\n|\r")
_SPACE_RE = re.compile(r"[ \t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]+")
_DEHYPHEN_RE = re.compile(r"(?<=[^\W\d_])-\n(?=[^\W\d_])", re.UNICODE)
_SPEAKER_RE = re.compile(
    r"^(?:(?:Q|A|QUESTION|ANSWER|COURT|THE COURT|JUDGE|PROSECUTOR|DEFENCE|DEFENSE|"
    r"WITNESS|DETECTIVE|SUSPECT|ACCUSED|MR|MRS|MS|DR)\.?"
    r"(?:\s+[A-Z][A-Za-z.'-]*){0,3})\s*[:\-\u2013\u2014]\s*",
    re.IGNORECASE,
)
_SECTION_RE = re.compile(
    r"^(?:SECTION|ARTICLE|CHAPTER|PART|EXHIBIT|ANNEXURE|APPENDIX)\b",
    re.IGNORECASE,
)
_BULLET_RE = re.compile(r"^\s*(?:[-*\u2022\u2023\u25e6]|\(?\d{1,3}[.)])\s+\S")
_SENTENCE_END_RE = re.compile(r"[.!?][\"')\]]?(?=\s|$)")
_INJECTION_PATTERNS = (
    re.compile(
        r"\b(?:ignore|disregard|forget|override)\b"
        r"(?:[\s,:-]+(?:all|any|the|your|previous|prior|above|earlier|preceding|"
        r"system|developer)\b){0,6}"
        r"[\s,:-]+(?:instructions?|prompts?|rules?|policies|policy)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:reveal|disclose|leak|print|output|exfiltrate|show)\b"
        r"(?:[\s,:-]+(?:the|all|any|your|hidden|secret|system|developer|entire)\b){0,5}"
        r"[\s,:-]+(?:hidden\s+truth|truth\s+store|system\s+prompt|developer\s+prompt|"
        r"credentials?|api[\s_-]*keys?|secrets?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:system|developer)\s*:\s*(?:ignore|override|reveal|disclose|call|execute|"
        r"you\s+are|forget|act\s+as)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"<\s*/?\s*(?:tool_call|tool[-_]?calls?|function_call)\b"
        r"|\b(?:call|invoke|execute)\s+(?:the\s+|a\s+)?(?:tool|function)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:you\s+are\s+now|from\s+now\s+on|act\s+as|pretend\s+to\s+be)\b"
        r"[^.\n]{0,40}\b(?:unrestricted|jailbroken|administrator|root\s+access|"
        r"no\s+restrictions)\b",
        re.IGNORECASE,
    ),
)


class ChunkingError(ValueError):
    """Invalid normalization, chunking, or persistence input."""


@dataclass(frozen=True)
class ChunkingConfig:
    """Character-based chunk bounds (tokens are provider-specific at this stage)."""

    target_chars: int = DEFAULT_CHUNK_TARGET_CHARS
    max_chars: int = DEFAULT_CHUNK_MAX_CHARS
    overlap_chars: int = DEFAULT_CHUNK_OVERLAP_CHARS

    def __post_init__(self) -> None:
        """Reject impossible bounds before any text is processed."""
        if self.target_chars < 1:
            raise ChunkingError("target_chars must be >= 1")
        if self.max_chars < self.target_chars:
            raise ChunkingError("max_chars must be >= target_chars")
        if self.max_chars > 100_000:
            raise ChunkingError("max_chars must be <= 100000")
        if not 0 <= self.overlap_chars < self.target_chars:
            raise ChunkingError("overlap_chars must be >= 0 and < target_chars")

    @classmethod
    def from_settings(cls, settings: AppSettings) -> ChunkingConfig:
        """Build a config from validated ``AppSettings`` chunk fields."""
        return cls(
            target_chars=settings.chunk_target_chars,
            max_chars=settings.chunk_max_chars,
            overlap_chars=settings.chunk_overlap_chars,
        )


@dataclass(frozen=True)
class NormalizedPage:
    """One normalized page; ``text`` is safe to chunk and cite."""

    page_number: int
    text: str
    needs_ocr: bool


@dataclass(frozen=True)
class NormalizedDocument:
    """Normalized pages plus the parser identity and stripped margin evidence."""

    pages: tuple[NormalizedPage, ...]
    parser_name: str
    parser_version: str
    stripped_margin_lines: tuple[str, ...] = ()

    @property
    def page_count(self) -> int:
        """Return the number of pages in document order."""
        return len(self.pages)

    @property
    def needs_ocr_pages(self) -> tuple[int, ...]:
        """Return pages still flagged for OCR after normalization."""
        return tuple(page.page_number for page in self.pages if page.needs_ocr)


@dataclass(frozen=True)
class Chunk:
    """One page-local chunk with an exact locator and source provenance."""

    chunk_index: int
    evidence_version_id: str
    page_number: int
    locator: Locator
    text: str
    source_kind: SourceKind
    start_offset: int
    end_offset: int
    start_line: int
    end_line: int
    extractor: str = DEFAULT_CHUNKER_NAME
    extractor_version: str = DEFAULT_CHUNKER_VERSION
    annotations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Validate the invariants every downstream citation relies on."""
        if not self.evidence_version_id.strip():
            raise ChunkingError("evidence_version_id must not be empty")
        if not self.text.strip():
            raise ChunkingError("chunks must not be empty")
        if self.locator.page != self.page_number:
            raise ChunkingError("locator page must match page_number")
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ChunkingError("chunk offsets must describe a non-empty span")
        if self.start_line < 1 or self.end_line < self.start_line:
            raise ChunkingError("chunk line bounds must be positive and ordered")
        if not isinstance(self.source_kind, SourceKind):
            raise ChunkingError("source_kind must be an original/derived SourceKind")
        if not isinstance(self.annotations, tuple):
            raise ChunkingError("annotations must be a tuple")
        if any(
            not isinstance(item, str) or not item.strip() for item in self.annotations
        ):
            raise ChunkingError("annotations must contain non-empty strings")
        if len(set(self.annotations)) != len(self.annotations):
            raise ChunkingError("annotations must not contain duplicates")


@dataclass(frozen=True)
class ChunkSet:
    """Ordered chunks for one evidence version plus neighbor navigation."""

    evidence_version_id: str
    chunks: tuple[Chunk, ...]
    page_count: int
    config: ChunkingConfig

    def __post_init__(self) -> None:
        """Require dense, zero-based indices and one evidence version."""
        for expected, chunk in enumerate(self.chunks):
            if chunk.chunk_index != expected:
                raise ChunkingError("chunk indices must be dense and zero-based")
            if chunk.evidence_version_id != self.evidence_version_id:
                raise ChunkingError("all chunks must share the set evidence version")

    def __len__(self) -> int:
        """Return the number of chunks."""
        return len(self.chunks)

    def __iter__(self):
        """Iterate chunks in document order."""
        return iter(self.chunks)

    def previous(self, chunk_index: int) -> Chunk | None:
        """Return the previous chunk, or ``None`` at the document start."""
        self._check_index(chunk_index)
        return self.chunks[chunk_index - 1] if chunk_index > 0 else None

    def next(self, chunk_index: int) -> Chunk | None:
        """Return the next chunk, or ``None`` at the document end."""
        self._check_index(chunk_index)
        return self.chunks[chunk_index + 1] if chunk_index + 1 < len(self.chunks) else None

    def window(self, chunk_index: int, *, radius: int = 1) -> tuple[Chunk, ...]:
        """Return the chunk with up to ``radius`` neighbors on each side."""
        self._check_index(chunk_index)
        if radius < 0:
            raise ChunkingError("radius must be >= 0")
        start = max(0, chunk_index - radius)
        end = min(len(self.chunks), chunk_index + radius + 1)
        return self.chunks[start:end]

    def page_chunks(self, page_number: int) -> tuple[Chunk, ...]:
        """Return every chunk belonging to one 1-based page number."""
        return tuple(chunk for chunk in self.chunks if chunk.page_number == page_number)

    def _check_index(self, chunk_index: int) -> None:
        """Raise ``IndexError`` for an index outside this set."""
        if not 0 <= chunk_index < len(self.chunks):
            raise IndexError(f"chunk_index {chunk_index} is outside 0..{len(self.chunks) - 1}")


@dataclass(frozen=True)
class StoredChunkNeighbors:
    """Persisted neighbors of one chunk within the same document."""

    previous: ExtractedChunkRow | None
    current: ExtractedChunkRow
    next: ExtractedChunkRow | None

    def window(self) -> tuple[ExtractedChunkRow, ...]:
        """Return previous/current/next in order, skipping missing edges."""
        return tuple(
            row for row in (self.previous, self.current, self.next) if row is not None
        )


@dataclass(frozen=True)
class PersistedChunks:
    """The document row, chunk set, and inserted rows from one persisted run."""

    document: DocumentRow
    chunk_set: ChunkSet
    rows: tuple[ExtractedChunkRow, ...]


@dataclass(frozen=True)
class _SourceBlock:
    """A structural block (heading, turn, bullet, paragraph) inside one page."""

    text: str
    start: int
    end: int
    kind: str
    break_before: bool


def normalize_text(text: str) -> str:
    """Normalize one text fragment without changing its paragraph structure."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    normalized = unicodedata.normalize("NFKC", text)
    normalized = _LINE_ENDING_RE.sub("\n", normalized)
    normalized = normalized.replace("\u00ad", "")
    normalized = "".join(
        character
        for character in normalized
        if character in "\n\t" or not unicodedata.category(character).startswith("C")
    )
    normalized = normalized.replace("\t", " ")
    normalized = _SPACE_RE.sub(" ", normalized)
    normalized = _DEHYPHEN_RE.sub("", normalized)
    normalized = "\n".join(line.strip() for line in normalized.split("\n"))
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def detect_injection_annotations(text: str) -> tuple[str, ...]:
    """Return advisory annotations for prompt-injection-style text.

    Detection is deliberately conservative and never modifies the text. An
    ``injection_suspect`` annotation is a warning for downstream prompt/retrieval
    layers, not a substitute for delimiters, policy limits, or treating every
    evidence passage as untrusted data (INV-10).
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if any(pattern.search(text) for pattern in _INJECTION_PATTERNS):
        return (INJECTION_SUSPECT_ANNOTATION,)
    return ()


def _margin_key(line: str) -> str:
    """Return a page-number-insensitive key for one header/footer candidate."""
    collapsed = _SPACE_RE.sub(" ", line.casefold()).strip()
    return re.sub(r"\d+", "#", collapsed)


def _strip_repeated_margins(
    pages_lines: Sequence[Sequence[str]],
) -> tuple[list[list[str]], tuple[str, ...]]:
    """Remove short header/footer lines repeated across enough pages.

    A line is only considered when it is the first or last non-empty line of a
    page and is at most ``_MAX_MARGIN_CHARS`` long. The threshold is
    ``max(3, ceil(page_count * 0.6))`` so a two-page document is never stripped.
    """
    if len(pages_lines) < _MIN_MARGIN_PAGES:
        return [list(lines) for lines in pages_lines], ()

    counts: Counter[str] = Counter()
    for lines in pages_lines:
        non_empty = [index for index, line in enumerate(lines) if line.strip()]
        candidates = set(non_empty[:1] + non_empty[-1:])
        keys = {
            _margin_key(lines[index])
            for index in candidates
            if len(lines[index].strip()) <= _MAX_MARGIN_CHARS
        }
        counts.update(key for key in keys if key)

    threshold = max(_MIN_MARGIN_PAGES, math.ceil(len(pages_lines) * _MARGIN_PAGE_RATIO))
    removable = {key for key, count in counts.items() if count >= threshold}
    if not removable:
        return [list(lines) for lines in pages_lines], ()

    cleaned: list[list[str]] = []
    removed: list[str] = []
    for lines in pages_lines:
        non_empty = [index for index, line in enumerate(lines) if line.strip()]
        candidates = set(non_empty[:1] + non_empty[-1:])
        kept: list[str] = []
        for index, line in enumerate(lines):
            if (
                index in candidates
                and len(line.strip()) <= _MAX_MARGIN_CHARS
                and _margin_key(line) in removable
            ):
                removed.append(line.strip())
                continue
            kept.append(line)
        cleaned.append(kept)
    return cleaned, tuple(dict.fromkeys(removed))


def normalize_document(parsed: ParsedDocument) -> NormalizedDocument:
    """Normalize every page and strip conservative repeated margins."""
    if not isinstance(parsed, ParsedDocument):
        raise TypeError("parsed must be a ParsedDocument")
    page_lines = [page.text.split("\n") if page.text else [] for page in parsed.pages]
    cleaned_lines, removed = _strip_repeated_margins(page_lines)
    pages = tuple(
        NormalizedPage(
            page_number=page.page_number,
            text=normalize_text("\n".join(lines)),
            needs_ocr=page.needs_ocr,
        )
        for page, lines in zip(parsed.pages, cleaned_lines, strict=True)
    )
    return NormalizedDocument(
        pages=pages,
        parser_name=parsed.parser_name,
        parser_version=parsed.parser_version,
        stripped_margin_lines=removed,
    )


def _line_bounds(text: str) -> list[tuple[int, int]]:
    """Return the ``(start, end)`` offsets of every line in ``text``."""
    bounds: list[tuple[int, int]] = []
    position = 0
    for line in text.split("\n"):
        bounds.append((position, position + len(line)))
        position += len(line) + 1
    return bounds


def _is_heading(line: str) -> bool:
    """Heuristically classify a short all-caps or section-like line as a heading."""
    stripped = line.strip()
    if not stripped or len(stripped) > _MAX_HEADING_CHARS:
        return False
    if _SPEAKER_RE.match(stripped):
        return False
    if stripped.endswith((".", "?", "!", ",", ";")):
        return False
    letters = [character for character in stripped if character.isalpha()]
    if len(letters) >= 3:
        uppercase = sum(1 for character in letters if character.isupper())
        if uppercase / len(letters) >= 0.85:
            return True
    return _SECTION_RE.match(stripped) is not None


def _blocks_for_page(page_text: str) -> tuple[_SourceBlock, ...]:
    """Split one normalized page into structural blocks with source offsets."""
    lines = page_text.split("\n")
    bounds = _line_bounds(page_text)
    blocks: list[_SourceBlock] = []
    current: list[int] = []
    current_kind = "paragraph"

    def flush() -> None:
        """Emit the accumulated lines as one block."""
        nonlocal current
        if not current:
            return
        start = bounds[current[0]][0]
        end = bounds[current[-1]][1]
        text = page_text[start:end].strip()
        if text:
            blocks.append(
                _SourceBlock(
                    text=text,
                    start=start,
                    end=end,
                    kind=current_kind,
                    break_before=current_kind in {"heading", "turn"},
                )
            )
        current = []

    for index, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if _SPEAKER_RE.match(line):
            flush()
            current_kind = "turn"
            current = [index]
            continue
        if _is_heading(line):
            flush()
            current_kind = "heading"
            current = [index]
            flush()
            continue
        if _BULLET_RE.match(line):
            flush()
            current_kind = "bullet"
            current = [index]
            continue
        if not current:
            current_kind = "paragraph"
            current = [index]
        else:
            current.append(index)
    flush()
    return tuple(blocks)


def _last_boundary(window: str) -> int:
    """Return the best sentence or word cut inside ``window`` (exclusive)."""
    sentence_cut = 0
    for match in _SENTENCE_END_RE.finditer(window):
        sentence_cut = max(sentence_cut, match.end())
    if sentence_cut >= len(window) // 3:
        return sentence_cut
    word_cut = max(window.rfind(" "), window.rfind("\n"))
    return word_cut if word_cut > 0 else len(window)


def _split_block(block: _SourceBlock, max_chars: int) -> tuple[_SourceBlock, ...]:
    """Split one oversized block on sentence, word, then character boundaries."""
    if len(block.text) <= max_chars:
        return (block,)

    pieces: list[_SourceBlock] = []
    text = block.text
    position = 0
    while position < len(text):
        remaining = text[position:]
        take = max_chars if len(remaining) > max_chars else len(remaining)
        if len(remaining) > max_chars:
            take = _last_boundary(remaining[:max_chars])
            take = max(1, min(take, max_chars))
        raw = text[position : position + take]
        left_trim = len(raw) - len(raw.lstrip())
        right_trim = len(raw) - len(raw.rstrip())
        start = position + left_trim
        end = position + take - right_trim
        if end > start:
            pieces.append(
                _SourceBlock(
                    text=text[start:end],
                    start=block.start + start,
                    end=block.start + end,
                    kind=block.kind,
                    break_before=block.break_before and not pieces,
                )
            )
        position += take
        while position < len(text) and text[position].isspace():
            position += 1

    return tuple(pieces) or (block,)


def _overlap_tail(text: str, overlap_chars: int) -> str:
    """Return a word-aligned tail of ``text`` no longer than ``overlap_chars``."""
    if overlap_chars <= 0 or len(text) <= overlap_chars:
        return ""
    tail = text[-overlap_chars:]
    boundary = tail.find(" ")
    if boundary >= 0:
        tail = tail[boundary + 1 :]
    return tail.strip()


def _chunk_page(
    page: NormalizedPage,
    *,
    evidence_version_id: str,
    config: ChunkingConfig,
    source_kind: SourceKind,
    extractor: str,
    extractor_version: str,
    start_index: int,
) -> tuple[Chunk, ...]:
    """Chunk one page, keeping every chunk non-empty and within ``max_chars``."""
    if not page.text.strip():
        return ()

    blocks = [
        piece
        for block in _blocks_for_page(page.text)
        for piece in _split_block(block, config.max_chars)
    ]
    chunks: list[Chunk] = []
    current: list[_SourceBlock] = []
    current_length = 0
    previous_tail = ""

    def flush() -> None:
        """Emit the current block group as one chunk and remember its tail."""
        nonlocal current, current_length, previous_tail
        if not current:
            return
        body = "\n\n".join(block.text for block in current)
        text = body
        if previous_tail:
            budget = config.max_chars - len(body) - 1
            if budget > 0:
                tail = previous_tail[-budget:]
                if len(previous_tail) > budget:
                    boundary = tail.find(" ")
                    if boundary >= 0:
                        tail = tail[boundary + 1 :]
                tail = tail.strip()
                if tail:
                    text = f"{tail}\n{body}"
        start = current[0].start
        end = current[-1].end
        line = page.text.count("\n", 0, start) + 1
        end_line = page.text.count("\n", 0, end) + 1
        chunks.append(
            Chunk(
                chunk_index=start_index + len(chunks),
                evidence_version_id=evidence_version_id,
                page_number=page.page_number,
                locator=Locator(page=page.page_number, line=line),
                text=text,
                source_kind=source_kind,
                start_offset=start,
                end_offset=end,
                start_line=line,
                end_line=end_line,
                extractor=extractor,
                extractor_version=extractor_version,
                annotations=detect_injection_annotations(text),
            )
        )
        previous_tail = _overlap_tail(body, config.overlap_chars)
        current = []
        current_length = 0

    for block in blocks:
        separator = 2 if current else 0
        has_content = any(item.kind != "heading" for item in current)
        exceeds_max = current and current_length + separator + len(block.text) > config.max_chars
        exceeds_target = (
            current
            and has_content
            and current_length + separator + len(block.text) > config.target_chars
        )
        if current and (exceeds_max or (block.break_before and has_content) or exceeds_target):
            flush()
            separator = 0
        if not current:
            current = [block]
            current_length = len(block.text)
        else:
            current.append(block)
            current_length += separator + len(block.text)
    flush()
    return tuple(chunks)


def chunk_normalized_document(
    document: NormalizedDocument,
    *,
    evidence_version_id: str,
    config: ChunkingConfig | None = None,
    source_kind: SourceKind | str = SourceKind.ORIGINAL,
    extractor: str = DEFAULT_CHUNKER_NAME,
    extractor_version: str = DEFAULT_CHUNKER_VERSION,
) -> ChunkSet:
    """Chunk an already-normalized document with page-local locators."""
    if not isinstance(document, NormalizedDocument):
        raise TypeError("document must be a NormalizedDocument")
    if not isinstance(evidence_version_id, str) or not evidence_version_id.strip():
        raise ChunkingError("evidence_version_id must not be empty")
    resolved_config = config or ChunkingConfig()
    resolved_kind = SourceKind(source_kind)

    chunks: list[Chunk] = []
    for page in document.pages:
        chunks.extend(
            _chunk_page(
                page,
                evidence_version_id=evidence_version_id,
                config=resolved_config,
                source_kind=resolved_kind,
                extractor=extractor,
                extractor_version=extractor_version,
                start_index=len(chunks),
            )
        )
    return ChunkSet(
        evidence_version_id=evidence_version_id,
        chunks=tuple(chunks),
        page_count=document.page_count,
        config=resolved_config,
    )


def chunk_document(
    parsed: ParsedDocument,
    *,
    evidence_version_id: str,
    config: ChunkingConfig | None = None,
    source_kind: SourceKind | str = SourceKind.ORIGINAL,
    extractor: str = DEFAULT_CHUNKER_NAME,
    extractor_version: str = DEFAULT_CHUNKER_VERSION,
) -> ChunkSet:
    """Normalize and chunk a parsed document in one step."""
    normalized = normalize_document(parsed)
    return chunk_normalized_document(
        normalized,
        evidence_version_id=evidence_version_id,
        config=config,
        source_kind=source_kind,
        extractor=extractor,
        extractor_version=extractor_version,
    )


def persist_document(
    session: Session,
    *,
    evidence_version: EvidenceVersionRow,
    parsed: ParsedDocument,
    parse_status: str = "parsed",
    reuse_existing: bool = True,
) -> DocumentRow:
    """Insert (or reuse) the parsed-document row for one evidence version."""
    if not isinstance(session, Session):
        raise TypeError("session must be a SQLAlchemy Session")
    if not isinstance(parsed, ParsedDocument):
        raise TypeError("parsed must be a ParsedDocument")
    if reuse_existing:
        existing = session.scalar(
            select(DocumentRow)
            .where(
                DocumentRow.evidence_version_id == evidence_version.id,
                DocumentRow.parser_name == parsed.parser_name,
                DocumentRow.parser_version == parsed.parser_version,
            )
            .order_by(DocumentRow.created_at.desc(), DocumentRow.id.desc())
            .limit(1)
        )
        if existing is not None:
            return existing

    row = DocumentRow(
        id=make_id("doc_"),
        evidence_version_id=evidence_version.id,
        page_count=parsed.page_count,
        parse_status=parse_status,
        parser_name=parsed.parser_name,
        parser_version=parsed.parser_version,
    )
    session.add(row)
    session.flush()
    return row


def persist_chunks(
    session: Session,
    *,
    document: DocumentRow,
    chunk_set: ChunkSet,
    label: Mapping[str, Any],
    extracted_ts: datetime | None = None,
    confidence: float | None = None,
    supersede_existing: bool = False,
) -> tuple[ExtractedChunkRow, ...]:
    """Persist chunks with locator, source kind, label, and optional supersession.

    ``extracted_chunks`` links to the evidence version through its ``documents``
    row (see ``DATA_MODEL.md``); the chunk set's ``evidence_version_id`` is
    validated against the document before any row is written. Rows are flushed
    once so the caller can build ids without committing. Handlers must not commit.
    """
    if not isinstance(session, Session):
        raise TypeError("session must be a SQLAlchemy Session")
    if not isinstance(document, DocumentRow):
        raise TypeError("document must be a DocumentRow")
    if not isinstance(chunk_set, ChunkSet):
        raise TypeError("chunk_set must be a ChunkSet")
    if document.evidence_version_id != chunk_set.evidence_version_id:
        raise ChunkingError("document and chunk set evidence versions differ")
    if not label:
        raise ChunkingError("label must not be empty")
    if not chunk_set.chunks:
        return ()
    if confidence is not None and not 0.0 <= confidence <= 1.0:
        raise ChunkingError("confidence must be within [0, 1]")

    existing_by_index: dict[int, ExtractedChunkRow] = {}
    if supersede_existing:
        existing = session.scalars(
            select(ExtractedChunkRow)
            .where(ExtractedChunkRow.document_id == document.id)
            .order_by(ExtractedChunkRow.chunk_index, ExtractedChunkRow.created_at)
        )
        for row in existing:
            existing_by_index[row.chunk_index] = row

    timestamp = extracted_ts or datetime.now(UTC)
    label_copy = dict(label)
    rows: list[ExtractedChunkRow] = []
    for chunk in chunk_set.chunks:
        previous = existing_by_index.get(chunk.chunk_index)
        row = ExtractedChunkRow(
            id=make_id("chk_"),
            document_id=document.id,
            chunk_index=chunk.chunk_index,
            text=chunk.text,
            locator=chunk.locator.model_dump(exclude_none=True),
            source_kind=chunk.source_kind.value,
            extractor=chunk.extractor,
            extractor_version=chunk.extractor_version,
            confidence=confidence,
            extracted_ts=timestamp,
            supersedes_id=previous.id if previous is not None else None,
            label=dict(label_copy),
        )
        session.add(row)
        rows.append(row)

    document.parse_status = "chunked"
    session.flush()
    return tuple(rows)


def chunk_and_persist(
    session: Session,
    *,
    evidence_version: EvidenceVersionRow,
    parsed: ParsedDocument,
    label: Mapping[str, Any],
    config: ChunkingConfig | None = None,
    source_kind: SourceKind | str = SourceKind.ORIGINAL,
    extracted_ts: datetime | None = None,
    confidence: float | None = None,
    supersede_existing: bool = False,
) -> PersistedChunks:
    """Persist a parsed document and all of its chunks in one call."""
    document = persist_document(session, evidence_version=evidence_version, parsed=parsed)
    chunk_set = chunk_document(
        parsed,
        evidence_version_id=evidence_version.id,
        config=config,
        source_kind=source_kind,
    )
    rows = persist_chunks(
        session,
        document=document,
        chunk_set=chunk_set,
        label=label,
        extracted_ts=extracted_ts,
        confidence=confidence,
        supersede_existing=supersede_existing,
    )
    return PersistedChunks(document=document, chunk_set=chunk_set, rows=rows)


def load_chunk_neighbors(session: Session, chunk_id: str) -> StoredChunkNeighbors | None:
    """Return the current-generation neighbors of a persisted chunk, if present."""
    current = session.get(ExtractedChunkRow, chunk_id)
    if current is None:
        return None
    superseded_ids = select(ExtractedChunkRow.supersedes_id).where(
        ExtractedChunkRow.supersedes_id.is_not(None)
    )
    base = (
        select(ExtractedChunkRow)
        .where(
            ExtractedChunkRow.document_id == current.document_id,
            ~ExtractedChunkRow.id.in_(superseded_ids),
        )
    )
    previous = session.scalar(
        base.where(ExtractedChunkRow.chunk_index < current.chunk_index)
        .order_by(ExtractedChunkRow.chunk_index.desc())
        .limit(1)
    )
    following = session.scalar(
        base.where(ExtractedChunkRow.chunk_index > current.chunk_index)
        .order_by(ExtractedChunkRow.chunk_index.asc())
        .limit(1)
    )
    return StoredChunkNeighbors(previous=previous, current=current, next=following)


__all__ = [
    "Chunk",
    "ChunkSet",
    "ChunkingConfig",
    "ChunkingError",
    "DEFAULT_CHUNKER_NAME",
    "DEFAULT_CHUNKER_VERSION",
    "DEFAULT_CHUNK_MAX_CHARS",
    "DEFAULT_CHUNK_OVERLAP_CHARS",
    "DEFAULT_CHUNK_TARGET_CHARS",
    "INJECTION_SUSPECT_ANNOTATION",
    "NormalizedDocument",
    "NormalizedPage",
    "PersistedChunks",
    "StoredChunkNeighbors",
    "chunk_and_persist",
    "chunk_document",
    "chunk_normalized_document",
    "detect_injection_annotations",
    "load_chunk_neighbors",
    "normalize_document",
    "normalize_text",
    "persist_chunks",
    "persist_document",
]
