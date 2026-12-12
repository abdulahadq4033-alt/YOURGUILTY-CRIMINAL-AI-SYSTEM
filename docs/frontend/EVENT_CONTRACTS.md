# Event Contracts (backend → presentation)

Public spectator stream only (INV-13). Transport: WebSocket JSON messages; each has `seq` (monotonic per trial), `type`, `ts`, `payload`. Events are derived from committed `trial_events`.

## Envelope
```json
{ "seq": 142, "trial_id": "trial_x", "type": "courtroom.say", "ts": "2026-12-12T10:00:00Z",
  "payload": { ... } }
```

## Core events
```json
{"type":"phase.changed","payload":{"from":"OPENING_STATEMENTS","to":"PROSECUTION_CASE"}}
{"type":"courtroom.say","payload":{
  "speaker":"prosecutor","text":"The defendant was at the building at 9:30 PM.",
  "emotion":"confident","gesture":"point","citations":[{"evidence_id":"ev_031","locator":{"t_start":92.5,"t_end":107.2}}],
  "channel":"public"}}
{"type":"courtroom.objection","payload":{"by":"defense","ground":"hearsay","target_seq":139}}
{"type":"courtroom.ruling","payload":{"by":"judge","outcome":"sustained","summary":"Hearsay; question stricken."}}
{"type":"evidence.presented","payload":{"evidence_id":"ev_014","title":"Police report","display":"zoom_page","page":4,"admission":"submitted"}}
{"type":"evidence.admitted","payload":{"evidence_id":"ev_014"}}
{"type":"courtroom.testimony","payload":{"speaker":"witness_2","text":"...","emotion":"nervous","reaction_to":139}}
{"type":"jury.votes_revealed","payload":{"votes":[{"juror":"A","vote":"not_guilty"}]}}
{"type":"verdict.delivered","payload":{"verdict":"not_guilty","report_id":"rep_1"}}
{"type":"system.paused","payload":{"reason":"provider_unavailable"}}
```
## Semantic enums (no free-form animation)
`emotion`: neutral, confident, nervous, angry, shocked, sad, smug, confused. `gesture`: none, point, slam, shrug, handsup, lookdown. `camera_hint`: none, focus_speaker, wide, shake. These come from the validated action's `presentation_hints` (enum-validated) or are derived by a deterministic mapper (`PresentationPlanner`) from action type and ruling outcome. Unknown enum values are rejected at validation.

## Consumption
Client store appends by `seq` (idempotent; gaps trigger REST backfill `GET /trials/{id}/events?after=seq`); `PresentationPlanner` converts events into cues; speed control and skipping operate client-side without changing server state. Replay mode uses recorded events.

## Versioning
`schema_version` in the WS handshake; additive changes only within a major version.
