"""Tests for ING-009 derived observations, provenance, and label inheritance."""

from __future__ import annotations

import inspect
import json
from datetime import UTC, datetime
from itertools import product

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tests.support.fixtures import GoldenCase, create_test_session, load_golden_case
from yourguilty.case_intelligence.provenance.observations import (
    DEFAULT_MAX_PROVENANCE_DEPTH,
    ObservationError,
    ProvenanceTrace,
    build_observation_provenance,
    create_observation,
    inherit_observation_label,
    load_observation,
    persist_observation,
    trace_observation_provenance,
)
from yourguilty.domain.enums import AccessScopeKind, ProvenanceProducer
from yourguilty.domain.ids import make_id
from yourguilty.domain.models import AccessLabel, Locator, Observation, Provenance
from yourguilty.permissions import PermissionService
from yourguilty.permissions.labels import is_at_least_as_restrictive
from yourguilty.store.models.evidence import (
    DerivedObservationRow,
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)

POLICE_SHA = "a" * 64
PHOTO_SHA = "b" * 64
POLICE_URI = "data/originals/case_golden/police_report.pdf"
CHUNK_TEXT = "Secret chunk text: the lobby door opened at 21:30."
OBS_TEXT = "Secret observation text: OCR reads 21:45."
OLD_OBS_TEXT = "Secret old observation text that must remain hidden."
SEED_TIME = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)

_LABEL_UNIVERSE = (
    AccessLabel(scope_kind=AccessScopeKind.PUBLIC, derived_from=("ev_public",)),
    AccessLabel(scope_kind=AccessScopeKind.RECORD, derived_from=("ev_record",)),
    AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_a"}),
        derived_from=("ev_a",),
    ),
    AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_b"}),
        derived_from=("ev_b",),
    ),
    AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_a", "prin_b"}),
        derived_from=("ev_ab",),
    ),
)


class _Seed:
    """Seeded golden case with two evidence versions plus one document/chunk."""

    def __init__(
        self,
        golden: GoldenCase,
        police_version: EvidenceVersionRow,
        photo_version: EvidenceVersionRow,
        document_id: str,
        chunk_id: str,
        chunk_text: str,
    ) -> None:
        self.golden = golden
        self.police_version = police_version
        self.photo_version = photo_version
        self.document_id = document_id
        self.chunk_id = chunk_id
        self.chunk_text = chunk_text


class _WideningPermissionService(PermissionService):
    """Faulty permission service whose label_for illegally widens visibility."""

    def __init__(self) -> None:
        pass

    def label_for(self, source_labels):  # type: ignore[no-untyped-def, override]
        return AccessLabel(scope_kind=AccessScopeKind.PUBLIC, derived_from=("ev_x",))


def _seed_case(session: Session) -> _Seed:
    """Create two immutable evidence versions, a document, and a chunk."""
    golden = load_golden_case(session)
    police_evidence = session.get(EvidenceRow, golden.evidence("police_report"))
    photo_evidence = session.get(EvidenceRow, golden.evidence("scene_photo"))
    assert police_evidence is not None
    assert photo_evidence is not None

    police_version = EvidenceVersionRow(
        id="evv_police_report",
        evidence_id=police_evidence.id,
        case_id=golden.case_id,
        sha256=POLICE_SHA,
        file_uri=POLICE_URI,
        size_bytes=512,
        uploaded_at=SEED_TIME,
    )
    photo_version = EvidenceVersionRow(
        id="evv_scene_photo",
        evidence_id=photo_evidence.id,
        case_id=golden.case_id,
        sha256=PHOTO_SHA,
        file_uri="data/originals/case_golden/scene_photo.jpg",
        size_bytes=256,
        uploaded_at=SEED_TIME,
    )
    session.add_all([police_version, photo_version])
    session.flush()

    document = DocumentRow(
        id="doc_police_report",
        evidence_version_id=police_version.id,
        page_count=1,
        parse_status="chunked",
        parser_name="test-parser",
        parser_version="1",
    )
    session.add(document)
    session.flush()

    chunk = ExtractedChunkRow(
        id="chk_police_report_1",
        document_id=document.id,
        chunk_index=0,
        text=CHUNK_TEXT,
        locator={"page": 1, "line": 2},
        source_kind="original",
        extractor="test-chunker",
        extractor_version="1",
        confidence=0.99,
        extracted_ts=SEED_TIME,
        label={
            "scope_kind": "principals",
            "principals": [golden.principal("prosecutor")],
            "derived_from": [police_evidence.id],
        },
    )
    session.add(chunk)
    session.flush()
    return _Seed(
        golden=golden,
        police_version=police_version,
        photo_version=photo_version,
        document_id=document.id,
        chunk_id=chunk.id,
        chunk_text=CHUNK_TEXT,
    )


