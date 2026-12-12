# Character Knowledge Generation

## Character spec
```python
class CharacterSpec(BaseModel):
    character_id: str; name: str; role: Literal["witness","suspect","victim","officer","other"]
    background: str; personality: PersonalityProfile        # fixed per case
    honesty: HonestyProfile                                  # style + target beliefs (see WITNESS_AGENT)
    relationships: list[Relation]; presence: list[PresenceInterval]   # where/when they were (truth-side)
```
Public profile (visible to agents/UI): name, role, appearance, general background. Hidden: presence intervals, motives, true involvement.

## Perception filter
For each event E and character C: `perceives(E,C)` determined by presence intervals, line-of-sight rules per place, and sense (saw/heard). Deterministic rule engine; LLM only drafts wording of beliefs for events already allowed. Mistakes: apply a *mistake model* (swap time by ± δ, misidentify clothing/person with similarity, misremember order) chosen by seed — recorded as `relation_to_truth=mistaken` with the exact distortion.

## Witness memory
Beliefs → `KnowledgeSheet`: items + honesty profile + background + prior statements (e.g., police statement text generated from beliefs). Prior statements are also published as evidence documents (consistency with sheet is validated: statement claims ⊆ belief set ∪ allowed fabrications).

## Suspect memory
`SuspectKnowledge`: own actions (accurate), motives, concealments (what it will hide), reaction triggers (evidence items that change behavior), involvement level. The suspect never receives other characters' sheets or the truth object.

## Knowledge boundary artifacts
Each sheet has a manifest of allowed fact IDs and entity IDs used by the Boundary Checker (deterministic matching first). Deceptive statements are allowed only for `lie_targets`.

## Initial authorized information (distribution)
`initial_distribution.json` maps principals → evidence IDs, sheets, background briefs. Includes: which evidence is prosecution-private, defense-private, judge-only, or shared at start.
