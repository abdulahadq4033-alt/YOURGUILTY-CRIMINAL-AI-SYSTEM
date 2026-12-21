"""Reciprocal Rank Fusion, scoped hybrid retrieval and metric smoke tests (RAG-006)."""

from __future__ import annotations

import inspect
from collections.abc import Sequence

import pytest
from qdrant_client import QdrantClient

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata, EmbeddingService
from yourguilty.case_intelligence.index import (
    CollectionMetadataError,
    IndexHit,
    IndexPoint,
    IndexQueryError,
    QdrantIndex,
    ScopeKey,
    point_id_for_chunk,
)
from yourguilty.case_intelligence.retrieval import (
    DEFAULT_RRF_K,
    HybridRetriever,
    reciprocal_rank_fusion,
)

EMBEDDING = EmbeddingIndexMetadata(
    model_id="BAAI/bge-m3",
    model_version="test-revision",
    dimension=4,
    normalized=True,
    dtype="float32",
    max_length=512,
)


def _hit(
    chunk_id: str,
    evidence_id: str,
    text: str,
    score: float,
    *,
    case_id: str = "case_a",
    scope_key: str = "record",
) -> IndexHit:
    return IndexHit(
        point_id=point_id_for_chunk(chunk_id),
        chunk_id=chunk_id,
        evidence_id=evidence_id,
        text=text,
        score=score,
        payload={
            "case_id": case_id,
            "scope_key": scope_key,
            "chunk_id": chunk_id,
            "evidence_id": evidence_id,
            "text": text,
        },
    )


class _StubEmbedder(EmbeddingService):
    def __init__(self, mapping: dict[str, tuple[float, ...]]) -> None:
        super().__init__(batch_size=8, normalize=True)
        self._mapping = mapping
        self.calls: list[str] = []

    @property
    def metadata(self) -> EmbeddingIndexMetadata:
        return EMBEDDING

    def _encode(self, texts: list[str], batch_size: int) -> Sequence[Sequence[float]]:
        self.calls.extend(texts)
        return [self._mapping[text] for text in texts]


@pytest.fixture()
def client() -> QdrantClient:
    qdrant = QdrantClient(":memory:")
    yield qdrant
    qdrant.close()


def _index(client: QdrantClient, *, enable_lexical: bool = True) -> QdrantIndex:
    return QdrantIndex(
        client,
        embedding=EMBEDDING,
        collection_prefix="test_",
        create_payload_indexes=False,
        enable_lexical=enable_lexical,
    )


# ----------------------------------------------------------- hand-computed RRF


def test_rrf_matches_hand_computed_ranks() -> None:
    a = _hit("chk_a", "ev_1", "alpha", 0.9)
    b = _hit("chk_b", "ev_2", "beta", 0.8)
    c = _hit("chk_c", "ev_3", "gamma", 0.7)

    # Dense: [a (rank 1), b (rank 2)]
    # Lexical: [b (rank 1), c (rank 2), a (rank 3)]
    fused = reciprocal_rank_fusion([a, b], [b, c, a], k=DEFAULT_RRF_K)

    assert [h.chunk_id for h in fused] == ["chk_b", "chk_a", "chk_c"]
    by_id = {h.chunk_id: h for h in fused}
    assert by_id["chk_b"].score == pytest.approx(1.0 / 62 + 1.0 / 61)
    assert by_id["chk_b"].dense_rank == 2
    assert by_id["chk_b"].lexical_rank == 1
    assert by_id["chk_a"].score == pytest.approx(1.0 / 61 + 1.0 / 63)
    assert by_id["chk_a"].dense_rank == 1
    assert by_id["chk_a"].lexical_rank == 3
    assert by_id["chk_c"].score == pytest.approx(1.0 / 62)
    assert by_id["chk_c"].dense_rank is None
    assert by_id["chk_c"].lexical_rank == 2


def test_rrf_custom_k_weights_and_deduplication() -> None:
    a = _hit("chk_a", "ev_1", "alpha", 0.9)
    b = _hit("chk_b", "ev_2", "beta", 0.8)

    # Duplicate chk_a inside dense list must be ignored after rank 1.
    fused = reciprocal_rank_fusion(
        [a, a, b],
        [b],
        k=10,
        dense_weight=1.0,
        lexical_weight=2.0,
    )

    by_id = {h.chunk_id: h for h in fused}
    assert by_id["chk_a"].score == pytest.approx(1.0 / 11)
    assert by_id["chk_b"].score == pytest.approx(1.0 / 12 + 2.0 / 11)
    assert [h.chunk_id for h in fused] == ["chk_b", "chk_a"]


def test_rrf_tie_breaks_deterministically_by_chunk_id() -> None:
    z = _hit("chk_z", "ev_1", "zeta", 0.9)
    a = _hit("chk_a", "ev_2", "alpha", 0.9)

    fused = reciprocal_rank_fusion([z], [a], k=60)
    assert [h.chunk_id for h in fused] == ["chk_a", "chk_z"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"k": 0},
        {"k": -5},
        {"k": True},
        {"dense_weight": -0.1},
        {"lexical_weight": float("nan")},
        {"dense_weight": 0.0, "lexical_weight": 0.0},
    ],
)
def test_rrf_rejects_invalid_parameters(kwargs: dict) -> None:
    a = _hit("chk_a", "ev_1", "alpha", 0.9)
    with pytest.raises(IndexQueryError):
        reciprocal_rank_fusion([a], [], **kwargs)


# ------------------------------------------------------ scoped hybrid search