def _source_labels(seed: _Seed) -> tuple[AccessLabel, AccessLabel, AccessLabel]:
    """Return public, two-principal, and narrower one-principal source labels."""
    return (
        AccessLabel(
            scope_kind=AccessScopeKind.PUBLIC,
            derived_from=(seed.golden.evidence("police_report"),),
        ),
        AccessLabel(
            scope_kind=AccessScopeKind.PRINCIPALS,
            principals=frozenset({"prin_a", "prin_b"}),
            derived_from=(seed.golden.evidence("scene_photo"),),
        ),
        AccessLabel(
            scope_kind=AccessScopeKind.PRINCIPALS,
            principals=frozenset({"prin_b"}),
            derived_from=("ev_related",),
        ),
    )


def _observation_count(session: Session) -> int:
    """Count persisted derived observation rows."""
    return int(session.scalar(select(func.count()).select_from(DerivedObservationRow)) or 0)


def _persist_default(
    session: Session,
    seed: _Seed,
    **overrides,
) -> Observation:
    """Persist a standard observation with optional keyword overrides."""
    source_labels = overrides.pop("source_labels", _source_labels(seed))
    kwargs = {
        "evidence_version_id": seed.police_version.id,
        "kind": "ocr",
        "text": OBS_TEXT,
        "locator": Locator(page=1, line=2),
        "source_labels": source_labels,
        "tool": "tesseract",
        "tool_version": "5.4",
        "model": "ocr-layout-v1",
        "inputs": (seed.chunk_id,),
        "confidence": 0.87,
        "extracted_ts": datetime(2026, 12, 15, 10, 0, tzinfo=UTC),
    }
    kwargs.update(overrides)
    return persist_observation(session, **kwargs)


# --------------------------------------------------------------- label propagation


def _source_labels_from_values() -> tuple[AccessLabel, AccessLabel, AccessLabel]:
    """Return three source labels with nested visibility and origins."""
    return (
        AccessLabel(scope_kind=AccessScopeKind.PUBLIC, derived_from=("ev_1",)),
        AccessLabel(
            scope_kind=AccessScopeKind.PRINCIPALS,
            principals=frozenset({"prin_a", "prin_b"}),
            derived_from=("ev_2",),
        ),
        AccessLabel(
            scope_kind=AccessScopeKind.PRINCIPALS,
            principals=frozenset({"prin_b"}),
            derived_from=("ev_3",),
        ),
    )


def test_inherit_label_uses_permission_service_and_narrowest_source() -> None:
    """Inherited observation label intersects sources and records all origins."""
    labels = list(_source_labels_from_values())
    service = PermissionService.__new__(PermissionService)
    inherited = inherit_observation_label(labels, permissions=service)
    assert inherited.scope_kind is AccessScopeKind.PRINCIPALS
    assert inherited.principals == frozenset({"prin_b"})
    assert inherited.derived_from == ("ev_1", "ev_2", "ev_3")

    default_inherited = inherit_observation_label([{"scope_kind": "public"}])
    assert default_inherited.scope_kind is AccessScopeKind.PUBLIC

    signature = inspect.signature(create_observation)
    assert "label" not in signature.parameters
    assert "label" not in inspect.signature(persist_observation).parameters


