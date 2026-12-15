"""Derived observation persistence, provenance chains, and label inheritance.

This module implements ING-009 on top of the pure domain models
(:class:`Observation`, :class:`Provenance`, :class:`AccessLabel`) and the
repository layer (which owns all raw evidence/chunk/observation ORM access):

- :func:`inherit_observation_label` asks :class:`PermissionService` for the
  least-permissive label across source labels, then re-checks the result
  against every source (defense in depth for INV-05). Persistence never accepts
  a caller-supplied label.
- :func:`build_observation_provenance` creates a :class:`Provenance` record
  whose ``inputs`` always link back to the observation's source evidence
  version, followed by any extra input artifact ids.
- :func:`create_observation` builds and validates an immutable domain
  :class:`Observation`; :func:`persist_observation` writes it through
  :class:`ObservationRepository` and supports same-version supersession via
  ``supersedes_id``. Neither commits.
- :func:`trace_observation_provenance` follows provenance inputs, source
  evidence versions, supersession links, chunks, documents, evidence, and
  evidence versions to return a metadata-only :class:`ProvenanceTrace`. Node
  metadata includes the original file's ``sha256`` and ``file_uri`` but never
  observation text or chunk text.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from yourguilty.domain.enums import ProvenanceProducer
from yourguilty.domain.ids import make_id
from yourguilty.domain.models import AccessLabel, Locator, Observation, Provenance
from yourguilty.permissions import PermissionService
from yourguilty.permissions.labels import coerce_label, is_at_least_as_restrictive
from yourguilty.store.repositories.observations import (
    ArtifactMetadata,
    ObservationRepository,
    ObservationRepositoryError,
)

#: Default maximum observation/artifact edge depth explored by provenance trace.
DEFAULT_MAX_PROVENANCE_DEPTH = 32
#: Default maximum provenance nodes collected before truncating traversal.
DEFAULT_MAX_PROVENANCE_NODES = 512


class ObservationError(ValueError):
    """Invalid derived observation, label inheritance, or persistence input."""


class ProvenanceNode(BaseModel):
    """Metadata-only node in a traversed provenance chain."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node_id: str
    kind: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProvenanceEdge(BaseModel):
    """Directed provenance relation from one node to another."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str
    target: str
    relation: str


class ProvenanceTrace(BaseModel):
    """Traversable, metadata-only provenance chain rooted at one observation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str
    nodes: tuple[ProvenanceNode, ...] = ()
    edges: tuple[ProvenanceEdge, ...] = ()
    unresolved_inputs: tuple[str, ...] = ()
    truncated: bool = False

    def get_node(self, node_id: str) -> ProvenanceNode | None:
        """Return the node with ``node_id`` when present in this trace."""
        for node in self.nodes:
            if node.node_id == node_id:
                return node
        return None


# ------------------------------------------------------------------ label helper


def inherit_observation_label(
    source_labels: Sequence[AccessLabel | Mapping[str, Any]],
    *,
    permissions: PermissionService | None = None,
) -> AccessLabel:
    """Return the least-permissive label shared by all source labels.

    Delegates the composition to :meth:`PermissionService.label_for`, then
    independently verifies the result is at least as restrictive as every
    source label so a faulty helper can never widen visibility (INV-05).
    """
    if isinstance(source_labels, str | bytes) or not isinstance(source_labels, Sequence):
        raise ObservationError("source_labels must be a sequence of labels")
    if not source_labels:
        raise ObservationError("source_labels must not be empty")

    coerced_sources: list[AccessLabel] = []
    for item in source_labels:
        try:
            coerced_sources.append(coerce_label(item))
        except (ValidationError, TypeError, ValueError) as exc:
            raise ObservationError(f"Invalid source label: {exc}") from exc

    if permissions is not None and not isinstance(permissions, PermissionService):
        raise TypeError("permissions must be a PermissionService or None")
    # label_for composes labels only; it does not read the session.
    service = (
        permissions if permissions is not None else PermissionService.__new__(PermissionService)
    )
    try:
        inherited = service.label_for(coerced_sources)
    except (ValidationError, TypeError, ValueError) as exc:
        raise ObservationError(f"Label inheritance failed: {exc}") from exc
    try:
        derived = coerce_label(inherited)
    except (ValidationError, TypeError, ValueError) as exc:
        raise ObservationError(f"Label inheritance returned an invalid label: {exc}") from exc

    for source in coerced_sources:
        if not is_at_least_as_restrictive(derived, source):
            raise ObservationError("derived observation label is wider than a source label")
    return derived


