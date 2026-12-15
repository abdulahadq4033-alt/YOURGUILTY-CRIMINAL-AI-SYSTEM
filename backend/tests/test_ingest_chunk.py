"""Tests for ING-006 normalization, structure-aware chunking, and persistence."""

from __future__ import annotations

import random
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from tests.support.fixtures import GoldenCase, create_test_session, load_golden_case
from yourguilty.case_intelligence.ingest.chunk import (
    Chunk,
    ChunkingConfig,
    ChunkingError,
    chunk_and_persist,
    chunk_document,
    chunk_normalized_document,
    load_chunk_neighbors,
    normalize_document,
    normalize_text,
    persist_chunks,
    persist_document,
)
from yourguilty.case_intelligence.ingest.pdf import ParsedDocument, ParsedPage
from yourguilty.core.config import AppSettings
from yourguilty.domain.enums import SourceKind
from yourguilty.domain.ids import make_id
from yourguilty.store.models.evidence import EvidenceRow, EvidenceVersionRow, ExtractedChunkRow


def _parsed(*pages: str) -> ParsedDocument:
    """Build a minimal parsed document with document-order page numbers."""
    parsed_pages = tuple(
        ParsedPage(
            page_number=index,
            text=text,
            char_count=sum(1 for character in text if not character.isspace()),
            needs_ocr=not text.strip(),
        )
        for index, text in enumerate(pages, start=1)
    )
    return ParsedDocument(pages=parsed_pages, parser_name="test-parser", parser_version="1")


def _seed_version(session: Session) -> tuple[GoldenCase, EvidenceVersionRow]:
    """Create one immutable evidence version on the golden-case skeleton."""
    golden = load_golden_case(session)
    evidence = session.get(EvidenceRow, golden.evidence("police_report"))
    assert evidence is not None
    version = EvidenceVersionRow(
        id=make_id("evv_"),
        evidence_id=evidence.id,
        case_id=golden.case_id,
        sha256="f" * 64,
        file_uri="data/originals/test",
        size_bytes=64,
        uploaded_at=datetime.now(UTC),
    )
    session.add(version)
    session.flush()
    return golden, version


def _assert_coverage(page_text: str, chunks: tuple[Chunk, ...]) -> None:
    """Assert every non-whitespace character on a page is inside a chunk span."""
    covered = [False] * len(page_text)
    for chunk in chunks:
        for offset in range(chunk.start_offset, chunk.end_offset):
            covered[offset] = True
    missing = [
        offset
        for offset, character in enumerate(page_text)
        if not character.isspace() and not covered[offset]
    ]
    assert not missing, f"uncovered non-whitespace offsets: {missing[:10]}"


def test_normalize_text_applies_unicode_space_and_hyphen_rules() -> None:
    """NFKC, line endings, controls, tabs, soft hyphens, and hyphenation are handled."""
    raw = "  A\u00a0\ufb01le\r\nco-\noperate\tnow\x00 \r\n\r\n\r\nnext\u00ad line  "
    assert normalize_text(raw) == "A file\ncooperate now\n\nnext line"


def test_repeated_headers_and_footers_are_stripped_from_all_pages() -> None:
    """Short first/last margin lines repeated on enough pages are removed."""
    pages = [
        f"CONFIDENTIAL CASE FILE\nBody line {index}\nPage {index} of 4"
        for index in range(1, 5)
    ]
    normalized = normalize_document(_parsed(*pages))

    assert [page.text for page in normalized.pages] == [
        f"Body line {index}" for index in range(1, 5)
    ]
    assert "CONFIDENTIAL CASE FILE" in normalized.stripped_margin_lines
    assert "Page 1 of 4" in normalized.stripped_margin_lines


def test_short_documents_keep_possible_margin_lines() -> None:
    """The margin heuristic never strips a document with fewer than three pages."""
    normalized = normalize_document(_parsed("Page 1\nBody one", "Page 2\nBody two"))
    assert normalized.pages[0].text == "Page 1\nBody one"
    assert normalized.pages[1].text == "Page 2\nBody two"