def test_inherit_label_rejects_empty_invalid_and_widening_inputs() -> None:
    """Missing sources, malformed labels, and widening helpers fail closed."""
    with pytest.raises(ObservationError, match="must not be empty"):
        inherit_observation_label([])
    with pytest.raises(ObservationError, match="sequence"):
        inherit_observation_label("public")  # type: ignore[arg-type]
    with pytest.raises(ObservationError, match="Invalid source label"):
        inherit_observation_label([{"scope_kind": "everyone"}])
    with pytest.raises(ObservationError, match="wider than a source"):
        inherit_observation_label(
            [{"scope_kind": "principals", "principals": ["prin_a"]}],
            permissions=_WideningPermissionService(),
        )


def test_label_propagation_property_derived_never_wider_than_sources() -> None:
    """Exhaustive finite-domain property: derived observation label subset of sources."""
    service = PermissionService.__new__(PermissionService)
    for size in (1, 2, 3):
        for combination in product(_LABEL_UNIVERSE, repeat=size):
            derived = inherit_observation_label(combination, permissions=service)
            for source in combination:
                assert is_at_least_as_restrictive(derived, source), (
                    f"derived {derived.scope_kind} from {combination} widens "
                    f"source {source.scope_kind}"
                )
            expected_sources: set[str] = set()
            for source in combination:
                expected_sources.update(source.derived_from)
            assert set(derived.derived_from) == expected_sources


def test_persistence_rejects_caller_supplied_label() -> None:
    """The persistence API does not accept a label keyword at all."""
    with pytest.raises(TypeError, match="label"):
        persist_observation(  # type: ignore[call-arg]
            None,  # type: ignore[arg-type]
            evidence_version_id="evv_test",
            kind="ocr",
            text="text",
            locator=Locator(page=1),
            source_labels=[{"scope_kind": "public"}],
            label={"scope_kind": "public"},
        )


# --------------------------------------------------------------- provenance builder


def test_build_observation_provenance_links_source_version_and_inputs() -> None:
    """Provenance always includes the source version plus deduplicated inputs."""
    created_at = datetime(2026, 12, 15, 11, 0, tzinfo=UTC)
    provenance = build_observation_provenance(
        source_evidence_version_id="evv_police_report",
        produced_by="extractor",
        tool="tesseract",
        tool_version="5.4",
        model="ocr-layout-v1",
        locator={"page": 2, "line": 4},
        inputs=("chk_1", "evv_police_report", "chk_1", "doc_1"),
        created_at=created_at,
    )
    assert provenance.source_evidence_version_id == "evv_police_report"
    assert provenance.produced_by is ProvenanceProducer.EXTRACTOR
    assert provenance.tool == "tesseract"
    assert provenance.tool_version == "5.4"
    assert provenance.model == "ocr-layout-v1"
    assert provenance.locator == Locator(page=2, line=4)
    assert provenance.inputs == ("evv_police_report", "chk_1", "doc_1")
    assert provenance.created_at == created_at

    defaults = build_observation_provenance(source_evidence_version_id="evv_police_report")
    assert defaults.inputs == ("evv_police_report",)


def test_build_observation_provenance_validates_inputs() -> None:
    """Bad producers, inputs, locators, and blank fields are rejected."""
    with pytest.raises(ObservationError, match="source_evidence_version_id"):
        build_observation_provenance(source_evidence_version_id=" ")
    with pytest.raises(ObservationError, match="inputs"):
        build_observation_provenance(
            source_evidence_version_id="evv_police_report",
            inputs="chk_1",  # type: ignore[arg-type]
        )
    with pytest.raises(ObservationError, match="non-empty strings"):
        build_observation_provenance(
            source_evidence_version_id="evv_police_report",
            inputs=("",),
        )
    with pytest.raises(ObservationError, match="producer"):
        build_observation_provenance(
            source_evidence_version_id="evv_police_report",
            produced_by="unknown",
        )
    with pytest.raises(ObservationError, match="tool"):
        build_observation_provenance(
            source_evidence_version_id="evv_police_report",
            tool=" ",
        )
    with pytest.raises(ObservationError, match="locator"):
        build_observation_provenance(
            source_evidence_version_id="evv_police_report",
            locator={"page": 0},
        )
    with pytest.raises(ObservationError, match="created_at"):
        build_observation_provenance(
            source_evidence_version_id="evv_police_report",
            created_at="2026-12-15",  # type: ignore[arg-type]
        )


