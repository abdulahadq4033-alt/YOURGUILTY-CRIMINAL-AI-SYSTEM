"""Witness/suspect knowledge sheets and honesty-profile statement checks (TRU-010)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import BaseModel, ConfigDict

from yourguilty.truth.publish import build_knowledge_sheets
from yourguilty.truth.schemas import PublishedKnowledgeSheet, TruthCharacterProfile, TruthPackage


class PriorStatement(BaseModel):
    """Rendered prior statement linked to the beliefs/lie_targets that authorize it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    character_id: str
    statement_text: str
    belief_ids: tuple[str, ...]
    lies_used: tuple[str, ...] = ()


class HonestyProfile(BaseModel):
    """Controls permitted deception scope for one witness or suspect."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    character_id: str
    tendency: str = "honest"
    lie_targets: tuple[str, ...] = ()


def build_honesty_profiles(
    characters: Sequence[TruthCharacterProfile],
) -> tuple[HonestyProfile, ...]:
    """Derive honesty profiles strictly from character involvement and ``lie_targets``."""
    profiles: list[HonestyProfile] = []
    for char in characters:
        tendency = "evasive" if char.lie_targets else "honest"
        profiles.append(
            HonestyProfile(
                character_id=char.character_id,
                tendency=tendency,
                lie_targets=char.lie_targets,
            )
        )
    return tuple(profiles)


def check_statement_consistency(
    statement: PriorStatement,
    *,
    allowed_belief_ids: set[str],
    allowed_lie_targets: set[str],
) -> tuple[str, ...]:
    """Return error messages if a statement exceeds allowed beliefs or ``lie_targets``."""
    errors: list[str] = []
    for bid in statement.belief_ids:
        if bid not in allowed_belief_ids:
            errors.append(
                f"Statement by '{statement.character_id}' cites unknown/unowned belief '{bid}'."
            )
    for target in statement.lies_used:
        if target not in allowed_lie_targets:
            errors.append(
                f"Statement by '{statement.character_id}' lies about disallowed target '{target}'."
            )
    return tuple(errors)


def generate_knowledge_and_statements(
    package: TruthPackage,
    principal_by_character: Mapping[str, str],
) -> tuple[tuple[PublishedKnowledgeSheet, ...], tuple[PriorStatement, ...]]:
    """Build stripped Knowledge Sheets and consistent prior statements from beliefs."""
    sheets = build_knowledge_sheets(package, principal_by_character)
    chars_by_id = {c.character_id: c for c in package.characters}
    beliefs_by_char: dict[str, list[tuple[str, str, str]]] = {}
    for belief in package.belief_records:
        beliefs_by_char.setdefault(belief.holder_character_id, []).append(
            (belief.belief_id, belief.content, belief.relation_to_truth)
        )

    statements: list[PriorStatement] = []
    for char_id in sorted(principal_by_character):
        char = chars_by_id.get(char_id)
        if char is None:
            continue
        entries = beliefs_by_char.get(char_id, [])
        lines = [f"# Prior Statement — {char.name}", ""]
        used_beliefs: list[str] = []
        used_lies: list[str] = []
        for bid, content, rel in entries:
            used_beliefs.append(bid)
            lines.append(f"- {content}")
            if rel == "fabricated" and char.lie_targets:
                used_lies.append(char.lie_targets[0])

        stmt = PriorStatement(
            character_id=char_id,
            statement_text="\n".join(lines).strip() + "\n",
            belief_ids=tuple(used_beliefs),
            lies_used=tuple(sorted(set(used_lies))),
        )
        errs = check_statement_consistency(
            stmt,
            allowed_belief_ids={b[0] for b in entries},
            allowed_lie_targets=set(char.lie_targets),
        )
        if errs:
            raise ValueError("; ".join(errs))
        statements.append(stmt)

    return sheets, tuple(statements)


__all__ = [
    "HonestyProfile",
    "PriorStatement",
    "build_honesty_profiles",
    "check_statement_consistency",
    "generate_knowledge_and_statements",
]
