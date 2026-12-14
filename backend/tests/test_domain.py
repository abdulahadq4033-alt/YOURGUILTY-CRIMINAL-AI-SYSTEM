"""Unit tests for pure domain identifiers, enums, and value models."""

from __future__ import annotations

import ast
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

from yourguilty.domain import (
    ID_PREFIXES,
    AccessLabel,
    AccessScopeKind,
    ActionType,
    CaseId,
    EvidenceId,
    EvidenceRef,
    Locator,
    MediaType,
    Phase,
    PresentationHints,
    PrincipalId,
    Provenance,
    ProvenanceProducer,
    Role,
    TimePrecision,
    TimeSet,
    TimeValue,
    make_id,
)

DOMAIN_DIR = Path(__file__).resolve().parents[1] / "yourguilty" / "domain"


class _SampleRefContainer(BaseModel):
    case_id: CaseId
    evidence_id: EvidenceId
    principal_id: PrincipalId


def test_make_id_and_prefix_validation() -> None:
    """Generated IDs match typed prefixes and invalid prefixes are rejected."""
    case_id = make_id(ID_PREFIXES["case"])
    ev_id = make_id(ID_PREFIXES["evidence"])
    prin_id = make_id(ID_PREFIXES["principal"])

    parsed = _SampleRefContainer(
        case_id=case_id,
        evidence_id=ev_id,
        principal_id=prin_id,
    )
    assert parsed.case_id.startswith("case_")
    assert parsed.evidence_id.startswith("ev_")
    assert parsed.principal_id.startswith("prin_")

    with pytest.raises(ValidationError):
        _SampleRefContainer(
            case_id="ev_wrongprefix",
            evidence_id=ev_id,
            principal_id=prin_id,
        )


def test_enums_cover_core_specs() -> None:
    """Core Phase, Role, ActionType, and MediaType enums match specification values."""
    assert Phase.OPENING_STATEMENTS == "OPENING_STATEMENTS"
    assert Phase.VERDICT_REPORT == "VERDICT_REPORT"
    assert {r.value for r in Role} == {
        "judge",
        "prosecutor",
        "defense",
        "detective",
        "witness",
        "suspect",
        "juror",
    }
    assert ActionType.RULE_ON_OBJECTION == "rule_on_objection"
    assert MediaType.PDF == "pdf"


def test_locator_and_evidence_ref_validation() -> None:
    """Locator requires coordinates and valid time bounds; quotes are capped at 200 chars."""
    with pytest.raises(ValidationError):
        Locator()

    with pytest.raises(ValidationError):
        Locator(t_start=15.0, t_end=10.0)

    ref = EvidenceRef(
        evidence_id="ev_014",
        locator=Locator(page=4),
        quote="The door was locked at 21:30.",
    )
    assert ref.model_dump()["locator"]["page"] == 4

    with pytest.raises(ValidationError):
        EvidenceRef(evidence_id="ev_014", quote="x" * 201)


def test_timeset_and_provenance_serialization_roundtrip() -> None:
    """TimeSet and Provenance serialize cleanly without losing distinct timestamps."""
    now = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
    displayed = TimeValue(
        value=datetime(2026, 12, 13, 12, 15, tzinfo=UTC),
        tz="UTC",
        precision=TimePrecision.MINUTE,
        confidence=0.95,
        source="cctv_overlay",
    )
    ts = TimeSet(uploaded_at=now, displayed_time=displayed)
    prov = Provenance(
        source_evidence_version_id="evv_001",
        locator=Locator(t_start=92.5, t_end=107.2),
        produced_by=ProvenanceProducer.EXTRACTOR,
        tool="tesseract",
        tool_version="5.4",
        inputs=("ev_031",),
        created_at=now,
    )

    assert TimeSet.model_validate_json(ts.model_dump_json()) == ts
    assert Provenance.model_validate_json(prov.model_dump_json()) == prov


def test_access_label_restrict_enforces_inv05_intersection() -> None:
    """Derived label must inherit the most restrictive scope across all sources."""
    public_lbl = AccessLabel(scope_kind=AccessScopeKind.PUBLIC, derived_from=("ev_1",))
    record_lbl = AccessLabel(scope_kind=AccessScopeKind.RECORD, derived_from=("ev_2",))
    pros_det = AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_pros", "prin_det"}),
        derived_from=("ev_3",),
    )
    pros_only = AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_pros"}),
        derived_from=("ev_4",),
    )

    assert AccessLabel.restrict([public_lbl, record_lbl]).scope_kind == AccessScopeKind.RECORD
    restricted = AccessLabel.restrict([public_lbl, record_lbl, pros_det, pros_only])
    assert restricted.scope_kind == AccessScopeKind.PRINCIPALS
    assert restricted.principals == frozenset({"prin_pros"})
    assert restricted.derived_from == ("ev_1", "ev_2", "ev_3", "ev_4")


def test_presentation_hints_defaults() -> None:
    """PresentationHints enforces enum defaults."""
    hints = PresentationHints()
    assert hints.emotion == "neutral"
    assert hints.gesture == "none"
    assert hints.camera_hint == "none"


def test_domain_package_is_pure_and_has_no_io_or_sibling_imports() -> None:
    """Static AST check guaranteeing domain imports no siblings or I/O modules."""
    forbidden_modules = {
        "os",
        "pathlib",
        "subprocess",
        "socket",
        "urllib",
        "http",
        "fastapi",
        "sqlalchemy",
        "httpx",
        "requests",
    }
    for py_file in DOMAIN_DIR.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in forbidden_modules
                    assert not alias.name.startswith("yourguilty.") or alias.name.startswith(
                        "yourguilty.domain"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                assert root not in forbidden_modules
                if node.module.startswith("yourguilty"):
                    assert node.module.startswith("yourguilty.domain")