# --------------------------------------------------------------- create/build domain


def test_create_observation_builds_domain_and_normalizes_provenance() -> None:
    """Create validates fields, derives labels, and links the source version."""
    labels = _source_labels_from_values()
    observation = create_observation(
        evidence_version_id="evv_police_report",
        kind="caption",
        text="A red car parked by the gate.",
        locator=Locator(page=1, bbox={"x": 0, "y": 0, "width": 0.5, "height": 0.5}),
        source_labels=labels,
        tool="captioner",
        tool_version="2.0",
        inputs=("chk_1",),
        confidence=0.4,
    )
    assert observation.observation_id.startswith("obs_")
    assert observation.kind == "caption"
    assert observation.text == observation.content == "A red car parked by the gate."
    assert observation.extractor == "captioner"
    assert observation.extractor_version == "2.0"
    assert observation.label.scope_kind is AccessScopeKind.PRINCIPALS
    assert observation.label.principals == frozenset({"prin_b"})
    assert observation.provenance.source_evidence_version_id == "evv_police_report"
    assert observation.provenance.inputs == ("evv_police_report", "chk_1")
    assert observation.provenance.locator == observation.locator
    assert observation.confidence == 0.4
    assert observation.extracted_ts.tzinfo is not None

    provided = Provenance(
        source_evidence_version_id="evv_police_report",
        produced_by=ProvenanceProducer.EXTRACTOR,
        tool="captioner",
        inputs=("chk_1",),
        created_at=datetime(2026, 12, 15, 12, 0, tzinfo=UTC),
    )
    normalized = create_observation(
        evidence_version_id="evv_police_report",
        kind="scene",
        text="Hallway scene.",
        locator={"t_start": 1.0, "t_end": 2.0},
        source_labels=[{"scope_kind": "public"}],
        provenance=provided,
        observation_id="obs_fixed_1",
    )
    assert normalized.observation_id == "obs_fixed_1"
    assert normalized.provenance.inputs == ("evv_police_report", "chk_1")
    assert normalized.extracted_ts.tzinfo is not None

    mapping_provenance = create_observation(
        evidence_version_id="evv_police_report",
        kind="entity",
        text="Detective Maya",
        locator={"frame_ts": 4.5},
        source_labels=[{"scope_kind": "record"}],
        provenance=provided.model_dump(mode="json"),
    )
    assert mapping_provenance.provenance.tool == "captioner"


def test_create_observation_rejects_invalid_fields_and_provenance() -> None:
    """Validation failures raise ObservationError instead of writing bad data."""
    base = {
        "evidence_version_id": "evv_police_report",
        "kind": "ocr",
        "text": "Observed text",
        "locator": Locator(page=1),
        "source_labels": [{"scope_kind": "public"}],
    }
    with pytest.raises(ObservationError, match="Invalid observation"):
        create_observation(**{**base, "kind": "clock_note"})
    with pytest.raises(ObservationError, match="Invalid observation"):
        create_observation(**{**base, "text": ""})
    with pytest.raises(ObservationError, match="confidence"):
        create_observation(**base, confidence=2)
    with pytest.raises(ObservationError, match="confidence"):
        create_observation(**base, confidence=True)
    with pytest.raises(ObservationError, match="Invalid observation"):
        create_observation(**base, supersedes_id="chk_bad_prefix")
    with pytest.raises(ObservationError, match="locator"):
        create_observation(**{**base, "locator": {"page": 0}})
    with pytest.raises(ObservationError, match="locator"):
        create_observation(**{**base, "locator": "page 1"})

    wrong_source = Provenance(
        source_evidence_version_id="evv_scene_photo",
        produced_by=ProvenanceProducer.EXTRACTOR,
        created_at=datetime(2026, 12, 15, 12, 0, tzinfo=UTC),
    )
    with pytest.raises(ObservationError, match="must match"):
        create_observation(**base, provenance=wrong_source)
    with pytest.raises(ObservationError, match="Invalid observation provenance"):
        create_observation(**base, provenance={"source_evidence_version_id": "evv_police_report"})
    with pytest.raises(ObservationError, match="provenance"):
        create_observation(**base, provenance="not-a-provenance")


