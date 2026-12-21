"""Collection metadata for scoped Qdrant indexes (RAG-003).

Every collection created by :class:`~yourguilty.case_intelligence.index.qdrant_index.QdrantIndex`
stores a marker under a reserved top-level key. The marker records the index
schema, the evidence-chunk kind, the exact scope, and the RAG-002
``EmbeddingIndexMetadata`` that produced the vectors. A collection without the
marker is never read or written, and an embedder mismatch raises before a write
or a read rather than silently mixing vector spaces.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from yourguilty.case_intelligence.embed import EmbeddingIndexMetadata

from .errors import CollectionMetadataError
from .scope import ScopeKey

COLLECTION_METADATA_SCHEMA_VERSION = "1.0"
COLLECTION_METADATA_KEY = "yourguilty"
COLLECTION_KIND = "evidence_chunks"


def build_collection_metadata(
    scope: ScopeKey,
    embedding: EmbeddingIndexMetadata,
) -> dict[str, Any]:
    """Build the metadata object passed to Qdrant collection creation."""
    return {
        COLLECTION_METADATA_KEY: {
            "schema_version": COLLECTION_METADATA_SCHEMA_VERSION,
            "kind": COLLECTION_KIND,
            "scope": scope.as_metadata(),
            "embedding": embedding.model_dump(mode="json"),
        }
    }


def read_collection_embedding_metadata(
    collection_info: Any,
    *,
    scope: ScopeKey,
    collection_name: str,
) -> EmbeddingIndexMetadata:
    """Extract and validate the embedding metadata for one collection.

    The expected scope must match the stored scope so a collection cannot be
    repurposed or accidentally addressed under the wrong scope.
    """
    raw_metadata = getattr(getattr(collection_info, "config", None), "metadata", None)
    if not isinstance(raw_metadata, Mapping):
        raise CollectionMetadataError(
            f"collection {collection_name!r} has no index metadata marker"
        )

    marker = raw_metadata.get(COLLECTION_METADATA_KEY)
    if not isinstance(marker, Mapping):
        raise CollectionMetadataError(
            f"collection {collection_name!r} has no {COLLECTION_METADATA_KEY!r} metadata"
        )

    schema_version = marker.get("schema_version")
    if schema_version != COLLECTION_METADATA_SCHEMA_VERSION:
        raise CollectionMetadataError(
            f"collection {collection_name!r} uses unsupported index metadata schema "
            f"{schema_version!r}"
        )

    kind = marker.get("kind")
    if kind != COLLECTION_KIND:
        raise CollectionMetadataError(
            f"collection {collection_name!r} is not an evidence-chunk index"
        )

    stored_scope = marker.get("scope")
    if not isinstance(stored_scope, Mapping):
        raise CollectionMetadataError(
            f"collection {collection_name!r} is missing its scope metadata"
        )
    expected_scope = scope.as_metadata()
    if dict(stored_scope) != expected_scope:
        raise CollectionMetadataError(
            f"collection {collection_name!r} metadata does not match the requested scope"
        )

    embedding_raw = marker.get("embedding")
    if not isinstance(embedding_raw, Mapping):
        raise CollectionMetadataError(
            f"collection {collection_name!r} is missing embedding metadata"
        )
    try:
        return EmbeddingIndexMetadata.model_validate(dict(embedding_raw))
    except ValidationError as exc:
        raise CollectionMetadataError(
            f"collection {collection_name!r} has invalid embedding metadata"
        ) from exc


__all__ = [
    "COLLECTION_KIND",
    "COLLECTION_METADATA_KEY",
    "COLLECTION_METADATA_SCHEMA_VERSION",
    "build_collection_metadata",
    "read_collection_embedding_metadata",
]
