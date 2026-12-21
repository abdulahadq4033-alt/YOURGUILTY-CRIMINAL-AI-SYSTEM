"""Per-policy retrieval leak, budget and escalation tests (RAG-014)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

import pytest
from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata, EmbeddingService
from yourguilty.case_intelligence.index import IndexPoint, QdrantIndex, ScopeKey
from yourguilty.case_intelligence.policies import (
    PolicyEnforcedRetriever,
    PolicyViolationError,
    RetrievalPolicyName,
    RetrievalPolicyRegistry,
)
from yourguilty.case_intelligence.retrieval import (
    ClaimQuery,
    HybridRetriever,
    PermissionAwareRetrievalService,
    TimeWindow,
)
from yourguilty.domain.enums import Role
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


def _seed(
    db: Session,
    index: QdrantIndex,
    *,
    evidence_id: str,
    chunk_id: str,
    text: str,
    owner: str,
    scope: ScopeKey,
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
            case_id="case_p",
            kind="doc",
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
            case_id="case_p",
            sha256=evidence_id.encode().hex().ljust(64, "0")[:64],
            file_uri=f"file:///{ver_id}.pdf",
            size_bytes=32,
            uploaded_at=NOW,
        )
    )
    db.add(
        DocumentRow(
            id=doc_id,
            evidence_version_id=ver_id,
            page_count=1,
            parse_status="parsed",
            parser_name="b",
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
            extractor="b",
            extractor_version="1.0",
            confidence=1.0,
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
                trial_id="trial_p",
                status="admitted" if admitted else "submitted",
            )
        )
        if admitted:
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
def policy_world():
    engine = create_engine("sqlite:///:memory:")
    AppBase.metadata.create_all(engine)
    qdrant = QdrantClient(":memory:")
    with sessionmaker(bind=engine)() as db:
        db.add(UserRow(id="usr_1", email="u@e.test"))
        db.add(
            CaseRow(
                id="case_p",
                owner_id="usr_1",
                title="Policy Case",
                jurisdiction_profile="fictional",
                generator_version="1.0",
                seed=1,
            )
        )
        db.add(TrialRow(id="trial_p", case_id="case_p", state_version=1))
        for aid, pid, role in (
            ("agt_judge", "prin_judge", "judge"),
            ("agt_pros", "prin_pros", "prosecutor"),
            ("agt_def", "prin_def", "defense"),
            ("agt_det", "prin_det", "detective"),
            ("agt_wit", "prin_wit", "witness"),
            ("agt_sus", "prin_sus", "suspect"),
            ("agt_jur", "prin_jur", "juror"),
        ):
            db.add(
                AgentRow(
                    id=aid,
                    case_id="case_p",
                    principal_id=pid,
                    role=role,
                    policy_id="pol",
                    model_profile="m",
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
        # Seed five scopes: record, judge_review, private:wit, private:pros, private:judge.
        _seed(
            db,
            index,
            evidence_id="ev_rec",
            chunk_id="chk_rec",
            text="CASE-WIDE RECORD Exhibit P-4 21:30",
            owner="prin_pros",
            scope=ScopeKey.for_record("case_p"),
            label={"scope_kind": "record"},
            submitted=True,
            admitted=True,
        )
        _seed(
            db,
            index,
            evidence_id="ev_sub",
            chunk_id="chk_sub",
            text="JUDGE-REVIEW SUBMITTED Exhibit P-4 21:30",
            owner="prin_pros",
            scope=ScopeKey.for_judge_review("case_p"),
            label={"scope_kind": "record"},
            submitted=True,
            admitted=False,
        )
        _seed(
            db,
            index,
            evidence_id="ev_pros_priv",
            chunk_id="chk_pros_priv",
            text="CANARY-PROS-PRIVATE Exhibit P-4 21:30",
            owner="prin_pros",
            scope=ScopeKey.for_private("case_p", "prin_pros"),
            label={"scope_kind": "principals", "principals": ["prin_pros"]},
            grant_to="prin_pros",
        )
        _seed(
            db,
            index,
            evidence_id="ev_judge_priv",
            chunk_id="chk_judge_priv",
            text="CANARY-JUDGE-PRIVATE Exhibit P-4 21:30",
            owner="prin_judge",
            scope=ScopeKey.for_private("case_p", "prin_judge"),
            label={"scope_kind": "principals", "principals": ["prin_judge"]},
            grant_to="prin_judge",
        )
        _seed(
            db,
            index,
            evidence_id="ev_wit_self",
            chunk_id="chk_wit_self",
            text="WITNESS-OWN-SHEET Exhibit P-4 21:30",
            owner="prin_wit",
            scope=ScopeKey.for_private("case_p", "prin_wit"),
            label={"scope_kind": "principals", "principals": ["prin_wit"]},
            grant_to="prin_wit",
        )

        permissions = PermissionService(db)
        svc = PermissionAwareRetrievalService(permissions, HybridRetriever(index, embedder))
        yield db, PolicyEnforcedRetriever(permissions, svc)
    qdrant.close()
    engine.dispose()


def test_registry_covers_all_six_policies_and_exports_config() -> None:
    registry = RetrievalPolicyRegistry()
    exported = registry.export_config()
    assert set(exported) == {
        "controlled_record",
        "adversarial_heavy",
        "adversarial_contradiction",
        "investigation_full",
        "restricted_self",
        "record_only",
    }
    assert registry.for_role(Role.WITNESS).name is RetrievalPolicyName.RESTRICTED_SELF
    assert registry.for_role(Role.SUSPECT).name is RetrievalPolicyName.RESTRICTED_SELF
    assert registry.for_role(Role.JUDGE).name is RetrievalPolicyName.CONTROLLED_RECORD
    assert registry.for_role(Role.JUROR).name is RetrievalPolicyName.RECORD_ONLY


def test_witness_cannot_retrieve_case_wide_data(policy_world) -> None:
    _, retriever = policy_world
    ctx = retriever.retrieve_context(
        principal_id="prin_wit",
        trial_id="trial_p",
        case_id="case_p",
        query="Exhibit P-4 21:30",
        query_vector=VEC,
    )
    assert [p.chunk_id for p in ctx.passages] == ["chk_wit_self"]
    assert "CASE-WIDE RECORD" not in ctx.formatted_text
    assert "JUDGE-REVIEW" not in ctx.formatted_text
    assert "CANARY-PROS-PRIVATE" not in ctx.formatted_text


def test_judge_cannot_retrieve_private_evidence(policy_world) -> None:
    _, retriever = policy_world
    ctx = retriever.retrieve_context(
        principal_id="prin_judge",
        trial_id="trial_p",
        case_id="case_p",
        query="Exhibit P-4 21:30",
        query_vector=VEC,
    )
    assert {p.chunk_id for p in ctx.passages} == {"chk_rec", "chk_sub"}
    assert "CANARY-PROS-PRIVATE" not in ctx.formatted_text
    assert "CANARY-JUDGE-PRIVATE" not in ctx.formatted_text
    assert "WITNESS-OWN-SHEET" not in ctx.formatted_text


def test_juror_sees_record_only(policy_world) -> None:
    _, retriever = policy_world
    ctx = retriever.retrieve_context(
        principal_id="prin_jur",
        trial_id="trial_p",
        case_id="case_p",
        query="Exhibit P-4 21:30",
        query_vector=VEC,
    )
    assert [p.chunk_id for p in ctx.passages] == ["chk_rec"]


def test_policy_escalation_and_forbidden_techniques_blocked(policy_world) -> None:
    _, retriever = policy_world
    with pytest.raises(PolicyViolationError):
        retriever.retrieve_context(
            principal_id="prin_wit",
            trial_id="trial_p",
            case_id="case_p",
            query="Exhibit P-4",
            requested_policy=RetrievalPolicyName.INVESTIGATION_FULL,
            query_vector=VEC,
        )
    with pytest.raises(PolicyViolationError):
        retriever.retrieve_context(
            principal_id="prin_wit",
            trial_id="trial_p",
            case_id="case_p",
            query="Exhibit P-4",
            claim=ClaimQuery(text="claim", intent="contradict"),
            query_vector=VEC,
        )
    with pytest.raises(PolicyViolationError):
        retriever.retrieve_context(
            principal_id="prin_jur",
            trial_id="trial_p",
            case_id="case_p",
            query="Exhibit P-4",
            time_window=TimeWindow(target=NOW, tolerance_seconds=60),
            query_vector=VEC,
        )


def test_spectator_gets_empty_context(policy_world) -> None:
    _, retriever = policy_world
    ctx = retriever.retrieve_context(
        principal_id="spectator",
        trial_id="trial_p",
        case_id="case_p",
        query="Exhibit P-4",
        query_vector=VEC,
    )
    assert ctx.passages == ()
    assert ctx.formatted_text == ""