# --------------------------------------------------------------- persistence


def test_persist_and_load_observation_roundtrip_with_inherited_label() -> None:
    """Persistence stores inherited label, provenance, and content fields."""
    with create_test_session() as session:
        seed = _seed_case(session)
        observation = _persist_default(session, seed)
        assert observation.observation_id.startswith("obs_")
        assert observation.label.principals == frozenset({"prin_b"})
        assert observation.supersedes_id is None

        row = session.get(DerivedObservationRow, observation.observation_id)
        assert row is not None
        assert row.evidence_version_id == seed.police_version.id
        assert row.kind == "ocr"
        assert row.content == OBS_TEXT
        assert row.locator == {"page": 1, "line": 2}
        assert row.confidence == 0.87
        assert row.supersedes_id is None
        assert row.label["scope_kind"] == "principals"
        assert sorted(row.label["principals"]) == ["prin_b"]
        assert row.label["derived_from"] == [
            seed.golden.evidence("police_report"),
            seed.golden.evidence("scene_photo"),
            "ev_related",
        ]
        assert row.provenance["source_evidence_version_id"] == seed.police_version.id
        assert row.provenance["tool"] == "tesseract"
        assert row.provenance["tool_version"] == "5.4"
        assert row.provenance["produced_by"] == "extractor"
        assert row.provenance["inputs"] == [seed.police_version.id, seed.chunk_id]

        loaded = load_observation(session, observation.observation_id)
        assert loaded is not None
        assert loaded.observation_id == observation.observation_id
        assert loaded.text == OBS_TEXT
        assert loaded.kind == observation.kind
        assert loaded.locator == observation.locator
        assert loaded.provenance.source_evidence_version_id == seed.police_version.id
        assert loaded.provenance.inputs == (seed.police_version.id, seed.chunk_id)
        assert loaded.label.principals == frozenset({"prin_b"})
        assert loaded.confidence == 0.87
        assert load_observation(session, "obs_missing") is None


def test_persist_rejects_missing_version_duplicate_and_bad_supersession() -> None:
    """Fail-closed persistence validates versions, ids, and same-version supersession."""
    with create_test_session() as session:
        seed = _seed_case(session)
        before = _observation_count(session)

        with pytest.raises(ObservationError, match="evidence version does not exist"):
            _persist_default(session, seed, evidence_version_id="evv_missing")
        assert _observation_count(session) == before

        with pytest.raises(ObservationError, match="Invalid observation"):
            _persist_default(session, seed, observation_id="not_an_observation_id")
        assert _observation_count(session) == before

        with pytest.raises(ObservationError, match="Invalid source label"):
            _persist_default(session, seed, source_labels=[{"scope_kind": "invalid"}])
        assert _observation_count(session) == before

        existing = _persist_default(session, seed, observation_id="obs_existing")
        after_first = _observation_count(session)
        with pytest.raises(ObservationError, match="already exists"):
            _persist_default(session, seed, observation_id="obs_existing")
        assert _observation_count(session) == after_first

        with pytest.raises(ObservationError, match="superseded observation does not exist"):
            _persist_default(session, seed, supersedes_id="obs_missing")
        assert _observation_count(session) == after_first

        with pytest.raises(ObservationError, match="same evidence version"):
            _persist_default(
                session,
                seed,
                evidence_version_id=seed.photo_version.id,
                supersedes_id=existing.observation_id,
            )
        assert _observation_count(session) == after_first

        with pytest.raises(ObservationError, match="cannot supersede itself"):
            _persist_default(
                session,
                seed,
                observation_id="obs_self_check",
                supersedes_id="obs_self_check",
            )
        assert _observation_count(session) == after_first


