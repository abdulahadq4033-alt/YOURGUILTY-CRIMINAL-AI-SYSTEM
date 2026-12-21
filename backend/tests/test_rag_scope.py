"""Scope, metadata, copy-on-disclosure and two-principal leak tests (RAG-003)."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime

import pytest
from qdrant_client import QdrantClient, models

from yourguilty.case_intelligence.embed import (
    EmbeddingDimensionMismatchError,
    EmbeddingIndexMetadata,
    EmbeddingMetadataMismatchError,
)
from yourguilty.case_intelligence.index import (
    AuditPhase,
    CollectionMetadataError,
    IndexAuditError,
    IndexOperation,
    IndexPoint,
    QdrantIndex,
    ScopeError,
    ScopeKey,
    ScopeManager,
    build_collection_metadata,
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


def _index(client: QdrantClient, embedding: EmbeddingIndexMetadata = EMBEDDING) -> QdrantIndex:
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
    metadata: dict | None = None,
) -> IndexPoint:
    return IndexPoint(
        chunk_id=chunk_id,
        evidence_id=evidence_id,
        text=text,
        vector=VECTOR,
        metadata=metadata or {},
    )


class RecordingAuditSink:
    """Capture audit events and optionally fail on selected operation phases."""

    def __init__(
        self,
        fail_phases: set[tuple[IndexOperation, AuditPhase]] | None = None,
    ) -> None:
        self.events: list = []
        self.fail_phases = fail_phases or set()

    def record(self, event) -> None:
        self.events.append(event)
        if (event.operation, event.phase) in self.fail_phases:
            raise RuntimeError("audit backend unavailable")


@pytest.fixture()
def client() -> QdrantClient:
    """Provide an isolated in-memory Qdrant client."""
    qdrant = QdrantClient(":memory:")
    yield qdrant
    qdrant.close()


# --------------------------------------------------------------------- scope keys


def test_scope_factories_produce_payload_and_collection_names() -> None:
    record = ScopeKey.for_record("case_a")
    judge = ScopeKey.for_judge_review("case_a")
    private = ScopeKey.for_private("case_a", "prin_p1")

    assert record.scope_key == "record"
    assert record.collection_name("test_") == "test_case_a__record"
    assert judge.scope_key == "judge_review"
    assert judge.collection_name("test_") == "test_case_a__judge_review"
    assert private.scope_key == "private:prin_p1"
    assert private.collection_name("test_") == "test_case_a__private__prin_p1"


def test_scope_kind_can_be_coerced_from_string() -> None:
    scope = ScopeKey(case_id="case_a", kind="record")  # type: ignore[arg-type]
    assert scope.kind is ScopeKey.for_record("case_a").kind


def test_private_scope_requires_principal() -> None:
    with pytest.raises(ScopeError):
        ScopeKey(case_id="case_a", kind="private")


def test_shared_scope_rejects_principal() -> None:
    with pytest.raises(ScopeError):
        ScopeKey(case_id="case_a", kind="record", principal_id="prin_p1")


@pytest.mark.parametrize(
    ("case_id", "principal_id"),
    [
        ("bad_case", None),
        ("case_a", "p1"),
        ("case_a", "prin_"),
        ("case_a", "prin_" + "x" * 200),
    ],
)
def test_scope_rejects_invalid_ids(case_id: str, principal_id: str | None) -> None:
    kind = "private" if principal_id is not None else "record"
    with pytest.raises(ScopeError):
        ScopeKey(case_id=case_id, kind=kind, principal_id=principal_id)


def test_long_collection_names_are_capped_and_deterministic() -> None:
    long_case = "case_" + "a" * 128
    principal = "prin_" + "b" * 128
    other_principal = "prin_" + "b" * 127 + "c"

    name = ScopeKey.for_private(long_case, principal).collection_name("test_")
    same = ScopeKey.for_private(long_case, principal).collection_name("test_")
    other = ScopeKey.for_private(long_case, other_principal).collection_name("test_")

    assert len(name) <= 255
    assert name == same
    assert name != other
    assert name.startswith("test_")


@pytest.mark.parametrize("prefix", ["case", "bad:prefix_", "", "_"])
def test_collection_prefix_must_be_safe(prefix: str) -> None:
    with pytest.raises(ScopeError):
        ScopeKey.for_record("case_a").collection_name(prefix)


# --------------------------------------------------------------------- metadata


def test_collection_metadata_round_trips(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")

    assert index.ensure_collection(scope) is True
    assert index.ensure_collection(scope) is False
    stored = client.get_collection(scope.collection_name("test_")).config.metadata

    assert stored is not None
    assert stored["yourguilty"]["scope"] == {
        "case_id": "case_a",
        "kind": "record",
        "principal_id": None,
    }
    assert stored["yourguilty"]["embedding"]["dimension"] == 4
    assert stored["yourguilty"]["embedding"]["model_id"] == "BAAI/bge-m3"


def test_collection_without_marker_is_refused(client: QdrantClient) -> None:
    scope = ScopeKey.for_record("case_a")
    client.create_collection(
        collection_name=scope.collection_name("test_"),
        vectors_config=models.VectorParams(size=4, distance=models.Distance.COSINE),
    )

    with pytest.raises(CollectionMetadataError):
        _index(client).ensure_collection(scope)


def test_collection_with_wrong_scope_metadata_is_refused(client: QdrantClient) -> None:
    scope = ScopeKey.for_record("case_a")
    other_scope = ScopeKey.for_record("case_b")
    client.create_collection(
        collection_name=scope.collection_name("test_"),
        vectors_config=models.VectorParams(size=4, distance=models.Distance.COSINE),
        metadata=build_collection_metadata(other_scope, EMBEDDING),
    )

    with pytest.raises(CollectionMetadataError):
        _index(client).ensure_collection(scope)


def test_collection_with_conflicting_vector_size_is_refused(client: QdrantClient) -> None:
    scope = ScopeKey.for_record("case_a")
    client.create_collection(
        collection_name=scope.collection_name("test_"),
        vectors_config=models.VectorParams(size=8, distance=models.Distance.COSINE),
        metadata=build_collection_metadata(scope, EMBEDDING),
    )

    with pytest.raises(CollectionMetadataError):
        _index(client).ensure_collection(scope)


def test_collection_with_different_embedder_is_refused(client: QdrantClient) -> None:
    scope = ScopeKey.for_record("case_a")
    _index(client).ensure_collection(scope)
    other = EMBEDDING.model_copy(update={"dimension": 8})

    with pytest.raises(EmbeddingDimensionMismatchError):
        _index(client, other).ensure_collection(scope)


def test_collection_with_different_model_version_is_refused(client: QdrantClient) -> None:
    scope = ScopeKey.for_record("case_a")
    _index(client).ensure_collection(scope)
    other = EMBEDDING.model_copy(update={"model_version": "different-revision"})

    with pytest.raises(EmbeddingMetadataMismatchError):
        _index(client, other).ensure_collection(scope)


# --------------------------------------------------------------------- copy-on-disclosure


def test_copy_on_disclosure_copies_keeps_source_and_audits(
    client: QdrantClient,
) -> None:
    index = _index(client)
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")
    index.upsert(
        source,
        [
            _point("chk_a", "ev_a", "CANARY-ALPHA disclosure text"),
            _point("chk_b", "ev_b", "CANARY-BETA disclosure text"),
        ],
    )
    sink = RecordingAuditSink()
    manager = ScopeManager(index, sink)

    result = manager.copy_on_disclosure(
        source=source,
        target=target,
        evidence_ids=["ev_a", "ev_b"],
        trigger_event_id="evt_1",
        actor_principal_id="prin_p1",
    )

    assert result.copied_points == 2
    assert {hit.chunk_id for hit in index.search(target, VECTOR, ["ev_a", "ev_b"])} == {
        "chk_a",
        "chk_b",
    }
    assert index.count(source) == 2

    assert [event.phase for event in sink.events] == [
        AuditPhase.STARTED,
        AuditPhase.COMPLETED,
    ]
    assert sink.events[0].point_count is None
    assert sink.events[1].point_count == 2
    serialized = json.dumps([asdict(event) for event in sink.events], default=str)
    assert "CANARY" not in serialized
    assert "disclosure text" not in serialized


def test_copy_on_disclosure_only_copies_requested_evidence(client: QdrantClient) -> None:
    index = _index(client)
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")
    index.upsert(
        source,
        [_point("chk_a", "ev_a"), _point("chk_b", "ev_b")],
    )

    ScopeManager(index, RecordingAuditSink()).copy_on_disclosure(
        source=source,
        target=target,
        evidence_ids=["ev_a"],
        trigger_event_id="evt_1",
        actor_principal_id="prin_p1",
    )

    assert [hit.chunk_id for hit in index.search(target, VECTOR, ["ev_a", "ev_b"])] == [
        "chk_a"
    ]


def test_copy_on_disclosure_is_idempotent(client: QdrantClient) -> None:
    index = _index(client)
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")
    index.upsert(source, [_point("chk_a", "ev_a"), _point("chk_b", "ev_b")])
    sink = RecordingAuditSink()
    manager = ScopeManager(index, sink)

    for _ in range(2):
        manager.copy_on_disclosure(
            source=source,
            target=target,
            evidence_ids=["ev_a", "ev_b"],
            trigger_event_id="evt_1",
            actor_principal_id="prin_p1",
        )

    assert index.count(target) == 2
    assert [event.phase for event in sink.events] == [
        AuditPhase.STARTED,
        AuditPhase.COMPLETED,
    ] * 2


def test_copy_on_disclosure_preserves_vectors_and_metadata(client: QdrantClient) -> None:
    index = _index(client)
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")
    index.upsert(
        source,
        [_point(metadata={"locator": {"page": 3}, "extractor": "ocr"})],
    )

    ScopeManager(index, RecordingAuditSink()).copy_on_disclosure(
        source=source,
        target=target,
        evidence_ids=["ev_a"],
        trigger_event_id="evt_1",
        actor_principal_id="prin_p1",
    )

    records, next_offset = index.scroll(target, ["ev_a"])
    assert next_offset is None
    assert len(records) == 1
    assert records[0].vector == VECTOR
    assert records[0].payload["locator"] == {"page": 3}
    assert records[0].payload["extractor"] == "ocr"


def test_copy_on_disclosure_rejects_cross_case(client: QdrantClient) -> None:
    sink = RecordingAuditSink()
    manager = ScopeManager(_index(client), sink)

    with pytest.raises(ScopeError):
        manager.copy_on_disclosure(
            source=ScopeKey.for_private("case_a", "prin_p1"),
            target=ScopeKey.for_record("case_b"),
            evidence_ids=["ev_a"],
            trigger_event_id="evt_1",
            actor_principal_id="prin_p1",
        )

    assert sink.events == []


def test_copy_on_disclosure_rejects_same_scope(client: QdrantClient) -> None:
    scope = ScopeKey.for_record("case_a")
    with pytest.raises(ScopeError):
        ScopeManager(_index(client), RecordingAuditSink()).copy_on_disclosure(
            source=scope,
            target=scope,
            evidence_ids=["ev_a"],
            trigger_event_id="evt_1",
            actor_principal_id="prin_p1",
        )


def test_copy_on_disclosure_rejects_invalid_trigger_and_actor(
    client: QdrantClient,
) -> None:
    manager = ScopeManager(_index(client), RecordingAuditSink())
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")

    with pytest.raises(ScopeError):
        manager.copy_on_disclosure(
            source=source,
            target=target,
            evidence_ids=["ev_a"],
            trigger_event_id="not-an-event",
            actor_principal_id="prin_p1",
        )
    with pytest.raises(ScopeError):
        manager.copy_on_disclosure(
            source=source,
            target=target,
            evidence_ids=["ev_a"],
            trigger_event_id="evt_1",
            actor_principal_id="not-a-principal",
        )


def test_started_audit_failure_prevents_copy(client: QdrantClient) -> None:
    index = _index(client)
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")
    index.upsert(source, [_point("chk_a", "ev_a", "CANARY-ALPHA")])
    sink = RecordingAuditSink(
        fail_phases={(IndexOperation.COPY_ON_DISCLOSURE, AuditPhase.STARTED)}
    )

    with pytest.raises(IndexAuditError):
        ScopeManager(index, sink).copy_on_disclosure(
            source=source,
            target=target,
            evidence_ids=["ev_a"],
            trigger_event_id="evt_1",
            actor_principal_id="prin_p1",
        )

    assert len(sink.events) == 1
    assert client.collection_exists(target.collection_name("test_")) is False
    assert index.count(source) == 1


def test_copy_failure_is_audited_and_source_is_kept(
    client: QdrantClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    index = _index(client)
    source = ScopeKey.for_private("case_a", "prin_p1")
    target = ScopeKey.for_record("case_a")
    index.upsert(source, [_point("chk_a", "ev_a", "CANARY-ALPHA")])
    sink = RecordingAuditSink()
    manager = ScopeManager(index, sink)

    def _boom(*_args, **_kwargs) -> int:
        raise RuntimeError("qdrant write failed")

    monkeypatch.setattr(index, "upsert", _boom)

    with pytest.raises(RuntimeError):
        manager.copy_on_disclosure(
            source=source,
            target=target,
            evidence_ids=["ev_a"],
            trigger_event_id="evt_1",
            actor_principal_id="prin_p1",
        )

    assert [event.phase for event in sink.events] == [
        AuditPhase.STARTED,
        AuditPhase.FAILED,
    ]
    assert sink.events[1].error_type == "RuntimeError"
    assert sink.events[1].point_count is None
    assert index.count(source) == 1


# --------------------------------------------------------------------- deletes


def test_delete_scope_is_audited_and_idempotent(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [_point()])
    sink = RecordingAuditSink()
    manager = ScopeManager(index, sink)

    assert manager.delete_scope(
        scope=scope,
        actor_principal_id="prin_p1",
        reason_code="retention_expired",
    )
    assert manager.delete_scope(
        scope=scope,
        actor_principal_id="prin_p1",
        reason_code="retention_expired",
    ) is False

    phases = [(event.operation, event.phase) for event in sink.events]
    assert phases == [
        (IndexOperation.DELETE_SCOPE, AuditPhase.STARTED),
        (IndexOperation.DELETE_SCOPE, AuditPhase.COMPLETED),
        (IndexOperation.DELETE_SCOPE, AuditPhase.STARTED),
        (IndexOperation.DELETE_SCOPE, AuditPhase.COMPLETED),
    ]
    assert sink.events[1].deleted is True
    assert sink.events[3].deleted is False


def test_remove_points_is_audited(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [_point("chk_a", "ev_a"), _point("chk_b", "ev_b")])
    sink = RecordingAuditSink()

    removed = ScopeManager(index, sink).remove_points(
        scope=scope,
        chunk_ids=["chk_a"],
        actor_principal_id="prin_p1",
        reason_code="extractor_reindex",
    )

    assert removed == 1
    assert index.count(scope) == 1
    assert sink.events[1].point_count == 1


# --------------------------------------------------------------------- leak tests


def test_two_principals_cannot_see_each_others_private_chunks(
    client: QdrantClient,
) -> None:
    index = _index(client)
    p1 = ScopeKey.for_private("case_a", "prin_p1")
    p2 = ScopeKey.for_private("case_a", "prin_p2")
    record = ScopeKey.for_record("case_a")
    index.upsert(p1, [_point("chk_a", "ev_a", "CANARY-ALPHA private to p1")])
    index.upsert(p2, [_point("chk_b", "ev_b", "CANARY-BETA private to p2")])

    all_evidence = ["ev_a", "ev_b"]
    p1_hits = index.search(p1, VECTOR, all_evidence)
    p2_hits = index.search(p2, VECTOR, all_evidence)
    record_hits = index.search(record, VECTOR, all_evidence)

    assert {hit.text for hit in p1_hits} == {"CANARY-ALPHA private to p1"}
    assert {hit.text for hit in p2_hits} == {"CANARY-BETA private to p2"}
    assert record_hits == []

    sink = RecordingAuditSink()
    ScopeManager(index, sink).copy_on_disclosure(
        source=p1,
        target=record,
        evidence_ids=["ev_a"],
        trigger_event_id="evt_1",
        actor_principal_id="prin_p1",
    )
    disclosed = index.search(record, VECTOR, all_evidence)

    assert {hit.text for hit in disclosed} == {"CANARY-ALPHA private to p1"}
    assert "CANARY-BETA" not in json.dumps(
        [asdict(event) for event in sink.events], default=str
    )
    assert index.search(p2, VECTOR, all_evidence)[0].text.startswith("CANARY-BETA")


def test_scope_manager_uses_audit_clock(client: QdrantClient) -> None:
    index = _index(client)
    scope = ScopeKey.for_record("case_a")
    index.upsert(scope, [_point()])
    sink = RecordingAuditSink()
    fixed = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)

    ScopeManager(index, sink, clock=lambda: fixed).delete_scope(
        scope=scope,
        actor_principal_id="prin_p1",
        reason_code="test_cleanup",
    )

    assert {event.occurred_at for event in sink.events} == {fixed}
