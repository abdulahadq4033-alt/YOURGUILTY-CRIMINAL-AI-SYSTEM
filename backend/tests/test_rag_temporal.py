"""Golden-case temporal retrieval and clock-offset correction tests (RAG-010)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime

import pytest
from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata, EmbeddingService
from yourguilty.case_intelligence.index import (
    IndexPoint,
    IndexQueryError,
    QdrantIndex,
    ScopeKey,
)
from yourguilty.case_intelligence.provenance.time import (
    TimeModelBundle,
    create_clock_offset_hypothesis,
    time_model_to_storage,
)
from yourguilty.case_intelligence.retrieval import (
    HybridRetriever,
    PermissionAwareRetrievalService,
    RetrievalRequest,
    TemporalRetriever,
    TimeWindow,
)
from yourguilty.domain.enums import TimePrecision
from yourguilty.domain.models import EvidenceRef, TimeSet, TimeValue
from yourguilty.permissions import PermissionService
from yourguilty.store.db import AppBase
from yourguilty.store.models.access import AdmissibilityDecisionRow, EvidenceSubmissionRow
from yourguilty.store.models.core import AgentRow, CaseRow, UserRow
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialRow

REF_DATE = date(2026, 12, 16)
NOW = datetime(2026, 12, 16, 21, 30, tzinfo=UTC)
VEC = (1.0, 0.0, 0.0, 0.0)


class _StubEmbedder(EmbeddingService):
    def __init__(self) -> None:
        super().__init__(batch_size=8, normalize=True)
        self._metadata = EmbeddingIndexMetadata(
            model_id="BAAI/bge-m3",
            model_version="test-revision",
            dimension=4,
            normalized=True,
            dtype="float32",
            max_length=512,
        )

    @property
    def metadata(self) -> EmbeddingIndexMetadata:
        return self._metadata

    def _encode(self, texts: list[str], batch_size: int) -> Sequence[Sequence[float]]:
        return [VEC for _ in texts]


def _seed_admitted_chunk(
    db: Session,
    *,
    evidence_id: str,
    chunk_id: str,
    text: str,
    index: QdrantIndex,
    metadata: dict | None = None,
) -> None:
    ver_id = f"evv_{evidence_id[3:]}"
    doc_id = f"doc_{evidence_id[3:]}"
    db.add(
        EvidenceRow(
            id=evidence_id,
            case_id="case_t",
            kind="report",
            title=evidence_id,
            media_type="pdf",
            owner_principal_id="prin_pros",
            current_version_id=ver_id,
            created_by="prin_pros",
        )
    )
    db.add(
        EvidenceVersionRow(
            id=ver_id,
            evidence_id=evidence_id,
            case_id="case_t",
            sha256=evidence_id.encode().hex().ljust(64, "0")[:64],
            file_uri=f"file:///{ver_id}.pdf",
            size_bytes=64,
            uploaded_at=NOW,
        )
    )
    db.add(
        DocumentRow(
            id=doc_id,
            evidence_version_id=ver_id,
            page_count=1,
            parse_status="parsed",
            parser_name="baseline",
            parser_version="1.0",
        )
    )
    db.add(
        ExtractedChunkRow(
            id=chunk_id,
            document_id=doc_id,
            chunk_index=0,
            text=text,
            locator={"page": 1},
            source_kind="original",
            extractor="baseline",
            extractor_version="1.0",
            confidence=0.9,
            extracted_ts=NOW,
            label={"scope_kind": "record"},
        )
    )
    sub_id = f"sub_{evidence_id[3:]}"
    db.add(
        EvidenceSubmissionRow(
            id=sub_id,
            evidence_id=evidence_id,
            submitted_by="prin_pros",
            trial_id="trial_t",
            status="admitted",
        )
    )
    db.add(
        AdmissibilityDecisionRow(
            id=f"adm_{evidence_id[3:]}",
            submission_id=sub_id,
            decision="admitted",
            reasoning_ref="admitted",
        )
    )
    db.commit()
    index.upsert(
        ScopeKey.for_record("case_t"),
        [IndexPoint(chunk_id, evidence_id, text, VEC, metadata or {})],
    )


@pytest.fixture()
def setup_world():
    engine = create_engine("sqlite:///:memory:")
    AppBase.metadata.create_all(engine)
    qdrant = QdrantClient(":memory:")
    with sessionmaker(bind=engine)() as db:
        db.add(UserRow(id="usr_1", email="owner@example.test"))
        db.add(
            CaseRow(
                id="case_t",
                owner_id="usr_1",
                title="Temporal Case",
                jurisdiction_profile="fictional",
                generator_version="test-1.0",
                seed=7,
            )
        )
        db.add(TrialRow(id="trial_t", case_id="case_t", state_version=1))
        db.add(
            AgentRow(
                id="agt_pros",
                case_id="case_t",
                principal_id="prin_pros",
                role="prosecutor",
                policy_id="pol_default",
                model_profile="default",
            )
        )
        db.commit()

        embedder = _StubEmbedder()
        index = QdrantIndex(
            qdrant,
            embedding=embedder.metadata,
            collection_prefix="test_",
            create_payload_indexes=False,
        )
        svc = PermissionAwareRetrievalService(PermissionService(db), HybridRetriever(index))
        yield db, index, TemporalRetriever(svc)
    qdrant.close()
    engine.dispose()


def test_retrieves_2130_including_offset_corrected_cctv(setup_world) -> None:
    db, index, temporal = setup_world

    # CCTV displays 21:45, running 15 minutes (+900s) ahead -> corrected 21:30.
    cctv_hyp = create_clock_offset_hypothesis(
        evidence_id="ev_cctv",
        offset_seconds=900,
        basis="CCTV DVR clock ran 15 min fast vs NTP log",
        support_refs=[EvidenceRef(evidence_id="ev_ntp")],
        confidence=0.9,
        asserted_by="prin_pros",
    )
    cctv_bundle = TimeModelBundle(
        timestamps=TimeSet(
            uploaded_at=NOW,
            displayed_time=TimeValue(
                value=datetime(2026, 12, 16, 21, 45, tzinfo=UTC),
                precision=TimePrecision.MINUTE,
                confidence=1.0,
                source="cctv_overlay",
            ),
        ),
        offset_hypotheses=(cctv_hyp,),
    )
    _seed_admitted_chunk(
        db,
        evidence_id="ev_cctv",
        chunk_id="chk_cctv",
        text="CCTV overlay shows figure at rear gate at 21:45.",
        index=index,
        metadata={"time_model": time_model_to_storage(cctv_bundle)},
    )
    _seed_admitted_chunk(
        db,
        evidence_id="ev_log",
        chunk_id="chk_log",
        text="Guard log records alarm beep at 21:30.",
        index=index,
    )
    _seed_admitted_chunk(
        db,
        evidence_id="ev_morning",
        chunk_id="chk_morning",
        text="Delivery van arrived at 08:15.",
        index=index,
    )

    window = TimeWindow(
        target=datetime(2026, 12, 16, 21, 30, tzinfo=UTC),
        tolerance_seconds=300,
    )
    resp = temporal.retrieve(
        RetrievalRequest("prin_pros", "trial_t", "case_t", "gate alarm"),
        window=window,
        reference_date=REF_DATE,
        query_vector=VEC,
    )

    ids = [item.hit.chunk_id for item in resp.hits]
    assert set(ids) == {"chk_cctv", "chk_log"}
    assert "chk_morning" not in ids

    cctv_hit = next(item for item in resp.hits if item.hit.chunk_id == "chk_cctv")
    assert cctv_hit.displayed_time == datetime(2026, 12, 16, 21, 45, tzinfo=UTC)
    assert cctv_hit.corrected_time == datetime(2026, 12, 16, 21, 30, tzinfo=UTC)
    assert cctv_hit.offset_seconds == 900
    assert cctv_hit.time_confidence == pytest.approx(0.9)


def test_min_confidence_and_include_displayed_controls(setup_world) -> None:
    db, index, temporal = setup_world
    low_hyp = create_clock_offset_hypothesis(
        evidence_id="ev_cctv",
        offset_seconds=900,
        basis="Unconfirmed guess",
        support_refs=[EvidenceRef(evidence_id="ev_note")],
        confidence=0.3,
        asserted_by="prin_pros",
    )
    bundle = TimeModelBundle(
        timestamps=TimeSet(
            uploaded_at=NOW,
            displayed_time=TimeValue(
                value=datetime(2026, 12, 16, 21, 45, tzinfo=UTC),
                precision=TimePrecision.MINUTE,
                confidence=1.0,
                source="cctv",
            ),
        ),
        offset_hypotheses=(low_hyp,),
    )
    _seed_admitted_chunk(
        db,
        evidence_id="ev_cctv",
        chunk_id="chk_cctv",
        text="CCTV shows 21:45.",
        index=index,
        metadata={"time_model": time_model_to_storage(bundle)},
    )

    # Low-confidence hypothesis dropped when min_confidence=0.5.
    w_strict = TimeWindow(
        target=datetime(2026, 12, 16, 21, 30, tzinfo=UTC),
        tolerance_seconds=60,
        min_confidence=0.5,
    )
    resp_strict = temporal.retrieve(
        RetrievalRequest("prin_pros", "trial_t", "case_t", "CCTV"),
        window=w_strict,
        query_vector=VEC,
    )
    assert resp_strict.hits == ()

    # Excluding displayed time still excludes uncorrected 21:45 when querying 21:45.
    w_no_disp = TimeWindow(
        target=datetime(2026, 12, 16, 21, 45, tzinfo=UTC),
        tolerance_seconds=60,
        include_displayed=False,
    )
    resp_no_disp = temporal.retrieve(
        RetrievalRequest("prin_pros", "trial_t", "case_t", "CCTV"),
        window=w_no_disp,
        query_vector=VEC,
    )
    assert resp_no_disp.hits == ()


def test_filter_unmatched_false_keeps_and_ranks_matched_first(setup_world) -> None:
    db, index, temporal = setup_world
    _seed_admitted_chunk(
        db,
        evidence_id="ev_1",
        chunk_id="chk_1",
        text="Event at 21:30.",
        index=index,
    )
    _seed_admitted_chunk(
        db,
        evidence_id="ev_2",
        chunk_id="chk_2",
        text="Event at 09:00.",
        index=index,
    )

    window = TimeWindow(
        target=datetime(2026, 12, 16, 21, 30, tzinfo=UTC),
        tolerance_seconds=60,
    )
    resp = temporal.retrieve(
        RetrievalRequest("prin_pros", "trial_t", "case_t", "Event"),
        window=window,
        reference_date=REF_DATE,
        query_vector=VEC,
        filter_unmatched=False,
    )

    assert [item.hit.chunk_id for item in resp.hits] == ["chk_1", "chk_2"]
    assert resp.hits[0].matched is True
    assert resp.hits[1].matched is False


def test_unauthorized_spectator_gets_empty_temporal_response(setup_world) -> None:
    db, index, temporal = setup_world
    _seed_admitted_chunk(
        db,
        evidence_id="ev_1",
        chunk_id="chk_1",
        text="Event at 21:30.",
        index=index,
    )

    window = TimeWindow(
        target=datetime(2026, 12, 16, 21, 30, tzinfo=UTC),
        tolerance_seconds=60,
    )
    resp = temporal.retrieve(
        RetrievalRequest("spectator", "trial_t", "case_t", "Event"),
        window=window,
        query_vector=VEC,
    )

    assert resp.hits == ()
    assert not hasattr(resp, "excluded_count")


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"start": datetime(2026, 12, 16, 21, 30)},  # naive datetime
        {
            "start": datetime(2026, 12, 16, 22, 0, tzinfo=UTC),
            "end": datetime(2026, 12, 16, 21, 0, tzinfo=UTC),
        },
        {"target": NOW, "tolerance_seconds": -1},
        {"target": NOW, "min_confidence": 1.5},
        {"target": NOW, "boost_weight": -0.2},
    ],
)
def test_time_window_rejects_invalid_inputs(kwargs: dict) -> None:
    with pytest.raises(IndexQueryError):
        TimeWindow(**kwargs)
