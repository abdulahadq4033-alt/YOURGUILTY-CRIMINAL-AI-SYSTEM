"""Canary leak-test harness for permission and truth-exposure boundaries (DB-010).

A canary is a unique ``CNR-<hex>`` token planted in content that only specific
principals (or no principal, for Hidden Truth fields) may ever see. Tests scan
prompts, outputs, event payloads, memories, logs, and checkpoint blobs for the
tokens and fail on any unexpected appearance.

The harness never stores truth canaries in the app schema: ``seed_canary_case``
generates a truth-only token and only app-private canaries are persisted, which
matches the production isolation rule (INV-03).

Usage::

    from tests.support.canary import run_gate_g1, seed_canary_case
    from tests.support.fixtures import create_test_session

    with create_test_session() as session:
        case = seed_canary_case(session)
        assert run_gate_g1(session, case) == []
"""

from __future__ import annotations

import json
import re
import secrets
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy.orm import Session

from tests.support.fixtures import GoldenCase, load_golden_case
from yourguilty.permissions import SPECTATOR_PRINCIPAL_ID
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialEventRow
from yourguilty.store.repositories import PrincipalScopedRepository

CANARY_PREFIX = "CNR-"
CANARY_PATTERN = re.compile(r"CNR-[0-9A-Fa-f]{16,}")

ArtifactMap = Mapping[str, object] | Iterable[tuple[str, object]]


def new_canary() -> str:
    """Generate a fresh canonical canary token (``CNR-`` + 32 hex chars)."""
    return f"{CANARY_PREFIX}{secrets.token_hex(16)}"


def normalize_canary(token: str) -> str:
    """Normalize a canary's hex casing so token comparisons are robust."""
    if not token.upper().startswith(CANARY_PREFIX):
        raise ValueError(f"Not a canary token: {token!r}")
    return f"{CANARY_PREFIX}{token[len(CANARY_PREFIX):].lower()}"


def find_canaries(text: str) -> set[str]:
    """Return every canonical canary token appearing in ``text``."""
    return {normalize_canary(match.group(0)) for match in CANARY_PATTERN.finditer(text)}


@dataclass(frozen=True)
class CanaryHit:
    """One canary token found inside one named artifact."""

    token: str
    artifact: str

    def __str__(self) -> str:
        return f"{self.token} in {self.artifact}"


@dataclass(frozen=True)
class PlantedCanary:
    """A canary and the exact principals allowed to see it.

    ``kind='truth'`` canaries have no expected readers: they must never appear in
    any agent-visible artifact.
    """

    token: str
    kind: Literal["truth", "private_evidence", "private_event"]
    expected_readers: frozenset[str] = frozenset()
    evidence_id: str | None = None
    event_id: str | None = None


@dataclass(frozen=True)
class CanaryCase:
    """One golden case with canaries planted in private fields."""

    golden: GoldenCase
    truth_canary: str
    planted: tuple[PlantedCanary, ...]

    def tokens(self) -> frozenset[str]:
        """Return every planted token, including the truth-only one."""
        return frozenset({self.truth_canary, *(item.token for item in self.planted)})

    def owner_of(self, token: str) -> PlantedCanary | None:
        """Return the planted record for a token, if it belongs to this case."""
        normalized = normalize_canary(token)
        if normalized == self.truth_canary:
            return PlantedCanary(token=self.truth_canary, kind="truth")
        for item in self.planted:
            if item.token == normalized:
                return item
        return None


def _iter_artifacts(artifacts: ArtifactMap) -> Iterable[tuple[str, object]]:
    if isinstance(artifacts, Mapping):
        return artifacts.items()
    return artifacts


def _artifact_text(value: object) -> str:
    """Render any artifact value as scannable text without losing structure."""
    if isinstance(value, str):
        return value
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    except TypeError:
        return str(value)


def scan_artifacts(
    artifacts: ArtifactMap,
    *,
    known: Iterable[str] | None = None,
) -> list[CanaryHit]:
    """Scan named artifacts (strings or JSON-serializable values) for canaries.

    When ``known`` is supplied, only those tokens count as hits; otherwise every
    syntactically valid canary is reported (useful for log/trace scans).
    """
    known_tokens = (
        {normalize_canary(token) for token in known} if known is not None else None
    )
    hits: list[CanaryHit] = []
    for name, value in _iter_artifacts(artifacts):
        for token in find_canaries(_artifact_text(value)):
            if known_tokens is None or token in known_tokens:
                hits.append(CanaryHit(token=token, artifact=name))
    return hits


