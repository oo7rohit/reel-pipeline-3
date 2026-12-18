# Planner Checklist (`/reel-pipeline-3 plan`)

Read `$SKILL/references/creator-references.md` (write `pipeline/REFERENCE_MAP.md`; plan `stock` nodes for real footage), `$SKILL/references/lessons.md`, `$SKILL/references/planning.md`, `$SKILL/references/motion-craft.md`, and `$SKILL/references/graph.md`.

Inputs: `scripts/script.txt`, `assets/vo/beats.json`, `pipeline/DISCOVERY.md`, locked style frame (`reports/style_frames/`), and `shared/style_tokens.json`.

**Plan A: scenes first (stop for the creator).**

- A1. List every scene (each distinct set piece, object or camera world in the picked pictures) in `pipeline/SCENES.md`: `S01…`, beats, time, one-line picture, voice word, what must read on mute.
- A2. Render ONE real final-fidelity `1080×1920` proof frame per scene (the key-word moment, mid-action; two frames for a morph) into `pipeline/scene_frames/<scene>.png`, in the actual world with the real set-piece size and light. No mock-ups or placeholders.
- A3. Build one numbered board (`pipe3 board`), state any weakness you can see, then **STOP**. The creator answers per scene: approve / change / drop / re-concept.
- A4. Copy approved frames to `pipeline/approved_frames/<scene>.png`, record verdicts in `SCENES.md`. Re-concept rejected scenes from the viewer's question, re-render and show again. Do not go on to Plan B until every scene is approved or dropped.

**Plan B: graph and prompts.**

1. Group beats into 3–5 continuous **Acts** sharing `setup.world` (`ReelStage`, materials, camera poses, reusable hero components).
2. Write `pipeline/PLAN.md` from `$SKILL/templates/PLAN.md`.
3. Update `pipeline/graph.yaml` from `$SKILL/templates/graph.patterns.yaml` (one owner per file; `claude-code` route for 3D/world/hero acts/assembly).
4. Write `pipeline/film_rules.md` from `$SKILL/templates/film_rules.md` matching the locked style pack and claim limits.
5. Write `pipeline/interfaces.md` from `$SKILL/templates/interfaces.md` with exact signatures for `world/`, `lib/`, and `ActNN` + `ActNN.events.ts`.
5b. Each act prompt lists the approved frames of its scenes under `Required External Context` and says "match this frame". Add the `scenes.approve` gate to `graph.yaml` (every act `needs` it).
6. Run `pipe3 frames <id>` for every node with beats and paste the word-frame tables directly into `nodes/<id>/prompt.md` (along with `film_rules.md` in full and verbatim interfaces).
7. Write `nodes/INDEX.md` from `$SKILL/templates/INDEX.md`.
8. Run `pipe3 validate`, `pipe3 shot-config` + `pipe3 kit` (if Blender), and `rp3 status`. Check prompts for zero broken internal pointers.
   - Character on: follow `$SKILL/references/character.md` §4 before validating. Off: delete the character sections from `PLAN.md` and `film_rules.md`.
9. **Stop** and present the plan summary and creator tasks. Build nothing without approval.
