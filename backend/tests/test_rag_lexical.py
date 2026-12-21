"""Scoped lexical tokenization, exact-match retrieval and leak tests (RAG-004)."""

from __future__ import annotations

import inspect
import math

import pytest
from qdrant_client import QdrantClient, models

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata
from yourguilty.case_intelligence.index import (
    SPARSE_VECTOR_NAME,
    AuditPhase,
    CollectionMetadataError,
    IndexOperation,
    IndexPoint,
    IndexQueryError,
    QdrantIndex,
    ScopeKey,
    ScopeManager,
    encode_sparse_lexical,
    point_id_for_chunk,
    token_to_sparse_index,
    tokenize_exact,
)

EMBEDDING = EmbeddingIndexMetadata(
    model_id="BAAI/bge-m3",
    model_version="test-revision",
    dimension=4,
    normalized=True,
    dtype="float32",
    max_length=512,
)
VECTOR = (1.0, 0.0, 0.0, 0.0)


def _index(client: QdrantClient, *, enable_lexical: bool = True) -> QdrantIndex:
    return QdrantIndex(
        client,
        embedding=EMBEDDING,
        collection_prefix="test_",
        create_payload_indexes=False,
        enable_lexical=enable_lexical,
    )


class _RecordingSink:
    def __init__(self) -> None:
        self.events: list = []

    def record(self, event) -> None:
        self.events.append(event)


@pytest.fixture()
def client() -> QdrantClient:
    """Provide an isolated in-memory Qdrant client."""
    qdrant = QdrantClient(":memory:")
    yield qdrant
    qdrant.close()


# ----------------------------------------------------------------- tokenizer


def test_tokenize_exact_preserves_courtroom_tokens() -> None:
    tokens = tokenize_exact(
        "Exhibit P-4 records entry at 21:30 on 2026-12-16 per FIR-104/2025 under s.302 IPC-302."
    )

    for expected in (
        "exhibit",
        "p-4",
        "21:30",
        "2026-12-16",
        "fir-104/2025",
        "s.302",
        "ipc-302",
    ):
        assert expected in tokens


def test_tokenize_exact_normalizes_unicode_and_case() -> None:
    composed = "CAF\u00c9 P-4"
    decomposed = "CAFE\u0301 p-4"

    assert tokenize_exact(composed) == tokenize_exact(decomposed)


def test_tokenize_exact_handles_blank_and_punctuation_only() -> None:
    assert tokenize_exact("   ") == []
    assert tokenize_exact("--- ... :::") == []
    assert encode_sparse_lexical("--- ... :::") == models.SparseVector(indices=[], values=[])


def test_token_to_sparse_index_is_deterministic_uint32() -> None:
    first = token_to_sparse_index("p-4")
    second = token_to_sparse_index("p-4")
    other = token_to_sparse_index("d-12")

    assert first == second
    assert first != other
    assert 0 <= first <= 0xFFFFFFFF
    assert 0 <= other <= 0xFFFFFFFF


def test_encode_sparse_lexical_sorts_unique_indices_with_sublinear_tf() -> None:
    vec = encode_sparse_lexical("21:30 21:30 21:30 marker")

    assert vec.indices == sorted(set(vec.indices))
    assert len(vec.indices) == len(vec.values)
    assert all(math.isfinite(value) and value > 0 for value in vec.values)
    idx_time = token_to_sparse_index("21:30")
    idx_marker = token_to_sparse_index("marker")
    weights = dict(zip(vec.indices, vec.values, strict=True))
    assert weights[idx_time] == pytest.approx(1.0 + math.log(3))
    assert weights[idx_marker] == pytest.approx(1.0)


# ----------------------------------------------------------- exact matching