def test_persist_observation_supports_same_version_supersession() -> None:
    """Reprocessing links new observations to old rows on the same evidence version."""
    with create_test_session() as session:
        seed = _seed_case(session)
        old = _persist_default(
            session,
            seed,
            observation_id="obs_old_1",
            text=OLD_OBS_TEXT,
        )
        new = _persist_default(
            session,
            seed,
            observation_id="obs_new_1",
            text=OBS_TEXT,
            supersedes_id=old.observation_id,
        )
        assert new.supersedes_id == old.observation_id
        assert old.supersedes_id is None
        assert _observation_count(session) == 2
        loaded_old = load_observation(session, old.observation_id)
        loaded_new = load_observation(session, new.observation_id)
        assert loaded_old is not None and loaded_old.text == OLD_OBS_TEXT
        assert loaded_new is not None and loaded_new.supersedes_id == old.observation_id


# --------------------------------------------------------------- provenance trace


def test_trace_provenance_is_metadata_only_and_traverses_chain() -> None:
    """Trace reaches observation, chunk, document, evidence, and version metadata."""
    with create_test_session() as session:
        seed = _seed_case(session)
        observation = _persist_default(session, seed)
        trace = trace_observation_provenance(session, observation.observation_id)
        assert trace is not None
        assert isinstance(trace, ProvenanceTrace)
        assert trace.observation_id == observation.observation_id
        assert trace.unresolved_inputs == ()
        assert trace.truncated is False

        root = trace.get_node(observation.observation_id)
        chunk = trace.get_node(seed.chunk_id)
        document = trace.get_node(seed.document_id)
        version = trace.get_node(seed.police_version.id)
        evidence_id = seed.golden.evidence("police_report")
        evidence = trace.get_node(evidence_id)
        assert root is not None and root.kind == "observation"
        assert root.metadata["observation_kind"] == "ocr"
        assert root.metadata["provenance"]["tool"] == "tesseract"
        assert root.metadata["provenance"]["tool_version"] == "5.4"
        assert root.metadata["source_evidence_version_id"] == seed.police_version.id
        assert root.metadata["inputs"] == [seed.police_version.id, seed.chunk_id]
        assert chunk is not None and chunk.kind == "chunk"
        assert chunk.metadata["document_id"] == seed.document_id
        assert chunk.metadata["evidence_version_id"] == seed.police_version.id
        assert chunk.metadata["extractor"] == "test-chunker"
        assert document is not None and document.kind == "document"
        assert document.metadata["evidence_version_id"] == seed.police_version.id
        assert version is not None and version.kind == "evidence_version"
        assert version.metadata["sha256"] == POLICE_SHA
        assert version.metadata["file_uri"] == POLICE_URI
        assert version.metadata["evidence_id"] == evidence_id
        assert evidence is not None and evidence.kind == "evidence"
        assert evidence.metadata["evidence_kind"] == "document"
        assert evidence.metadata["case_id"] == seed.golden.case_id

        edge_triples = {(edge.source, edge.target, edge.relation) for edge in trace.edges}
        assert (
            observation.observation_id,
            seed.police_version.id,
            "source_evidence_version",
        ) in edge_triples
        assert (observation.observation_id, seed.chunk_id, "input") in edge_triples
        assert (seed.chunk_id, seed.document_id, "document") in edge_triples
        assert (seed.document_id, seed.police_version.id, "evidence_version") in edge_triples
        assert (seed.police_version.id, evidence_id, "evidence") in edge_triples

        dumped = json.dumps(trace.model_dump(mode="json"))
        assert OBS_TEXT not in dumped
        assert CHUNK_TEXT not in dumped
        assert "Secret" not in dumped
        for node in trace.nodes:
            assert "text" not in node.metadata
            assert "content" not in node.metadata


