"""CRUD and schema validation tests for core tables (users, cases, characters, agents)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from yourguilty.store.db import AppBase, create_session_factory, session_scope
from yourguilty.store.models.core import PublicCharacterProfile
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


def test_core_repository_crud_and_queries(db_session: Session) -> None:
    """Users, cases, characters, and agents persist and query cleanly."""
    repo = CoreRepository(db_session)
    user = repo.create_user(email="owner@example.com")
    case = repo.create_case(
        owner_id=user.id,
        title="The Locked Study",
        jurisdiction_profile="fictional_common",
        generator_version="0.1.0",
        seed=42,
        config={"jury_mode": "advisory"},
    )
    char = repo.create_character(
        case_id=case.id,
        name="Elena Vance",
        role="witness",
        public_profile=PublicCharacterProfile(
            display_name="Elena Vance",
            occupation="Archivist",
            public_summary="Night-shift archivist on duty at 9 PM.",
            traits=["observant"],
        ),
    )
    agent = repo.create_agent(
        case_id=case.id,
        principal_id="prin_witness_elena",
        role="witness",
        character_id=char.id,
        policy_id="witness_default",
        model_profile="groq-mid",
    )

    assert repo.get_user(user.id) is not None
    assert [c.id for c in repo.list_cases_for_owner(user.id)] == [case.id]
    assert [c.name for c in repo.list_characters(case.id)] == ["Elena Vance"]
    fetched_agent = repo.get_agent_by_principal(case.id, "prin_witness_elena")
    assert fetched_agent is not None
    assert fetched_agent.id == agent.id


@pytest.mark.parametrize(
    "forbidden_field",
    ["motive", "relation_to_truth", "reliability", "authenticity", "is_culprit", "secret_note"],
)
def test_character_public_profile_rejects_secret_or_unknown_fields(
    db_session: Session,
    forbidden_field: str,
) -> None:
    """case_characters.public_profile must reject any secret/truth or unknown field."""
    repo = CoreRepository(db_session)
    user = repo.create_user(email="owner2@example.com")
    case = repo.create_case(
        owner_id=user.id,
        title="Case 2",
        jurisdiction_profile="fictional_common",
        generator_version="0.1.0",
        seed=7,
    )

    with pytest.raises(ValidationError):
        repo.create_character(
            case_id=case.id,
            name="Marcus",
            role="suspect",
            public_profile={
                "display_name": "Marcus",
                forbidden_field: "hidden_truth_leak",
            },
        )


def test_core_table_constraints_enforce_unique_email_and_principal(
    db_session: Session,
) -> None:
    """Unique email and unique (case_id, principal_id) constraints are enforced."""
    repo = CoreRepository(db_session)
    user = repo.create_user(email="dup@example.com")
    with pytest.raises(IntegrityError):
        repo.create_user(email="dup@example.com")
    db_session.rollback()

    user = repo.create_user(email="valid@example.com")
    case = repo.create_case(
        owner_id=user.id,
        title="Case 3",
        jurisdiction_profile="fictional_common",
        generator_version="0.1.0",
        seed=99,
    )
    repo.create_agent(
        case_id=case.id,
        principal_id="prin_prosecutor",
        role="prosecutor",
        policy_id="pros_v1",
        model_profile="strong-hosted",
    )
    with pytest.raises(IntegrityError):
        repo.create_agent(
            case_id=case.id,
            principal_id="prin_prosecutor",
            role="prosecutor",
            policy_id="pros_v1",
            model_profile="strong-hosted",
        )
    db_session.rollback()
