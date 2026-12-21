"""Deterministic reference-integrity and perception-feasibility validators (TRU-005).

Checks:
- Unique IDs across characters, events, beliefs, evidence origins, planted contradictions.
- All character, event, evidence, and planted-contradiction references resolve.
- Every ``EvidenceOrigin`` links to at least one existing ``TrueEvent``.
- Direct-perception beliefs (``saw``/``heard``, non-``fabricated``) only reference
  events the holder acted in, had line-of-sight to (``visible_to_witnesses``),
  or overlapped via a ``PresenceInterval`` at the event's place.
- Aggregates timeline/world and integrity/perception checks and provides a
  publication gate (``assert_truth_package_valid``).
"""

from __future__ import annotations

from collections.abc import Iterable

from yourguilty.truth.schemas import TrueEvent, TruthCharacterProfile, TruthPackage, TruthRef
from yourguilty.truth.validators.timeline import (
    ValidationIssue,
    ValidationReport,
    validate_timeline_and_world,
)


class TruthValidationError(ValueError):
    """Raised when a ``TruthPackage`` fails deterministic validation gates."""

    def __init__(self, report: ValidationReport) -> None:
        self.report = report
        codes = ", ".join(sorted({issue.code for issue in report.errors}))
        super().__init__(
            f"TruthPackage '{report.case_id}' failed validation with "
            f"{len(report.errors)} error(s): {codes}"
        )


def _check_unique(
    items: Iterable[str],
    *,
    code: str,
    label: str,
    issues: list[ValidationIssue],
) -> set[str]:
    seen: set[str] = set()
    for item_id in items:
        if item_id in seen:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code=code,
                    validator="integrity",
                    message=f"Duplicate {label} ID '{item_id}'.",
                    ref_ids=(item_id,),
                )
            )
        seen.add(item_id)
    return seen


def _holder_can_perceive(
    holder_id: str,
    event: TrueEvent,
    profile: TruthCharacterProfile | None,
) -> bool:
    if holder_id in event.actors or holder_id in event.visible_to_witnesses:
        return True
    if profile is None:
        return False
    ev_start = event.t_start
    ev_end = event.t_end if event.t_end is not None else event.t_start
    for interval in profile.presence:
        if interval.place_id != event.place_id:
            continue
        if interval.t_start <= ev_end and ev_start <= interval.t_end:
            return True
    return False


def _check_truth_ref(
    ref: TruthRef,
    *,
    pc_id: str,
    field_name: str,
    event_ids: set[str],
    belief_ids: set[str],
    evidence_ids: set[str],
    issues: list[ValidationIssue],
) -> None:
    if ref.kind == "event":
        valid = ref.ref_id in event_ids
    elif ref.kind == "belief":
        valid = ref.ref_id in belief_ids
    elif ref.kind == "evidence":
        valid = ref.ref_id in evidence_ids
    else:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="contradiction_unverified_claim_ref",
                validator="integrity",
                message=(
                    f"Planted contradiction '{pc_id}' {field_name} references claim "
                    f"'{ref.ref_id}' (claims are not stored in TruthPackage)."
                ),
                ref_ids=(pc_id, ref.ref_id),
            )
        )
        return

    if not valid:
        issues.append(
            ValidationIssue(
                severity="error",
                code="contradiction_dangling_ref",
                validator="integrity",
                message=(
                    f"Planted contradiction '{pc_id}' {field_name} references unknown "
                    f"{ref.kind} '{ref.ref_id}'."
                ),
                ref_ids=(pc_id, ref.ref_id),
            )
        )


