"""Repository layer for persistence operations.

``CoreRepository`` handles non-evidence records. Evidence, chunk, and trial
event reads must go through ``PrincipalScopedRepository`` so a principal is
always part of the query contract (INV-01/INV-02).
"""

from yourguilty.store.repositories.core import CoreRepository
from yourguilty.store.repositories.scoped import PrincipalScopedRepository
from yourguilty.store.repositories.views import ChunkView, EventView, EvidenceView

__all__ = [
    "ChunkView",
    "CoreRepository",
    "EventView",
    "EvidenceView",
    "PrincipalScopedRepository",
]
