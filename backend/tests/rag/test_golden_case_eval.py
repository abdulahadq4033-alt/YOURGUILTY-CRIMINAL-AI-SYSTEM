"""Golden-case RAG evaluation & permission-precision harness (RAG-019).

Evaluates the real PermissionAwareRetrievalService + HybridRetriever + QdrantIndex
sparse lexical pipeline on ``cases/golden_001/`` across 4 retrieval modes
(dense, lexical-sparse, hybrid RRF, hybrid RRF + rerank) and an RRF ``k`` sweep.

NOTE: Because ``BAAI/bge-m3`` / ``FlagEmbedding`` / ``torch`` are not installed in
this environment, the dense leg uses a deterministic hashed-token bag-of-words
embedder (``_HashedBoWEmbedder``) and reranking uses a deterministic token-overlap
scorer (``_TokenOverlapReranker``). Real neural BGE-M3 embedding/reranking quality
remains ``UNVERIFIED`` until evaluated with GPU dependencies installed.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata, EmbeddingService
from yourguilty.case_intelligence.index import IndexingPipeline, QdrantIndex, ScopeManager
from yourguilty.case_intelligence.retrieval import (
    BGEReranker,
    HybridRetriever,
    PermissionAwareRetrievalService,
    RetrievalRequest,
)
from yourguilty.domain.enums import Role
from yourguilty.permissions import PermissionService
from yourguilty.store.db import AppBase
from yourguilty.store.models.access import EvidenceGrantRow
from yourguilty.store.models.core import AgentRow, CaseRow, UserRow
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialRow
from yourguilty.truth.schemas import CaseBundle

GOLDEN_DIR = Path(__file__).resolve().parents[3] / "cases" / "golden_001"
NOW = datetime(2025, 11, 14, 22, 10, tzinfo=UTC)
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-/:][a-z0-9]+)*")
_DIM = 64


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


class _HashedBoWEmbedder(EmbeddingService):
    """Deterministic local placeholder embedder (NOT BGE-M3)."""

    def __init__(self, dimension: int = _DIM) -> None:
        super().__init__(batch_size=16, normalize=True)
        self._dim = dimension
        self._metadata = EmbeddingIndexMetadata(
            model_id="local-hashed-bow-placeholder",
            model_version="1.0",
            dimension=dimension,
            normalized=True,
            dtype="float32",
            max_length=512,
        )

    @property
    def metadata(self) -> EmbeddingIndexMetadata:
        return self._metadata

    def _encode(self, texts: list[str], batch_size: int) -> Sequence[Sequence[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self._dim
            for tok in _tokenize(text):
                digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest()
                idx = int.from_bytes(digest, "big") % self._dim
                vec[idx] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


class _TokenOverlapRerankerModel:
    """Deterministic token-overlap cross-encoder stand-in for FlagReranker."""

    def compute_score(self, pairs: Sequence[Sequence[str]], max_length: int = 512) -> list[float]:
        scores: list[float] = []
        for query, passage in pairs:
            q_toks = set(_tokenize(query))
            p_toks = set(_tokenize(passage))
            if not q_toks or not p_toks:
                scores.append(0.0)
                continue
            overlap = len(q_toks & p_toks)
            scores.append(overlap / math.sqrt(len(q_toks) * len(p_toks)))
        return scores


class _NoOpAuditSink:
    def record(self, _event) -> None:
        return None


@dataclass(frozen=True)
class EvalQuery:
    query_id: str
    principal_id: str
    query: str
    expected_evidence_ids: frozenset[str]


EVAL_QUERIES: tuple[EvalQuery, ...] = (
    EvalQuery(
        query_id="q1_pros_badge",
        principal_id="prin_pros",
        query="Badge G-07 entered Archive Vault at 21:27:14",
        expected_evidence_ids=frozenset({"ev_03_keycard_log"}),
    ),
    EvalQuery(
        query_id="q2_pros_meera",
        principal_id="prin_pros",
        query="Meera saw Rohan walk through Main Lobby toward East Corridor",
        expected_evidence_ids=frozenset({"ev_05_stmt_meera"}),
    ),
    EvalQuery(
        query_id="q3_pros_latch",
        principal_id="prin_pros",
        query="heard metallic snap Locker L-4 shutting at 21:30",
        expected_evidence_ids=frozenset({"ev_07_stmt_priya"}),
    ),
    EvalQuery(
        query_id="q4_pros_backdated",
        principal_id="prin_pros",
        query="South Gate patrol entry crowded below margin R.K.",
        expected_evidence_ids=frozenset({"ev_02_gate_log"}),
    ),
    EvalQuery(
        query_id="q5_def_alibi",
        principal_id="prin_def",
        query="remained at South Gate guard desk 21:15 to 21:45",
        expected_evidence_ids=frozenset({"ev_08_stmt_rohan"}),
    ),
    EvalQuery(
        query_id="q6_def_arjun_clock",
        principal_id="prin_def",
        query="wall clock above the plant read 21:05 hook 14 gone",
        expected_evidence_ids=frozenset({"ev_06_stmt_arjun"}),
    ),
    EvalQuery(
        query_id="q7_judge_photo",
        principal_id="prin_judge",
        query="Crime-Scene Photo Locker L-4 thread",
        expected_evidence_ids=frozenset({"ev_10_locker_photo"}),
    ),
    EvalQuery(
        query_id="q8_def_cannot_see_keycard",
        principal_id="prin_def",
        query="Badge G-07 ENTER GRANTED 21:27:14",
        expected_evidence_ids=frozenset(),  # Defense has NO grant on ev_03_keycard_log!
    ),
)


def _build_eval_harness():
    bundle = CaseBundle.model_validate_json(
        (GOLDEN_DIR / "bundle" / "case_bundle.json").read_text(encoding="utf-8")
    )
    engine = create_engine("sqlite:///:memory:")
    AppBase.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    embedder = _HashedBoWEmbedder()
    qdrant = QdrantClient(":memory:")
    index = QdrantIndex(
        qdrant,
        embedding=embedder.metadata,
        collection_prefix="yg_eval_",
        create_payload_indexes=False,
    )
    scopes = ScopeManager(index, _NoOpAuditSink())

    session.add(UserRow(id="usr_eval", email="eval@example.test"))
    session.add(
        CaseRow(
            id=bundle.case_id,
            owner_id="usr_eval",
            title=bundle.title,
            jurisdiction_profile=bundle.jurisdiction_profile,
            generator_version=bundle.manifest.generator_version,
            seed=bundle.manifest.seed,
        )
    )
    session.add_all(
        [
            AgentRow(
                id="ag_pros",
                case_id=bundle.case_id,
                principal_id="prin_pros",
                role=Role.PROSECUTOR.value,
                policy_id="pol_pros",
                model_profile="default",
            ),
            AgentRow(
                id="ag_def",
                case_id=bundle.case_id,
                principal_id="prin_def",
                role=Role.DEFENSE.value,
                policy_id="pol_def",
                model_profile="default",
            ),
            AgentRow(
                id="ag_judge",
                case_id=bundle.case_id,
                principal_id="prin_judge",
                role=Role.JUDGE.value,
                policy_id="pol_judge",
                model_profile="default",
            ),
            TrialRow(
                id="trial_eval",
                case_id=bundle.case_id,
                current_phase="PROSECUTION_CASE",
                state_version=1,
            ),
        ]
    )

    grants_by_ev: dict[str, set[str]] = {}
    for principal_id, ev_ids in bundle.initial_distribution.grants_by_principal.items():
        for ev_id in ev_ids:
            grants_by_ev.setdefault(ev_id, set()).add(principal_id)

    for idx, item in enumerate(bundle.evidence):
        ev_id = item.evidence_id
        evv_id = f"evv_{ev_id}"
        doc_id = f"doc_{ev_id}"
        chk_id = f"chk_{ev_id}_0"
        allowed_principals = sorted(grants_by_ev.get(ev_id, set()))
        if item.media_type.value == "text":
            text = (GOLDEN_DIR / "bundle" / item.file_path).read_text(encoding="utf-8")
        else:
            text = f"{item.title}. {item.summary}".strip()

        session.add(
            EvidenceRow(
                id=ev_id,
                case_id=bundle.case_id,
                kind=item.kind,
                title=item.title,
                media_type=item.media_type.value,
                owner_principal_id=item.owner_principal_id,
                current_version_id=evv_id,
                created_by="eval_loader",
            )
        )
        session.add(
            EvidenceVersionRow(
                id=evv_id,
                evidence_id=ev_id,
                case_id=bundle.case_id,
                sha256=item.sha256,
                file_uri=item.file_path,
                size_bytes=max(len(text.encode("utf-8")), 1),
                uploaded_at=NOW,
            )
        )
        session.add(
            DocumentRow(
                id=doc_id,
                evidence_version_id=evv_id,
                page_count=1,
                parse_status="ok",
                parser_name="golden_loader",
                parser_version="1.0",
            )
        )
        session.add(
            ExtractedChunkRow(
                id=chk_id,
                document_id=doc_id,
                chunk_index=0,
                text=text,
                locator={"page": 1},
                source_kind="original",
                extractor="golden_loader",
                extractor_version="1.0",
                confidence=1.0,
                extracted_ts=NOW,
                label={
                    "scope_kind": "principals",
                    "principals": allowed_principals,
                    "derived_from": [ev_id],
                },
            )
        )
        for p_idx, principal_id in enumerate(allowed_principals):
            session.add(
                EvidenceGrantRow(
                    id=f"gr_{idx}_{p_idx}",
                    evidence_id=ev_id,
                    principal_id=principal_id,
                )
            )
    session.commit()

    pipeline = IndexingPipeline(session, index, scopes, embedder)
    for item in bundle.evidence:
        pipeline.index_evidence(item.evidence_id)

    perms = PermissionService(session)
    hybrid = HybridRetriever(index, embedder)
    reranker = BGEReranker(model_factory=lambda *_args, **_kwargs: _TokenOverlapRerankerModel())
    service = PermissionAwareRetrievalService(perms, hybrid, reranker=reranker)
    return engine, session, bundle, perms, service, embedder


def _run_mode(
    *,
    service: PermissionAwareRetrievalService,
    perms: PermissionService,
    embedder: _HashedBoWEmbedder,
    case_id: str,
    dense_weight: float,
    lexical_weight: float,
    use_reranker: bool,
    rrf_k: int = 60,
    top_k: int = 3,
) -> dict[str, float]:
    total_returned = 0
    total_authorized = 0
    pos_queries = 0
    hits_at_1 = 0
    hits_at_3 = 0
    mrr_sum = 0.0

    for eq in EVAL_QUERIES:
        allowed = perms.allowed_evidence_ids(eq.principal_id, "trial_eval")
        qvec = embedder.embed_query(eq.query) if dense_weight > 0 else None
        resp = service.retrieve(
            RetrievalRequest(
                principal_id=eq.principal_id,
                trial_id="trial_eval",
                case_id=case_id,
                query=eq.query,
                top_k=top_k,
                candidate_limit=10,
                rrf_k=rrf_k,
                dense_weight=dense_weight,
                lexical_weight=lexical_weight,
                use_reranker=use_reranker,
            ),
            query_vector=qvec,
        )
        for hit in resp.hits:
            total_returned += 1
            if hit.evidence_id in allowed:
                total_authorized += 1

        if eq.expected_evidence_ids:
            pos_queries += 1
            ranked_ev = [hit.evidence_id for hit in resp.hits]
            if ranked_ev and ranked_ev[0] in eq.expected_evidence_ids:
                hits_at_1 += 1
            if any(ev in eq.expected_evidence_ids for ev in ranked_ev[:3]):
                hits_at_3 += 1
            for rank, ev_id in enumerate(ranked_ev, start=1):
                if ev_id in eq.expected_evidence_ids:
                    mrr_sum += 1.0 / rank
                    break
        else:
            # Negative/unauthorized query must NEVER return the restricted evidence.
            assert "ev_03_keycard_log" not in {hit.evidence_id for hit in resp.hits}

    perm_precision = 1.0 if total_returned == 0 else total_authorized / total_returned
    return {
        "permission_precision": perm_precision,
        "hit_at_1": hits_at_1 / pos_queries,
        "recall_at_3": hits_at_3 / pos_queries,
        "mrr": mrr_sum / pos_queries,
        "total_returned": float(total_returned),
    }


def test_golden_case_rag_eval_modes_and_rrf_sweep() -> None:
    engine, session, bundle, perms, service, embedder = _build_eval_harness()
    try:
        modes = {
            "dense_only_bow": _run_mode(
                service=service,
                perms=perms,
                embedder=embedder,
                case_id=bundle.case_id,
                dense_weight=1.0,
                lexical_weight=0.0,
                use_reranker=False,
            ),
            "lexical_sparse": _run_mode(
                service=service,
                perms=perms,
                embedder=embedder,
                case_id=bundle.case_id,
                dense_weight=0.0,
                lexical_weight=1.0,
                use_reranker=False,
            ),
            "hybrid_rrf_k60": _run_mode(
                service=service,
                perms=perms,
                embedder=embedder,
                case_id=bundle.case_id,
                dense_weight=1.0,
                lexical_weight=1.0,
                use_reranker=False,
                rrf_k=60,
            ),
            "hybrid_rrf_k60_rerank": _run_mode(
                service=service,
                perms=perms,
                embedder=embedder,
                case_id=bundle.case_id,
                dense_weight=1.0,
                lexical_weight=1.0,
                use_reranker=True,
                rrf_k=60,
            ),
        }
        rrf_sweep = {
            k: _run_mode(
                service=service,
                perms=perms,
                embedder=embedder,
                case_id=bundle.case_id,
                dense_weight=1.0,
                lexical_weight=1.0,
                use_reranker=False,
                rrf_k=k,
            )
            for k in (10, 30, 60, 100)
        }

        print("\nEVAL_RESULTS_JSON=" + json.dumps({"modes": modes, "rrf_sweep": rrf_sweep}))

        # Acceptance invariant: Permission precision must be 100% in every mode & k value.
        for name, metrics in modes.items():
            assert metrics["permission_precision"] == 1.0, f"{name} leaked unauthorized hit"
        for k, metrics in rrf_sweep.items():
            assert metrics["permission_precision"] == 1.0, f"rrf_k={k} leaked unauthorized hit"

        # Lexical sparse & hybrid should hit every positive golden query in top-3.
        assert modes["lexical_sparse"]["recall_at_3"] == 1.0
        assert modes["hybrid_rrf_k60"]["recall_at_3"] == 1.0
        assert modes["hybrid_rrf_k60_rerank"]["recall_at_3"] == 1.0

        # Unknown / spectator principal receives uniform empty response.
        empty_resp = service.retrieve(
            RetrievalRequest(
                principal_id="spectator",
                trial_id="trial_eval",
                case_id=bundle.case_id,
                query="Badge G-07 entered Archive Vault",
            ),
            query_vector=embedder.embed_query("Badge G-07 entered Archive Vault"),
        )
        assert empty_resp.hits == ()
    finally:
        session.close()
        engine.dispose()
