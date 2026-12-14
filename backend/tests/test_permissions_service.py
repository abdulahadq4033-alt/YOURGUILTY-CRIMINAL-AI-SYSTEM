"""Tests for deterministic PermissionService role rules, caching, and isolation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from yourguilty.domain.enums import AccessScopeKind, AdmissionStatus, Role
from yourguilty.permissions import (
    SPECTATOR_PRINCIPAL_ID,
    SYSTEM_PRINCIPAL_ID,
    PermissionService,
)
from yourguilty.store.db import AppBase, create_session_factory, session_scope
from yourguilty.store.models.access import (
    AdmissibilityDecisionRow,
    DisclosureEventRow,
    EvidenceGrantRow,
    EvidenceSubmissionRow,
)
from yourguilty.store.models.core import AgentRow, CaseRow, UserRow
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialEventRow, TrialRow

_UTC = UTC


@dataclass(frozen=True)
class SeededCase:
    """Identifiers created by the permission test fixture."""

    case_id: str
    trial_id: str
    other_case_id: str
    other_trial_id: str
    evidence: dict[str, str]
    other_evidence_id: str
    grant_for_new_evidence: EvidenceGrantRow | None = None


@pytest.fixture()
def db_session() -> Session:
    """Provide an in-memory SQLite session with foreign keys enabled."""
    engine = create_engine("sqlite+pysqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _record) -> None:
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    AppBase.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with session_scope(factory) as session:
        yield session
    engine.dispose()


def _add_evidence(session: Session, case_id: str, evidence_id: str, owner: str) -> None:
    session.add(
        EvidenceRow(
            id=evidence_id,
            case_id=case_id,
            kind="witness_statement",
            title=evidence_id,
            media_type="text",
            owner_principal_id=owner,
            created_by="test",
        )
    )


def _add_agent(
    session: Session,
    case_id: str,
    principal_id: str,
    role: Role,
) -> None:
    session.add(
        AgentRow(
            id=f"agt_{case_id}_{principal_id}",
            case_id=case_id,
            principal_id=principal_id,
            role=role.value,
            policy_id="policy_default",
            model_profile="local-default",
        )
    )


def _grant(session: Session, evidence_id: str, principal_id: str) -> EvidenceGrantRow:
    row = EvidenceGrantRow(
        id=f"grant_{principal_id}_{evidence_id}",
        evidence_id=evidence_id,
        principal_id=principal_id,
    )
    session.add(row)
    return row


def _disclose(session: Session, evidence_id: str, principal_id: str) -> None:
    session.add(
        DisclosureEventRow(
            id=f"disc_{principal_id}_{evidence_id}",
            evidence_id=evidence_id,
            to_principal_id=principal_id,
            reason="test disclosure",
        )
    )


def _submit(
    session: Session,
    evidence_id: str,
    trial_id: str,
    status: AdmissionStatus,
    decision: AdmissionStatus | None,
) -> None:
    submission_id = f"sub_{evidence_id}"
    session.add(
        EvidenceSubmissionRow(
            id=submission_id,
            evidence_id=evidence_id,
            submitted_by="prin_pros",
            trial_id=trial_id,
            status=status.value,
        )
    )
    session.flush()
    if decision is not None:
        session.add(
            AdmissibilityDecisionRow(
                id=f"rul_{evidence_id}",
                submission_id=submission_id,
                decision=decision.value,
                reasoning_ref="test decision",
            )
        )


@pytest.fixture()
def seeded(db_session: Session) -> SeededCase:
    """Seed one case with every role, explicit ACL channels, and a second case."""
    session = db_session
    session.add(UserRow(id="usr_perm", email="perm@example.com"))
    session.flush()
    session.add(
        CaseRow(
            id="case_perm_1",
            owner_id="usr_perm",
            title="Permissions Case",
            jurisdiction_profile="fictional_common",
            generator_version="0.1.0",
            seed=7,
        )
    )
    session.add(
        CaseRow(
            id="case_perm_2",
            owner_id="usr_perm",
            title="Other Case",
            jurisdiction_profile="fictional_common",
            generator_version="0.1.0",
            seed=8,
        )
    )
    session.flush()
    session.add(TrialRow(id="trial_perm_1", case_id="case_perm_1"))
    session.add(TrialRow(id="trial_perm_2", case_id="case_perm_2"))
    session.flush()

    roles = {
        "prin_pros": Role.PROSECUTOR,
        "prin_def": Role.DEFENSE,
        "prin_judge": Role.JUDGE,
        "prin_det": Role.DETECTIVE,
        "prin_wit": Role.WITNESS,
        "prin_sus": Role.SUSPECT,
        "prin_jur": Role.JUROR,
    }
    for principal_id, role in roles.items():
        _add_agent(session, "case_perm_1", principal_id, role)
    _add_agent(session, "case_perm_2", "prin_pros", Role.PROSECUTOR)
    session.flush()

    evidence = {
        "pros_grant": "ev_pros_grant",
        "def_grant": "ev_def_grant",
        "judge_grant": "ev_judge_grant",
        "det_grant": "ev_det_grant",
        "wit_grant": "ev_wit_grant",
        "sus_grant": "ev_sus_grant",
        "juror_grant": "ev_juror_grant",
        "wit_owned": "ev_wit_owned",
        "sus_owned": "ev_sus_owned",
        "disclosed_pros": "ev_disclosed_pros",
        "disclosed_def": "ev_disclosed_def",
        "disclosed_wit": "ev_disclosed_wit",
        "admitted": "ev_admitted",
        "excluded": "ev_excluded",
        "pending": "ev_pending",
        "unrelated": "ev_unrelated",
    }
    owners = {
        "wit_owned": "prin_wit",
        "sus_owned": "prin_sus",
    }
    for key, evidence_id in evidence.items():
        _add_evidence(session, "case_perm_1", evidence_id, owners.get(key, "prin_pros"))
    other_evidence_id = "ev_other_case"
    _add_evidence(session, "case_perm_2", other_evidence_id, "prin_pros")
    session.flush()

    _grant(session, evidence["pros_grant"], "prin_pros")
    _grant(session, evidence["def_grant"], "prin_def")
    _grant(session, evidence["judge_grant"], "prin_judge")
    _grant(session, evidence["det_grant"], "prin_det")
    _grant(session, evidence["wit_grant"], "prin_wit")
    _grant(session, evidence["sus_grant"], "prin_sus")
    _grant(session, evidence["juror_grant"], "prin_jur")
    _grant(session, other_evidence_id, "prin_pros")

    _disclose(session, evidence["disclosed_pros"], "prin_pros")
    _disclose(session, evidence["disclosed_def"], "prin_def")
    _disclose(session, evidence["disclosed_wit"], "prin_wit")

    _submit(
        session,
        evidence["admitted"],
        "trial_perm_1",
        AdmissionStatus.ADMITTED,
        AdmissionStatus.ADMITTED,
    )
    _submit(
        session,
        evidence["excluded"],
        "trial_perm_1",
        AdmissionStatus.EXCLUDED,
        AdmissionStatus.EXCLUDED,
    )
    _submit(
        session,
        evidence["pending"],
        "trial_perm_1",
        AdmissionStatus.UNDER_REVIEW,
        None,
    )

    _seed_chunks(session, evidence["pros_grant"], evidence["unrelated"])
    _seed_events(session)
    session.flush()
    return SeededCase(
        case_id="case_perm_1",
        trial_id="trial_perm_1",
        other_case_id="case_perm_2",
        other_trial_id="trial_perm_2",
        evidence=evidence,
        other_evidence_id=other_evidence_id,
    )


def _seed_chunks(session: Session, granted_evidence: str, unrelated_evidence: str) -> None:
    for version_id, evidence_id in (
        ("evv_pros", granted_evidence),
        ("evv_unrelated", unrelated_evidence),
    ):
        session.add(
            EvidenceVersionRow(
                id=version_id,
                evidence_id=evidence_id,
                case_id="case_perm_1",
                sha256=f"sha_{version_id}",
                file_uri=f"file:///{version_id}",
                size_bytes=10,
            )
        )
    session.flush()

    for document_id, version_id in (("doc_pros", "evv_pros"), ("doc_unrel", "evv_unrelated")):
        session.add(
            DocumentRow(
                id=document_id,
                evidence_version_id=version_id,
                parse_status="parsed",
                parser_name="test",
                parser_version="1",
            )
        )
    session.flush()

    labels = {
        "chk_pros_public": ("doc_pros", "public", []),
        "chk_pros_private": ("doc_pros", "principals", ["prin_def"]),
        "chk_unrelated_public": ("doc_unrel", "public", []),
        "chk_pros_invalid_label": ("doc_pros", "invalid", []),
    }
    for index, (chunk_id, (document_id, scope_kind, principals)) in enumerate(labels.items()):
        session.add(
            ExtractedChunkRow(
                id=chunk_id,
                document_id=document_id,
                chunk_index=index,
                text=f"text for {chunk_id}",
                locator={"page": 1},
                source_kind="original",
                extractor="test",
                extractor_version="1",
                extracted_ts=datetime(2026, 12, 14, 10, 0, tzinfo=_UTC),
                label={
                    "scope_kind": scope_kind,
                    "principals": principals,
                    "derived_from": [granted_evidence],
                },
            )
        )


def _seed_events(session: Session) -> None:
    events = (
        ("evt_public", 1, "public", []),
        ("evt_record", 2, "record", []),
        ("evt_private_wit", 3, "private", ["prin_wit"]),
        ("evt_private_pros", 4, "private", ["prin_pros"]),
        ("evt_record_wit", 5, "record", ["prin_wit"]),
        ("evt_invalid_channel", 6, "secret", []),
        ("evt_private_pros_late", 7, "private", ["prin_pros"]),
    )
    for event_id, seq, channel, scope in events:
        session.add(
            TrialEventRow(
                id=event_id,
                trial_id="trial_perm_1",
                seq=seq,
                type="courtroom.say",
                channel=channel,
                principal_scope=scope,
                payload={"text": f"payload {event_id}"},
                idempotency_key=f"idem_{event_id}",
            )
        )


def _expected_role_sets(seeded: SeededCase) -> dict[str, set[str]]:
    ev = seeded.evidence
    admitted = {ev["admitted"]}
    return {
        "prin_pros": {ev["pros_grant"], ev["disclosed_pros"]} | admitted,
        "prin_def": {ev["def_grant"], ev["disclosed_def"]} | admitted,
        "prin_judge": {
            ev["judge_grant"],
            ev["admitted"],
            ev["excluded"],
            ev["pending"],
        },
        "prin_det": {ev["det_grant"]},
        "prin_wit": {ev["wit_grant"], ev["wit_owned"], ev["disclosed_wit"]},
        "prin_sus": {ev["sus_grant"], ev["sus_owned"]},
        "prin_jur": {ev["juror_grant"], ev["admitted"]},
        SPECTATOR_PRINCIPAL_ID: set(),
    }


def test_role_defaults_match_governance_table(db_session: Session, seeded: SeededCase) -> None:
    """Every role resolves exactly the default access table plus explicit grants."""
    service = PermissionService(db_session)
    expected = _expected_role_sets(seeded)
    for principal_id, ids in expected.items():
        assert service.allowed_evidence_ids(principal_id, seeded.trial_id) == ids

    all_case_evidence = set(seeded.evidence.values())
    assert service.allowed_evidence_ids(SYSTEM_PRINCIPAL_ID, seeded.trial_id) == all_case_evidence


def test_cross_case_evidence_is_never_visible(
    db_session: Session,
    seeded: SeededCase,
) -> None:
    """Grants from another case never widen access inside this trial's case."""
    service = PermissionService(db_session)
    assert seeded.other_evidence_id not in service.allowed_evidence_ids(
        "prin_pros", seeded.trial_id
    )
    assert not service.can_read_evidence("prin_pros", seeded.other_evidence_id, seeded.trial_id)

    other_case_ids = service.allowed_evidence_ids("prin_pros", seeded.other_trial_id)
    assert other_case_ids == {seeded.other_evidence_id}