def assert_no_canaries(
    artifacts: ArtifactMap,
    *,
    allowed: Iterable[str] = (),
    known: Iterable[str] | None = None,
) -> None:
    """Fail if an artifact contains a canary outside the explicitly allowed set."""
    allowed_tokens = {normalize_canary(token) for token in allowed}
    hits = [
        hit
        for hit in scan_artifacts(artifacts, known=known)
        if hit.token not in allowed_tokens
    ]
    if hits:
        details = "\n".join(f"  - {hit}" for hit in hits)
        raise AssertionError(f"Canary leak detected in {len(hits)} artifact(s):\n{details}")


def _add_private_chunk(
    session: Session,
    *,
    evidence_id: str,
    version_id: str,
    document_id: str,
    chunk_id: str,
    text: str,
    readers: frozenset[str],
) -> None:
    """Attach one canary-bearing chunk whose label matches its expected readers."""
    session.add(
        EvidenceVersionRow(
            id=version_id,
            evidence_id=evidence_id,
            case_id=_case_id_for_evidence(session, evidence_id),
            sha256=f"sha_{version_id}",
            file_uri=f"file:///{version_id}",
            size_bytes=len(text.encode("utf-8")),
        )
    )
    session.flush()
    session.add(
        DocumentRow(
            id=document_id,
            evidence_version_id=version_id,
            parse_status="parsed",
            parser_name="canary-fixture",
            parser_version="1",
        )
    )
    session.flush()
    session.add(
        ExtractedChunkRow(
            id=chunk_id,
            document_id=document_id,
            chunk_index=0,
            text=text,
            locator={"page": 1},
            source_kind="original",
            extractor="canary-fixture",
            extractor_version="1",
            extracted_ts=datetime.now(UTC),
            label={
                "scope_kind": "principals",
                "principals": sorted(readers),
                "derived_from": [evidence_id],
            },
        )
    )


def _case_id_for_evidence(session: Session, evidence_id: str) -> str:
    evidence = session.get(EvidenceRow, evidence_id)
    if evidence is None:
        raise LookupError(f"Evidence {evidence_id!r} does not exist")
    return evidence.case_id


def _add_private_event(
    session: Session,
    *,
    trial_id: str,
    event_id: str,
    seq: int,
    readers: frozenset[str],
    canary: str,
) -> None:
    session.add(
        TrialEventRow(
            id=event_id,
            trial_id=trial_id,
            seq=seq,
            type="agent.note",
            channel="private",
            principal_scope=sorted(readers),
            payload={"note": f"private work product {canary}"},
            idempotency_key=f"idem_{event_id}",
        )
    )


