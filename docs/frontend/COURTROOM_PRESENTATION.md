# Courtroom Presentation

AI agents emit **semantic events**, never animation code. A presentation layer maps events to scenes (EVENT_CONTRACTS.md).

## Requirements
Pixel-art characters; dialogue with typewriter text; sprite animation (idle/talk/emotes); objection sequences; camera movement; audio; scene transitions; web deployment; React integration; manageable complexity.

## Renderer comparison (decision **PENDING**, ADR-012)
| Criterion | Godot 4 (web export) | React + PixiJS | React + Canvas/CSS |
|---|---|---|---|
| Pixel sprites/animation | built-in AnimatedSprite, tilesets | sprite sheets + ticker | CSS steps / canvas drawImage |
| Dialogue | Dialogic plugin (UNDER EVALUATION) or custom | custom React overlay | custom React overlay |
| Objection sequence/camera | AnimationPlayer, Camera2D | tweens (GSAP/own) | CSS transforms/keyframes |
| Audio | built-in | Howler.js | Howler.js |
| Web deployment | export to WASM; larger bundle, threading/header constraints (`UNVERIFIED` current requirements) | native web | native web |
| React integration | JS bridge/iframe + message passing | direct component | direct component |
| Dev complexity | second toolchain (GDScript), asset pipeline | moderate | lowest to start |
| Ceiling for polish | highest | high | limited for complex scenes |
| Risk | integration/bridge + deployment size | engine code maintenance | scaling effects/perf |

**Recommendation (not a decision):** prototype with **React + PixiJS** (one toolchain, direct event binding, good sprite/camera support), keeping a `CourtroomRenderer` interface so Godot can replace it if polish needs outgrow Pixi. Choose Godot only if the team wants its editor/animation tooling and accepts the bridge and bundle trade-offs. Evaluation spike: TASK-CRT-001 builds the same 20-second scene (talk, objection, evidence reveal, camera shake) in the top candidates and records effort/performance.

## Scene model
`Scene{background, characters[position, sprite, expression, state], camera, overlays}`; `PresentationPlanner` converts events to `Cue[]` (say, emote, camera, sfx, music, showEvidence, transition) with durations; renderer executes cues; user speed control scales durations; skippable.

## Asset pipeline
Pixel Studio (OPTIONAL) for authoring; sprite sheets with JSON atlas; naming `char_<id>/<expression>_<anim>.png`; licenses tracked in `assets/LICENSES.md`.
