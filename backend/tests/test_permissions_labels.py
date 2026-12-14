"""Unit and property tests for label propagation and authorization semantics (INV-05)."""

from __future__ import annotations

from itertools import product

import pytest

from yourguilty.domain.enums import AccessScopeKind, PrincipalKind, Role
from yourguilty.domain.models import AccessLabel
from yourguilty.permissions.labels import (
    coerce_label,
    is_at_least_as_restrictive,
    label_allows,
    restrict_labels,
)

_LABEL_UNIVERSE = (
    AccessLabel(scope_kind=AccessScopeKind.PUBLIC, derived_from=("ev_public",)),
    AccessLabel(scope_kind=AccessScopeKind.RECORD, derived_from=("ev_record",)),
    AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_a"}),
        derived_from=("ev_a",),
    ),
    AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_b"}),
        derived_from=("ev_b",),
    ),
    AccessLabel(
        scope_kind=AccessScopeKind.PRINCIPALS,
        principals=frozenset({"prin_a", "prin_b"}),
        derived_from=("ev_ab",),
    ),
)


def test_restrict_labels_accepts_domain_and_database_json_labels() -> None:
    """DB JSON labels and domain labels normalize to the same restrictive result."""
    public_json = {"scope_kind": "public", "principals": [], "derived_from": ["ev_1"]}
    record_domain = AccessLabel(
        scope_kind=AccessScopeKind.RECORD,
        derived_from=("ev_2",),
    )

    result = restrict_labels([public_json, record_domain])
    assert result == AccessLabel(
        scope_kind=AccessScopeKind.RECORD,
        principals=frozenset(),
        derived_from=("ev_1", "ev_2"),
    )
    assert coerce_label(public_json).scope_kind is AccessScopeKind.PUBLIC


def test_restrict_labels_requires_at_least_one_source() -> None:
    """An empty source sequence is a caller bug, never an implicit public label."""
    with pytest.raises(ValueError, match="empty sequence"):
        restrict_labels([])


def test_derived_label_is_never_wider_than_any_source() -> None:
    """Exhaustive finite-domain property: derived scope subset of every source scope."""
    for size in (1, 2, 3):
        for combination in product(_LABEL_UNIVERSE, repeat=size):
            derived = restrict_labels(combination)
            for source in combination:
                assert is_at_least_as_restrictive(derived, source), (
                    f"derived {derived.scope_kind} from {combination} exceeds "
                    f"source {source.scope_kind}"
                )
            expected_sources: set[str] = set()
            for source in combination:
                expected_sources.update(source.derived_from)
            assert set(derived.derived_from) == expected_sources


def test_restrict_labels_is_commutative_and_idempotent() -> None:
    """Intersection order does not change scope, and a single label is unchanged."""
    for size in (2, 3):
        for combination in product(_LABEL_UNIVERSE, repeat=size):
            forward = restrict_labels(combination)
            backward = restrict_labels(tuple(reversed(combination)))
            assert forward.scope_kind is backward.scope_kind
            assert forward.principals == backward.principals
            assert set(forward.derived_from) == set(backward.derived_from)

    for single in _LABEL_UNIVERSE:
        assert restrict_labels([single]) == single


def test_label_allows_respects_scope_and_role() -> None:
    """Public, record, and principal-scoped labels gate the right roles."""
    public = _LABEL_UNIVERSE[0]
    record = _LABEL_UNIVERSE[1]
    witness_only = _LABEL_UNIVERSE[2]

    assert label_allows(public, "prin_witness", Role.WITNESS)
    assert label_allows(public, "spectator", None, kind=PrincipalKind.SPECTATOR)

    for role in (Role.JUDGE, Role.PROSECUTOR, Role.DEFENSE, Role.JUROR):
        assert label_allows(record, f"prin_{role.value}", role)
    for role in (Role.WITNESS, Role.SUSPECT, Role.DETECTIVE):
        assert not label_allows(record, f"prin_{role.value}", role)
    assert not label_allows(record, "spectator", None, kind=PrincipalKind.SPECTATOR)
    assert label_allows(record, "system", None, kind=PrincipalKind.SYSTEM)

    assert label_allows(witness_only, "prin_a", Role.WITNESS)
    assert not label_allows(witness_only, "prin_b", Role.WITNESS)
    assert label_allows(witness_only, "system", None, kind=PrincipalKind.SYSTEM)


def test_label_allows_rejects_malformed_scope_kind() -> None:
    """Unknown scope values fail validation instead of defaulting to public."""
    with pytest.raises(ValueError):
        label_allows({"scope_kind": "everyone", "principals": []}, "prin_a", Role.WITNESS)
