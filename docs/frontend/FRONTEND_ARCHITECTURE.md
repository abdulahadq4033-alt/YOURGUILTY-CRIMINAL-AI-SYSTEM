# Frontend Architecture

React + TypeScript + Vite + Tailwind; Framer Motion for UI (not courtroom) animation; Playwright for E2E. Status of each: PROPOSED. The courtroom renderer is separate (COURTROOM_PRESENTATION.md).

## Screens
| Screen | Purpose | Data |
|---|---|---|
| Dashboard | list cases/trials, statuses | REST |
| Case creation | choose/generate case (parameters, seed) | REST + job status |
| Case management | case brief, characters (public profile), config | REST |
| Evidence upload / viewer | upload (POST_MVP user cases), view PDFs/images/media with locator jump and derived observations marked | REST + file streaming (authorized) |
| Agent status | who is active, last action, budgets | WS |
| Trial transcript | on-the-record events, citations clickable to viewer | WS + REST history |
| Courtroom spectator view | renderer + dialogue + evidence display | WS presentation events |
| Trial controls | start/pause/resume/speed/step, cancel | REST + WS |
| Verdict report | verdict, findings, admitted evidence, jury votes, replay | REST |

## State
Event store (client) keyed by `seq`; reducers build transcript/courtroom state; replay = feed stored events. Server is authoritative; the client never computes legality.

## Layering
`api/` client (generated from OpenAPI) · `ws/` client with resume (`last_seq`) · `store/` · `features/*` · `courtroom/` (renderer adapter) · `components/`.

## Security
Frontend never holds provider keys; stream is the spectator view (policy INV-13); evidence file URLs are short-lived signed URLs after server authorization.