# --------------------------------------------------------------- provenance


def _optional_non_empty_text(name: str, value: Any) -> str | None:
    """Validate an optional non-empty string field."""
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ObservationError(f"{name} must be a non-empty string or None")
    return value


def build_observation_provenance(
    *,
    source_evidence_version_id: str,
    produced_by: ProvenanceProducer | str = ProvenanceProducer.EXTRACTOR,
    tool: str | None = None,
    tool_version: str | None = None,
    model: str | None = None,
    locator: Locator | Mapping[str, Any] | None = None,
    inputs: Sequence[str] = (),
    created_at: datetime | None = None,
) -> Provenance:
    """Build observation provenance that always links its source evidence version.

    ``inputs`` holds artifact ids used by the extractor. The source evidence
    version id is prepended (deduplicated, order preserving) so the chain can
    always be traversed back to the original evidence version.
    """
    if not isinstance(source_evidence_version_id, str) or not source_evidence_version_id.strip():
        raise ObservationError("source_evidence_version_id must be a non-empty string")
    if isinstance(inputs, str | bytes) or not isinstance(inputs, Sequence):
        raise ObservationError("inputs must be a sequence of artifact identifiers")
    input_ids: list[str] = [source_evidence_version_id]
    for artifact_id in inputs:
        if not isinstance(artifact_id, str) or not artifact_id.strip():
            raise ObservationError("inputs must contain only non-empty strings")
        if artifact_id not in input_ids:
            input_ids.append(artifact_id)

    resolved_locator: Locator | None
    if locator is None:
        resolved_locator = None
    elif isinstance(locator, Locator):
        resolved_locator = locator
    elif isinstance(locator, Mapping):
        try:
            resolved_locator = Locator.model_validate(dict(locator))
        except (ValidationError, TypeError, ValueError) as exc:
            raise ObservationError(f"Invalid provenance locator: {exc}") from exc
    else:
        raise ObservationError("locator must be a Locator, mapping, or None")

    try:
        producer = ProvenanceProducer(produced_by)
    except (TypeError, ValueError) as exc:
        raise ObservationError(f"Invalid provenance producer: {produced_by!r}") from exc
    if created_at is not None and not isinstance(created_at, datetime):
        raise ObservationError("created_at must be a datetime or None")
    resolved_created_at = created_at or datetime.now(UTC)

    try:
        return Provenance(
            source_evidence_version_id=source_evidence_version_id,
            locator=resolved_locator,
            produced_by=producer,
            tool=_optional_non_empty_text("tool", tool),
            tool_version=_optional_non_empty_text("tool_version", tool_version),
            model=_optional_non_empty_text("model", model),
            inputs=tuple(input_ids),
            created_at=resolved_created_at,
        )
    except (ValidationError, TypeError, ValueError) as exc:
        raise ObservationError(f"Invalid observation provenance: {exc}") from exc


def _coerce_locator(locator: Locator | Mapping[str, Any]) -> Locator:
    """Validate a locator passed as a domain model or mapping."""
    if isinstance(locator, Locator):
        return locator
    if isinstance(locator, Mapping):
        try:
            return Locator.model_validate(dict(locator))
        except (ValidationError, TypeError, ValueError) as exc:
            raise ObservationError(f"Invalid observation locator: {exc}") from exc
    raise ObservationError("locator must be a Locator or mapping")