def test_unknown_principals_trials_and_entities_fail_closed(
    db_session: Session,
    seeded: SeededCase,
) -> None:
    """Missing and unauthorized requests are indistinguishable to the caller."""
    service = PermissionService(db_session)
    missing_trial = "trial_missing"
    missing_principal = "prin_missing"
    missing_evidence = "ev_missing"
    missing_chunk = "chk_missing"
    missing_event = "evt_missing"

    assert service.allowed_evidence_ids(missing_principal, seeded.trial_id) == set()
    assert service.allowed_evidence_ids("prin_pros", missing_trial) == set()
    assert service.visible_record_cursor(missing_principal, seeded.trial_id) == 0
    assert service.visible_record_cursor("prin_pros", missing_trial) == 0

    assert not service.can_read_evidence("prin_pros", missing_evidence, seeded.trial_id)
    assert not service.can_read_evidence(
        missing_principal,
        seeded.evidence["pros_grant"],
        seeded.trial_id,
    )
    assert not service.can_read_chunk("prin_pros", missing_chunk, seeded.trial_id)
    assert not service.can_read_chunk("prin_pros", "chk_unrelated_public", seeded.trial_id)
    assert not service.can_read_chunk(missing_principal, "chk_pros_public", seeded.trial_id)
    assert not service.can_read_event("prin_pros", missing_event)
    assert not service.can_read_event(missing_principal, "evt_public")


