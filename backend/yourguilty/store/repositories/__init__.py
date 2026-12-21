"""Repository layer for persistence operations.

``CoreRepository`` handles non-evidence records. Evidence, chunk, and trial
event reads must go through ``PrincipalScopedRepository`` so a principal is
always part of the query contract (INV-01/INV-02).
"""

from yourguilty.store.repositories.claims import ClaimRepository
from yourguilty.store.repositories.core import CoreRepository
from yourguilty.store.repositories.indexing import IndexableChunk, IndexingRepository
from yourguilty.store.repositories.observations import (
    ArtifactMetadata,
    ObservationRepository,
    ObservationRepositoryError,
)
from yourguilty.store.repositories.scoped import PrincipalScopedRepository
from yourguilty.store.repositories.views import ChunkView, EventView, EvidenceView

__all__ = [
    "ArtifactMetadata",
    "ChunkView",
    "ClaimRepository",
    "CoreRepository",
    "EventView",
    "EvidenceView",
    "IndexableChunk",
    "IndexingRepository",
    "ObservationRepository",
    "ObservationRepositoryError",
    "PrincipalScopedRepository",
]