def _coerce_provenance(provenance: Provenance | Mapping[str, Any]) -> Provenance:
    """Validate a provenance passed as a domain model or mapping."""
    if isinstance(provenance, Provenance):
        return provenance
    if isinstance(provenance, Mapping):
        try:
            return Provenance.model_validate(dict(provenance))
        except (ValidationError, TypeError, ValueError) as exc:
            raise ObservationError(f"Invalid observation provenance: {exc}") from exc
    raise ObservationError("provenance must be a Provenance or mapping")


def _validate_confidence(confidence: float | None) -> float | None:
    """Validate optional confidence within [0, 1], rejecting booleans."""
    if confidence is None:
        return None
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise ObservationError("confidence must be a number within [0, 1] or None")
    value = float(confidence)
    if not 0.0 <= value <= 1.0:
        raise ObservationError("confidence must be within [0, 1]")
    return value


# ------------------------------------------------------------- observations


def create_observation(
    *,
    evidence_version_id: str,
    kind: str,
    text: str,
    locator: Locator | Mapping[str, Any],
    source_labels: Sequence[AccessLabel | Mapping[str, Any]],
    provenance: Provenance | Mapping[str, Any] | None = None,
    produced_by: ProvenanceProducer | str = ProvenanceProducer.EXTRACTOR,
    tool: str | None = None,
    tool_version: str | None = None,
    model: str | None = None,
    inputs: Sequence[str] = (),
    confidence: float | None = None,
    extracted_ts: datetime | None = None,
    observation_id: str | None = None,
    supersedes_id: str | None = None,
    permissions: PermissionService | None = None,
) -> Observation:
    """Build a validated domain observation with an inherited label.

    The label is never accepted from the caller: it is derived from
    ``source_labels`` through :func:`inherit_observation_label`. If
    ``provenance`` is omitted it is built from the extractor fields; if
    supplied, its source evidence version must match ``evidence_version_id``
    and is normalized so ``provenance.inputs`` includes that source version.
    """
    resolved_locator = _coerce_locator(locator)
    label = inherit_observation_label(source_labels, permissions=permissions)
    resolved_confidence = _validate_confidence(confidence)

    if extracted_ts is None:
        timestamp = datetime.now(UTC)
    elif isinstance(extracted_ts, datetime):
        timestamp = extracted_ts
    else:
        raise ObservationError("extracted_ts must be a datetime or None")

    if observation_id is None:
        resolved_observation_id = make_id("obs_")
    elif isinstance(observation_id, str):
        resolved_observation_id = observation_id
    else:
        raise ObservationError("observation_id must be a string or None")

    if provenance is None:
        resolved_provenance = build_observation_provenance(
            source_evidence_version_id=evidence_version_id,
            produced_by=produced_by,
            tool=tool,
            tool_version=tool_version,
            model=model,
            locator=resolved_locator,
            inputs=inputs,
            created_at=timestamp,
        )
    else:
        resolved_provenance = _coerce_provenance(provenance)
        if resolved_provenance.source_evidence_version_id != evidence_version_id:
            raise ObservationError(
                "provenance source evidence version must match observation evidence version"
            )
        if evidence_version_id not in resolved_provenance.inputs:
            resolved_provenance = resolved_provenance.model_copy(
                update={
                    "inputs": (
                        resolved_provenance.source_evidence_version_id,
                        *resolved_provenance.inputs,
                    )
                }
            )

    try:
        return Observation(
            observation_id=resolved_observation_id,
            evidence_version_id=evidence_version_id,
            kind=kind,  # type: ignore[arg-type]
            text=text,
            locator=resolved_locator,
            provenance=resolved_provenance,
            label=label,
            confidence=resolved_confidence,
            extracted_ts=timestamp,
            supersedes_id=supersedes_id,
        )
    except (ValidationError, TypeError, ValueError) as exc:
        raise ObservationError(f"Invalid observation: {exc}") from exc


