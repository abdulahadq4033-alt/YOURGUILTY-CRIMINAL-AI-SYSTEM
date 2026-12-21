"""Leak-test comparison of per-scope collections versus a shared collection (RAG-003).

These tests are the evidence behind ADR-021. They show that a single collection
is only safe while every query includes the server-built scope filter, and that
the production API removes the ability to omit it by requiring a typed scope.
"""

from __future__ import annotations

import inspect

import pytest
from qdrant_client import QdrantClient, models

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata
from yourguilty.case_intelligence.index import (
    IndexPoint,
    QdrantIndex,
    ScopeKey,
    ScopeManager,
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
SINGLE_COLLECTION = "single_case_a"
P1_CANARY = "CANARY-ALPHA only principal one"
P2_CANARY = "CANARY-BETA only principal two"


def _make_index(client: QdrantClient) -> QdrantIndex:
    return QdrantIndex(
        client,
        embedding=EMBEDDING,
        collection_prefix="test_",
        create_payload_indexes=False,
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


def _seed_single_collection(client: QdrantClient) -> None:
    client.create_collection(
        collection_name=SINGLE_COLLECTION,
        vectors_config=models.VectorParams(size=4, distance=models.Distance.COSINE),
    )
    client.upsert(
        collection_name=SINGLE_COLLECTION,
        points=[
            models.PointStruct(
                id=point_id_for_chunk("chk_a"),
                vector=list(VECTOR),
                payload={
                    "case_id": "case_a",
                    "scope_key": "private:prin_p1",
                    "chunk_id": "chk_a",
                    "evidence_id": "ev_a",
                    "text": P1_CANARY,
                },
            ),
            models.PointStruct(
                id=point_id_for_chunk("chk_b"),
                vector=list(VECTOR),
                payload={
                    "case_id": "case_a",
                    "scope_key": "private:prin_p2",
                    "chunk_id": "chk_b",
                    "evidence_id": "ev_b",
                    "text": P2_CANARY,
                },
            ),
        ],
        wait=True,
    )


def _single_collection_query(
    client: QdrantClient,
    *,
    include_scope_key: bool,
) -> list[str]:
    conditions = [
        models.FieldCondition(
            key="case_id",
            match=models.MatchValue(value="case_a"),
        ),
        models.FieldCondition(
            key="evidence_id",
            match=models.MatchAny(any=["ev_a", "ev_b"]),
        ),
    ]
    if include_scope_key:
        conditions.append(
            models.FieldCondition(
                key="scope_key",
                match=models.MatchValue(value="private:prin_p1"),
            )
        )
    response = client.query_points(
        collection_name=SINGLE_COLLECTION,
        query=list(VECTOR),
        query_filter=models.Filter(must=conditions),
        limit=10,
        with_payload=True,
    )
    return [point.payload["text"] for point in response.points]


def test_single_collection_without_scope_filter_leaks(client: QdrantClient) -> None:
    _seed_single_collection(client)

    leaked = _single_collection_query(client, include_scope_key=False)

    assert set(leaked) == {P1_CANARY, P2_CANARY}


def test_single_collection_with_scope_filter_isolates(client: QdrantClient) -> None:
    _seed_single_collection(client)

    isolated = _single_collection_query(client, include_scope_key=True)

    assert isolated == [P1_CANARY]


def test_per_scope_collections_isolate_without_an_explicit_filter(
    client: QdrantClient,
) -> None:
    index = _make_index(client)
    p1 = ScopeKey.for_private("case_a", "prin_p1")
    p2 = ScopeKey.for_private("case_a", "prin_p2")
    index.upsert(p1, [IndexPoint("chk_a", "ev_a", P1_CANARY, VECTOR)])
    index.upsert(p2, [IndexPoint("chk_b", "ev_b", P2_CANARY, VECTOR)])

    p1_hits = index.search(p1, VECTOR, ["ev_a", "ev_b"])
    p2_hits = index.search(p2, VECTOR, ["ev_a", "ev_b"])

    assert [hit.text for hit in p1_hits] == [P1_CANARY]
    assert [hit.text for hit in p2_hits] == [P2_CANARY]


def test_production_search_api_cannot_omit_the_scope() -> None:
    parameters = inspect.signature(QdrantIndex.search).parameters

    assert "scope" in parameters
    assert parameters["scope"].default is inspect.Parameter.empty
    assert "collection_name" not in parameters
    assert not hasattr(QdrantIndex, "search_collection")


def test_mandatory_filter_always_contains_case_scope_and_evidence() -> None:
    filter_ = build_scope_filter(
        ScopeKey.for_record("case_a"),
        ["ev_a"],
    )

    keys = [condition.key for condition in filter_.must]
    assert keys == ["case_id", "scope_key", "evidence_id"]


def test_copy_on_disclosure_duplicates_points_as_documented(
    client: QdrantClient,
) -> None:
    index = _make_index(client)
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")
    index.upsert(source, [IndexPoint("chk_a", "ev_a", P1_CANARY, VECTOR)])

    ScopeManager(index, _RecordingSink()).copy_on_disclosure(
        source=source,
        target=target,
        evidence_ids=["ev_a"],
        trigger_event_id="evt_1",
        actor_principal_id="prin_p1",
    )

    assert index.count(source) == 1
    assert index.count(target) == 1
    assert index.scroll(target, ["ev_a"])[0][0].vector == VECTOR
