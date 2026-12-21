"""Fail-closed Case Bundle publisher with canary leak guards (TRU-006, INV-03).

Publishes only authorized, non-hidden artifacts from a validated ``CaseBundle``:
- ``cases`` row (created if absent; ownership mismatch rejected)
- ``case_characters`` rows validated by ``PublicCharacterProfile`` (``extra="forbid"``)
- ``evidence`` rows and initial ``evidence_grants`` strictly from
  ``bundle.initial_distribution.grants_by_principal``
- ``PublishedKnowledgeSheet`` projections stripped of ``relation_to_truth``,
  ``motive``, ``distortion_note``, and ``about_event_ids``
- ``workspace_seeds`` mapped per principal from ``initial_distribution``
- ``truth.publication_log`` audit entry containing only hashes and identifier lists
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.domain.ids import EvidenceId, PrincipalId
from yourguilty.store.models.access import EvidenceGrantRow
from yourguilty.store.models.core import CaseCharacterRow, CaseRow
from yourguilty.store.models.evidence import EvidenceRow
from yourguilty.truth.schemas import (
    HIDDEN_ONLY_FIELD_NAMES,
    CaseBundle,
    KnowledgeSheetItem,
    PublicationLogEntry,
    PublishedKnowledgeSheet,
    TruthPackage,
)
from yourguilty.truth.store import TruthRepository
from yourguilty.truth.validators import assert_truth_package_valid

_MIN_CANARY_LEN = 16


class HiddenTruthLeakError(RuntimeError):
    """Raised when a hidden-truth field or canary leaks into a publishable artifact."""


class PublishConflictError(ValueError):
    """Raised when publishing conflicts with existing case ownership or invalid grant refs."""


class PublishedBundleResult(BaseModel):
    """Summary and non-hidden principal artifacts produced by ``publish_case_bundle``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    bundle_sha256: str
    publication_id: str
    evidence_ids: tuple[EvidenceId, ...] = ()
    grant_count: int = 0
    knowledge_sheets: dict[PrincipalId, PublishedKnowledgeSheet] = Field(default_factory=dict)
    workspace_seeds: dict[PrincipalId, tuple[str, ...]] = Field(default_factory=dict)


def _find_forbidden_keys(node: Any, path: str = "$") -> list[str]:
    hits: list[str] = []
    if isinstance(node, Mapping):
        for key, value in node.items():
            key_str = str(key)
            next_path = f"{path}.{key_str}"
            if key_str in HIDDEN_ONLY_FIELD_NAMES:
                hits.append(next_path)
            hits.extend(_find_forbidden_keys(value, next_path))
    elif isinstance(node, (list, tuple)):
        for idx, item in enumerate(node):
            hits.extend(_find_forbidden_keys(item, f"{path}[{idx}]"))
    return hits


def verify_no_hidden_fields(payload: Any, *, label: str = "artifact") -> None:
    """Recursively reject any key listed in ``HIDDEN_ONLY_FIELD_NAMES``."""
    data = payload.model_dump(mode="json") if isinstance(payload, BaseModel) else payload
    hits = _find_forbidden_keys(data)
    if hits:
        raise HiddenTruthLeakError(
            f"Hidden truth field(s) detected in publishable {label}: {', '.join(hits)}"
        )


def _verify_no_truth_canaries(
    payload: Any,
    truth_package: TruthPackage,
    *,
    label: str,
) -> None:
    serialized = (
        payload.model_dump_json()
        if isinstance(payload, BaseModel)
        else repr(payload)
    )
    candidates: list[tuple[str, str]] = [("truth.summary", truth_package.summary)]
    for pc in truth_package.planted_contradictions:
        candidates.append((f"planted_contradiction:{pc.pc_id}", pc.explanation))
    for origin in truth_package.evidence_origins:
        candidates.append((f"evidence_origin:{origin.evidence_id}", origin.what_it_truly_shows))
    for belief in truth_package.belief_records:
        if belief.motive:
            candidates.append((f"belief_motive:{belief.belief_id}", belief.motive))
        if belief.distortion_note:
            candidates.append(
                (f"belief_distortion:{belief.belief_id}", belief.distortion_note)
            )
    for char in truth_package.characters:
        if char.motive:
            candidates.append((f"character_motive:{char.character_id}", char.motive))

    for source_label, text in candidates:
        cleaned = text.strip()
        if len(cleaned) >= _MIN_CANARY_LEN and cleaned in serialized:
            raise HiddenTruthLeakError(
                f"Hidden truth text from '{source_label}' leaked into publishable {label}"
            )