def persist_observation(
    session: Session,
    *,
    evidence_version_id: str,
    kind: str,
    text: str,
    locator: Locator | Mapping[str, Any],
    source_labels: Sequence[AccessLabel | Mapping[str, Any]],
    provenance: Provenance | Mapping[str, Any] | None = None,
    produced_by: ProvenanceProducer | str = ProvenanceProducer.EXTRACTOR,
    tool: str | None = None,
    tool_version: str | None = None,
    model: str | None = None,
    inputs: Sequence[str] = (),
    confidence: float | None = None,
    extracted_ts: datetime | None = None,
    observation_id: str | None = None,
    supersedes_id: str | None = None,
    permissions: PermissionService | None = None,
    repository: ObservationRepository | None = None,
) -> Observation:
    """Persist a derived observation through the repository layer.

    The caller supplies source labels, never a label; the stored label is
    inherited from those sources. ``supersedes_id`` must reference an existing
    observation on the same evidence version. The row is flushed, not
    committed, so callers control the transaction boundary.
    """
    if not isinstance(session, Session):
        raise TypeError("session must be a SQLAlchemy Session")
    observation = create_observation(
        evidence_version_id=evidence_version_id,
        kind=kind,
        text=text,
        locator=locator,
        source_labels=source_labels,
        provenance=provenance,
        produced_by=produced_by,
        tool=tool,
        tool_version=tool_version,
        model=model,
        inputs=inputs,
        confidence=confidence,
        extracted_ts=extracted_ts,
        observation_id=observation_id,
        supersedes_id=supersedes_id,
        permissions=permissions,
    )
    repo = repository if repository is not None else ObservationRepository(session)
    if not isinstance(repo, ObservationRepository):
        raise TypeError("repository must be an ObservationRepository or None")
    try:
        return repo.insert_observation(observation)
    except ObservationRepositoryError as exc:
        raise ObservationError(str(exc)) from exc


def load_observation(
    session: Session,
    observation_id: str,
    *,
    repository: ObservationRepository | None = None,
) -> Observation | None:
    """Load one persisted observation as a domain object, or None when missing."""
    if not isinstance(session, Session):
        raise TypeError("session must be a SQLAlchemy Session")
    repo = repository if repository is not None else ObservationRepository(session)
    if not isinstance(repo, ObservationRepository):
        raise TypeError("repository must be an ObservationRepository or None")
    try:
        return repo.get_observation(observation_id)
    except ObservationRepositoryError as exc:
        raise ObservationError(str(exc)) from exc


# ------------------------------------------------------------- provenance trace


def _neighbor_specs(
    artifact: ArtifactMetadata,
    repository: ObservationRepository,
) -> list[tuple[str, str, bool]]:
    """List ``(target_id, relation, is_declared_input)`` neighbors for one node."""
    metadata = artifact.metadata
    neighbors: list[tuple[str, str, bool]] = []
    if artifact.kind == "observation":
        source_id = metadata.get("source_evidence_version_id")
        if isinstance(source_id, str) and source_id:
            neighbors.append((source_id, "source_evidence_version", False))
        inputs = metadata.get("inputs", ())
        if isinstance(inputs, list | tuple):
            for input_id in inputs:
                if isinstance(input_id, str) and input_id:
                    neighbors.append((input_id, "input", True))
        supersedes_id = metadata.get("supersedes_id")
        if isinstance(supersedes_id, str) and supersedes_id:
            neighbors.append((supersedes_id, "supersedes", False))
        for newer_id in repository.list_superseding_observation_ids(artifact.node_id):
            if newer_id:
                neighbors.append((newer_id, "superseded_by", False))
    elif artifact.kind == "chunk":
        document_id = metadata.get("document_id")
        if isinstance(document_id, str) and document_id:
            neighbors.append((document_id, "document", False))
        chunk_supersedes = metadata.get("supersedes_id")
        if isinstance(chunk_supersedes, str) and chunk_supersedes:
            neighbors.append((chunk_supersedes, "supersedes", False))
    elif artifact.kind == "document":
        version_id = metadata.get("evidence_version_id")
        if isinstance(version_id, str) and version_id:
            neighbors.append((version_id, "evidence_version", False))
    elif artifact.kind == "evidence_version":
        evidence_id = metadata.get("evidence_id")
        if isinstance(evidence_id, str) and evidence_id:
            neighbors.append((evidence_id, "evidence", False))
    return neighbors