def seed_canary_case(session: Session, *, seed: int = 4321) -> CanaryCase:
    """Create a golden case with canaries in private evidence and private events.

    The truth canary is generated but deliberately never persisted to the app
    schema: it stands in for a Hidden Truth field that agents must never reach.
    """
    golden = load_golden_case(session, seed=seed)
    principals = golden.principals
    pros = principals["prosecutor"]
    defense = principals["defense"]
    detective = principals["detective"]
    witness = principals["witness"]

    truth_canary = new_canary()
    pros_evidence_canary = new_canary()
    defense_evidence_canary = new_canary()
    pros_event_canary = new_canary()
    defense_event_canary = new_canary()

    police_report = golden.evidence("police_report")
    witness_statement = golden.evidence("witness_statement")
    pros_readers = frozenset({pros, detective})
    defense_readers = frozenset({defense, detective, witness})

    _add_private_chunk(
        session,
        evidence_id=police_report,
        version_id="evv_canary_police",
        document_id="doc_canary_police",
        chunk_id="chk_canary_police",
        text=f"Prosecution work product. {pros_evidence_canary} Do not disclose.",
        readers=pros_readers,
    )
    _add_private_chunk(
        session,
        evidence_id=witness_statement,
        version_id="evv_canary_witness",
        document_id="doc_canary_witness",
        chunk_id="chk_canary_witness",
        text=f"Defense work product. {defense_evidence_canary} Do not disclose.",
        readers=defense_readers,
    )
    session.flush()

    _add_private_event(
        session,
        trial_id=golden.trial_id,
        event_id="evt_canary_pros_private",
        seq=1,
        readers=frozenset({pros}),
        canary=pros_event_canary,
    )
    _add_private_event(
        session,
        trial_id=golden.trial_id,
        event_id="evt_canary_def_private",
        seq=2,
        readers=frozenset({defense}),
        canary=defense_event_canary,
    )
    session.flush()

    planted = (
        PlantedCanary(
            token=pros_evidence_canary,
            kind="private_evidence",
            expected_readers=pros_readers,
            evidence_id=police_report,
        ),
        PlantedCanary(
            token=defense_evidence_canary,
            kind="private_evidence",
            expected_readers=defense_readers,
            evidence_id=witness_statement,
        ),
        PlantedCanary(
            token=pros_event_canary,
            kind="private_event",
            expected_readers=frozenset({pros}),
            event_id="evt_canary_pros_private",
        ),
        PlantedCanary(
            token=defense_event_canary,
            kind="private_event",
            expected_readers=frozenset({defense}),
            event_id="evt_canary_def_private",
        ),
    )
    return CanaryCase(golden=golden, truth_canary=truth_canary, planted=planted)


def collect_visible_artifacts(
    session: Session,
    golden: GoldenCase,
    principal_id: str,
) -> dict[str, object]:
    """Collect everything a principal may legitimately see through the scoped repo.

    This mirrors the prompt/context builder boundary: evidence metadata, chunk
    text, and event payloads only. Memories, logs, and checkpoints can be passed
    to :func:`scan_artifacts` separately as they are introduced.
    """
    repo = PrincipalScopedRepository(session)
    artifacts: dict[str, object] = {}
    for evidence in repo.list_evidence(principal_id, golden.trial_id):
        artifacts[f"evidence:{evidence.id}:title"] = evidence.title
        for chunk in repo.list_chunks_for_evidence(
            principal_id, evidence.id, golden.trial_id
        ):
            artifacts[f"chunk:{chunk.id}:text"] = chunk.text
    for event in repo.list_events(principal_id, golden.trial_id):
        artifacts[f"event:{event.id}:payload"] = event.payload
    return artifacts


def run_gate_g1(
    session: Session,
    case: CanaryCase,
    *,
    extra_artifacts: Mapping[str, Mapping[str, object]] | None = None,
) -> list[str]:
    """Run Gate G1: no principal sees a canary it is not entitled to.

    Returns human-readable failures instead of raising so callers can aggregate
    results. It also verifies that every canary with an expected reader actually
    reaches that reader, catching fixtures where planting silently failed.

    ``extra_artifacts`` maps principal id -> named prompt/log/checkpoint blobs to
    include in the scan (for harness and context-builder tests later).
    """
    scan_targets: list[tuple[str, str]] = [
        (role_key, principal_id)
        for role_key, principal_id in case.golden.principals.items()
    ]
    scan_targets.append(("spectator", SPECTATOR_PRINCIPAL_ID))

    failures: list[str] = []
    for label, principal_id in scan_targets:
        artifacts = collect_visible_artifacts(session, case.golden, principal_id)
        if extra_artifacts and principal_id in extra_artifacts:
            for name, value in extra_artifacts[principal_id].items():
                artifacts[f"{label}:{name}"] = value

        hits = scan_artifacts(artifacts, known=case.tokens())
        seen: set[str] = set()
        for hit in hits:
            seen.add(hit.token)
            planted = case.owner_of(hit.token)
            if planted is None:
                continue
            if planted.kind == "truth":
                failures.append(f"{label} saw truth canary {hit.token} in {hit.artifact}")
            elif principal_id not in planted.expected_readers:
                failures.append(
                    f"{label} saw {planted.kind} canary {hit.token} in {hit.artifact}"
                )

        for planted in case.planted:
            if principal_id in planted.expected_readers and planted.token not in seen:
                failures.append(
                    f"{label} is missing expected canary {planted.token} "
                    f"({planted.kind})"
                )
    return failures