def _grant_id(case_id: str, evidence_id: str, principal_id: str) -> str:
    digest = hashlib.sha256(f"{case_id}:{evidence_id}:{principal_id}".encode()).hexdigest()[:24]
    return f"gr_{digest}"


def _default_publication_id(bundle: CaseBundle, published_at: datetime) -> str:
    raw = f"{bundle.case_id}:{bundle.manifest.bundle_sha256}:{published_at.isoformat()}"
    return f"pub_{hashlib.sha256(raw.encode()).hexdigest()[:24]}"


def build_knowledge_sheets(
    package: TruthPackage,
    principal_by_character: Mapping[str, str],
) -> tuple[PublishedKnowledgeSheet, ...]:
    """Project hidden ``BeliefRecord``s into publishable Knowledge Sheets.

    Strips ``relation_to_truth``, ``motive``, ``distortion_note``, and ``about_event_ids``.
    """
    beliefs_by_char: dict[str, list[KnowledgeSheetItem]] = {}
    for belief in package.belief_records:
        if belief.holder_character_id not in principal_by_character:
            continue
        item = KnowledgeSheetItem(
            item_id=belief.belief_id,
            content=belief.content,
            source=belief.source,
            confidence=belief.confidence,
        )
        beliefs_by_char.setdefault(belief.holder_character_id, []).append(item)

    sheets: list[PublishedKnowledgeSheet] = []
    for char in package.characters:
        principal_id = principal_by_character.get(char.character_id)
        if principal_id is None:
            continue
        sheet = PublishedKnowledgeSheet(
            sheet_id=f"ks_{char.character_id}",
            character_id=char.character_id,
            principal_id=principal_id,
            background=char.background,
            items=tuple(beliefs_by_char.get(char.character_id, ())),
            allowed_entity_ids=(char.character_id,),
        )
        verify_no_hidden_fields(sheet, label=f"knowledge_sheet:{sheet.sheet_id}")
        sheets.append(sheet)
    return tuple(sheets)