def test_headings_and_speaker_turns_start_new_chunks() -> None:
    """A section heading and each Q/A or court turn become structure boundaries."""
    parsed = _parsed(
        "WITNESS STATEMENT\n"
        "Q: What did you see?\n"
        "A: I saw the accused leave the building.\n"
        "COURT: Continue."
    )
    result = chunk_document(parsed, evidence_version_id="evv_turns")

    assert len(result) == 3
    assert result.chunks[0].text == "WITNESS STATEMENT\n\nQ: What did you see?"
    assert result.chunks[1].text.startswith("A: I saw the accused")
    assert result.chunks[2].text == "COURT: Continue."


def test_every_chunk_has_evidence_version_and_page_line_locator() -> None:
    """Locators point to the chunk's own page and starting line."""
    parsed = _parsed("First line.\nSecond line.", "Third page line.")
    result = chunk_document(parsed, evidence_version_id="evv_locator")

    assert len(result) >= 2
    for chunk in result:
        assert chunk.evidence_version_id == "evv_locator"
        assert chunk.locator.page == chunk.page_number
        assert chunk.locator.line == chunk.start_line
        assert chunk.start_line >= 1
    assert result.page_chunks(1)[0].locator.line == 1
    assert result.page_chunks(2)[0].locator.line == 1


def test_chunk_sizes_stay_within_config_and_never_empty() -> None:
    """Every chunk is non-empty and the hard maximum is respected."""
    text = "\n\n".join(
        f"Sentence number {index}. " + "word " * 30 for index in range(20)
    )
    config = ChunkingConfig(target_chars=120, max_chars=200, overlap_chars=30)
    result = chunk_document(_parsed(text), evidence_version_id="evv_sizes", config=config)

    assert result
    for chunk in result:
        assert chunk.text.strip()
        assert len(chunk.text) <= config.max_chars


@pytest.mark.parametrize("seed", range(25))
def test_chunk_coverage_is_complete_for_generated_documents(seed: int) -> None:
    """Property: generated pages are fully covered without empty or oversized chunks."""
    rng = random.Random(seed)
    pages: list[str] = []
    for _ in range(rng.randint(1, 4)):
        blocks: list[str] = []
        for _ in range(rng.randint(1, 6)):
            kind = rng.choice(("paragraph", "heading", "turn", "bullet"))
            if kind == "paragraph":
                words = [
                    rng.choice(("alpha", "beta", "gamma", "delta", "co-\noperate"))
                    for _ in range(rng.randint(3, 40))
                ]
                blocks.append(" ".join(words) + ".")
            elif kind == "heading":
                blocks.append(
                    rng.choice(("SECTION 1", "FINDINGS", "EXHIBIT A", "WITNESS STATEMENT"))
                )
            elif kind == "turn":
                words = [
                    rng.choice(("yes", "no", "I saw it", "the accused left"))
                    for _ in range(rng.randint(2, 20))
                ]
                blocks.append(rng.choice(("Q", "A", "COURT", "WITNESS")) + ": " + " ".join(words))
            else:
                words = [
                    rng.choice(("item", "detail", "fact")) for _ in range(rng.randint(2, 15))
                ]
                blocks.append("- " + " ".join(words))
        pages.append("\n\n".join(blocks))

    parsed = _parsed(*pages)
    normalized = normalize_document(parsed)
    target = rng.randint(40, 200)
    config = ChunkingConfig(
        target_chars=target,
        max_chars=target + rng.randint(0, 120),
        overlap_chars=rng.randint(0, max(0, target - 1)),
    )
    result = chunk_normalized_document(
        normalized,
        evidence_version_id="evv_property",
        config=config,
    )

    for page in normalized.pages:
        chunks = result.page_chunks(page.page_number)
        if page.text.strip():
            assert chunks, f"page {page.page_number} produced no chunks"
        _assert_coverage(page.text, chunks)
    for chunk in result:
        assert chunk.text.strip()
        assert len(chunk.text) <= config.max_chars
        assert chunk.evidence_version_id == "evv_property"
        assert chunk.locator.page == chunk.page_number


