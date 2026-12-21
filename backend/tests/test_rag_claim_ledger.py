"""Claim ledger visibility, intersection label and provenance tests (RAG-011)."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.case_intelligence.claims import (
    ClaimLedgerError,
    ClaimLedgerService,
)
from yourguilty.domain.enums import (
    AccessScopeKind,
    Channel,
    ClaimAssessment,
    ClaimRelation,
    ClaimStatus,
)
from yourguilty.domain.models import AccessLabel, Locator
from yourguilty.permissions import PermissionService
from yourguilty.store.db import AppBase
from yourguilty.store.models.access import DisclosureEventRow, EvidenceGrantRow
from yourguilty.store.models.core import AgentRow, CaseRow, UserRow
from yourguilty.store.models.evidence import EvidenceRow
from yourguilty.store.models.trial import TrialEventRow, TrialRow


@pytest.fixture()
def ledger_world():
    engine = create_engine("sqlite:///:memory:")
    AppBase.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as db:
        db.add(UserRow(id="usr_1", email="owner@example.test"))
        db.add(
            CaseRow(
                id="case_c",
                owner_id="usr_1",
                title="Claim Case",
                jurisdiction_profile="fictional",
                generator_version="test-1.0",
                seed=3,
            )
        )
        db.add(
            CaseRow(
                id="case_other",
                owner_id="usr_1",
                title="Other Case",
                jurisdiction_profile="fictional",
                generator_version="test-1.0",
                seed=4,
            )
        )
        db.add(TrialRow(id="trial_c", case_id="case_c", state_version=1))
        for aid, pid, role in (
            ("agt_pros", "prin_pros", "prosecutor"),
            ("agt_def", "prin_def", "defense"),
            ("agt_juror", "prin_juror", "juror"),
        ):
            db.add(
                AgentRow(
                    id=aid,
                    case_id="case_c",
                    principal_id=pid,
                    role=role,
                    policy_id="pol_default",
                    model_profile="default",
                )
            )
        db.add(
            TrialEventRow(
                id="evt_src_1",
                trial_id="trial_c",
                seq=1,
                type="testimony",
                channel=Channel.RECORD.value,
                principal_scope=[],
                payload={"text": "I arrived at 21:00"},
                idempotency_key="src_1",
            )
        )
        db.add(
            EvidenceRow(
                id="ev_pros_secret",
                case_id="case_c",
                kind="cctv",
                title="Private CCTV",
                media_type="pdf",
                owner_principal_id="prin_pros",
                created_by="prin_pros",
            )
        )
        db.add(
            EvidenceGrantRow(
                id="grt_pros",
                evidence_id="ev_pros_secret",
                principal_id="prin_pros",
            )
        )
        db.add(
            EvidenceRow(
                id="ev_other_case",
                case_id="case_other",
                kind="note",
                title="Foreign",
                media_type="pdf",
                owner_principal_id="prin_pros",
                created_by="prin_pros",
            )
        )
        db.commit()
        permissions = PermissionService(db)
        yield db, permissions, ClaimLedgerService(db, permissions)
    engine.dispose()


def test_claim_label_is_intersection_of_sources(ledger_world) -> None:
    _, _, ledger = ledger_world
    claim = ledger.create_claim(
        case_id="case_c",
        trial_id="trial_c",
        speaker_principal_id="prin_pros",
        text="Suspect arrived at 21:00.",
        source_event_id="evt_src_1",
        source_labels=[
            AccessLabel(scope_kind=AccessScopeKind.RECORD),
            AccessLabel(
                scope_kind=AccessScopeKind.PRINCIPALS,
                principals=frozenset({"prin_pros", "prin_def"}),
            ),
            AccessLabel(
                scope_kind=AccessScopeKind.PRINCIPALS,
                principals=frozenset({"prin_pros"}),
            ),
        ],
    )

    assert claim.label.scope_kind is AccessScopeKind.PRINCIPALS
    assert claim.label.principals == frozenset({"prin_pros"})


def test_contradiction_visible_only_when_both_sources_visible(ledger_world) -> None:
    db, permissions, ledger = ledger_world
    claim = ledger.create_claim(
        case_id="case_c",
        trial_id="trial_c",
        speaker_principal_id="prin_def",
        text="Witness states suspect arrived at 21:00.",
        source_event_id="evt_src_1",
        source_labels=[AccessLabel(scope_kind=AccessScopeKind.RECORD)],
    )
    ledger.link_evidence(
        claim_id=claim.claim_id,
        evidence_id="ev_pros_secret",
        locator=Locator(page=1),
        relation=ClaimRelation.CONTRADICTS,
        assessed_by=ClaimAssessment.RULE,
        confidence=1.0,
    )
    ledger.update_status(
        claim_id=claim.claim_id,
        new_status=ClaimStatus.CONTRADICTED,
        actor_principal_id="prin_pros",
        reason="Conflicts with CCTV at 21:30",
        trigger_event_id="evt_src_1",
    )

    # Prosecution sees both the claim and the contradicting private source.
    pros_view = ledger.get_claim_view("prin_pros", claim.claim_id, "trial_c")
    assert pros_view is not None
    assert pros_view.visible_status is ClaimStatus.CONTRADICTED
    assert len(pros_view.links) == 1
    contradictions = ledger.list_contradictions_for_principal("prin_pros", "trial_c")
    assert [c.claim_id for c in contradictions] == [claim.claim_id]

    # Defense and jury see the record claim, NOT the hidden link or CONTRADICTED status!
    def_view = ledger.get_claim_view("prin_def", claim.claim_id, "trial_c")
    juror_view = ledger.get_claim_view("prin_juror", claim.claim_id, "trial_c")
    assert def_view is not None and def_view.links == ()
    assert def_view.visible_status is ClaimStatus.ASSERTED
    assert juror_view is not None and juror_view.links == ()
    assert juror_view.visible_status is ClaimStatus.ASSERTED
    assert ledger.list_contradictions_for_principal("prin_def", "trial_c") == []
    assert ledger.list_contradictions_for_principal("prin_juror", "trial_c") == []

    # After disclosure to defense, defense now sees the contradiction too.
    db.add(
        DisclosureEventRow(
            id="disc_1",
            evidence_id="ev_pros_secret",
            to_principal_id="prin_def",
            reason="Ordered disclosure",
        )
    )
    trial = db.get(TrialRow, "trial_c")
    assert trial is not None
    trial.state_version += 1
    db.commit()
    permissions.clear_cache()

    def_after = ledger.get_claim_view("prin_def", claim.claim_id, "trial_c")
    assert def_after is not None
    assert def_after.visible_status is ClaimStatus.CONTRADICTED
    assert len(def_after.links) == 1


def test_status_changes_record_label_scoped_provenance_events(ledger_world) -> None:
    db: Session
    db, _, ledger = ledger_world
    claim = ledger.create_claim(
        case_id="case_c",
        trial_id="trial_c",
        speaker_principal_id="prin_pros",
        text="Private prosecution theory.",
        source_event_id="evt_src_1",
        source_labels=[
            AccessLabel(
                scope_kind=AccessScopeKind.PRINCIPALS,
                principals=frozenset({"prin_pros"}),
            )
        ],
    )
    change = ledger.update_status(
        claim_id=claim.claim_id,
        new_status=ClaimStatus.UNPROVEN,
        actor_principal_id="prin_pros",
        reason="Awaiting lab confirmation",
        trigger_event_id="evt_src_1",
    )

    assert change.previous_status is ClaimStatus.ASSERTED
    assert change.new_status is ClaimStatus.UNPROVEN
    assert change.provenance_event_id is not None

    event = db.get(TrialEventRow, change.provenance_event_id)
    assert event is not None
    assert event.channel == Channel.PRIVATE.value
    assert event.principal_scope == ["prin_pros"]
    assert event.payload["previous_status"] == "asserted"
    assert event.payload["new_status"] == "unproven"
    assert event.payload["actor_principal_id"] == "prin_pros"
    assert event.payload["reason"] == "Awaiting lab confirmation"
    assert event.payload["trigger_event_id"] == "evt_src_1"
    events = db.scalars(
        select(TrialEventRow).where(TrialEventRow.type == "claim_status_changed")
    ).all()
    assert len(events) == 1


def test_validation_cross_case_and_spectator_guards(ledger_world) -> None:
    _, _, ledger = ledger_world
    claim = ledger.create_claim(
        case_id="case_c",
        trial_id="trial_c",
        speaker_principal_id="prin_pros",
        text="On-record assertion.",
        source_event_id="evt_src_1",
        source_labels=[AccessLabel(scope_kind=AccessScopeKind.RECORD)],
    )

    assert ledger.get_claim_view("spectator", claim.claim_id, "trial_c") is None
    assert ledger.list_claims_for_principal("spectator", "trial_c") == []
    assert ledger.get_claim_view("prin_unknown", claim.claim_id, "trial_c") is None

    with pytest.raises(ClaimLedgerError):
        ledger.link_evidence(
            claim_id=claim.claim_id,
            evidence_id="ev_other_case",
            locator=Locator(page=1),
            relation=ClaimRelation.SUPPORTS,
            assessed_by=ClaimAssessment.RULE,
        )
    with pytest.raises(ClaimLedgerError):
        ledger.create_claim(
            case_id="case_c",
            trial_id="trial_c",
            speaker_principal_id="prin_pros",
            text="   ",
            source_event_id="evt_src_1",
            source_labels=[AccessLabel(scope_kind=AccessScopeKind.RECORD)],
        )
    with pytest.raises(ClaimLedgerError):
        ledger.link_evidence(
            claim_id=claim.claim_id,
            evidence_id="ev_pros_secret",
            locator=Locator(page=1),
            relation=ClaimRelation.CONTEXT,
            assessed_by=ClaimAssessment.LLM,
            confidence=1.5,
        )
