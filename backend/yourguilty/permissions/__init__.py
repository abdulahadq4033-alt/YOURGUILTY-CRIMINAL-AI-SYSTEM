"""Server-side principal authorization and evidence grant resolution."""

from yourguilty.permissions.labels import (
    RECORD_FACING_ROLES,
    coerce_label,
    is_at_least_as_restrictive,
    label_allows,
    restrict_labels,
)
from yourguilty.permissions.service import (
    SPECTATOR_PRINCIPAL_ID,
    SYSTEM_PRINCIPAL_ID,
    PermissionService,
    PrincipalContext,
)

__all__ = [
    "PermissionService",
    "PrincipalContext",
    "RECORD_FACING_ROLES",
    "SPECTATOR_PRINCIPAL_ID",
    "SYSTEM_PRINCIPAL_ID",
    "coerce_label",
    "is_at_least_as_restrictive",
    "label_allows",
    "restrict_labels",
]