def publish_case_bundle(
    bundle: CaseBundle,
    *,
    app_session: Session,
    truth_repo: TruthRepository,
    owner_id: str,
    published_at: datetime,
    truth_package: TruthPackage | None = None,
    publication_id: str | None = None,
    created_by: str = "truth_publisher",
) -> PublishedBundleResult:
    """Validate and publish authorized case metadata, evidence, grants, and sheets.

    Fails closed before writing any DB rows if validation fails or any hidden-truth
    field/canary is detected in publishable artifacts.
    """
    if truth_package is not None:
        if truth_package.case_id != bundle.case_id:
            raise PublishConflictError(
                f"TruthPackage case_id '{truth_package.case_id}' does not match "
                f"CaseBundle case_id '{bundle.case_id}'"
            )
        assert_truth_package_valid(truth_package)

    # Structural and canary checks before any mutation.
    verify_no_hidden_fields(bundle, label="case_bundle")
    sheets_by_principal: dict[PrincipalId, PublishedKnowledgeSheet] = {}
    for sheet in bundle.knowledge_sheets:
        verify_no_hidden_fields(sheet, label=f"knowledge_sheet:{sheet.sheet_id}")
        sheets_by_principal[sheet.principal_id] = sheet

    seeds_by_principal: dict[PrincipalId, tuple[str, ...]] = {
        principal: tuple(items)
        for principal, items in bundle.initial_distribution.workspace_seeds_by_principal.items()
    }
    verify_no_hidden_fields(seeds_by_principal, label="workspace_seeds")

    if truth_package is not None:
        _verify_no_truth_canaries(bundle, truth_package, label="case_bundle")
        for sheet in sheets_by_principal.values():
            _verify_no_truth_canaries(
                sheet,
                truth_package,
                label=f"knowledge_sheet:{sheet.sheet_id}",
            )
        _verify_no_truth_canaries(seeds_by_principal, truth_package, label="workspace_seeds")

    declared_evidence_ids = {item.evidence_id for item in bundle.evidence}
    for principal_id, ev_ids in bundle.initial_distribution.grants_by_principal.items():
        for ev_id in ev_ids:
            if ev_id not in declared_evidence_ids:
                raise PublishConflictError(
                    f"Initial grant for '{principal_id}' references unknown evidence '{ev_id}'"
                )

    # 1. Upsert CaseRow cleanly (reject ownership mismatch).
    existing_case = app_session.get(CaseRow, bundle.case_id)
    if existing_case is None:
        app_session.add(
            CaseRow(
                id=bundle.case_id,
                owner_id=owner_id,
                title=bundle.title,
                status="created",
                jurisdiction_profile=bundle.jurisdiction_profile,
                generator_version=bundle.manifest.generator_version,
                seed=bundle.manifest.seed,
                config={
                    "bundle_version": bundle.manifest.bundle_version,
                    "bundle_sha256": bundle.manifest.bundle_sha256,
                    "public_brief": bundle.public_brief,
                },
            )
        )
    elif existing_case.owner_id != owner_id:
        raise PublishConflictError(
            f"Case '{bundle.case_id}' already exists under a different owner"
        )

    # 2. Public character rows (strictly validated by PublicCharacterProfile).
    for char in bundle.characters:
        if app_session.get(CaseCharacterRow, char.character_id) is None:
            app_session.add(
                CaseCharacterRow(
                    id=char.character_id,
                    case_id=bundle.case_id,
                    name=char.name,
                    role=char.role,
                    public_profile={
                        "display_name": char.name,
                        "occupation": char.role,
                        "public_summary": char.public_summary,
                        "traits": list(char.traits),
                        "avatar_key": None,
                    },
                )
            )

    # 3. Evidence rows.
    evidence_ids: list[EvidenceId] = []
    for item in bundle.evidence:
        evidence_ids.append(item.evidence_id)
        if app_session.get(EvidenceRow, item.evidence_id) is None:
            app_session.add(
                EvidenceRow(
                    id=item.evidence_id,
                    case_id=bundle.case_id,
                    kind=item.kind,
                    title=item.title,
                    media_type=item.media_type.value,
                    owner_principal_id=item.owner_principal_id,
                    current_version_id=None,
                    created_by=created_by,
                )
            )

    app_session.flush()

    # 4. Initial grants strictly from initial_distribution.grants_by_principal.
    grant_count = 0
    for principal_id, ev_ids in sorted(
        bundle.initial_distribution.grants_by_principal.items()
    ):
        for ev_id in sorted(set(ev_ids)):
            existing_grant = app_session.execute(
                select(EvidenceGrantRow).where(
                    EvidenceGrantRow.evidence_id == ev_id,
                    EvidenceGrantRow.principal_id == principal_id,
                    EvidenceGrantRow.revoked_at.is_(None),
                )
            ).scalar_one_or_none()
            if existing_grant is None:
                app_session.add(
                    EvidenceGrantRow(
                        id=_grant_id(bundle.case_id, ev_id, principal_id),
                        evidence_id=ev_id,
                        principal_id=principal_id,
                        granted_by_event_id=None,
                        revoked_at=None,
                        revoked_by_event_id=None,
                    )
                )
                grant_count += 1

    app_session.commit()

    # 5. Record publication audit entry (IDs and hashes only — no private content).
    pub_id = publication_id or _default_publication_id(bundle, published_at)
    published_items = {
        "case_id": bundle.case_id,
        "character_ids": [c.character_id for c in bundle.characters],
        "evidence_ids": evidence_ids,
        "knowledge_sheet_ids": [s.sheet_id for s in sheets_by_principal.values()],
        "granted_principals": sorted(bundle.initial_distribution.grants_by_principal.keys()),
        "workspace_seed_principals": sorted(seeds_by_principal.keys()),
    }
    verify_no_hidden_fields(published_items, label="publication_log.published_items")

    if truth_package is not None:
        truth_repo.record_publication(
            PublicationLogEntry(
                publication_id=pub_id,
                truth_package_id=truth_package.truth_package_id,
                bundle_sha256=bundle.manifest.bundle_sha256,
                published_items=published_items,
                published_at=published_at,
            )
        )

    return PublishedBundleResult(
        case_id=bundle.case_id,
        bundle_sha256=bundle.manifest.bundle_sha256,
        publication_id=pub_id,
        evidence_ids=tuple(evidence_ids),
        grant_count=grant_count,
        knowledge_sheets=sheets_by_principal,
        workspace_seeds=seeds_by_principal,
    )


__all__ = [
    "HiddenTruthLeakError",
    "PublishConflictError",
    "PublishedBundleResult",
    "build_knowledge_sheets",
    "publish_case_bundle",
    "verify_no_hidden_fields",
]
