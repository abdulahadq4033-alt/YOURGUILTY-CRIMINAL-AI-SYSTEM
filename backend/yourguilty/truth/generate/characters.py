"""Deterministic perception filter and mistake model for beliefs (TRU-009)."""

from __future__ import annotations

import random
from datetime import timedelta

from yourguilty.truth.schemas import BeliefRecord, TrueEvent, TruthCharacterProfile


def event_perceivable_by(character: TruthCharacterProfile, event: TrueEvent) -> bool:
    """Return ``True`` iff *character* acted in, saw, or overlapped *event*."""
    if character.character_id in event.actors:
        return True
    if character.character_id in event.visible_to_witnesses:
        return True
    ev_start = event.t_start
    ev_end = event.t_end if event.t_end is not None else event.t_start
    for interval in character.presence:
        if interval.place_id != event.place_id:
            continue
        if interval.t_start <= ev_end and ev_start <= interval.t_end:
            return True
    return False


def derive_beliefs_with_mistakes(
    characters: tuple[TruthCharacterProfile, ...],
    events: tuple[TrueEvent, ...],
    *,
    seed: int,
    mistake_rate: float = 0.25,
    time_shift_minutes: int = 10,
) -> tuple[BeliefRecord, ...]:
    """Deterministically generate perception-feasible beliefs with seeded mistake tracking.

    Every non-fabricated belief traces strictly to a perceivable event.
    Seeded mistakes record ``relation_to_truth="mistaken"`` with the exact
    ``distortion_note``.
    """
    if not 0.0 <= mistake_rate <= 1.0:
        raise ValueError("mistake_rate must be between 0.0 and 1.0")
    rng = random.Random(seed)
    beliefs: list[BeliefRecord] = []
    counter = 0

    for char in characters:
        for ev in events:
            if not event_perceivable_by(char, ev):
                continue
            counter += 1
            belief_id = f"bel_{char.character_id}_{counter}"
            source = "saw" if char.character_id in ev.visible_to_witnesses or (
                char.character_id in ev.actors
            ) else "heard"

            if char.involvement_level == "culprit" and char.lie_targets:
                beliefs.append(
                    BeliefRecord(
                        belief_id=belief_id,
                        holder_character_id=char.character_id,
                        about_event_ids=(ev.event_id,),
                        content=f"Denies involvement in event at {ev.place_id}.",
                        source=source,
                        confidence="certain",
                        relation_to_truth="fabricated",
                        motive=char.motive or "Conceal involvement.",
                        distortion_note=f"Deliberate fabrication targeting {char.lie_targets[0]}.",
                    )
                )
            elif rng.random() < mistake_rate:
                delta_min = rng.choice([-time_shift_minutes, time_shift_minutes])
                shifted_time = (ev.t_start + timedelta(minutes=delta_min)).strftime("%H:%M UTC")
                true_time = ev.t_start.strftime("%H:%M UTC")
                beliefs.append(
                    BeliefRecord(
                        belief_id=belief_id,
                        holder_character_id=char.character_id,
                        about_event_ids=(ev.event_id,),
                        content=f"Recalls '{ev.action}' occurring around {shifted_time}.",
                        source=source,
                        confidence="fairly",
                        relation_to_truth="mistaken",
                        distortion_note=(
                            f"Time shifted by {delta_min:+d}m "
                            f"(recalled {shifted_time}, true {true_time})."
                        ),
                    )
                )
            else:
                true_time = ev.t_start.strftime("%H:%M UTC")
                beliefs.append(
                    BeliefRecord(
                        belief_id=belief_id,
                        holder_character_id=char.character_id,
                        about_event_ids=(ev.event_id,),
                        content=f"Observed '{ev.action}' at {ev.place_id} around {true_time}.",
                        source=source,
                        confidence="certain",
                        relation_to_truth="accurate",
                    )
                )

    return tuple(beliefs)


__all__ = ["derive_beliefs_with_mistakes", "event_perceivable_by"]