def test_exact_token_retrieval_ranks_exhibit_and_timestamp(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(
        scope,
        [
            IndexPoint("chk_1", "ev_1", "Exhibit P-4 shows the back door opened at 21:30.", VECTOR),
            IndexPoint(
                "chk_2",
                "ev_2",
                "Exhibit D-12 shows the back door opened at 21:00.",
                VECTOR,
            ),
            IndexPoint("chk_3", "ev_3", "Witness log notes arrival around 09:30.", VECTOR),
        ],
    )

    exhibit_hits = index.search_lexical(scope, "Exhibit P-4", ["ev_1", "ev_2", "ev_3"])
    time_hits = index.search_lexical(scope, "21:30", ["ev_1", "ev_2", "ev_3"])

    assert exhibit_hits[0].chunk_id == "chk_1"
    assert exhibit_hits[0].evidence_id == "ev_1"
    assert [hit.chunk_id for hit in time_hits] == ["chk_1"]


def test_exact_token_retrieval_matches_fir_and_date(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(
        scope,
        [
            IndexPoint("chk_1", "ev_1", "Registered under FIR-104/2025 dated 14/03/2025.", VECTOR),
            IndexPoint("chk_2", "ev_2", "Registered under FIR-202/2025 dated 18/03/2025.", VECTOR),
        ],
    )

    fir_hits = index.search_lexical(scope, "FIR-104/2025", ["ev_1", "ev_2"])
    date_hits = index.search_lexical(scope, "14/03/2025", ["ev_1", "ev_2"])

    assert fir_hits[0].chunk_id == "chk_1"
    assert date_hits[0].chunk_id == "chk_1"


def test_dense_and_lexical_share_one_collection(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [IndexPoint("chk_1", "ev_1", "Exhibit P-4 at 21:30", VECTOR)])

    collections = [c.name for c in client.get_collections().collections]
    assert collections == [index.collection_name(scope)]
    info = client.get_collection(index.collection_name(scope))
    assert SPARSE_VECTOR_NAME in info.config.params.sparse_vectors
    assert info.config.params.sparse_vectors[SPARSE_VECTOR_NAME].modifier == models.Modifier.IDF


# --------------------------------------------------------- scope & security


def test_lexical_search_api_cannot_omit_scope() -> None:
    parameters = inspect.signature(QdrantIndex.search_lexical).parameters

    assert "scope" in parameters
    assert parameters["scope"].default is inspect.Parameter.empty
    assert "collection_name" not in parameters


def test_lexical_two_principal_isolation(client: QdrantClient) -> None:
    index = _index(client)
    p1 = ScopeKey.for_private("case_a", "prin_p1")
    p2 = ScopeKey.for_private("case_a", "prin_p2")
    index.upsert(p1, [IndexPoint("chk_p1", "ev_p1", "CANARY-ALPHA Exhibit P-4 21:30", VECTOR)])
    index.upsert(p2, [IndexPoint("chk_p2", "ev_p2", "CANARY-BETA Exhibit P-4 21:30", VECTOR)])

    p1_hits = index.search_lexical(p1, "Exhibit P-4 21:30", ["ev_p1", "ev_p2"])
    p2_hits = index.search_lexical(p2, "Exhibit P-4 21:30", ["ev_p1", "ev_p2"])

    assert [hit.text for hit in p1_hits] == ["CANARY-ALPHA Exhibit P-4 21:30"]
    assert [hit.text for hit in p2_hits] == ["CANARY-BETA Exhibit P-4 21:30"]


def test_lexical_respects_allowed_evidence_and_short_circuits(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(
        scope,
        [
            IndexPoint("chk_1", "ev_1", "Exhibit P-4 at 21:30", VECTOR),
            IndexPoint("chk_2", "ev_2", "Secret Exhibit P-4 at 21:30", VECTOR),
        ],
    )

    assert [hit.evidence_id for hit in index.search_lexical(scope, "21:30", ["ev_1"])] == ["ev_1"]
    assert index.search_lexical(scope, "21:30", []) == []
    assert index.search_lexical(scope, "::: ---", ["ev_1", "ev_2"]) == []
    assert index.search_lexical(ScopeKey.for_record("case_missing"), "21:30", ["ev_1"]) == []


@pytest.mark.parametrize("query_text", [None, 123, b"21:30"])
def test_lexical_rejects_non_string_query(client: QdrantClient, query_text: object) -> None:
    index = _index(client)
    with pytest.raises(IndexQueryError):
        index.search_lexical(ScopeKey.for_record("case_a"), query_text, ["ev_1"])  # type: ignore[arg-type]


@pytest.mark.parametrize("limit", [0, -1, 1001, True, "10"])
def test_lexical_rejects_invalid_limit(client: QdrantClient, limit: object) -> None:
    index = _index(client)
    with pytest.raises(IndexQueryError):
        index.search_lexical(ScopeKey.for_record("case_a"), "21:30", ["ev_1"], limit=limit)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "override",
    [
        {"case_id": "case_b"},
        {"scope_key": "private:prin_other"},
        {"evidence_id": "ev_forbidden"},
        {"chunk_id": "chk_wrong"},
    ],
)
def test_lexical_search_drops_rogue_hits(client: QdrantClient, override: dict, monkeypatch) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [IndexPoint("chk_1", "ev_1", "Exhibit P-4 at 21:30", VECTOR)])

    class _FakePoint:
        def __init__(self) -> None:
            self.id = point_id_for_chunk("chk_1")
            self.score = 1.5
            self.payload = {
                "case_id": "case_a",
                "scope_key": "record",
                "chunk_id": "chk_1",
                "evidence_id": "ev_1",
                "text": "Exhibit P-4 at 21:30",
                **override,
            }

    class _FakeResponse:
        points = [_FakePoint()]

    monkeypatch.setattr(client, "query_points", lambda **_: _FakeResponse())
    assert index.search_lexical(scope, "21:30", ["ev_1"]) == []


def test_copy_on_disclosure_preserves_dense_and_lexical_search(client: QdrantClient) -> None:
    index = _index(client)
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")
    sink = _RecordingSink()
    index.upsert(source, [IndexPoint("chk_1", "ev_1", "Exhibit P-4 logged at 21:30", VECTOR)])

    result = ScopeManager(index, sink).copy_on_disclosure(
        source=source,
        target=target,
        evidence_ids=["ev_1"],
        trigger_event_id="evt_lex_1",
        actor_principal_id="prin_p1",
    )

    assert result.copied_points == 1
    assert index.count(source) == 1
    assert index.count(target) == 1
    assert [hit.chunk_id for hit in index.search(target, VECTOR, ["ev_1"])] == ["chk_1"]
    assert [hit.chunk_id for hit in index.search_lexical(target, "Exhibit P-4", ["ev_1"])] == [
        "chk_1"
    ]
    assert [(e.operation, e.phase) for e in sink.events] == [
        (IndexOperation.COPY_ON_DISCLOSURE, AuditPhase.STARTED),
        (IndexOperation.COPY_ON_DISCLOSURE, AuditPhase.COMPLETED),
    ]


def test_legacy_dense_only_collection_refuses_lexical_search(client: QdrantClient) -> None:
    legacy = _index(client, enable_lexical=False)
    scope = ScopeKey.for_record("case_a")
    legacy.upsert(scope, [IndexPoint("chk_1", "ev_1", "Exhibit P-4 at 21:30", VECTOR)])

    assert [hit.chunk_id for hit in legacy.search(scope, VECTOR, ["ev_1"])] == ["chk_1"]
    with pytest.raises(CollectionMetadataError):
        legacy.search_lexical(scope, "Exhibit P-4", ["ev_1"])
