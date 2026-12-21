"""Fact-grounded evidence renderer with metadata-only origin tracking (TRU-011)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from yourguilty.truth.schemas import TrueEvent

FLAVOR_WHITELIST: frozenset[str] = frozenset(
    {
        "header",
        "signature_line",
        "formatting",
    }
)


class RenderedSentence(BaseModel):
    """Single rendered sentence mapped to either a fact ID or whitelisted flavor tag."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    kind: Literal["fact", "flavor"]
    fact_id: str | None = None
    flavor_tag: str | None = None


class RenderedArtifact(BaseModel):
    """Rendered evidence text with origin event IDs stored strictly in metadata."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    source_type: str
    title: str
    rendered_text: str
    sentences: tuple[RenderedSentence, ...]
    origin_event_ids: tuple[str, ...]


def render_evidence_from_facts(
    *,
    evidence_id: str,
    source_type: str,
    title: str,
    events: Sequence[TrueEvent],
    flavor_header: str | None = None,
    flavor_footer: str | None = None,
) -> RenderedArtifact:
    """Render an evidence document strictly from ``TrueEvent`` facts + flavor whitelist.

    Origin event IDs are stored on ``RenderedArtifact.origin_event_ids`` metadata
    only — never embedded inside ``rendered_text``.
    """
    if not events:
        raise ValueError("render_evidence_from_facts requires at least one TrueEvent")

    sentences: list[RenderedSentence] = []
    if flavor_header is not None:
        sentences.append(
            RenderedSentence(text=flavor_header, kind="flavor", flavor_tag="header")
        )
    else:
        sentences.append(
            RenderedSentence(text=f"# {title} ({source_type})", kind="flavor", flavor_tag="header")
        )

    for ev in events:
        ts = ev.t_start.strftime("%Y-%m-%d %H:%M UTC")
        actors = ", ".join(ev.actors) if ev.actors else "unknown"
        sentences.append(
            RenderedSentence(
                text=f"At {ts} in {ev.place_id}, {actors}: {ev.action}",
                kind="fact",
                fact_id=ev.event_id,
            )
        )

    if flavor_footer is not None:
        sentences.append(
            RenderedSentence(text=flavor_footer, kind="flavor", flavor_tag="signature_line")
        )

    rendered_text = "\n".join(s.text for s in sentences) + "\n"
    origin_ids = tuple(ev.event_id for ev in events)
    for ev_id in origin_ids:
        assert ev_id not in rendered_text, "Origin event ID must never leak into rendered text"

    return RenderedArtifact(
        evidence_id=evidence_id,
        source_type=source_type,
        title=title,
        rendered_text=rendered_text,
        sentences=tuple(sentences),
        origin_event_ids=origin_ids,
    )


__all__ = [
    "FLAVOR_WHITELIST",
    "RenderedArtifact",
    "RenderedSentence",
    "render_evidence_from_facts",
]