def test_oversized_paragraph_splits_without_losing_coverage() -> None:
    """A whitespace-free oversized paragraph is hard-split under the maximum."""
    text = "Supercalifragilisticexpialidocious" * 200
    config = ChunkingConfig(target_chars=100, max_chars=150, overlap_chars=0)
    parsed = _parsed(text)
    normalized = normalize_document(parsed)
    result = chunk_normalized_document(
        normalized,
        evidence_version_id="evv_long",
        config=config,
    )

    assert len(result) > 1
    assert all(len(chunk.text) <= 150 for chunk in result)
    _assert_coverage(normalized.pages[0].text, result.chunks)


def test_overlap_is_word_aligned_and_bounded() -> None:
    """Adjacent chunks share a configurable word-aligned prefix."""
    text = "\n\n".join(f"Paragraph {index} " + "word " * 10 for index in range(12))
    config = ChunkingConfig(target_chars=100, max_chars=200, overlap_chars=30)
    result = chunk_document(_parsed(text), evidence_version_id="evv_overlap", config=config)

    overlaps = 0
    for previous, following in zip(result.chunks, result.chunks[1:], strict=False):
        prefix = following.text.split("\n", 1)[0]
        if previous.page_number == following.page_number and prefix in previous.text:
            overlaps += 1
            assert len(prefix) <= config.overlap_chars
    assert overlaps >= 1


def test_empty_and_whitespace_pages_produce_no_empty_chunks() -> None:
    """Whitespace-only pages are skipped while later pages keep real chunks."""
    parsed = _parsed("", "   \n\n", "Body text.")
    normalized = normalize_document(parsed)
    result = chunk_normalized_document(normalized, evidence_version_id="evv_empty")

    assert len(result) == 1
    assert result.chunks[0].page_number == 3
    assert result.page_chunks(1) == ()
    assert result.page_chunks(2) == ()


def test_heading_starts_a_new_chunk() -> None:
    """A heading closes the preceding paragraph and stays with the following text."""
    parsed = _parsed(
        "Opening paragraph text.\n\nSECTION 2: FINDINGS\n\nClosing paragraph text."
    )
    result = chunk_document(parsed, evidence_version_id="evv_heading")

    assert len(result) == 2
    assert result.chunks[0].text == "Opening paragraph text."
    assert result.chunks[1].text.startswith("SECTION 2: FINDINGS")
    assert "Closing paragraph text." in result.chunks[1].text


def test_chunk_set_neighbors_and_window() -> None:
    """Neighbor navigation is dense, ordered, and bounded."""
    parsed = _parsed("First page.", "Second page.", "Third page.")
    result = chunk_document(parsed, evidence_version_id="evv_window")

    assert len(result) == 3
    assert result.previous(0) is None
    assert result.next(0) is not None
    assert result.next(0).chunk_index == 1
    assert result.next(2) is None
    assert [chunk.chunk_index for chunk in result.window(1, radius=1)] == [0, 1, 2]
    assert len(result.window(0, radius=2)) == 3
    with pytest.raises(IndexError):
        result.window(3)


