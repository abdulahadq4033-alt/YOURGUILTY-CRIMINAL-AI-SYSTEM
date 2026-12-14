"""Core ORM models: users, cases, case_characters, and agents (public schema)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, validates

from yourguilty.store.db import AppBase

_JSON_COL = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


class PublicCharacterProfile(BaseModel):
    """Strict schema for case_characters.public_profile (forbids secret truth fields)."""

    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=120)
    occupation: str | None = Field(default=None, max_length=120)
    public_summary: str = Field(default="", max_length=2000)
    traits: list[str] = Field(default_factory=list)
    avatar_key: str | None = Field(default=None, max_length=120)


class TimestampMixin:
    """Standard created_at / updated_at columns for mutable tables."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        onupdate=_utcnow,
        nullable=False,
    )


class UserRow(AppBase, TimestampMixin):
    """Application user owning cases."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)


class CaseRow(AppBase, TimestampMixin):
    """Fictional criminal case metadata and trial configuration."""

    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False)
    jurisdiction_profile: Mapped[str] = mapped_column(String(64), nullable=False)
    generator_version: Mapped[str] = mapped_column(String(64), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, default=dict, nullable=False)


class CaseCharacterRow(AppBase, TimestampMixin):
    """Public character entry (witness/suspect/victim); never stores hidden truth."""

    __tablename__ = "case_characters"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    public_profile: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)

    @validates("public_profile")
    def _validate_public_profile(self, _key: str, value: Any) -> dict[str, Any]:
        validated = PublicCharacterProfile.model_validate(value)
        return validated.model_dump()


class AgentRow(AppBase, TimestampMixin):
    """Agent instance bound to a case and principal identity."""

    __tablename__ = "agents"
    __table_args__ = (
        UniqueConstraint("case_id", "principal_id", name="uq_agents_case_principal"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    principal_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    character_id: Mapped[str | None] = mapped_column(
        ForeignKey("case_characters.id", ondelete="SET NULL"),
        nullable=True,
    )
    policy_id: Mapped[str] = mapped_column(String(64), nullable=False)
    model_profile: Mapped[str] = mapped_column(String(64), nullable=False)
