# WebSocket Events

Endpoint: `GET /ws/trials/{id}?after_seq=N` (design). Server → client only (spectator). Client messages: `{"type":"ack","seq":N}`, `{"type":"speed","value":1.0}` (presentation hint, no server effect), `{"type":"ping"}`.

Handshake: server sends `{"type":"hello","schema_version":"1.0","head_seq":N}`; if `after_seq < head_seq`, it first replays missed events in order, then streams live.

Event types: `phase.changed`, `courtroom.say`, `courtroom.testimony`, `courtroom.objection`, `courtroom.ruling`, `evidence.presented`, `evidence.admitted`, `evidence.excluded`, `claim.flagged` (public ledger items only), `jury.votes_revealed`, `jury.deliberation`, `verdict.delivered`, `system.paused|resumed|error`, `agent.status`. Payload schemas: frontend/EVENT_CONTRACTS.md.

Guarantees: at-least-once delivery with monotonic `seq`; clients dedupe by `seq`; no private-channel events; heartbeat every 15 s (configurable); backpressure: server drops to REST backfill if the client falls behind.