def test_chunk_authorization_requires_evidence_and_label_access(
    db_session: Session,
    seeded: SeededCase,
) -> None:
    """A chunk is readable only if its evidence is granted and its label allows."""
    service = PermissionService(db_session)
    assert service.can_read_chunk("prin_pros", "chk_pros_public", seeded.trial_id)
    assert not service.can_read_chunk("prin_pros", "chk_pros_private", seeded.trial_id)
    assert not service.can_read_chunk("prin_pros", "chk_pros_invalid_label", seeded.trial_id)
    assert not service.can_read_chunk("prin_def", "chk_pros_public", seeded.trial_id)
    assert not service.can_read_chunk("prin_judge", "chk_pros_public", seeded.trial_id)


def test_event_visibility_uses_channel_and_principal_scope(
    db_session: Session,
    seeded: SeededCase,
) -> None:
    """Public, record, and private channels gate event access exactly."""
    service = PermissionService(db_session)
    assert service.can_read_event("prin_wit", "evt_public")
    assert service.can_read_event(SPECTATOR_PRINCIPAL_ID, "evt_public")
    assert not service.can_read_event("prin_missing", "evt_public")

    assert service.can_read_event("prin_judge", "evt_record")
    assert service.can_read_event("prin_pros", "evt_record")
    assert service.can_read_event("prin_jur", "evt_record")
    assert not service.can_read_event("prin_wit", "evt_record")
    assert not service.can_read_event("prin_det", "evt_record")
    assert not service.can_read_event(SPECTATOR_PRINCIPAL_ID, "evt_record")
    assert service.can_read_event(SYSTEM_PRINCIPAL_ID, "evt_record")

    assert service.can_read_event("prin_wit", "evt_private_wit")
    assert service.can_read_event("prin_wit", "evt_record_wit")
    assert not service.can_read_event("prin_sus", "evt_private_wit")
    assert not service.can_read_event("prin_pros", "evt_private_wit")
    assert service.can_read_event("prin_pros", "evt_private_pros")
    assert service.can_read_event("prin_pros", "evt_private_pros_late")
    assert not service.can_read_event("prin_def", "evt_private_pros")

    assert not service.can_read_event("prin_judge", "evt_invalid_channel")
    assert not service.can_read_event(SYSTEM_PRINCIPAL_ID, "evt_invalid_channel")


