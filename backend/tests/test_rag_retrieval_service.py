"""Permission-aware retrieval, canary leak and post-check tests (RAG-008)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest
from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata, EmbeddingService
from yourguilty.case_intelligence.index import (
    IndexingPipeline,
    QdrantIndex,
    ScopeManager,
)
from yourguilty.case_intelligence.retrieval import (
    BGEReranker,
    HybridRetriever,
    PermissionAwareRetrievalService,
    RetrievalRequest,
    RetrievalResponse,
)
from yourguilty.permissions import PermissionService
from yourguilty.store.db import AppBase
from yourguilty.store.models.access import (
    AdmissibilityDecisionRow,
    EvidenceGrantRow,
    EvidenceSubmissionRow,
)
from yourguilty.store.models.core import AgentRow, CaseRow, UserRow
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialRow

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
VEC = (1.0, 0.0, 0.0, 0.0)


class _RecordingEmbedder(EmbeddingService):
    def __init__(self) -> None:
        super().__init__(batch_size=8, normalize=True)
        self.calls: list[list[str]] = []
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
        self.calls.append(list(texts))
        return [VEC for _ in texts]


class _AuditSink:
    def __init__(self) -> None:
        self.events: list = []

    def record(self, event) -> None:
        self.events.append(event)


class _SpyReranker:
    """Fake FlagReranker model that records texts seen and optionally triggers a hook."""

    def __init__(self, scores: dict[str, float], on_score=None) -> None:
        self.seen_texts: list[str] = []
        self._scores = scores
        self._on_score = on_score

    def compute_score(self, pairs, max_length=512):
        self.seen_texts.extend(pair[1] for pair in pairs)
        if self._on_score is not None:
            self._on_score()
        return [self._scores.get(pair[1], 0.5) for pair in pairs]


@pytest.fixture()
def world():
    engine = create_engine("sqlite:///:memory:")
    AppBase.metadata.create_all(engine)
    qdrant = QdrantClient(":memory:")
    with sessionmaker(bind=engine)() as db:
        db.add(UserRow(id="usr_1", email="owner@example.test"))
        db.add(
            CaseRow(
                id="case_a",
                owner_id="usr_1",
                title="Case A",
                jurisdiction_profile="fictional",
                generator_version="test-1.0",
                seed=1,
            )
        )
        db.add(TrialRow(id="trial_a", case_id="case_a", state_version=1))
        for aid, pid, role in (
            ("agt_pros", "prin_pros", "prosecutor"),
            ("agt_def", "prin_def", "defense"),
            ("agt_judge", "prin_judge", "judge"),
            ("agt_juror", "prin_juror", "juror"),
        ):
            db.add(
                AgentRow(
                    id=aid,
                    case_id="case_a",
                    principal_id=pid,
                    role=role,
                    policy_id="pol_default",
                    model_profile="default",
                )
            )
        db.commit()

        embedder = _RecordingEmbedder()
        index = QdrantIndex(
            qdrant,
            embedding=embedder.metadata,
            collection_prefix="test_",
            create_payload_indexes=False,
        )
        sink = _AuditSink()
        mgr = ScopeManager(index, sink)
        pipeline = IndexingPipeline(db, index, mgr, embedder)
        permissions = PermissionService(db)
        hybrid = HybridRetriever(index, embedder)
        yield db, qdrant, index, pipeline, permissions, hybrid, embedder
    qdrant.close()
    engine.dispose()


def _seed_chunk(
    db: Session,
    *,
    evidence_id: str,
    chunk_id: str,
    text: str,
    owner: str,
    label: dict,
    grant_to: str | None = None,
    submitted: bool = False,
    admitted: bool = False,
) -> None:
    ver_id = f"evv_{evidence_id[3:]}"
    doc_id = f"doc_{evidence_id[3:]}"
    db.add(
        EvidenceRow(
            id=evidence_id,
            case_id="case_a",
            kind="report",
            title=evidence_id,
            media_type="pdf",
            owner_principal_id=owner,
            current_version_id=ver_id,
            created_by=owner,
        )
    )
    db.add(
        EvidenceVersionRow(
            id=ver_id,
            evidence_id=evidence_id,
            case_id="case_a",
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
            label=label,
        )
    )
    if grant_to is not None:
        db.add(
            EvidenceGrantRow(
                id=f"grt_{evidence_id}_{grant_to}",
                evidence_id=evidence_id,
                principal_id=grant_to,
            )
        )
    if submitted:
        sub_id = f"sub_{evidence_id[3:]}"
        db.add(
            EvidenceSubmissionRow(
                id=sub_id,
                evidence_id=evidence_id,
                submitted_by=owner,
                trial_id="trial_a",
                status="admitted" if admitted else "submitted",
            )
        )
        if admitted:
            db.add(
                AdmissibilityDecisionRow(
                    id=f"adm_{evidence_id[3:]}",
                    submission_id=sub_id,
                    decision="admitted",
                    reasoning_ref="admitted on record",
                )
            )
    db.commit()


def test_canary_isolation_across_dense_lexical_and_rerank(world) -> None:
    db, _, _, pipeline, permissions, hybrid, _ = world
    _seed_chunk(
        db,
        evidence_id="ev_pros_only",
        chunk_id="chk_pros",
        text="CANARY-PROS-ONLY Exhibit P-4 at 21:30",
        owner="prin_pros",
        label={"scope_kind": "principals", "principals": ["prin_pros"]},
        grant_to="prin_pros",
    )
    _seed_chunk(
        db,
        evidence_id="ev_record",
        chunk_id="chk_rec",
        text="Exhibit P-4 admitted testimony at 21:30",
        owner="prin_pros",
        label={"scope_kind": "record"},
        grant_to="prin_pros",
        submitted=True,
        admitted=True,
    )
    _seed_chunk(
        db,
        evidence_id="ev_judge",
        chunk_id="chk_judge",
        text="CANARY-JUDGE-SUBMITTED Exhibit P-4 at 21:30",
        owner="prin_pros",
        label={"scope_kind": "principals", "principals": ["prin_pros"]},
        grant_to="prin_pros",
        submitted=True,
        admitted=False,
    )
    pipeline.index_evidence("ev_pros_only")
    pipeline.index_evidence("ev_record")
    pipeline.index_evidence("ev_judge")
    pipeline.handle_submission(
        "ev_judge",
        submitter_principal_id="prin_pros",
        trigger_event_id="evt_sub_j",
    )

    spy = _SpyReranker({})
    reranker = BGEReranker(device="cpu", min_candidates_to_rerank=1, model_factory=lambda **_: spy)
    service = PermissionAwareRetrievalService(permissions, hybrid, reranker=reranker)

    def_resp = service.retrieve(
        RetrievalRequest(
            principal_id="prin_def",
            trial_id="trial_a",
            case_id="case_a",
            query="Exhibit P-4 21:30",
        ),
        query_vector=VEC,
    )
    juror_resp = service.retrieve(
        RetrievalRequest(
            principal_id="prin_juror",
            trial_id="trial_a",
            case_id="case_a",
            query="Exhibit P-4 21:30",
        ),
        query_vector=VEC,
    )

    assert [h.chunk_id for h in def_resp.hits] == ["chk_rec"]
    assert [h.chunk_id for h in juror_resp.hits] == ["chk_rec"]
    assert all("CANARY-PROS-ONLY" not in text for text in spy.seen_texts)
    assert all("CANARY-JUDGE-SUBMITTED" not in text for text in spy.seen_texts)
    # Response never exposes exclusion counts or reasons.
    assert not hasattr(def_resp, "excluded_count")
    assert not hasattr(def_resp, "denied_reasons")


def test_unauthorized_callers_receive_identical_empty_response(world) -> None:
    db, _, _, pipeline, permissions, hybrid, embedder = world
    _seed_chunk(
        db,
        evidence_id="ev_1",
        chunk_id="chk_1",
        text="Exhibit P-4 at 21:30",
        owner="prin_pros",
        label={"scope_kind": "record"},
        submitted=True,
        admitted=True,
    )
    pipeline.index_evidence("ev_1")
    embedder.calls.clear()

    service = PermissionAwareRetrievalService(permissions, hybrid)
    responses = [
        service.retrieve(
            RetrievalRequest("spectator", "trial_a", "case_a", "Exhibit P-4")
        ),
        service.retrieve(
            RetrievalRequest("prin_unknown", "trial_a", "case_a", "Exhibit P-4")
        ),
        service.retrieve(
            RetrievalRequest("prin_pros", "trial_missing", "case_a", "Exhibit P-4")
        ),
        service.retrieve(
            RetrievalRequest("prin_pros", "trial_a", "case_other", "Exhibit P-4")
        ),
    ]

    expected = RetrievalResponse(hits=(), rerank_applied=False, rerank_latency_ms=None)
    assert all(resp == expected for resp in responses)
    assert embedder.calls == []


def test_mid_flight_revocation_dropped_by_final_post_check(world) -> None:
    db, _, _, pipeline, permissions, hybrid, _ = world
    _seed_chunk(
        db,
        evidence_id="ev_1",
        chunk_id="chk_1",
        text="First item Exhibit P-4",
        owner="prin_pros",
        label={"scope_kind": "principals", "principals": ["prin_pros", "prin_def"]},
        grant_to="prin_def",
    )
    _seed_chunk(
        db,
        evidence_id="ev_2",
        chunk_id="chk_2",
        text="Second item Exhibit P-4",
        owner="prin_pros",
        label={"scope_kind": "principals", "principals": ["prin_pros", "prin_def"]},
        grant_to="prin_def",
    )
    pipeline.index_evidence("ev_1")
    pipeline.index_evidence("ev_2")

    def _revoke_ev1() -> None:
        grant = db.get(EvidenceGrantRow, "grt_ev_1_prin_def")
        assert grant is not None
        grant.revoked_at = NOW
        db.commit()
        permissions.clear_cache()

    spy = _SpyReranker(
        {"First item Exhibit P-4": 0.99, "Second item Exhibit P-4": 0.50},
        on_score=_revoke_ev1,
    )
    reranker = BGEReranker(device="cpu", model_factory=lambda **_: spy)
    service = PermissionAwareRetrievalService(permissions, hybrid, reranker=reranker)

    resp = service.retrieve(
        RetrievalRequest("prin_def", "trial_a", "case_a", "Exhibit P-4"),
        query_vector=VEC,
    )

    assert [h.chunk_id for h in resp.hits] == ["chk_2"]
    assert resp.rerank_applied is True


def test_agents_cannot_import_vector_index_contract_present() -> None:
    config = Path(__file__).resolve().parents[1] / ".importlinter"
    text = config.read_text(encoding="utf-8")
    assert "agents-no-direct-index" in text
    assert "yourguilty.case_intelligence.index" in text
    assert "qdrant_client" in text
