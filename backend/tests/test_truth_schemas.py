"""Case Bundle and Hidden Truth Package schema isolation tests (TRU-001)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from yourguilty.domain.enums import MediaType, Vote
from yourguilty.truth.schemas import (
    BUNDLE_SCHEMA_VERSION,
    HIDDEN_ONLY_FIELD_NAMES,
    TRUTH_SCHEMA_VERSION,
    BeliefRecord,
    BundleEvidenceItem,
    BundleManifest,
    BundlePublicCharacter,
    CaseBundle,
    EvidenceOrigin,
    KnowledgeSheetItem,
    PlantedContradiction,
    PublishedKnowledgeSheet,
    TrueEvent,
    TruthCharacterProfile,
    TruthPackage,
    TruthRef,
    export_bundle_json_schemas,
    export_truth_json_schemas,
)

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
SHA = "a" * 64


def _collect_property_names(node: Any) -> set[str]:
    names: set[str] = set()
    if isinstance(node, dict):
        props = node.get("properties")
        if isinstance(props, dict):
            names.update(props.keys())
        for value in node.values():
            names.update(_collect_property_names(value))
    elif isinstance(node, list):
        for item in node:
            names.update(_collect_property_names(item))
    return names


def _sample_manifest() -> BundleManifest:
    return BundleManifest(
        case_id="case_golden_001",
        bundle_version="1.0",
        generator_version="hand-authored-1.0",
        seed=42,
        file_hashes={"brief.md": SHA},
        bundle_sha256=SHA,
        created_at=NOW,
    )


def test_truth_package_round_trips_with_hidden_fields() -> None:
    pkg = TruthPackage(
        truth_package_id="tpkg_001",
        case_id="case_golden_001",
        seed=42,
        generator_version="hand-authored-1.0",
        culprit_character_id="char_suspect",
        verdict_truth=Vote.GUILTY,
        summary="Hidden ground truth summary.",
        characters=(
            TruthCharacterProfile(
                character_id="char_suspect",
                name="Rohan",
                role="suspect",
                background="Night guard",
                motive="Covered missing key",
                involvement_level="culprit",
                lie_targets=("key_location",),
            ),
        ),
        true_events=(
            TrueEvent(
                event_id="te_1",
                t_start=NOW,
                place_id="pl_gate",
                actors=("char_suspect",),
                action="Opened rear gate.",
            ),
        ),
        belief_records=(
            BeliefRecord(
                belief_id="bel_1",
                holder_character_id="char_suspect",
                about_event_ids=("te_1",),
                content="Claims gate stayed locked.",
                source="saw",
                confidence="certain",
                relation_to_truth="fabricated",
                motive="Hide entry",
            ),
        ),
        evidence_origins=(
            EvidenceOrigin(
                evidence_id="ev_1",
                origin_event_ids=("te_1",),
                what_it_truly_shows="Figure entering at 21:30.",
                authenticity="authentic",
                reliability=0.95,
            ),
        ),
        planted_contradictions=(
            PlantedContradiction(
                pc_id="pc_1",
                a_ref=TruthRef(kind="belief", ref_id="bel_1"),
                b_ref=TruthRef(kind="evidence", ref_id="ev_1"),
                explanation="Belief conflicts with CCTV.",
                resolvable_by=(TruthRef(kind="evidence", ref_id="ev_1"),),
            ),
        ),
        sealed_at=NOW,
    )

    reloaded = TruthPackage.model_validate_json(pkg.model_dump_json())
    assert reloaded.schema_version == TRUTH_SCHEMA_VERSION
    assert reloaded.culprit_character_id == "char_suspect"
    assert reloaded.evidence_origins[0].reliability == pytest.approx(0.95)


def test_bundle_schemas_contain_zero_hidden_only_fields() -> None:
    bundle_schemas = export_bundle_json_schemas()
    truth_schemas = export_truth_json_schemas()

    bundle_props = _collect_property_names(bundle_schemas)
    truth_props = _collect_property_names(truth_schemas)

    assert bundle_schemas["schema_version"] == BUNDLE_SCHEMA_VERSION
    assert truth_schemas["schema_version"] == TRUTH_SCHEMA_VERSION
    assert bundle_props.isdisjoint(HIDDEN_ONLY_FIELD_NAMES), (
        f"Hidden truth fields leaked into CaseBundle schema: "
        f"{sorted(bundle_props & HIDDEN_ONLY_FIELD_NAMES)}"
    )
    assert HIDDEN_ONLY_FIELD_NAMES.issubset(truth_props)


@pytest.mark.parametrize(
    "forbidden_field",
    [
        {"culprit_character_id": "char_suspect"},
        {"verdict_truth": "guilty"},
        {"planted_contradictions": []},
        {"true_events": []},
        {"belief_records": []},
        {"evidence_origins": []},
        {"sealed_at": NOW.isoformat()},
    ],
)
def test_case_bundle_rejects_truth_fields(forbidden_field: dict) -> None:
    payload = {
        "case_id": "case_golden_001",
        "title": "Golden Case",
        "jurisdiction_profile": "fictional",
        "public_brief": "Public summary.",
        "manifest": _sample_manifest().model_dump(mode="json"),
        **forbidden_field,
    }
    with pytest.raises(ValidationError):
        CaseBundle.model_validate(payload)


def test_bundle_child_models_reject_hidden_fields() -> None:
    with pytest.raises(ValidationError):
        BundleEvidenceItem(
            evidence_id="ev_1",
            kind="cctv",
            title="Gate CCTV",
            media_type=MediaType.IMAGE,
            file_path="evidence/ev_1.jpg",
            sha256=SHA,
            owner_principal_id="prin_pros",
            reliability=0.9,  # type: ignore[call-arg]
        )
    with pytest.raises(ValidationError):
        KnowledgeSheetItem(
            item_id="ki_1",
            content="Saw a figure at 21:30.",
            source="saw",
            confidence="certain",
            relation_to_truth="accurate",  # type: ignore[call-arg]
        )
    with pytest.raises(ValidationError):
        BundlePublicCharacter(
            character_id="char_w1",
            name="Meera",
            role="witness",
            motive="None",  # type: ignore[call-arg]
        )

    # Valid publishable bundle passes cleanly.
    bundle = CaseBundle(
        case_id="case_golden_001",
        title="Golden Case",
        jurisdiction_profile="fictional",
        public_brief="Public summary.",
        manifest=_sample_manifest(),
        characters=(BundlePublicCharacter(character_id="char_w1", name="Meera", role="witness"),),
        evidence=(
            BundleEvidenceItem(
                evidence_id="ev_1",
                kind="cctv",
                title="Gate CCTV",
                media_type=MediaType.IMAGE,
                file_path="evidence/ev_1.jpg",
                sha256=SHA,
                owner_principal_id="prin_pros",
            ),
        ),
        knowledge_sheets=(
            PublishedKnowledgeSheet(
                sheet_id="ks_1",
                character_id="char_w1",
                principal_id="prin_w1",
                items=(
                    KnowledgeSheetItem(
                        item_id="ki_1",
                        content="Saw a figure at 21:30.",
                        source="saw",
                        confidence="certain",
                    ),
                ),
            ),
        ),
    )
    assert bundle.manifest.bundle_sha256 == SHA
