"""Reference integrity and perception-feasibility validator tests (TRU-005)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from yourguilty.domain.enums import Vote
from yourguilty.truth.schemas import (
    BeliefRecord,
    EvidenceOrigin,
    Place,
    PlantedContradiction,
    PresenceInterval,
    TravelEdge,
    TrueEvent,
    TruthCharacterProfile,
    TruthPackage,
    TruthRef,
)
from yourguilty.truth.validators import (
    TruthValidationError,
    assert_truth_package_valid,
    validate_reference_integrity_and_perception,
    validate_truth_package,
)

BASE = datetime(2026, 12, 21, 21, 0, tzinfo=UTC)


def _ts(minutes: int) -> datetime:
    return BASE + timedelta(minutes=minutes)


def _valid_package() -> TruthPackage:
    return TruthPackage(
        truth_package_id="tpkg_ok",
        case_id="case_ok",
        seed=11,
        generator_version="test-1.0",
        culprit_character_id="char_s",
        verdict_truth=Vote.GUILTY,
        summary="Consistent case world.",
        places=(
            Place(place_id="pl_gate", name="Gate", connected_to=("pl_office",)),
            Place(place_id="pl_office", name="Office", connected_to=("pl_gate",)),
        ),
        travel_matrix=(
            TravelEdge(from_place_id="pl_gate", to_place_id="pl_office", min_travel_seconds=60),
        ),
        characters=(
            TruthCharacterProfile(
                character_id="char_s",
                name="Rohan",
                role="suspect",
                background="Guard",
                involvement_level="culprit",
                presence=(
                    PresenceInterval(
                        character_id="char_s",
                        place_id="pl_office",
                        t_start=_ts(0),
                        t_end=_ts(20),
                    ),
                ),
            ),
            TruthCharacterProfile(
                character_id="char_w1",
                name="Meera",
                role="witness",
                background="Clerk",
                presence=(
                    PresenceInterval(
                        character_id="char_w1",
                        place_id="pl_gate",
                        t_start=_ts(0),
                        t_end=_ts(20),
                    ),
                ),
            ),
        ),
        true_events=(
            TrueEvent(
                event_id="te_1",
                t_start=_ts(5),
                t_end=_ts(10),
                place_id="pl_office",
                actors=("char_s",),
                action="Opened safe.",
                visible_to_witnesses=("char_w1",),
            ),
        ),
        belief_records=(
            BeliefRecord(
                belief_id="bel_1",
                holder_character_id="char_w1",
                about_event_ids=("te_1",),
                content="Saw Rohan open the safe through the glass door.",
                source="saw",
                confidence="certain",
                relation_to_truth="accurate",
            ),
            BeliefRecord(
                belief_id="bel_2",
                holder_character_id="char_s",
                about_event_ids=("te_1",),
                content="Claims he was asleep at the gate.",
                source="saw",
                confidence="certain",
                relation_to_truth="fabricated",
                motive="Create alibi",
            ),
        ),
        evidence_origins=(
            EvidenceOrigin(
                evidence_id="ev_1",
                origin_event_ids=("te_1",),
                what_it_truly_shows="Rohan at the safe.",
                authenticity="authentic",
                reliability=0.95,
            ),
        ),
        planted_contradictions=(
            PlantedContradiction(
                pc_id="pc_1",
                a_ref=TruthRef(kind="belief", ref_id="bel_2"),
                b_ref=TruthRef(kind="evidence", ref_id="ev_1"),
                explanation="Alibi conflicts with CCTV.",
                resolvable_by=(TruthRef(kind="event", ref_id="te_1"),),
            ),
        ),
    )


def test_valid_package_passes_combined_gate() -> None:
    report = assert_truth_package_valid(_valid_package())
    assert report.is_valid
    assert report.errors == ()


def test_detects_impossible_direct_perception_belief() -> None:
    base = _valid_package()
    unseen_event = TrueEvent(
        event_id="te_secret",
        t_start=_ts(30),
        place_id="pl_office",
        actors=("char_s",),
        action="Hid key.",
        visible_to_witnesses=(),
    )
    impossible_belief = BeliefRecord(
        belief_id="bel_bad",
        holder_character_id="char_w1",
        about_event_ids=("te_secret",),
        content="Claims she saw Rohan hide the key.",
        source="saw",
        confidence="certain",
        relation_to_truth="accurate",
    )
    pkg = base.model_copy(
        update={
            "true_events": base.true_events + (unseen_event,),
            "belief_records": base.belief_records + (impossible_belief,),
        }
    )
    report = validate_reference_integrity_and_perception(pkg)
    assert not report.is_valid
    assert any(i.code == "belief_not_perceivable" for i in report.errors)

    # Same unseen event IS allowed if source is told_by or inferred.
    for allowed_source in ("told_by", "inferred"):
        allowed = impossible_belief.model_copy(update={"source": allowed_source})
        pkg_ok = base.model_copy(
            update={
                "true_events": base.true_events + (unseen_event,),
                "belief_records": base.belief_records + (allowed,),
            }
        )
        assert validate_reference_integrity_and_perception(pkg_ok).is_valid


def test_detects_dangling_refs_and_missing_evidence_origin_events() -> None:
    pkg = _valid_package().model_copy(
        update={
            "culprit_character_id": "char_ghost",
            "belief_records": (
                BeliefRecord(
                    belief_id="bel_d",
                    holder_character_id="char_missing",
                    about_event_ids=("te_missing",),
                    content="Bad refs.",
                    source="heard",
                    confidence="unsure",
                    relation_to_truth="mistaken",
                ),
            ),
            "evidence_origins": (
                EvidenceOrigin(
                    evidence_id="ev_empty",
                    origin_event_ids=(),
                    what_it_truly_shows="Orphan evidence.",
                    authenticity="authentic",
                    reliability=0.5,
                ),
                EvidenceOrigin(
                    evidence_id="ev_bad",
                    origin_event_ids=("te_nowhere",),
                    what_it_truly_shows="Dangling origin.",
                    authenticity="authentic",
                    reliability=0.5,
                ),
            ),
            "planted_contradictions": (
                PlantedContradiction(
                    pc_id="pc_bad",
                    a_ref=TruthRef(kind="belief", ref_id="bel_missing"),
                    b_ref=TruthRef(kind="evidence", ref_id="ev_missing"),
                    explanation="Broken refs.",
                    resolvable_by=(TruthRef(kind="event", ref_id="te_missing"),),
                ),
            ),
        }
    )
    report = validate_truth_package(pkg)
    codes = {i.code for i in report.errors}
    assert {
        "culprit_unknown_character",
        "belief_unknown_holder",
        "belief_unknown_event",
        "evidence_missing_origin_events",
        "evidence_unknown_event",
        "contradiction_dangling_ref",
    } <= codes

    with pytest.raises(TruthValidationError) as exc_info:
        assert_truth_package_valid(pkg)
    assert not exc_info.value.report.is_valid


def test_detects_duplicate_ids_and_warns_on_claim_refs() -> None:
    base = _valid_package()
    pkg = base.model_copy(
        update={
            "evidence_origins": base.evidence_origins + base.evidence_origins,
            "planted_contradictions": (
                PlantedContradiction(
                    pc_id="pc_claim",
                    a_ref=TruthRef(kind="claim", ref_id="clm_1"),
                    b_ref=TruthRef(kind="evidence", ref_id="ev_1"),
                    explanation="Claim ref emits warning only.",
                ),
            ),
        }
    )
    report = validate_reference_integrity_and_perception(pkg)
    assert any(i.code == "evidence_origin_duplicate" for i in report.errors)
    assert any(i.code == "contradiction_unverified_claim_ref" for i in report.warnings)


def test_perception_allowed_via_presence_interval_overlap() -> None:
    base = _valid_package()
    ev = TrueEvent(
        event_id="te_gate",
        t_start=_ts(12),
        place_id="pl_gate",
        actors=("char_s",),  # Note: char_s is elsewhere in presence; tested separately below.
        action="Dropped note.",
        visible_to_witnesses=(),
    )
    bel = BeliefRecord(
        belief_id="bel_present",
        holder_character_id="char_w1",  # char_w1 has presence at pl_gate [0, 20]
        about_event_ids=("te_gate",),
        content="Heard a note drop at the gate.",
        source="heard",
        confidence="fairly",
        relation_to_truth="accurate",
    )
    pkg = base.model_copy(
        update={
            "true_events": base.true_events + (ev,),
            "belief_records": base.belief_records + (bel,),
        }
    )
    # Integrity/perception itself passes because char_w1 was present at pl_gate during ev_gate.
    assert validate_reference_integrity_and_perception(pkg).is_valid