def test_trace_follows_supersession_and_nested_observation_inputs() -> None:
    """Trace follows supersedes links and inputs that are other observations."""
    with create_test_session() as session:
        seed = _seed_case(session)
        old = _persist_default(
            session,
            seed,
            observation_id="obs_old_trace",
            text=OLD_OBS_TEXT,
            inputs=(seed.chunk_id,),
        )
        newer = _persist_default(
            session,
            seed,
            observation_id="obs_new_trace",
            text=OBS_TEXT,
            inputs=(old.observation_id,),
            supersedes_id=old.observation_id,
        )
        trace = trace_observation_provenance(session, newer.observation_id)
        assert trace is not None
        old_node = trace.get_node(old.observation_id)
        assert old_node is not None and old_node.kind == "observation"
        assert old_node.metadata["observation_kind"] == "ocr"
        assert trace.get_node(seed.chunk_id) is not None
        assert trace.get_node(seed.police_version.id) is not None
        edges = {(edge.source, edge.target, edge.relation) for edge in trace.edges}
        assert (newer.observation_id, old.observation_id, "supersedes") in edges
        assert (newer.observation_id, old.observation_id, "input") in edges
        assert (old.observation_id, seed.chunk_id, "input") in edges
        assert (old.observation_id, seed.police_version.id, "source_evidence_version") in edges

        old_trace = trace_observation_provenance(session, old.observation_id)
        assert old_trace is not None
        old_edges = {(edge.source, edge.target, edge.relation) for edge in old_trace.edges}
        assert (old.observation_id, newer.observation_id, "superseded_by") in old_edges
        dumped = json.dumps(trace.model_dump(mode="json"))
        assert OLD_OBS_TEXT not in dumped
        assert OBS_TEXT not in dumped
        assert CHUNK_TEXT not in dumped


def test_trace_handles_unresolved_inputs_cycles_and_bounds() -> None:
    """Trace handles missing inputs, cyclic references, depth, and node caps."""
    with create_test_session() as session:
        seed = _seed_case(session)
        assert trace_observation_provenance(session, "obs_missing") is None

        missing_input = "chk_missing_artifact"
        first = _persist_default(
            session,
            seed,
            observation_id="obs_cycle_a",
            inputs=(missing_input, "obs_cycle_b"),
        )
        second = _persist_default(
            session,
            seed,
            observation_id="obs_cycle_b",
            inputs=(first.observation_id,),
        )
        trace = trace_observation_provenance(session, first.observation_id)
        assert trace is not None
        assert missing_input in trace.unresolved_inputs
        missing_node = trace.get_node(missing_input)
        assert missing_node is not None and missing_node.kind == "unresolved"
        assert trace.get_node(second.observation_id) is not None
        assert len({node.node_id for node in trace.nodes}) == len(trace.nodes)
        assert len(trace.nodes) < 20

        shallow = trace_observation_provenance(session, first.observation_id, max_depth=0)
        assert shallow is not None
        assert len(shallow.nodes) == 1
        assert shallow.edges == ()
        assert shallow.truncated is True

        capped = trace_observation_provenance(session, first.observation_id, max_nodes=1)
        assert capped is not None
        assert len(capped.nodes) == 1
        assert capped.truncated is True
        assert capped.edges == ()

        with pytest.raises(ObservationError, match="max_depth"):
            trace_observation_provenance(session, first.observation_id, max_depth=-1)
        with pytest.raises(ObservationError, match="max_nodes"):
            trace_observation_provenance(session, first.observation_id, max_nodes=0)
        assert DEFAULT_MAX_PROVENANCE_DEPTH > 0
        assert make_id("obs_").startswith("obs_")


def test_direct_repository_rejects_invalid_stored_payload() -> None:
    """A malformed stored observation fails closed instead of yielding bad content."""
    with create_test_session() as session:
        seed = _seed_case(session)
        session.add(
            DerivedObservationRow(
                id="obs_corrupt",
                evidence_version_id=seed.police_version.id,
                kind="ocr",
                content="corrupt",
                locator={"page": 1},
                provenance={"produced_by": "not-a-producer"},
                label={"scope_kind": "public"},
                extracted_ts=SEED_TIME,
            )
        )
        session.flush()
        with pytest.raises(ObservationError, match="Invalid stored observation"):
            load_observation(session, "obs_corrupt")


def test_validation_error_is_wrapped_by_create_observation() -> None:
    """Internal domain validators raise ObservationError instead of raw Pydantic errors."""
    with pytest.raises(ObservationError, match="extracted_ts"):
        create_observation(
            evidence_version_id="evv_police_report",
            kind="ocr",
            text="text",
            locator=Locator(page=1),
            source_labels=[{"scope_kind": "public"}],
            extracted_ts="not-a-datetime",  # type: ignore[arg-type]
        )