def trace_observation_provenance(
    session: Session,
    observation_id: str,
    *,
    repository: ObservationRepository | None = None,
    max_depth: int = DEFAULT_MAX_PROVENANCE_DEPTH,
    max_nodes: int = DEFAULT_MAX_PROVENANCE_NODES,
) -> ProvenanceTrace | None:
    """Traverse an observation's provenance chain as metadata-only nodes/edges.

    Follows declared provenance inputs, the source evidence version, observation
    supersession links, chunks, documents, evidence, and evidence versions.
    Missing artifacts are represented as ``unresolved`` nodes, declared inputs
    are also listed in ``unresolved_inputs``, cycles are visited once, and
    traversal is bounded by ``max_depth`` and ``max_nodes``. Returns ``None``
    when the root observation does not exist.
    """
    if not isinstance(session, Session):
        raise TypeError("session must be a SQLAlchemy Session")
    if not isinstance(observation_id, str) or not observation_id:
        return None
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 0:
        raise ObservationError("max_depth must be an integer >= 0")
    if isinstance(max_nodes, bool) or not isinstance(max_nodes, int) or max_nodes < 1:
        raise ObservationError("max_nodes must be an integer >= 1")
    repo = repository if repository is not None else ObservationRepository(session)
    if not isinstance(repo, ObservationRepository):
        raise TypeError("repository must be an ObservationRepository or None")

    root = repo.get_observation_metadata(observation_id)
    if root is None:
        return None

    nodes: dict[str, ProvenanceNode] = {
        root.node_id: ProvenanceNode(
            node_id=root.node_id,
            kind=root.kind,
            metadata=dict(root.metadata),
        )
    }
    edges: list[ProvenanceEdge] = []
    edge_keys: set[tuple[str, str, str]] = set()
    unresolved_inputs: list[str] = []
    unresolved_seen: set[str] = set()
    truncated = False
    queue: deque[tuple[ArtifactMetadata, int]] = deque([(root, 0)])

    def add_edge(source: str, target: str, relation: str) -> None:
        key = (source, target, relation)
        if key in edge_keys:
            return
        edge_keys.add(key)
        edges.append(ProvenanceEdge(source=source, target=target, relation=relation))

    while queue:
        artifact, depth = queue.popleft()
        neighbor_specs = _neighbor_specs(artifact, repo)
        if depth >= max_depth:
            if neighbor_specs:
                truncated = True
            continue
        for target_id, relation, is_input in neighbor_specs:
            target = repo.get_artifact_metadata(target_id)
            if target is not None:
                target_node_id = target.node_id
                if target_node_id not in nodes:
                    if len(nodes) >= max_nodes:
                        truncated = True
                        continue
                    nodes[target_node_id] = ProvenanceNode(
                        node_id=target_node_id,
                        kind=target.kind,
                        metadata=dict(target.metadata),
                    )
                    queue.append((target, depth + 1))
                add_edge(artifact.node_id, target_node_id, relation)
                continue

            if target_id not in nodes:
                if len(nodes) >= max_nodes:
                    truncated = True
                    continue
                nodes[target_id] = ProvenanceNode(
                    node_id=target_id,
                    kind="unresolved",
                    metadata={"resolved": False},
                )
            add_edge(artifact.node_id, target_id, relation)
            if is_input and target_id not in unresolved_seen:
                unresolved_seen.add(target_id)
                unresolved_inputs.append(target_id)

    return ProvenanceTrace(
        observation_id=root.node_id,
        nodes=tuple(nodes.values()),
        edges=tuple(edges),
        unresolved_inputs=tuple(unresolved_inputs),
        truncated=truncated,
    )


__all__ = [
    "DEFAULT_MAX_PROVENANCE_DEPTH",
    "DEFAULT_MAX_PROVENANCE_NODES",
    "ObservationError",
    "ProvenanceEdge",
    "ProvenanceNode",
    "ProvenanceTrace",
    "build_observation_provenance",
    "create_observation",
    "inherit_observation_label",
    "load_observation",
    "persist_observation",
    "trace_observation_provenance",
]
