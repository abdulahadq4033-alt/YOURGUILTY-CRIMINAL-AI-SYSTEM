"""Tests for trial tables, append-only trial_events, and idempotency constraints."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from yourguilty.store.db import AppBase, create_session_factory, session_scope
from yourguilty.store.models.trial import (
    AgentActionRow,
    ObjectionRow,
    RulingRow,
    TrialEventRow,
    TrialPhaseRow,
    TrialRow,
    TrialTurnRow,
    ValidationRecordRow,
)
from yourguilty.store.repositories.core import CoreRepository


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


def _seed_trial(session: Session) -> str:
    repo = CoreRepository(session)
    user = repo.create_user(email="trial_owner@example.com")
    case = repo.create_case(
        owner_id=user.id,
        title="Trial Log Case",
        jurisdiction_profile="fictional_common",
        generator_version="0.1.0",
        seed=12,
    )
    trial = TrialRow(id="trial_1", case_id=case.id)
    session.add(trial)
    session.flush()
    return trial.id


def test_trial_event_append_only_rejects_update_and_delete(db_session: Session) -> None:
    """trial_events must reject UPDATE and DELETE operations."""
    trial_id = _seed_trial(db_session)
    evt = TrialEventRow(
        id="evt_1",
        trial_id=trial_id,
        seq=1,
        type="courtroom.say",
        channel="public",
        principal_scope=["all"],
        payload={"text": "Your Honor, the prosecution calls Witness A."},
        idempotency_key="idem_trial1_turn1",
    )
    db_session.add(evt)
    db_session.flush()

    with pytest.raises(ValueError, match="append-only"):
        with db_session.begin_nested():
            evt.payload = {"text": "tampered"}
            db_session.flush()
    db_session.expire(evt)

    with pytest.raises(ValueError, match="append-only"):
        with db_session.begin_nested():
            db_session.delete(evt)
            db_session.flush()
    db_session.expire_all()


def test_trial_event_idempotency_and_seq_uniqueness(db_session: Session) -> None:
    """Duplicate idempotency_key and duplicate (trial_id, seq) are rejected."""
    trial_id = _seed_trial(db_session)
    db_session.add(
        TrialEventRow(
            id="evt_1",
            trial_id=trial_id,
            seq=1,
            type="phase.changed",
            channel="public",
            principal_scope=["all"],
            payload={"to": "OPENING_STATEMENTS"},
            idempotency_key="idem_unique_1",
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                TrialEventRow(
                    id="evt_dup_idem",
                    trial_id=trial_id,
                    seq=2,
                    type="phase.changed",
                    channel="public",
                    principal_scope=["all"],
                    payload={},
                    idempotency_key="idem_unique_1",
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                TrialEventRow(
                    id="evt_dup_seq",
                    trial_id=trial_id,
                    seq=1,
                    type="phase.changed",
                    channel="public",
                    principal_scope=["all"],
                    payload={},
                    idempotency_key="idem_unique_2",
                )
            )
            db_session.flush()


def test_phases_turns_actions_validation_objections_and_rulings(db_session: Session) -> None:
    """Related trial lifecycle tables link cleanly via foreign keys."""
    trial_id = _seed_trial(db_session)
    phase = TrialPhaseRow(id="phs_1", trial_id=trial_id, phase="PROSECUTION_CASE")
    turn = TrialTurnRow(
        id="turn_1",
        trial_id=trial_id,
        phase="PROSECUTION_CASE",
        principal_id="prin_defense",
        turn_no=1,
        token="signed_tok_1",
    )
    evt = TrialEventRow(
        id="evt_obj",
        trial_id=trial_id,
        seq=1,
        type="courtroom.objection",
        channel="public",
        principal_scope=["all"],
        payload={"ground": "hearsay"},
        idempotency_key="idem_obj_1",
    )
    db_session.add_all([phase, turn, evt])
    db_session.flush()

    action = AgentActionRow(
        id="act_1",
        turn_id=turn.id,
        principal_id="prin_defense",
        action_type="raise_objection",
        payload={"ground": "hearsay"},
        status="accepted",
    )
    db_session.add(action)
    db_session.flush()

    val = ValidationRecordRow(
        id="val_1",
        action_id=action.id,
        stage="authorization",
        outcome="accepted",
        code="OK",
        detail={},
    )
    obj = ObjectionRow(
        id="obj_1",
        trial_id=trial_id,
        event_id=evt.id,
        target_event_id="evt_0",
        raised_by="prin_defense",
        ground="hearsay",
    )
    db_session.add_all([val, obj])
    db_session.flush()

    ruling = RulingRow(
        id="rul_1",
        trial_id=trial_id,
        objection_id=obj.id,
        event_id=evt.id,
        outcome="sustained",
        grounds="hearsay",
        cited_evidence=[],
    )
    db_session.add(ruling)
    db_session.flush()

    assert db_session.get(RulingRow, "rul_1") is not None