def validate_reference_integrity_and_perception(package: TruthPackage) -> ValidationReport:
    """Validate ID uniqueness, referential integrity, evidence linkage, and perception rules."""
    issues: list[ValidationIssue] = []

    char_ids = _check_unique(
        (c.character_id for c in package.characters),
        code="character_duplicate",
        label="character",
        issues=issues,
    )
    event_ids = _check_unique(
        (e.event_id for e in package.true_events),
        code="event_duplicate",
        label="event",
        issues=issues,
    )
    belief_ids = _check_unique(
        (b.belief_id for b in package.belief_records),
        code="belief_duplicate",
        label="belief",
        issues=issues,
    )
    evidence_ids = _check_unique(
        (eo.evidence_id for eo in package.evidence_origins),
        code="evidence_origin_duplicate",
        label="evidence_origin",
        issues=issues,
    )
    _check_unique(
        (pc.pc_id for pc in package.planted_contradictions),
        code="contradiction_duplicate",
        label="planted_contradiction",
        issues=issues,
    )

    chars_by_id = {c.character_id: c for c in package.characters}
    events_by_id = {e.event_id: e for e in package.true_events}

    # Culprit reference.
    if char_ids and package.culprit_character_id not in char_ids:
        issues.append(
            ValidationIssue(
                severity="error",
                code="culprit_unknown_character",
                validator="integrity",
                message=(
                    f"culprit_character_id '{package.culprit_character_id}' "
                    "does not match any declared character."
                ),
                ref_ids=(package.culprit_character_id,),
            )
        )

    # PresenceInterval character owner check.
    for char in package.characters:
        for idx, interval in enumerate(char.presence):
            if interval.character_id != char.character_id:
                ref = f"{char.character_id}:presence[{idx}]"
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="presence_character_mismatch",
                        validator="integrity",
                        message=(
                            f"Presence interval '{ref}' has character_id "
                            f"'{interval.character_id}', expected '{char.character_id}'."
                        ),
                        ref_ids=(char.character_id, interval.character_id),
                    )
                )

    # Event character references.
    for ev in package.true_events:
        if char_ids:
            for actor_id in ev.actors:
                if actor_id not in char_ids:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="event_unknown_actor",
                            validator="integrity",
                            message=(
                                f"Event '{ev.event_id}' references unknown actor '{actor_id}'."
                            ),
                            ref_ids=(ev.event_id, actor_id),
                        )
                    )
            for witness_id in ev.visible_to_witnesses:
                if witness_id not in char_ids:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="event_unknown_witness",
                            validator="integrity",
                            message=(
                                f"Event '{ev.event_id}' visible_to_witnesses references "
                                f"unknown character '{witness_id}'."
                            ),
                            ref_ids=(ev.event_id, witness_id),
                        )
                    )

    # Belief references and perception feasibility.
    for belief in package.belief_records:
        if char_ids and belief.holder_character_id not in char_ids:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="belief_unknown_holder",
                    validator="integrity",
                    message=(
                        f"Belief '{belief.belief_id}' references unknown holder "
                        f"'{belief.holder_character_id}'."
                    ),
                    ref_ids=(belief.belief_id, belief.holder_character_id),
                )
            )
        profile = chars_by_id.get(belief.holder_character_id)
        requires_perception = (
            belief.source in {"saw", "heard"} and belief.relation_to_truth != "fabricated"
        )
        for ev_id in belief.about_event_ids:
            ev = events_by_id.get(ev_id)
            if ev is None:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="belief_unknown_event",
                        validator="integrity",
                        message=(
                            f"Belief '{belief.belief_id}' references unknown event '{ev_id}'."
                        ),
                        ref_ids=(belief.belief_id, ev_id),
                    )
                )
                continue
            if requires_perception and not _holder_can_perceive(
                belief.holder_character_id,
                ev,
                profile,
            ):
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="belief_not_perceivable",
                        validator="perception",
                        message=(
                            f"Character '{belief.holder_character_id}' cannot have "
                            f"'{belief.source}' belief '{belief.belief_id}' about "
                            f"unperceived event '{ev_id}'."
                        ),
                        ref_ids=(belief.belief_id, belief.holder_character_id, ev_id),
                    )
                )

    # Evidence origin linkage.
    for origin in package.evidence_origins:
        if not origin.origin_event_ids:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="evidence_missing_origin_events",
                    validator="integrity",
                    message=(
                        f"Evidence origin '{origin.evidence_id}' must link to at least one event."
                    ),
                    ref_ids=(origin.evidence_id,),
                )
            )
        for ev_id in origin.origin_event_ids:
            if ev_id not in event_ids:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="evidence_unknown_event",
                        validator="integrity",
                        message=(
                            f"Evidence origin '{origin.evidence_id}' references "
                            f"unknown event '{ev_id}'."
                        ),
                        ref_ids=(origin.evidence_id, ev_id),
                    )
                )

    # Planted contradictions reference checks.
    for pc in package.planted_contradictions:
        _check_truth_ref(
            pc.a_ref,
            pc_id=pc.pc_id,
            field_name="a_ref",
            event_ids=event_ids,
            belief_ids=belief_ids,
            evidence_ids=evidence_ids,
            issues=issues,
        )
        _check_truth_ref(
            pc.b_ref,
            pc_id=pc.pc_id,
            field_name="b_ref",
            event_ids=event_ids,
            belief_ids=belief_ids,
            evidence_ids=evidence_ids,
            issues=issues,
        )
        for idx, res_ref in enumerate(pc.resolvable_by):
            _check_truth_ref(
                res_ref,
                pc_id=pc.pc_id,
                field_name=f"resolvable_by[{idx}]",
                event_ids=event_ids,
                belief_ids=belief_ids,
                evidence_ids=evidence_ids,
                issues=issues,
            )

    return ValidationReport(case_id=package.case_id, issues=tuple(issues))


def validate_truth_package(package: TruthPackage) -> ValidationReport:
    """Run all deterministic Truth Engine validators and return an aggregated report."""
    return validate_timeline_and_world(package).merge(
        validate_reference_integrity_and_perception(package)
    )


def assert_truth_package_valid(package: TruthPackage) -> ValidationReport:
    """Validate ``package`` and raise ``TruthValidationError`` on any error."""
    report = validate_truth_package(package)
    if not report.is_valid:
        raise TruthValidationError(report)
    return report


__all__ = [
    "TruthValidationError",
    "assert_truth_package_valid",
    "validate_reference_integrity_and_perception",
    "validate_truth_package",
]
