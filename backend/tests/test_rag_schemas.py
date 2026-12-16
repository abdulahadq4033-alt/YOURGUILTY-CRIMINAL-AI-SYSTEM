"""Serialization and contract tests for RAG chunk, locator and citation schemas."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from yourguilty.case_intelligence.schemas import (
    JSON_SCHEMA_DIALECT,
    SCHEMA_VERSION,
    ChunkMeta,
    Citation,
    RetrievedPassage,
    export_json_schemas,
)
from yourguilty.domain.enums import (
    AccessScopeKind,
    ExtractionStatus,
    MediaType,
    SourceKind,
    TimePrecision,
)
from yourguilty.domain.models import AccessLabel, BoundingBox, Locator, TimeSet, TimeValue

CASE_ID = "case_rag001"
DOCUMENT_ID = "doc_rag001"
EVIDENCE_ID = "ev_rag001"
VERSION_ID = "evv_rag001"
CHUNK_ID = "chk_rag001"
RECORDED_AT = datetime(2026, 12, 15, 21, 30, tzinfo=UTC)
UPLOADED_AT = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)


def _timestamps() -> TimeSet:
    """Build a complete time model with a distinct displayed time."""
    return TimeSet(
        event_time=TimeValue(
            value=RECORDED_AT,
            tz="UTC",
            precision=TimePrecision.MINUTE,
            confidence=0.92,
            source="cctv metadata",
        ),
        document_created_at=RECORDED_AT,
        uploaded_at=UPLOADED_AT,
        displayed_time=TimeValue(
            value=RECORDED_AT,
            tz="UTC",
            precision=TimePrecision.SECOND,
            confidence=0.88,
            source="burned-in clock",
        ),
    )


def _label() -> AccessLabel:
    """Build a record-scoped label suitable for a chunk hint."""
    return AccessLabel(
        scope_kind=AccessScopeKind.RECORD,
        derived_from=("ev_source",),
    )


def _chunk_meta(locator: Locator | None = None) -> ChunkMeta:
    """Build a valid page-addressable chunk metadata object."""
    return ChunkMeta(
        case_id=CASE_ID,
        document_id=DOCUMENT_ID,
        evidence_id=EVIDENCE_ID,
        evidence_version_id=VERSION_ID,
        chunk_id=CHUNK_ID,
        chunk_index=3,
        media_type=MediaType.PDF,
        source_type="police_report",
        locator=locator or Locator(page=4, line=12),
        source_kind=SourceKind.ORIGINAL,
        extractor="pdf-text",
        extractor_version="0.1",
        extractor_confidence=0.97,
        timestamps=_timestamps(),
        label=_label(),
        extraction_status=ExtractionStatus.OK,
        lang="en",
        annotations=("injection_suspect",),
    )


def test_chunk_meta_page_locator_json_round_trip() -> None:
    """Chunk metadata survives JSON serialization without widening or losing fields."""
    meta = _chunk_meta()
    payload = json.loads(json.dumps(meta.model_dump(mode="json"), sort_keys=True))

    assert payload["chunk_id"] == CHUNK_ID
    assert payload["locator"]["page"] == 4
    assert payload["locator"]["line"] == 12
    assert payload["locator"]["t_start"] is None
    assert payload["media_type"] == "pdf"
    assert payload["source_kind"] == "original"
    assert payload["extraction_status"] == "ok"
    assert payload["timestamps"]["uploaded_at"] == "2026-12-16T09:00:00Z"

    restored = ChunkMeta.model_validate(payload)
    assert restored == meta
    assert restored.timestamps.displayed_time is not None
    assert restored.timestamps.displayed_time.confidence == pytest.approx(0.88)


def test_time_range_and_frame_locators_support_multimodal_citations() -> None:
    """Locators describe video ranges, frames, and optional bounding boxes."""
    video_range = Locator(t_start=92.5, t_end=107.2)
    frame = Locator(frame_ts=93.0, bbox=BoundingBox(x=0.1, y=0.2, width=0.3, height=0.4))

    assert video_range.model_dump(exclude_none=True) == {"t_start": 92.5, "t_end": 107.2}
    assert frame.model_dump(exclude_none=True) == {
        "frame_ts": 93.0,
        "bbox": {"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.4},
    }

    passage = RetrievedPassage(
        chunk_id=CHUNK_ID,
        evidence_id=EVIDENCE_ID,
        text="The lobby camera shows the defendant entering at 21:30.",
        score=0.031,
        locator=video_range,
        source_kind=SourceKind.DERIVED,
        extractor="captioner",
        extractor_confidence=0.83,
        citation=Citation(
            evidence_id=EVIDENCE_ID,
            locator=video_range,
            quote="the defendant entering at 21:30",
        ),
    )
    restored = RetrievedPassage.model_validate_json(passage.model_dump_json())
    assert restored == passage
    assert restored.source_kind is SourceKind.DERIVED


def test_locator_requires_a_position_and_ordered_time_range() -> None:
    """An empty or reversed locator must never become a citable location."""
    with pytest.raises(ValidationError, match="at least one position"):
        Locator()
    with pytest.raises(ValidationError, match="t_end must be >= t_start"):
        Locator(t_start=10.0, t_end=9.0)
    with pytest.raises(ValidationError):
        Locator(page=0)
    with pytest.raises(ValidationError):
        Locator(frame_ts=-0.1)


def _invalid_chunk_meta(**updates: object) -> ChunkMeta:
    """Revalidate a changed payload so model_copy cannot bypass validation."""
    payload = _chunk_meta().model_dump(mode="json")
    payload.update(updates)
    return ChunkMeta.model_validate(payload)


def test_chunk_meta_rejects_invalid_annotations_language_and_confidence() -> None:
    """Advisory metadata stays a unique tuple and confidence stays in range."""
    with pytest.raises(ValidationError, match="duplicates"):
        _invalid_chunk_meta(annotations=("injection_suspect", "injection_suspect"))
    with pytest.raises(ValidationError, match="non-empty"):
        _invalid_chunk_meta(annotations=("",))
    with pytest.raises(ValidationError, match="lang"):
        _invalid_chunk_meta(lang="   ")
    with pytest.raises(ValidationError):
        _invalid_chunk_meta(extractor_confidence=1.01)


def test_chunk_meta_is_frozen_strict_and_requires_all_identity_fields() -> None:
    """The contract is immutable and rejects unknown or missing fields."""
    meta = _chunk_meta()
    with pytest.raises(ValidationError):
        meta.chunk_index = 4  # type: ignore[misc]

    payload = meta.model_dump(mode="json")
    payload["unexpected"] = True
    with pytest.raises(ValidationError):
        ChunkMeta.model_validate(payload)

    del payload["unexpected"]
    del payload["evidence_version_id"]
    with pytest.raises(ValidationError):
        ChunkMeta.model_validate(payload)


def test_citation_enforces_exact_quote_bound_and_evidence_prefix() -> None:
    """Citations are short, non-blank, and tied to a typed evidence identifier."""
    quote = "x" * 200
    citation = Citation(evidence_id=EVIDENCE_ID, locator=Locator(page=4), quote=quote)
    assert citation.quote == quote
    assert len(citation.quote) == 200

    with pytest.raises(ValidationError):
        Citation(evidence_id=EVIDENCE_ID, locator=Locator(page=4), quote="x" * 201)
    with pytest.raises(ValidationError, match="whitespace-only"):
        Citation(evidence_id=EVIDENCE_ID, locator=Locator(page=4), quote="   ")
    with pytest.raises(ValidationError):
        Citation(evidence_id="not-an-evidence-id", locator=Locator(page=4), quote="quote")


def test_retrieved_passage_rejects_cross_evidence_citation_and_non_finite_score() -> None:
    """A passage may only carry a citation for its own evidence item."""
    passage = RetrievedPassage(
        chunk_id=CHUNK_ID,
        evidence_id=EVIDENCE_ID,
        text="Lobby camera footage shows the defendant.",
        score=0.25,
        locator=Locator(t_start=1.0, t_end=2.0),
        source_kind=SourceKind.ORIGINAL,
        citation=Citation(
            evidence_id=EVIDENCE_ID,
            locator=Locator(t_start=1.0, t_end=2.0),
            quote="shows the defendant",
        ),
    )
    assert passage.extractor is None

    wrong_citation = passage.model_dump(mode="json")
    wrong_citation["citation"]["evidence_id"] = "ev_other"
    with pytest.raises(ValidationError, match="citation evidence_id"):
        RetrievedPassage.model_validate(wrong_citation)

    nan_score = passage.model_dump(mode="json")
    nan_score["score"] = float("nan")
    with pytest.raises(ValidationError):
        RetrievedPassage.model_validate(nan_score)

    blank_text = passage.model_dump(mode="json")
    blank_text["text"] = "   "
    with pytest.raises(ValidationError, match="whitespace-only"):
        RetrievedPassage.model_validate(blank_text)


def test_export_json_schemas_is_versioned_and_serializable() -> None:
    """Consumers can persist the versioned contract bundle as plain JSON."""
    bundle = export_json_schemas()
    assert bundle["schema_version"] == SCHEMA_VERSION
    assert bundle["$schema"] == JSON_SCHEMA_DIALECT
    assert set(bundle["schemas"]) == {"ChunkMeta", "Locator", "Citation", "RetrievedPassage"}
    assert bundle["schemas"]["ChunkMeta"]["title"] == "ChunkMeta"
    assert "properties" in bundle["schemas"]["Citation"]

    json.dumps(bundle)
    custom = export_json_schemas(version="1.1")
    assert custom["schema_version"] == "1.1"
    with pytest.raises(ValueError, match="version"):
        export_json_schemas(version="  ")
