"""Scoped, permission-aware Qdrant access for evidence chunks (RAG-003).

The index exposes no raw collection name and no raw filter. Every read requires
a typed :class:`~yourguilty.case_intelligence.index.scope.ScopeKey`, an
explicit allowed-evidence set, and a query vector whose dimension matches the
collection metadata. The server-resolved filter always injects ``case_id``,
``scope_key`` and ``evidence_id IN allowed``; returned rows are post-checked
against the same values and against the deterministic point id before they are
surfaced (INV-01, INV-02, INV-05, INV-08).

Point ids must be uint64 or UUID in Qdrant, so a domain ``chk_...`` id is mapped
to a stable UUIDv5 and kept verbatim in the payload for citations.
"""

from __future__ import annotations

import json
import math
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from pydantic import TypeAdapter, ValidationError
from qdrant_client import QdrantClient, models

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata
from yourguilty.domain.ids import ChunkId, EvidenceId

from .errors import (
    CollectionMetadataError,
    IndexPointError,
    IndexQueryError,
    ScopeError,
)
from .lexical import (
    SPARSE_VECTOR_NAME,
    encode_sparse_lexical,
    validate_lexical_query,
)
from .metadata import (
    build_collection_metadata,
    read_collection_embedding_metadata,
)
from .scope import ScopeKey, validate_collection_prefix

RESERVED_PAYLOAD_KEYS = frozenset(
    {"case_id", "scope_key", "chunk_id", "evidence_id", "text"}
)
_PAYLOAD_INDEX_FIELDS = ("case_id", "scope_key", "evidence_id")
_MAX_LIMIT = 1_000
_CHUNK_ID_ADAPTER = TypeAdapter(ChunkId)
_EVIDENCE_ID_ADAPTER = TypeAdapter(EvidenceId)


def validate_chunk_id(value: str) -> str:
    """Return a validated chunk id or raise :class:`IndexPointError`."""
    try:
        return _CHUNK_ID_ADAPTER.validate_python(value)
    except ValidationError as exc:
        raise IndexPointError("chunk_id must be a valid ChunkId") from exc


def point_id_for_chunk(chunk_id: str) -> str:
    """Map a domain chunk id to the deterministic UUID stored in Qdrant."""
    validated = validate_chunk_id(chunk_id)
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"yourguilty:chunk:{validated}"))


def _normalize_vector(values: Iterable[float]) -> tuple[float, ...]:
    """Return a finite, non-empty tuple of floats or raise ``IndexPointError``."""
    if isinstance(values, (str, bytes)):
        raise IndexPointError("vector must be a sequence of numbers")
    try:
        items = tuple(values)
    except TypeError as exc:
        raise IndexPointError("vector must be a sequence of numbers") from exc
    if not items:
        raise IndexPointError("vector must not be empty")
    normalized: list[float] = []
    for value in items:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise IndexPointError("vector values must be numbers")
        number = float(value)
        if not math.isfinite(number):
            raise IndexPointError("vector values must be finite")
        normalized.append(number)
    return tuple(normalized)


def validate_evidence_ids(values: Iterable[str]) -> tuple[str, ...]:
    """Validate and deduplicate an allowed-evidence collection."""
    if isinstance(values, (str, bytes)):
        raise IndexQueryError("allowed_evidence_ids must be a collection of EvidenceId")
    try:
        items = tuple(values)
    except TypeError as exc:
        raise IndexQueryError("allowed_evidence_ids must be iterable") from exc
    validated: list[str] = []
    for value in items:
        try:
            validated.append(_EVIDENCE_ID_ADAPTER.validate_python(value))
        except ValidationError as exc:
            raise IndexQueryError("allowed_evidence_ids contains an invalid EvidenceId") from exc
    return tuple(dict.fromkeys(validated))


def _validate_limit(limit: int) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= _MAX_LIMIT:
        raise IndexQueryError(f"limit must be an integer between 1 and {_MAX_LIMIT}")
    return limit


