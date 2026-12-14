"""Label propagation helpers enforcing INV-05 (derived data inherits minimum visibility)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from yourguilty.domain.enums import AccessScopeKind, PrincipalKind, Role
from yourguilty.domain.models import AccessLabel

LabelLike = AccessLabel | Mapping[str, Any]

# Roles that read the official court record (transcript, admitted exhibits, rulings).
RECORD_FACING_ROLES = frozenset({Role.JUDGE, Role.PROSECUTOR, Role.DEFENSE, Role.JUROR})

_SCOPE_RANK: dict[AccessScopeKind, int] = {
    AccessScopeKind.PUBLIC: 0,
    AccessScopeKind.RECORD: 1,
    AccessScopeKind.PRINCIPALS: 2,
}


def coerce_label(value: LabelLike) -> AccessLabel:
    """Normalize a domain label or a database JSON label into an AccessLabel."""
    if isinstance(value, AccessLabel):
        return value
    return AccessLabel.model_validate(dict(value))


def restrict_labels(source_labels: Sequence[LabelLike]) -> AccessLabel:
    """Compute the most restrictive label across sources (never widens scope)."""
    if not source_labels:
        raise ValueError("Cannot compute a restrictive label from an empty sequence")
    return AccessLabel.restrict([coerce_label(label) for label in source_labels])


def is_at_least_as_restrictive(derived: LabelLike, source: LabelLike) -> bool:
    """Return whether ``derived`` is no wider than ``source`` in scope."""
    derived_label = coerce_label(derived)
    source_label = coerce_label(source)
    if _SCOPE_RANK[derived_label.scope_kind] < _SCOPE_RANK[source_label.scope_kind]:
        return False
    if (
        derived_label.scope_kind is AccessScopeKind.PRINCIPALS
        and source_label.scope_kind is AccessScopeKind.PRINCIPALS
    ):
        return derived_label.principals <= source_label.principals
    return True


def label_allows(
    label: LabelLike,
    principal_id: str,
    role: Role | None = None,
    *,
    kind: PrincipalKind = PrincipalKind.AGENT,
) -> bool:
    """Return whether a principal may read content carrying this label."""
    resolved = coerce_label(label)
    if kind is PrincipalKind.SYSTEM:
        return True
    if resolved.scope_kind is AccessScopeKind.PUBLIC:
        return True
    if resolved.scope_kind is AccessScopeKind.RECORD:
        return kind is not PrincipalKind.SPECTATOR and role in RECORD_FACING_ROLES
    return principal_id in resolved.principals