def test_visible_record_cursor_tracks_each_principal(
    db_session: Session,
    seeded: SeededCase,
) -> None:
    """The cursor is the highest public/record event visible; private events do not advance it."""
    service = PermissionService(db_session)
    assert service.visible_record_cursor("prin_wit", seeded.trial_id) == 5
    assert service.visible_record_cursor("prin_pros", seeded.trial_id) == 5
    assert service.visible_record_cursor("prin_jur", seeded.trial_id) == 5
    assert service.visible_record_cursor("prin_judge", seeded.trial_id) == 5
    assert service.visible_record_cursor("prin_sus", seeded.trial_id) == 1
    assert service.visible_record_cursor(SPECTATOR_PRINCIPAL_ID, seeded.trial_id) == 1
    assert service.visible_record_cursor(SYSTEM_PRINCIPAL_ID, seeded.trial_id) == 5


def test_caches_are_keyed_by_principal_and_state_version(
    db_session: Session,
    seeded: SeededCase,
) -> None:
    """Cache hits stay inside one principal+state_version; bumps refresh results."""
    service = PermissionService(db_session)
    trial = db_session.get(TrialRow, seeded.trial_id)
    assert trial is not None

    initial_pros = service.allowed_evidence_ids("prin_pros", seeded.trial_id)
    initial_def = service.allowed_evidence_ids("prin_def", seeded.trial_id)
    assert initial_pros != initial_def

    new_evidence = "ev_new_grant"
    _add_evidence(db_session, seeded.case_id, new_evidence, "prin_pros")
    db_session.flush()
    _grant(db_session, new_evidence, "prin_pros")
    db_session.flush()

    cached_pros = service.allowed_evidence_ids("prin_pros", seeded.trial_id)
    assert new_evidence not in cached_pros
    assert cached_pros == initial_pros
    assert service.allowed_evidence_ids("prin_def", seeded.trial_id) == initial_def

    trial.state_version += 1
    db_session.flush()
    refreshed_pros = service.allowed_evidence_ids("prin_pros", seeded.trial_id)
    assert new_evidence in refreshed_pros
    assert refreshed_pros >= initial_pros
    assert service.allowed_evidence_ids("prin_def", seeded.trial_id) == initial_def

    grant = db_session.query(EvidenceGrantRow).filter_by(
        evidence_id=new_evidence, principal_id="prin_pros"
    ).one()
    grant.revoked_at = datetime.now(_UTC)
    trial.state_version += 1
    db_session.flush()
    assert new_evidence not in service.allowed_evidence_ids("prin_pros", seeded.trial_id)

    assert service.visible_record_cursor("prin_wit", seeded.trial_id) == 5
    db_session.add(
        TrialEventRow(
            id="evt_late_public",
            trial_id=seeded.trial_id,
            seq=8,
            type="courtroom.say",
            channel="public",
            principal_scope=[],
            payload={"text": "late public event"},
            idempotency_key="idem_evt_late_public",
        )
    )
    db_session.flush()
    assert service.visible_record_cursor("prin_wit", seeded.trial_id) == 5
    trial.state_version += 1
    db_session.flush()
    assert service.visible_record_cursor("prin_wit", seeded.trial_id) == 8