@dataclass(frozen=True, slots=True)
class IndexPoint:
    """One evidence chunk ready for a scoped collection.

    Reserved payload fields are derived from the scope and the validated ids;
    ``metadata`` may carry locator, extractor and provenance fields but must not
    attempt to override the reserved authorization keys.
    """

    chunk_id: str
    evidence_id: str
    text: str
    vector: tuple[float, ...]
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        try:
            chunk_id = _CHUNK_ID_ADAPTER.validate_python(self.chunk_id)
        except ValidationError as exc:
            raise IndexPointError("chunk_id must be a valid ChunkId") from exc
        try:
            evidence_id = _EVIDENCE_ID_ADAPTER.validate_python(self.evidence_id)
        except ValidationError as exc:
            raise IndexPointError("evidence_id must be a valid EvidenceId") from exc
        if not isinstance(self.text, str) or not self.text.strip():
            raise IndexPointError("point text must be a non-blank string")
        vector = _normalize_vector(self.vector)

        if not isinstance(self.metadata, Mapping):
            raise IndexPointError("metadata must be a mapping")
        metadata = dict(self.metadata)
        reserved = RESERVED_PAYLOAD_KEYS.intersection(metadata)
        if reserved:
            raise IndexPointError(
                "metadata must not override reserved payload keys: "
                + ", ".join(sorted(reserved))
            )
        if any(not isinstance(key, str) or not key.strip() for key in metadata):
            raise IndexPointError("metadata keys must be non-blank strings")
        try:
            json.dumps(metadata, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise IndexPointError("metadata must be JSON-serializable without NaN") from exc

        object.__setattr__(self, "chunk_id", chunk_id)
        object.__setattr__(self, "evidence_id", evidence_id)
        object.__setattr__(self, "vector", vector)
        object.__setattr__(self, "metadata", MappingProxyType(metadata))


@dataclass(frozen=True, slots=True)
class IndexHit:
    """One post-checked search result with its stored payload."""

    point_id: str
    chunk_id: str
    evidence_id: str
    text: str
    score: float
    payload: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class IndexRecord:
    """One post-checked scroll record including its vector for copying."""

    point_id: str
    chunk_id: str
    evidence_id: str
    text: str
    vector: tuple[float, ...]
    payload: Mapping[str, Any]


def build_scope_filter(
    scope: ScopeKey,
    allowed_evidence_ids: Iterable[str],
) -> models.Filter:
    """Build the mandatory server-side filter for one authorized scope.

    An empty allowed set is rejected here; callers short-circuit before this
    function so an empty permission result never turns into an unfiltered read.
    """
    allowed = validate_evidence_ids(allowed_evidence_ids)
    if not allowed:
        raise ScopeError("refusing to build a scope filter with no allowed evidence ids")
    return models.Filter(
        must=[
            models.FieldCondition(
                key="case_id",
                match=models.MatchValue(value=scope.case_id),
            ),
            models.FieldCondition(
                key="scope_key",
                match=models.MatchValue(value=scope.scope_key),
            ),
            models.FieldCondition(
                key="evidence_id",
                match=models.MatchAny(any=sorted(allowed)),
            ),
        ]
    )


class QdrantIndex:
    """Scoped dense-vector index bound to one embedder contract."""

    def __init__(
        self,
        client: QdrantClient,
        *,
        embedding: EmbeddingIndexMetadata,
        collection_prefix: str = "case_",
        create_payload_indexes: bool = True,
        enable_lexical: bool = True,
    ) -> None:
        if not isinstance(embedding, EmbeddingIndexMetadata):
            raise TypeError("embedding must be EmbeddingIndexMetadata")
        if not isinstance(enable_lexical, bool):
            raise TypeError("enable_lexical must be a boolean")
        self._client = client
        self._embedding = embedding
        self._prefix = validate_collection_prefix(collection_prefix)
        self._create_payload_indexes = create_payload_indexes
        self._enable_lexical = enable_lexical

    @property
    def embedding(self) -> EmbeddingIndexMetadata:
        """Return the embedder contract enforced by this index."""
        return self._embedding

    @property
    def lexical_enabled(self) -> bool:
        """Return whether newly created collections include the sparse lexical slot."""
        return self._enable_lexical

    def collection_name(self, scope: ScopeKey) -> str:
        """Return the collection name for a scope without exposing a raw-name API."""
        return scope.collection_name(self._prefix)

    def ensure_collection(self, scope: ScopeKey) -> bool:
        """Create the scope collection if missing; return whether it was created."""
        name = self.collection_name(scope)
        if self._client.collection_exists(name):
            self._require_collection_metadata(name, scope)
            return False

        sparse_config = (
            {SPARSE_VECTOR_NAME: models.SparseVectorParams(modifier=models.Modifier.IDF)}
            if self._enable_lexical
            else None
        )
        self._client.create_collection(
            collection_name=name,
            vectors_config=models.VectorParams(
                size=self._embedding.dimension,
                distance=models.Distance.COSINE,
            ),
            sparse_vectors_config=sparse_config,
            metadata=build_collection_metadata(scope, self._embedding),
        )
        if self._create_payload_indexes:
            for field_name in _PAYLOAD_INDEX_FIELDS:
                self._client.create_payload_index(
                    collection_name=name,
                    field_name=field_name,
                    field_schema=models.PayloadSchemaType.KEYWORD,
                )
        try:
            self._require_collection_metadata(name, scope)
        except Exception:
            self._client.delete_collection(name)
            raise
        return True

    def upsert(self, scope: ScopeKey, points: Iterable[IndexPoint]) -> int:
        """Write points into one scope; repeated writes with the same ids are idempotent."""
        point_list = tuple(points)
        if not point_list:
            return 0
        seen: set[str] = set()
        for point in point_list:
            if not isinstance(point, IndexPoint):
                raise IndexPointError("points must contain IndexPoint instances")
            if len(point.vector) != self._embedding.dimension:
                raise IndexPointError(
                    "point vector dimension mismatch: "
                    f"expected {self._embedding.dimension}, got {len(point.vector)}"
                )
            if point.chunk_id in seen:
                raise IndexPointError(f"duplicate chunk_id in upsert batch: {point.chunk_id}")
            seen.add(point.chunk_id)

        name = self.collection_name(scope)
        self.ensure_collection(scope)
        has_lexical = self._collection_has_lexical(self._client.get_collection(name))
        requests = [
            models.PointStruct(
                id=point_id_for_chunk(point.chunk_id),
                vector=(
                    {
                        "": list(point.vector),
                        SPARSE_VECTOR_NAME: encode_sparse_lexical(point.text),
                    }
                    if has_lexical
                    else list(point.vector)
                ),
                payload=self._payload_for(scope, point),
            )
            for point in point_list
        ]
        self._client.upsert(collection_name=name, points=requests, wait=True)
        return len(requests)

    def search(
        self,
        scope: ScopeKey,
        query_vector: Sequence[float],
        allowed_evidence_ids: Iterable[str],
        *,
        limit: int = 10,
    ) -> list[IndexHit]:
        """Search only the authorized scope and post-check every returned row."""
        vector = self._validated_query_vector(query_vector)
        allowed = validate_evidence_ids(allowed_evidence_ids)
        validated_limit = _validate_limit(limit)
        if not allowed:
            return []

        name = self.collection_name(scope)
        if not self._client.collection_exists(name):
            return []
        self._require_collection_metadata(name, scope)

        response = self._client.query_points(
            collection_name=name,
            query=list(vector),
            query_filter=build_scope_filter(scope, allowed),
            limit=validated_limit,
            with_payload=True,
            with_vectors=False,
        )
        hits: list[IndexHit] = []
        for point in response.points:
            hit = self._hit_from_point(scope, allowed, point)
            if hit is not None:
                hits.append(hit)
        return hits

    def search_lexical(
        self,
        scope: ScopeKey,
        query_text: str,
        allowed_evidence_ids: Iterable[str],
        *,
        limit: int = 10,
    ) -> list[IndexHit]:
        """Search exact lexical tokens inside one authorized scope with post-checks."""
        validated_query = validate_lexical_query(query_text)
        allowed = validate_evidence_ids(allowed_evidence_ids)
        validated_limit = _validate_limit(limit)
        if not allowed:
            return []
        sparse_query = encode_sparse_lexical(validated_query)
        if not sparse_query.indices:
            return []

        name = self.collection_name(scope)
        if not self._client.collection_exists(name):
            return []
        self._require_collection_metadata(name, scope, require_lexical=True)

        response = self._client.query_points(
            collection_name=name,
            query=sparse_query,
            using=SPARSE_VECTOR_NAME,
            query_filter=build_scope_filter(scope, allowed),
            limit=validated_limit,
            with_payload=True,
            with_vectors=False,
        )
        hits: list[IndexHit] = []
        for point in response.points:
            hit = self._hit_from_point(scope, allowed, point)
            if hit is not None:
                hits.append(hit)
        return hits

    def scroll(
        self,
        scope: ScopeKey,
        allowed_evidence_ids: Iterable[str],
        *,
        limit: int = 256,
        offset: Any | None = None,
    ) -> tuple[list[IndexRecord], Any | None]:
        """Scroll the authorized scope, returning post-checked records with vectors."""
        allowed = validate_evidence_ids(allowed_evidence_ids)
        validated_limit = _validate_limit(limit)
        if not allowed:
            return [], None

        name = self.collection_name(scope)
        if not self._client.collection_exists(name):
            return [], None
        self._require_collection_metadata(name, scope)

        records, next_offset = self._client.scroll(
            collection_name=name,
            scroll_filter=build_scope_filter(scope, allowed),
            limit=validated_limit,
            offset=offset,
            with_payload=True,
            with_vectors=True,
        )
        checked: list[IndexRecord] = []
        for record in records:
            checked_record = self._record_from_point(scope, allowed, record)
            if checked_record is not None:
                checked.append(checked_record)
        return checked, next_offset

    def count(self, scope: ScopeKey) -> int:
        """Return the exact point count for one collection, or zero when absent."""
        name = self.collection_name(scope)
        if not self._client.collection_exists(name):
            return 0
        self._require_collection_metadata(name, scope)
        result = self._client.count(collection_name=name, exact=True)
        return int(result.count or 0)

    def delete_points(self, scope: ScopeKey, chunk_ids: Iterable[str]) -> int:
        """Delete deterministic point ids from one scope; return the requested count."""
        ids = tuple(dict.fromkeys(chunk_ids))
        if not ids:
            return 0
        point_ids = [point_id_for_chunk(chunk_id) for chunk_id in ids]
        name = self.collection_name(scope)
        if not self._client.collection_exists(name):
            return 0
        self._require_collection_metadata(name, scope)
        self._client.delete(
            collection_name=name,
            points_selector=models.PointIdsList(points=point_ids),
            wait=True,
        )
        return len(point_ids)

    def delete_collection(self, scope: ScopeKey) -> bool:
        """Delete one scope collection; refuse collections without our marker."""
        name = self.collection_name(scope)
        if not self._client.collection_exists(name):
            return False
        self._require_collection_metadata(name, scope)
        self._client.delete_collection(name)
        return True

    # ------------------------------------------------------------------ internals

    def _require_collection_metadata(
        self,
        name: str,
        scope: ScopeKey,
        *,
        require_lexical: bool = False,
    ) -> None:
        info = self._client.get_collection(name)
        existing = read_collection_embedding_metadata(
            info,
            scope=scope,
            collection_name=name,
        )
        self._embedding.require_compatible(existing)

        vectors_config = info.config.params.vectors
        if not isinstance(vectors_config, models.VectorParams):
            raise CollectionMetadataError(
                f"collection {name!r} must use one unnamed dense vector"
            )
        if vectors_config.size != self._embedding.dimension:
            raise CollectionMetadataError(
                f"collection {name!r} vector size {vectors_config.size} does not match "
                f"embedding dimension {self._embedding.dimension}"
            )
        if vectors_config.distance != models.Distance.COSINE:
            raise CollectionMetadataError(
                f"collection {name!r} must use cosine distance"
            )
        if require_lexical:
            self._require_lexical_config(info, name)
        elif self._collection_has_lexical(info):
            self._require_lexical_config(info, name)

    @staticmethod
    def _sparse_vectors_config(info: Any) -> Any:
        params = getattr(getattr(info, "config", None), "params", None)
        return getattr(params, "sparse_vectors", None)

    @classmethod
    def _collection_has_lexical(cls, info: Any) -> bool:
        sparse_cfg = cls._sparse_vectors_config(info)
        return isinstance(sparse_cfg, Mapping) and SPARSE_VECTOR_NAME in sparse_cfg

    @classmethod
    def _require_lexical_config(cls, info: Any, name: str) -> None:
        sparse_cfg = cls._sparse_vectors_config(info)
        if not isinstance(sparse_cfg, Mapping) or SPARSE_VECTOR_NAME not in sparse_cfg:
            raise CollectionMetadataError(
                f"collection {name!r} does not define the {SPARSE_VECTOR_NAME!r} sparse vector"
            )
        params = sparse_cfg[SPARSE_VECTOR_NAME]
        if getattr(params, "modifier", None) != models.Modifier.IDF:
            raise CollectionMetadataError(
                f"collection {name!r} sparse vector {SPARSE_VECTOR_NAME!r} must use IDF modifier"
            )

    def _validated_query_vector(self, values: Sequence[float]) -> tuple[float, ...]:
        try:
            vector = _normalize_vector(values)
        except IndexPointError as exc:
            raise IndexQueryError(str(exc)) from exc
        if len(vector) != self._embedding.dimension:
            raise IndexQueryError(
                "query vector dimension mismatch: "
                f"expected {self._embedding.dimension}, got {len(vector)}"
            )
        return vector

    def _payload_for(self, scope: ScopeKey, point: IndexPoint) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "case_id": scope.case_id,
            "scope_key": scope.scope_key,
            "chunk_id": point.chunk_id,
            "evidence_id": point.evidence_id,
            "text": point.text,
        }
        payload.update(dict(point.metadata))
        return payload

    def _payload_matches(
        self,
        scope: ScopeKey,
        allowed: tuple[str, ...],
        payload: Any,
        point_id: Any,
    ) -> tuple[str, str, str] | None:
        if not isinstance(payload, Mapping):
            return None
        if payload.get("case_id") != scope.case_id:
            return None
        if payload.get("scope_key") != scope.scope_key:
            return None
        evidence_id = payload.get("evidence_id")
        if not isinstance(evidence_id, str) or evidence_id not in allowed:
            return None
        chunk_id = payload.get("chunk_id")
        text = payload.get("text")
        if not isinstance(chunk_id, str) or not isinstance(text, str) or not text.strip():
            return None
        try:
            validated_chunk_id = _CHUNK_ID_ADAPTER.validate_python(chunk_id)
        except ValidationError:
            return None
        if str(point_id).lower() != point_id_for_chunk(validated_chunk_id):
            return None
        return validated_chunk_id, evidence_id, text

    def _hit_from_point(
        self,
        scope: ScopeKey,
        allowed: tuple[str, ...],
        point: Any,
    ) -> IndexHit | None:
        payload = getattr(point, "payload", None)
        matched = self._payload_matches(scope, allowed, payload, getattr(point, "id", None))
        if matched is None:
            return None
        score = getattr(point, "score", None)
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            return None
        score_value = float(score)
        if not math.isfinite(score_value):
            return None
        chunk_id, evidence_id, text = matched
        return IndexHit(
            point_id=str(point.id),
            chunk_id=chunk_id,
            evidence_id=evidence_id,
            text=text,
            score=score_value,
            payload=MappingProxyType(dict(payload)),
        )

    def _record_from_point(
        self,
        scope: ScopeKey,
        allowed: tuple[str, ...],
        record: Any,
    ) -> IndexRecord | None:
        payload = getattr(record, "payload", None)
        matched = self._payload_matches(scope, allowed, payload, getattr(record, "id", None))
        if matched is None:
            return None
        raw_vector = getattr(record, "vector", None)
        if isinstance(raw_vector, Mapping):
            raw_vector = raw_vector.get("")
        if not isinstance(raw_vector, list):
            return None
        try:
            vector = _normalize_vector(raw_vector)
        except IndexPointError:
            return None
        if len(vector) != self._embedding.dimension:
            return None
        chunk_id, evidence_id, text = matched
        return IndexRecord(
            point_id=str(record.id),
            chunk_id=chunk_id,
            evidence_id=evidence_id,
            text=text,
            vector=vector,
            payload=MappingProxyType(dict(payload)),
        )


__all__ = [
    "RESERVED_PAYLOAD_KEYS",
    "IndexHit",
    "IndexPoint",
    "IndexRecord",
    "QdrantIndex",
    "build_scope_filter",
    "point_id_for_chunk",
    "validate_chunk_id",
    "validate_evidence_ids",
]
