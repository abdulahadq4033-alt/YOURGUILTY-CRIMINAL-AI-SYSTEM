"""One-call golden-case fixtures for database, permission, and harness tests.

Usage::

    from tests.support.fixtures import create_test_session, load_golden_case

    with create_test_session() as session:
        golden = load_golden_case(session)
        assert golden.principal("prosecutor").startswith("prin_")
        assert "police_report" in golden.evidence_ids

``create_test_session`` builds an in-memory SQLite database with every app table
and foreign-key enforcement. ``load_golden_case`` creates a user, one fictional
case, its trial, every courtroom principal, three empty evidence items, and the
initial grant distribution in a single call.

Lower-level factories (``create_case``, ``create_trial``, ``create_principals``,
``create_evidence``, ``grant_evidence``) are exported for tests that need a
different shape. This module never touches the Hidden Truth schema or the truth
role; it is a public-schema fixture only (INV-03).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from types import MappingProxyType

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session

from yourguilty.domain.enums import Role
from yourguilty.domain.ids import make_id
from yourguilty.store.db import AppBase, create_session_factory, session_scope
from yourguilty.store.models.access import EvidenceGrantRow
from yourguilty.store.models.core import AgentRow, CaseRow, UserRow
from yourguilty.store.models.evidence import EvidenceRow
from yourguilty.store.models.trial import TrialRow

DEFAULT_OWNER_ID = "usr_golden"
DEFAULT_CASE_TITLE = "The Golden Case"
DEFAULT_SEED = 1234
DEFAULT_GENERATOR_VERSION = "0.1.0"
DEFAULT_JURISDICTION = "fictional_common"

#: Stable role keys exposed by :class:`GoldenCase`.
ROLE_PRINCIPALS: tuple[str, ...] = (
    "prosecutor",
    "defense",
    "judge",
    "detective",
    "witness",
    "suspect",
    "juror",
)

_ROLE_VALUES: dict[str, Role] = {
    "prosecutor": Role.PROSECUTOR,
    "defense": Role.DEFENSE,
    "judge": Role.JUDGE,
    "detective": Role.DETECTIVE,
    "witness": Role.WITNESS,
    "suspect": Role.SUSPECT,
    "juror": Role.JUROR,
}


@dataclass(frozen=True)
class GoldenCase:
    """Identifiers produced by :func:`load_golden_case`.

    ``principals`` maps role keys (``prosecutor``, ``defense``, ...) to principal
    ids; ``evidence_ids`` maps fixture evidence keys (``police_report``,
    ``witness_statement``, ``scene_photo``) to evidence ids.
    """

    case_id: str
    trial_id: str
    owner_id: str
    principals: Mapping[str, str]
    evidence_ids: Mapping[str, str]

    def principal(self, role_key: str) -> str:
        """Return the principal id for one role key, raising on unknown keys."""
        try:
            return self.principals[role_key]
        except KeyError:
            raise KeyError(
                f"Unknown role key {role_key!r}; expected one of {sorted(self.principals)}"
            ) from None

    def evidence(self, evidence_key: str) -> str:
        """Return the evidence id for one fixture key, raising on unknown keys."""
        try:
            return self.evidence_ids[evidence_key]
        except KeyError:
            raise KeyError(
                f"Unknown evidence key {evidence_key!r}; "
                f"expected one of {sorted(self.evidence_ids)}"
            ) from None


def create_test_engine(url: str = "sqlite+pysqlite:///:memory:") -> Engine:
    """Create an engine with all app tables and SQLite foreign keys enabled."""
    engine = create_engine(url)

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record) -> None:
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    AppBase.metadata.create_all(engine)
    return engine


@contextmanager
def create_test_session(url: str = "sqlite+pysqlite:///:memory:") -> Iterator[Session]:
    """Yield a session on a fresh test database, disposing the engine afterwards."""
    engine = create_test_engine(url)
    factory = create_session_factory(engine)
    try:
        with session_scope(factory) as session:
            yield session
    finally:
        engine.dispose()


def create_case(
    session: Session,
    *,
    case_id: str | None = None,
    owner_id: str = DEFAULT_OWNER_ID,
    title: str = DEFAULT_CASE_TITLE,
    seed: int = DEFAULT_SEED,
    generator_version: str = DEFAULT_GENERATOR_VERSION,
    jurisdiction_profile: str = DEFAULT_JURISDICTION,
) -> CaseRow:
    """Create (or reuse) the owner user and insert one case row."""
    if session.get(UserRow, owner_id) is None:
        session.add(UserRow(id=owner_id, email=f"{owner_id}@example.test"))
        session.flush()
    row = CaseRow(
        id=case_id or make_id("case_"),
        owner_id=owner_id,
        title=title,
        jurisdiction_profile=jurisdiction_profile,
        generator_version=generator_version,
        seed=seed,
    )
    session.add(row)
    session.flush()
    return row


def create_trial(
    session: Session,
    case_id: str,
    *,
    trial_id: str | None = None,
) -> TrialRow:
    """Create one trial row for an existing case."""
    row = TrialRow(id=trial_id or make_id("trial_"), case_id=case_id)
    session.add(row)
    session.flush()
    return row


def create_principals(
    session: Session,
    case_id: str,
    *,
    prefix: str = "prin_golden",
) -> dict[str, str]:
    """Create one agent per courtroom role and return role key -> principal id."""
    principals: dict[str, str] = {}
    for role_key in ROLE_PRINCIPALS:
        principal_id = f"{prefix}_{role_key}"
        session.add(
            AgentRow(
                id=f"agt_{case_id}_{role_key}",
                case_id=case_id,
                principal_id=principal_id,
                role=_ROLE_VALUES[role_key].value,
                policy_id="policy_default",
                model_profile="local-default",
            )
        )
        principals[role_key] = principal_id
    session.flush()
    return principals


def create_evidence(
    session: Session,
    case_id: str,
    *,
    evidence_id: str | None = None,
    kind: str = "document",
    title: str = "Untitled evidence",
    media_type: str = "text/plain",
    owner_principal_id: str,
    created_by: str = "fixture",
) -> EvidenceRow:
    """Create one empty evidence row (no version or extracted content yet)."""
    row = EvidenceRow(
        id=evidence_id or make_id("ev_"),
        case_id=case_id,
        kind=kind,
        title=title,
        media_type=media_type,
        owner_principal_id=owner_principal_id,
        created_by=created_by,
    )
    session.add(row)
    session.flush()
    return row


def grant_evidence(
    session: Session,
    evidence_id: str,
    principal_id: str,
    *,
    granted_by_event_id: str | None = None,
) -> EvidenceGrantRow:
    """Insert one active read grant for an evidence item."""
    row = EvidenceGrantRow(
        id=f"grant_{principal_id}_{evidence_id}",
        evidence_id=evidence_id,
        principal_id=principal_id,
        granted_by_event_id=granted_by_event_id,
    )
    session.add(row)
    session.flush()
    return row


def load_golden_case(session: Session, *, seed: int = DEFAULT_SEED) -> GoldenCase:
    """Create a complete case skeleton -- the one-call fixture required by DB-011.

    The distribution mirrors the fictional courtroom default: each side holds
    private material, the detective is assigned everything for investigation,
    and the judge, jurors, witness, and suspect start with no explicit grants.
    """
    case_row = create_case(session, seed=seed)
    trial_row = create_trial(session, case_row.id)
    principals = create_principals(session, case_row.id)

    evidence_specs = {
        "police_report": (
            "Police report",
            "document",
            "text/plain",
            principals["prosecutor"],
            ("prosecutor", "detective"),
        ),
        "witness_statement": (
            "Witness statement",
            "witness_statement",
            "text/plain",
            principals["witness"],
            ("defense", "detective", "witness"),
        ),
        "scene_photo": (
            "Scene photograph",
            "image",
            "image/jpeg",
            principals["prosecutor"],
            ("prosecutor", "detective"),
        ),
    }
    evidence_ids: dict[str, str] = {}
    for key, (title, kind, media_type, owner, grantees) in evidence_specs.items():
        evidence_row = create_evidence(
            session,
            case_row.id,
            evidence_id=make_id("ev_"),
            kind=kind,
            title=title,
            media_type=media_type,
            owner_principal_id=owner,
        )
        evidence_ids[key] = evidence_row.id
        for role_key in grantees:
            grant_evidence(session, evidence_row.id, principals[role_key])

    return GoldenCase(
        case_id=case_row.id,
        trial_id=trial_row.id,
        owner_id=case_row.owner_id,
        principals=MappingProxyType(dict(principals)),
        evidence_ids=MappingProxyType(dict(evidence_ids)),
    )