def test_added_grants_disclosures_and_admissions_never_reduce_access(
    db_session: Session,
    seeded: SeededCase,
) -> None:
    """Permission monotonicity: adding ACL rows only widens the allowed set."""
    service = PermissionService(db_session)
    trial = db_session.get(TrialRow, seeded.trial_id)
    assert trial is not None

    principals = (
        "prin_pros",
        "prin_def",
        "prin_judge",
        "prin_det",
        "prin_wit",
        "prin_sus",
        "prin_jur",
        SPECTATOR_PRINCIPAL_ID,
        SYSTEM_PRINCIPAL_ID,
    )
    baseline = {
        principal_id: service.allowed_evidence_ids(principal_id, seeded.trial_id)
        for principal_id in principals
    }

    granted_evidence = "ev_monotonic_grant"
    admitted_evidence = "ev_monotonic_admitted"
    _add_evidence(db_session, seeded.case_id, granted_evidence, "prin_pros")
    _add_evidence(db_session, seeded.case_id, admitted_evidence, "prin_pros")
    db_session.flush()
    for principal_id in (
        "prin_pros",
        "prin_def",
        "prin_judge",
        "prin_det",
        "prin_wit",
        "prin_sus",
        "prin_jur",
    ):
        _grant(db_session, granted_evidence, principal_id)
    _disclose(db_session, granted_evidence, "prin_wit")
    _submit(
        db_session,
        admitted_evidence,
        seeded.trial_id,
        AdmissionStatus.ADMITTED,
        AdmissionStatus.ADMITTED,
    )
    trial.state_version += 1
    db_session.flush()

    for principal_id in principals:
        widened = service.allowed_evidence_ids(principal_id, seeded.trial_id)
        assert widened >= baseline[principal_id], principal_id

    for principal_id in (
        "prin_pros",
        "prin_def",
        "prin_judge",
        "prin_det",
        "prin_wit",
        "prin_sus",
        "prin_jur",
        SYSTEM_PRINCIPAL_ID,
    ):
        assert granted_evidence in service.allowed_evidence_ids(principal_id, seeded.trial_id)
    for principal_id in ("prin_pros", "prin_def", "prin_judge", "prin_jur", SYSTEM_PRINCIPAL_ID):
        assert admitted_evidence in service.allowed_evidence_ids(principal_id, seeded.trial_id)
    assert admitted_evidence not in service.allowed_evidence_ids("prin_det", seeded.trial_id)
    assert granted_evidence not in service.allowed_evidence_ids(
        SPECTATOR_PRINCIPAL_ID, seeded.trial_id
    )


def test_label_for_delegates_to_restrictive_intersection() -> None:
    """label_for uses the same least-permissive intersection as INV-05."""
    # PermissionService needs no session access for label composition.
    service = PermissionService.__new__(PermissionService)
    label = service.label_for(
        [
            {"scope_kind": "public", "principals": [], "derived_from": ["ev_1"]},
            {
                "scope_kind": "principals",
                "principals": ["prin_a", "prin_b"],
                "derived_from": ["ev_2"],
            },
            {
                "scope_kind": "principals",
                "principals": ["prin_b"],
                "derived_from": ["ev_3"],
            },
        ]
    )
    assert label.scope_kind is AccessScopeKind.PRINCIPALS
    assert label.principals == frozenset({"prin_b"})
    assert label.derived_from == ("ev_1", "ev_2", "ev_3")
