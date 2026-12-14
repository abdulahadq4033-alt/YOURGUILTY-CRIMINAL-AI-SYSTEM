"""Typed, prefixed domain identifiers (I/O-free)."""

from __future__ import annotations

import re
import secrets
import time
from typing import Annotated

from pydantic import AfterValidator

ID_PREFIXES: dict[str, str] = {
    "case": "case_",
    "evidence": "ev_",
    "evidence_version": "evv_",
    "document": "doc_",
    "chunk": "chk_",
    "claim": "clm_",
    "event": "evt_",
    "job": "job_",
    "trial": "trial_",
    "turn": "turn_",
    "action": "act_",
    "principal": "prin_",
    "agent": "agt_",
    "character": "char_",
    "submission": "sub_",
    "ruling": "rul_",
    "observation": "obs_",
    "verdict": "vrd_",
    "report": "rep_",
}

_BODY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")


def make_id(prefix: str) -> str:
    """Generate a time-ordered unique identifier with the given prefix."""
    if not prefix.endswith("_"):
        raise ValueError(f"ID prefix must end with '_': {prefix!r}")
    ts_ms = time.time_ns() // 1_000_000
    rand_hex = secrets.token_hex(8)
    return f"{prefix}{ts_ms:012x}{rand_hex}"


def _prefixed_validator(prefix: str):
    """Build a Pydantic validator ensuring an ID begins with the expected prefix."""

    def _validate(value: str) -> str:
        if not isinstance(value, str) or not value.startswith(prefix):
            raise ValueError(f"Identifier must start with {prefix!r}")
        suffix = value[len(prefix) :]
        if not _BODY_RE.match(suffix):
            raise ValueError(f"Identifier body after {prefix!r} is invalid: {suffix!r}")
        return value

    return AfterValidator(_validate)


CaseId = Annotated[str, _prefixed_validator("case_")]
EvidenceId = Annotated[str, _prefixed_validator("ev_")]
EvidenceVersionId = Annotated[str, _prefixed_validator("evv_")]
DocumentId = Annotated[str, _prefixed_validator("doc_")]
ChunkId = Annotated[str, _prefixed_validator("chk_")]
ClaimId = Annotated[str, _prefixed_validator("clm_")]
EventId = Annotated[str, _prefixed_validator("evt_")]
TrialId = Annotated[str, _prefixed_validator("trial_")]
TurnId = Annotated[str, _prefixed_validator("turn_")]
ActionId = Annotated[str, _prefixed_validator("act_")]
PrincipalId = Annotated[str, _prefixed_validator("prin_")]
AgentId = Annotated[str, _prefixed_validator("agt_")]
CharacterId = Annotated[str, _prefixed_validator("char_")]
SubmissionId = Annotated[str, _prefixed_validator("sub_")]
RulingId = Annotated[str, _prefixed_validator("rul_")]
ObservationId = Annotated[str, _prefixed_validator("obs_")]
VerdictId = Annotated[str, _prefixed_validator("vrd_")]
ReportId = Annotated[str, _prefixed_validator("rep_")]