def test_hybrid_search_api_cannot_omit_scope() -> None:
    parameters = inspect.signature(HybridRetriever.search).parameters

    assert "scope" in parameters
    assert parameters["scope"].default is inspect.Parameter.empty
    assert "collection_name" not in parameters


def test_hybrid_empty_allowed_short_circuits_without_embedding(client: QdrantClient) -> None:
    index = _index(client)
    embedder = _StubEmbedder({"21:30": (1.0, 0.0, 0.0, 0.0)})
    retriever = HybridRetriever(index, embedder)

    hits = retriever.search(ScopeKey.for_record("case_a"), "21:30", [])

    assert hits == []
    assert embedder.calls == []


def test_hybrid_requires_embedder_or_query_vector(client: QdrantClient) -> None:
    index = _index(client)
    retriever = HybridRetriever(index)

    with pytest.raises(IndexQueryError):
        retriever.search(ScopeKey.for_record("case_a"), "21:30", ["ev_1"])


def test_hybrid_two_principal_isolation(client: QdrantClient) -> None:
    index = _index(client)
    p1 = ScopeKey.for_private("case_a", "prin_p1")
    p2 = ScopeKey.for_private("case_a", "prin_p2")
    vec = (1.0, 0.0, 0.0, 0.0)
    index.upsert(p1, [IndexPoint("chk_p1", "ev_p1", "CANARY-ALPHA Exhibit P-4 21:30", vec)])
    index.upsert(p2, [IndexPoint("chk_p2", "ev_p2", "CANARY-BETA Exhibit P-4 21:30", vec)])

    retriever = HybridRetriever(index)
    p1_hits = retriever.search(p1, "Exhibit P-4 21:30", ["ev_p1", "ev_p2"], query_vector=vec)
    p2_hits = retriever.search(p2, "Exhibit P-4 21:30", ["ev_p1", "ev_p2"], query_vector=vec)

    assert [h.text for h in p1_hits] == ["CANARY-ALPHA Exhibit P-4 21:30"]
    assert [h.text for h in p2_hits] == ["CANARY-BETA Exhibit P-4 21:30"]


def test_hybrid_beats_single_mode_on_golden_queries(client: QdrantClient) -> None:
    """Metric smoke test: MRR@1 on mixed semantic + exact-code courtroom queries."""
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    allowed = ["ev_1", "ev_2", "ev_3", "ev_4"]
    index.upsert(
        scope,
        [
            # Semantic match for forced entry, exact token Exhibit P-4 / 21:30
            IndexPoint(
                "chk_1",
                "ev_1",
                "Exhibit P-4 records the rear latch forced open at 21:30.",
                (0.9, 0.1, 0.0, 0.0),
            ),
            # Distractor: strong semantic match on entry without exact code
            IndexPoint(
                "chk_2",
                "ev_2",
                "Witness recalls someone entering through the garden side late evening.",
                (1.0, 0.0, 0.0, 0.0),
            ),
            # Distractor: shares generic word Exhibit D-12 with different vector
            IndexPoint(
                "chk_3",
                "ev_3",
                "Exhibit D-12 describes a quiet morning inspection at 08:00.",
                (0.0, 1.0, 0.0, 0.0),
            ),
            # Target for alibi semantic paraphrase query (no exact shared words)
            IndexPoint(
                "chk_4",
                "ev_4",
                "Suspect remained seated inside the station cafe from dusk onward.",
                (0.0, 0.0, 1.0, 0.0),
            ),
        ],
    )

    retriever = HybridRetriever(index)
    queries = [
        # (query_text, query_vector, expected_chunk_id)
        # Dense puts chk_2 #1; hybrid fuses exact Exhibit P-4 to put chk_1 #1.
        ("Exhibit P-4 entry", (1.0, 0.0, 0.0, 0.0), "chk_1"),
        # Lexical finds nothing on paraphrase; hybrid puts chk_4 #1.
        ("alibi coffee shop", (0.0, 0.0, 1.0, 0.0), "chk_4"),
        ("21:30 rear latch", (0.85, 0.15, 0.0, 0.0), "chk_1"),
    ]

    def mrr(rank_fn) -> float:
        total = 0.0
        for text, vec, expected in queries:
            ids = rank_fn(text, vec)
            total += 1.0 / (ids.index(expected) + 1) if expected in ids else 0.0
        return total / len(queries)

    dense_mrr = mrr(lambda _t, v: [h.chunk_id for h in index.search(scope, v, allowed, limit=4)])
    lexical_mrr = mrr(
        lambda t, _v: [h.chunk_id for h in index.search_lexical(scope, t, allowed, limit=4)]
    )
    hybrid_mrr = mrr(
        lambda t, v: [
            h.chunk_id
            for h in retriever.search(scope, t, allowed, query_vector=v, top_k=4, candidate_limit=4)
        ]
    )

    assert hybrid_mrr == pytest.approx(1.0)
    assert hybrid_mrr > dense_mrr
    assert hybrid_mrr > lexical_mrr


def test_hybrid_legacy_dense_only_raises_instead_of_silent_drop(client: QdrantClient) -> None:
    legacy = _index(client, enable_lexical=False)
    scope = ScopeKey.for_record("case_a")
    vec = (1.0, 0.0, 0.0, 0.0)
    legacy.upsert(scope, [IndexPoint("chk_1", "ev_1", "Exhibit P-4 at 21:30", vec)])

    retriever = HybridRetriever(legacy)
    with pytest.raises(CollectionMetadataError):
        retriever.search(scope, "21:30", ["ev_1"], query_vector=vec)
