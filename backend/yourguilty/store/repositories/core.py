"""Non-evidence repository operations for users, cases, characters, and agents."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.domain.ids import ID_PREFIXES, make_id
from yourguilty.store.models.core import (
    AgentRow,
    CaseCharacterRow,
    CaseRow,
    PublicCharacterProfile,
    UserRow,
)


class CoreRepository:
    """CRUD repository for core non-evidence case and principal records."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_user(self, *, email: str, user_id: str | None = None) -> UserRow:
        row = UserRow(id=user_id or make_id("usr_"), email=email)
        self._session.add(row)
        self._session.flush()
        return row

    def get_user(self, user_id: str) -> UserRow | None:
        return self._session.get(UserRow, user_id)

    def create_case(
        self,
        *,
        owner_id: str,
        title: str,
        jurisdiction_profile: str,
        generator_version: str,
        seed: int,
        config: dict[str, Any] | None = None,
        status: str = "created",
        case_id: str | None = None,
    ) -> CaseRow:
        row = CaseRow(
            id=case_id or make_id(ID_PREFIXES["case"]),
            owner_id=owner_id,
            title=title,
            status=status,
            jurisdiction_profile=jurisdiction_profile,
            generator_version=generator_version,
            seed=seed,
            config=config or {},
        )
        self._session.add(row)
        self._session.flush()
        return row

    def get_case(self, case_id: str) -> CaseRow | None:
        return self._session.get(CaseRow, case_id)

    def list_cases_for_owner(self, owner_id: str) -> list[CaseRow]:
        stmt = select(CaseRow).where(CaseRow.owner_id == owner_id).order_by(CaseRow.created_at)
        return list(self._session.scalars(stmt))

    def create_character(
        self,
        *,
        case_id: str,
        name: str,
        role: str,
        public_profile: PublicCharacterProfile | dict[str, Any],
        character_id: str | None = None,
    ) -> CaseCharacterRow:
        profile_dict = (
            public_profile.model_dump()
            if isinstance(public_profile, PublicCharacterProfile)
            else public_profile
        )
        row = CaseCharacterRow(
            id=character_id or make_id(ID_PREFIXES["character"]),
            case_id=case_id,
            name=name,
            role=role,
            public_profile=profile_dict,
        )
        self._session.add(row)
        self._session.flush()
        return row

    def list_characters(self, case_id: str) -> list[CaseCharacterRow]:
        stmt = (
            select(CaseCharacterRow)
            .where(CaseCharacterRow.case_id == case_id)
            .order_by(CaseCharacterRow.created_at)
        )
        return list(self._session.scalars(stmt))

    def create_agent(
        self,
        *,
        case_id: str,
        principal_id: str,
        role: str,
        policy_id: str,
        model_profile: str,
        character_id: str | None = None,
        agent_id: str | None = None,
    ) -> AgentRow:
        row = AgentRow(
            id=agent_id or make_id(ID_PREFIXES["agent"]),
            case_id=case_id,
            principal_id=principal_id,
            role=role,
            character_id=character_id,
            policy_id=policy_id,
            model_profile=model_profile,
        )
        self._session.add(row)
        self._session.flush()
        return row

    def get_agent_by_principal(self, case_id: str, principal_id: str) -> AgentRow | None:
        stmt = select(AgentRow).where(
            AgentRow.case_id == case_id,
            AgentRow.principal_id == principal_id,
        )
        return self._session.scalar(stmt)

    def list_agents(self, case_id: str) -> list[AgentRow]:
        stmt = select(AgentRow).where(AgentRow.case_id == case_id).order_by(AgentRow.created_at)
        return list(self._session.scalars(stmt))
