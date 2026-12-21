"""Claim-oriented retrieval tests: intents, counter-evidence and isolation (RAG-012)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

import pytest
from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.case_intelligence.claims import ClaimLedgerService
from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata, EmbeddingService
from yourguilty.case_intelligence.index import IndexPoint, IndexQueryError, QdrantIndex, ScopeKey
from yourguilty.case_intelligence.retrieval import (
    MAX_EXPANDED_QUERIES,
    ClaimQuery,
    ClaimRetriever,
    HybridRetriever,
    PermissionAwareRetrievalService,
    TemporalRetriever,
    expand_claim_queries,
)
from yourguilty.domain.enums import AccessScopeKind, Channel
from yourguilty.domain.models import AccessLabel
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
from yourguilty.store.models.trial import TrialEventRow, TrialRow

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


def _seed_chunk(
    db: Session,
    index: QdrantIndex,
    *,
    evidence_id: str,
    chunk_id: str,
    text: str,
    scope: ScopeKey,
    label: dict,
    grant_to: str | None = None,
    admitted: bool = False,
) -> None:
    ver_id = f"evv_{evidence_id[3:]}"
    doc_id = f"doc_{evidence_id[3:]}"
    db.add(
        EvidenceRow(
            id=evidence_id,
            case_id="case_clm",
            kind="statement",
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
            case_id="case_clm",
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
    if admitted:
        sub_id = f"sub_{evidence_id[3:]}"
        db.add(
            EvidenceSubmissionRow(
                id=sub_id,
                evidence_id=evidence_id,
                submitted_by="prin_pros",
                trial_id="trial_clm",
                status="admitted",
            )
        )
        db.add(
            AdmissibilityDecisionRow(
                id=f"adm_{evidence_id[3:]}",
                submission_id=sub_id,
                decision="admitted",
                reasoning_ref="ok",
            )
        )
    db.commit()
    index.upsert(scope, [IndexPoint(chunk_id, evidence_id, text, VEC)])


@pytest.fixture()
def world():
    engine = create_engine("sqlite:///:memory:")
    AppBase.metadata.create_all(engine)
    qdrant = QdrantClient(":memory:")
    with sessionmaker(bind=engine)() as db:
        db.add(UserRow(id="usr_1", email="owner@example.test"))
        db.add(
            CaseRow(
                id="case_clm",
                owner_id="usr_1",
                title="Claim Retrieval Case",
                jurisdiction_profile="fictional",
                generator_version="test-1.0",
                seed=9,
            )
        )
        db.add(TrialRow(id="trial_clm", case_id="case_clm", state_version=1))
        for aid, pid, role in (
            ("agt_pros", "prin_pros", "prosecutor"),
            ("agt_def", "prin_def", "defense"),
        ):
            db.add(
                AgentRow(
                    id=aid,
                    case_id="case_clm",
                    principal_id=pid,
                    role=role,
                    policy_id="pol_default",
                    model_profile="default",
                )
            )
        db.add(
            TrialEventRow(
                id="evt_base",
                trial_id="trial_clm",
                seq=1,
                type="testimony",
                channel=Channel.RECORD.value,
                principal_scope=[],
                payload={},
                idempotency_key="base",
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
        permissions = PermissionService(db)
        svc = PermissionAwareRetrievalService(permissions, HybridRetriever(index, embedder))
        temporal = TemporalRetriever(svc)
        ledger = ClaimLedgerService(db, permissions)
        yield (
            db,
            index,
            ledger,
            ClaimRetriever(svc, temporal_retriever=temporal, claim_ledger=ledger),
        )
    qdrant.close()
    engine.dispose()


def test_query_expansion_is_bounded_and_deterministic() -> None:
    claim = ClaimQuery(
        text="Rohan was inside the cafe at 21:30",
        entities=("Rohan",),
        location="cafe",
        time_ref=NOW,
        intent="contradict",
    )
    queries = expand_claim_queries(claim)
    assert 1 <= len(queries) <= MAX_EXPANDED_QUERIES
    assert queries == expand_claim_queries(claim)


def test_contradict_intent_finds_counter_evidence_and_hides_private(world) -> None:
    db, index, _, retriever = world
    rec = ScopeKey.for_record("case_clm")
    pros = ScopeKey.for_private("case_clm", "prin_pros")

    _seed_chunk(
        db,
        index,
        evidence_id="ev_sup",
        chunk_id="chk_sup",
        text="Receipt confirms Rohan stayed inside the cafe at 21:30.",
        scope=rec,
        label={"scope_kind": "record"},
        admitted=True,
    )
    _seed_chunk(
        db,
        index,
        evidence_id="ev_ctr",
        chunk_id="chk_ctr",
        text="Guard log states Rohan was absent from the cafe; door alarm fired at 21:45.",
        scope=rec,
        label={"scope_kind": "record"},
        admitted=True,
    )
    _seed_chunk(
        db,
        index,
        evidence_id="ev_priv",
        chunk_id="chk_priv",
        text="CANARY-PROS-ONLY Rohan was never at the cafe at 21:30.",
        scope=pros,
        label={"scope_kind": "principals", "principals": ["prin_pros"]},
        grant_to="prin_pros",
    )

    claim = ClaimQuery(
        text="Rohan was at the cafe at 21:30",
        claim_type="location",
        entities=("Rohan",),
        location="cafe",
        expected_value="21:30",
        time_ref=NOW,
        intent="contradict",
    )
    def_resp = retriever.retrieve(
        principal_id="prin_def",
        trial_id="trial_clm",
        case_id="case_clm",
        claim=claim,
        query_vector=VEC,
    )

    assert def_resp.hits[0].hit.chunk_id == "chk_ctr"
    assert def_resp.hits[0].relation_hint == "contradicts_hint"
    assert all("CANARY-PROS-ONLY" not in p.hit.text for p in def_resp.hits)


def test_support_intent_prefers_corroborating_passage(world) -> None:
    db, index, _, retriever = world
    rec = ScopeKey.for_record("case_clm")
    _seed_chunk(
        db,
        index,
        evidence_id="ev_sup",
        chunk_id="chk_sup",
        text="Receipt confirms Rohan sat inside the cafe at 21:30.",
        scope=rec,
        label={"scope_kind": "record"},
        admitted=True,
    )
    _seed_chunk(
        db,
        index,
        evidence_id="ev_ctr",
        chunk_id="chk_ctr",
        text="Guard log states Rohan was absent from the cafe at 21:30.",
        scope=rec,
        label={"scope_kind": "record"},
        admitted=True,
    )

    claim = ClaimQuery(
        text="Rohan was at the cafe at 21:30",
        entities=("Rohan",),
        location="cafe",
        expected_value="21:30",
        intent="support",
    )
    resp = retriever.retrieve(
        principal_id="prin_def",
        trial_id="trial_clm",
        case_id="case_clm",
        claim=claim,
        query_vector=VEC,
    )

    assert resp.hits[0].hit.chunk_id == "chk_sup"
    assert resp.hits[0].relation_hint == "supports_hint"


def test_hidden_claim_id_returns_empty_response(world) -> None:
    db, index, ledger, retriever = world
    pros = ScopeKey.for_private("case_clm", "prin_pros")
    _seed_chunk(
        db,
        index,
        evidence_id="ev_1",
        chunk_id="chk_1",
        text="Rohan entered at 21:30.",
        scope=pros,
        label={"scope_kind": "principals", "principals": ["prin_pros"]},
        grant_to="prin_pros",
    )
    private_claim = ledger.create_claim(
        case_id="case_clm",
        trial_id="trial_clm",
        speaker_principal_id="prin_pros",
        text="Private prosecution claim.",
        source_event_id="evt_base",
        source_labels=[
            AccessLabel(
                scope_kind=AccessScopeKind.PRINCIPALS,
                principals=frozenset({"prin_pros"}),
            )
        ],
    )

    resp = retriever.retrieve(
        principal_id="prin_def",
        trial_id="trial_clm",
        case_id="case_clm",
        claim=ClaimQuery(text="Rohan", claim_id=private_claim.claim_id, intent="support"),
        query_vector=VEC,
    )
    assert resp.hits == ()


def test_claim_query_validation() -> None:
    with pytest.raises(IndexQueryError):
        ClaimQuery(text="   ")
    with pytest.raises(IndexQueryError):
        ClaimQuery(text="valid", intent="decide")  # type: ignore[arg-type]
