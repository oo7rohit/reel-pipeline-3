# Planner Checklist (`/reel-pipeline-3 plan`)

Read `$SKILL/references/creator-references.md` (write `pipeline/REFERENCE_MAP.md`; plan `stock` nodes for real footage), `$SKILL/references/lessons.md`, `$SKILL/references/planning.md`, `$SKILL/references/motion-craft.md`, and `$SKILL/references/graph.md`.

Inputs: `scripts/script.txt`, `assets/vo/beats.json`, `pipeline/DISCOVERY.md`, locked style frame (`reports/style_frames/`), and `shared/style_tokens.json`.

1. Group beats into 3–5 continuous **Acts** sharing `setup.world` (`ReelStage`, materials, camera poses, reusable hero components).
2. Write `pipeline/PLAN.md` from `$SKILL/templates/PLAN.md`.
3. Update `pipeline/graph.yaml` from `$SKILL/templates/graph.patterns.yaml` (one owner per file; `claude-code` route for 3D/world/hero acts/assembly).
4. Write `pipeline/film_rules.md` from `$SKILL/templates/film_rules.md` matching the locked style pack and claim limits.
5. Write `pipeline/interfaces.md` from `$SKILL/templates/interfaces.md` with exact signatures for `world/`, `lib/`, and `ActNN` + `ActNN.events.ts`.
6. Run `pipe3 frames <id>` for every node with beats and paste the word-frame tables directly into `nodes/<id>/prompt.md` (along with `film_rules.md` in full and verbatim interfaces).
7. Write `nodes/INDEX.md` from `$SKILL/templates/INDEX.md`.
8. Run `pipe3 validate`, `pipe3 shot-config` + `pipe3 kit` (if Blender), and `rp3 status`. Check prompts for zero broken internal pointers.
   - Character on: follow `$SKILL/references/character.md` §4 before validating. Off: delete the character sections from `PLAN.md` and `film_rules.md`.
9. **Stop** and present the plan summary and creator tasks. Build nothing without approval.
