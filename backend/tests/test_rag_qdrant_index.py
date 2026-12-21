"""Qdrant point, filter, post-check and deletion contract tests (RAG-003)."""

from __future__ import annotations

import uuid

import pytest
from qdrant_client import QdrantClient, models
from qdrant_client.http.models import models as qdrant_models

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata
from yourguilty.case_intelligence.index import (
    CollectionMetadataError,
    IndexPoint,
    IndexPointError,
    IndexQueryError,
    QdrantIndex,
    ScopeError,
    ScopeKey,
    build_scope_filter,
    point_id_for_chunk,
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


def _index(client, embedding: EmbeddingIndexMetadata = EMBEDDING) -> QdrantIndex:
    return QdrantIndex(
        client,
        embedding=embedding,
        collection_prefix="test_",
        create_payload_indexes=False,
    )


def _point(
    chunk_id: str = "chk_a",
    evidence_id: str = "ev_a",
    text: str = "ordinary evidence text",
    vector: tuple[float, ...] = VECTOR,
    metadata: dict | None = None,
) -> IndexPoint:
    return IndexPoint(
        chunk_id=chunk_id,
        evidence_id=evidence_id,
        text=text,
        vector=vector,
        metadata=metadata or {},
    )


@pytest.fixture()
def client() -> QdrantClient:
    """Provide an isolated in-memory Qdrant client."""
    qdrant = QdrantClient(":memory:")
    yield qdrant
    qdrant.close()


# --------------------------------------------------------------------- point ids


def test_point_ids_are_deterministic_uuid5() -> None:
    first = point_id_for_chunk("chk_a")
    second = point_id_for_chunk("chk_a")
    other = point_id_for_chunk("chk_b")
    expected = str(uuid.uuid5(uuid.NAMESPACE_URL, "yourguilty:chunk:chk_a"))

    assert first == second == expected
    assert first != other
    assert uuid.UUID(first).version == 5


@pytest.mark.parametrize("chunk_id", ["not-a-chunk", "ev_a", "chk_", 42])
def test_point_id_rejects_invalid_chunk_ids(chunk_id: object) -> None:
    with pytest.raises(IndexPointError):
        point_id_for_chunk(chunk_id)  # type: ignore[arg-type]


# --------------------------------------------------------------------- point contract


@pytest.mark.parametrize(
    "kwargs",
    [
        {"chunk_id": "bad"},
        {"evidence_id": "bad"},
        {"text": "   "},
        {"vector": ()},
        {"vector": (1.0, 0.0, 0.0, float("nan"))},
        {"vector": (1.0, 0.0, 0.0, float("inf"))},
        {"vector": (True, 0.0, 0.0, 0.0)},
        {"vector": ("1", 0.0, 0.0, 0.0)},
        {"metadata": {"scope_key": "record"}},
        {"metadata": {"case_id": "case_b"}},
        {"metadata": {"confidence": float("nan")}},
        {"metadata": {"object": object()}},
        {"metadata": {" ": "value"}},
    ],
)
def test_index_point_rejects_invalid_values(kwargs: dict) -> None:
    base = {
        "chunk_id": "chk_a",
        "evidence_id": "ev_a",
        "text": "text",
        "vector": VECTOR,
        "metadata": {},
    }
    base.update(kwargs)
    with pytest.raises(IndexPointError):
        IndexPoint(**base)


def test_index_point_metadata_cannot_be_mutated() -> None:
    point = _point(metadata={"locator": {"page": 1}})
    with pytest.raises(TypeError):
        point.metadata["locator"] = {}  # type: ignore[index]


# --------------------------------------------------------------------- upsert / read


def test_upsert_writes_reserved_payload_and_is_idempotent(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    point = _point(metadata={"locator": {"page": 7}, "extractor": "ocr"})

    assert index.upsert(scope, [point]) == 1
    assert index.upsert(scope, [point]) == 1
    assert index.count(scope) == 1

    records, next_offset = index.scroll(scope, ["ev_a"])
    assert next_offset is None
    assert len(records) == 1
    payload = dict(records[0].payload)
    assert payload["case_id"] == "case_a"
    assert payload["scope_key"] == "record"
    assert payload["chunk_id"] == "chk_a"
    assert payload["evidence_id"] == "ev_a"
    assert payload["text"] == "ordinary evidence text"
    assert payload["locator"] == {"page": 7}
    assert records[0].point_id == point_id_for_chunk("chk_a")


def test_upsert_rejects_vector_dimension_mismatch(client: QdrantClient) -> None:
    with pytest.raises(IndexPointError):
        _index(client).upsert(
            ScopeKey.for_record("case_a"),
            [_point(vector=(1.0, 0.0, 0.0))],
        )


def test_upsert_rejects_duplicate_chunk_ids(client: QdrantClient) -> None:
    with pytest.raises(IndexPointError):
        _index(client).upsert(
            ScopeKey.for_record("case_a"),
            [_point(), _point(metadata={"duplicate": True})],
        )


def test_upsert_rejects_non_index_point(client: QdrantClient) -> None:
    with pytest.raises(IndexPointError):
        _index(client).upsert(ScopeKey.for_record("case_a"), [{"chunk_id": "chk_a"}])  # type: ignore[list-item]


def test_search_returns_only_allowed_evidence(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [_point("chk_a", "ev_a"), _point("chk_b", "ev_b")])

    hits = index.search(scope, VECTOR, ["ev_a"])

    assert [hit.chunk_id for hit in hits] == ["chk_a"]
    assert index.search(scope, VECTOR, ["ev_b"])[0].chunk_id == "chk_b"


def test_search_is_scoped_to_the_requested_collection(client: QdrantClient) -> None:
    index = _index(client)
    record = ScopeKey.for_record("case_a")
    private = ScopeKey.for_private("case_a", "prin_p1")
    index.upsert(record, [_point("chk_a", "ev_a")])

    assert index.search(private, VECTOR, ["ev_a"]) == []
    assert index.search(record, VECTOR, ["ev_a"])[0].chunk_id == "chk_a"


def test_search_missing_collection_returns_empty(client: QdrantClient) -> None:
    assert _index(client).search(ScopeKey.for_record("case_a"), VECTOR, ["ev_a"]) == []


def test_search_empty_allowed_short_circuits(
    client: QdrantClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    index = _index(client)

    def _boom(**_kwargs):
        raise AssertionError("Qdrant must not be queried without allowed evidence")

    monkeypatch.setattr(client, "query_points", _boom)
    assert index.search(ScopeKey.for_record("case_a"), VECTOR, []) == []


def test_scroll_empty_allowed_short_circuits(
    client: QdrantClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    index = _index(client)

    def _boom(**_kwargs):
        raise AssertionError("Qdrant must not be scrolled without allowed evidence")

    monkeypatch.setattr(client, "scroll", _boom)
    assert index.scroll(ScopeKey.for_record("case_a"), []) == ([], None)


@pytest.mark.parametrize(
    "vector",
    [
        (1.0, 0.0, 0.0),
        (1.0, 0.0, 0.0, float("nan")),
        (1.0, 0.0, 0.0, float("inf")),
        ("1", 0.0, 0.0, 0.0),
        (True, 0.0, 0.0, 0.0),
        (),
    ],
)
def test_search_rejects_invalid_query_vectors(
    client: QdrantClient, vector: tuple
) -> None:
    with pytest.raises(IndexQueryError):
        _index(client).search(ScopeKey.for_record("case_a"), vector, ["ev_a"])


@pytest.mark.parametrize("limit", [0, -1, 1_001, True, "10"])
def test_search_rejects_invalid_limits(client: QdrantClient, limit: object) -> None:
    with pytest.raises(IndexQueryError):
        _index(client).search(
            ScopeKey.for_record("case_a"),
            VECTOR,
            ["ev_a"],
            limit=limit,  # type: ignore[arg-type]
        )


# --------------------------------------------------------------------- filter


def test_build_scope_filter_has_three_mandatory_conditions() -> None:
    scope = ScopeKey.for_private("case_a", "prin_p1")
    filter_ = build_scope_filter(scope, ["ev_b", "ev_a"])

    assert filter_.must is not None
    assert len(filter_.must) == 3
    case_condition, scope_condition, evidence_condition = filter_.must
    assert case_condition.key == "case_id"
    assert case_condition.match.value == "case_a"
    assert scope_condition.key == "scope_key"
    assert scope_condition.match.value == "private:prin_p1"
    assert evidence_condition.key == "evidence_id"
    assert evidence_condition.match.any == ["ev_a", "ev_b"]


def test_build_scope_filter_rejects_empty_evidence() -> None:
    with pytest.raises(ScopeError):
        build_scope_filter(ScopeKey.for_record("case_a"), [])


# --------------------------------------------------------------------- row post-check


class _RogueQueryClient:
    """Delegate everything except ``query_points`` to the real client."""

    def __init__(self, inner: QdrantClient, points: list) -> None:
        self._inner = inner
        self._points = points

    def __getattr__(self, name: str):
        return getattr(self._inner, name)

    def query_points(self, **_kwargs):
        return qdrant_models.QueryResponse(points=self._points)


class _RogueScrollClient:
    """Delegate everything except ``scroll`` to the real client."""

    def __init__(self, inner: QdrantClient, records: list) -> None:
        self._inner = inner
        self._records = records

    def __getattr__(self, name: str):
        return getattr(self._inner, name)

    def scroll(self, **_kwargs):
        return self._records, None


ROGUE_BASE_PAYLOAD = {
    "case_id": "case_a",
    "scope_key": "record",
    "chunk_id": "chk_a",
    "evidence_id": "ev_a",
    "text": "rogue text",
}


@pytest.mark.parametrize(
    "override",
    [
        {"case_id": "case_b"},
        {"scope_key": "private:prin_p1"},
        {"evidence_id": "ev_b"},
        {"chunk_id": "chk_other"},
        {"text": "   "},
        None,
    ],
)
def test_search_drops_rogue_hits(client: QdrantClient, override: dict | None) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [_point()])
    payload = None if override is None else {**ROGUE_BASE_PAYLOAD, **override}
    rogue = models.ScoredPoint(
        id=point_id_for_chunk("chk_a"),
        version=0,
        score=0.9,
        payload=payload,
    )
    rogue_index = QdrantIndex(
        _RogueQueryClient(client, [rogue]),
        embedding=EMBEDDING,
        collection_prefix="test_",
        create_payload_indexes=False,
    )

    assert rogue_index.search(scope, VECTOR, ["ev_a"]) == []


def test_search_drops_non_finite_scores(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [_point()])
    rogue = models.ScoredPoint(
        id=point_id_for_chunk("chk_a"),
        version=0,
        score=float("nan"),
        payload=dict(ROGUE_BASE_PAYLOAD),
    )
    rogue_index = QdrantIndex(
        _RogueQueryClient(client, [rogue]),
        embedding=EMBEDDING,
        collection_prefix="test_",
        create_payload_indexes=False,
    )

    assert rogue_index.search(scope, VECTOR, ["ev_a"]) == []


def test_scroll_drops_rogue_records(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [_point()])
    rogue = models.Record(
        id=point_id_for_chunk("chk_a"),
        payload={**ROGUE_BASE_PAYLOAD, "evidence_id": "ev_b"},
        vector=list(VECTOR),
    )
    rogue_index = QdrantIndex(
        _RogueScrollClient(client, [rogue]),
        embedding=EMBEDDING,
        collection_prefix="test_",
        create_payload_indexes=False,
    )

    assert rogue_index.scroll(scope, ["ev_a"]) == ([], None)


# --------------------------------------------------------------------- deletion


def test_delete_points_only_deletes_named_chunks(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [_point("chk_a", "ev_a"), _point("chk_b", "ev_b")])

    assert index.delete_points(scope, ["chk_a"]) == 1
    assert index.count(scope) == 1
    assert [hit.chunk_id for hit in index.search(scope, VECTOR, ["ev_a", "ev_b"])] == [
        "chk_b"
    ]


def test_delete_collection_refuses_unmarked_collection(client: QdrantClient) -> None:
    scope = ScopeKey.for_record("case_a")
    client.create_collection(
        collection_name=scope.collection_name("test_"),
        vectors_config=models.VectorParams(size=4, distance=models.Distance.COSINE),
    )

    with pytest.raises(CollectionMetadataError):
        _index(client).delete_collection(scope)


def test_count_missing_collection_is_zero(client: QdrantClient) -> None:
    assert _index(client).count(ScopeKey.for_record("case_a")) == 0