def test_persist_chunks_links_document_label_and_neighbors() -> None:
    """Persistence writes locator, source kind, label, and ordered neighbors."""
    with create_test_session() as session:
        golden, version = _seed_version(session)
        parsed = _parsed(
            "Page one paragraph text.",
            "Page two paragraph text.",
            "Page three paragraph text.",
        )
        label = {
            "scope_kind": "principals",
            "principals": [golden.principal("prosecutor")],
        }
        persisted = chunk_and_persist(
            session,
            evidence_version=version,
            parsed=parsed,
            label=label,
            config=ChunkingConfig(target_chars=40, max_chars=60, overlap_chars=5),
        )

        assert persisted.document.evidence_version_id == version.id
        assert persisted.document.page_count == 3
        assert persisted.document.parse_status == "chunked"
        rows = session.scalars(
            select(ExtractedChunkRow).order_by(ExtractedChunkRow.chunk_index)
        ).all()
        assert [row.chunk_index for row in rows] == list(range(len(rows)))
        assert len(rows) == len(persisted.rows) == len(persisted.chunk_set)
        for row, chunk in zip(rows, persisted.chunk_set.chunks, strict=True):
            assert row.text == chunk.text
            assert row.locator == chunk.locator.model_dump(exclude_none=True)
            assert row.source_kind == SourceKind.ORIGINAL.value
            assert row.extractor == "structure-chunker"
            assert row.label["scope_kind"] == "principals"
            assert row.label["principals"] == [golden.principal("prosecutor")]

        middle = persisted.rows[len(persisted.rows) // 2]
        neighbors = load_chunk_neighbors(session, middle.id)
        assert neighbors is not None
        assert neighbors.current.id == middle.id
        assert neighbors.previous is not None
        assert neighbors.previous.chunk_index == middle.chunk_index - 1
        assert neighbors.next is not None
        assert neighbors.next.chunk_index == middle.chunk_index + 1


def test_persist_rejects_mismatched_evidence_version() -> None:
    """A chunk set from another evidence version cannot be persisted."""
    with create_test_session() as session:
        _golden, version = _seed_version(session)
        parsed = _parsed("Text.")
        document = persist_document(session, evidence_version=version, parsed=parsed)
        chunk_set = chunk_document(parsed, evidence_version_id="evv_other")

        with pytest.raises(ChunkingError):
            persist_chunks(
                session,
                document=document,
                chunk_set=chunk_set,
                label={"scope_kind": "public"},
            )


def test_rechunking_supersedes_old_rows_and_neighbors_use_current_generation() -> None:
    """Re-chunking links new rows to old ones and neighbor lookup skips superseded rows."""
    with create_test_session() as session:
        _golden, version = _seed_version(session)
        parsed = _parsed("First page text.", "Second page text.", "Third page text.")
        label = {"scope_kind": "public"}
        config = ChunkingConfig(target_chars=25, max_chars=50, overlap_chars=0)
        first = chunk_and_persist(
            session,
            evidence_version=version,
            parsed=parsed,
            label=label,
            config=config,
        )
        second = chunk_and_persist(
            session,
            evidence_version=version,
            parsed=parsed,
            label=label,
            config=config,
            supersede_existing=True,
        )

        assert second.document.id == first.document.id
        assert len(second.rows) == len(first.rows)
        all_rows = session.scalars(select(ExtractedChunkRow)).all()
        assert len(all_rows) == len(first.rows) * 2
        old_ids = {row.id for row in first.rows}
        new_rows = [row for row in all_rows if row.id not in old_ids]
        assert {row.supersedes_id for row in new_rows} == old_ids

        middle = second.rows[1]
        neighbors = load_chunk_neighbors(session, middle.id)
        assert neighbors is not None
        assert neighbors.previous is not None
        assert neighbors.previous.id == second.rows[0].id
        assert neighbors.next is not None
        assert neighbors.next.id == second.rows[2].id


def test_chunk_settings_are_validated() -> None:
    """Chunk bounds load from settings and reject impossible combinations."""
    base: dict[str, object] = {
        "_env_file": None,
        "database_url": "postgresql://app:pw@localhost/yourguilty",
        "qdrant_url": "http://localhost:6333",
    }
    settings = AppSettings(**base)  # type: ignore[arg-type]
    assert (
        settings.chunk_target_chars,
        settings.chunk_max_chars,
        settings.chunk_overlap_chars,
    ) == (1200, 1800, 150)
    assert ChunkingConfig.from_settings(settings).max_chars == 1800

    with pytest.raises(ValidationError):
        AppSettings(**base, chunk_target_chars=0)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        AppSettings(**base, chunk_target_chars=500, chunk_max_chars=400)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        AppSettings(**base, chunk_target_chars=100, chunk_overlap_chars=100)  # type: ignore[arg-type]
