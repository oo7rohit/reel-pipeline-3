---
name: reel-pipeline-3
description: >
  Produce high-retention 9:16 explainer Reels in the style of speedy_devv and charles.zhengg:
  kinetic UI, physical 3D worlds, continuous camera journeys, event-synced sound, and hybrid node
  execution. Triggers on reel-pipeline-3, starting a reel (start), brainstorming pictures (discover),
  rendering style frames (style), planning acts/nodes (plan), building/reviewing/inspecting a node
  (work, review, inspect), status, revise, or learn.
---

# Reel pipeline 3

Build cinema-grade 9:16 explainers (60–90 s) by **discovering inventive pictures first, locking a rendered style frame before building, staging acts inside a continuous atmospheric world, animating with physics and secondary mechanics, and binding sound to exported motion events**.

The creator keeps full control over execution route (Claude Code, external chat via `rp3 pack`/`apply`, or Blender/AI tools) and approvals. Nothing runs without the creator starting it.

`$SKILL` resolves dynamically from the installed skill directory (`~/.gemini/config/skills/reel-pipeline-3` or `skills/reel-pipeline-3`).
- `pipe3` (`$SKILL/bin/pipe3`): `init`, `beats`, `frames`, `validate`, `status`, `next`, `queue`, `set`, `check`, `deliver`, `approve`, `reset`, `inspect`, `events`, `board`, `mix`, `kit`, `shot-config`, `conform`, `dot`, `log`, `assets` (search/fetch CC0 models, HDRIs, PBR surfaces), `lib` (reuse components and assets across reels).
- `rp3` (`$SKILL/bin/rp3`): `status`, `pack`, `apply`, `sync`.
- `shot` (`$SKILL/scripts/shot`): Blender 5 harness (creator runs it; API in `references/harness-api.md`).
- **Linux / Claude Code cloud sessions:** read `LINUX.md` first. Once the reel has a plan, run `scripts/setup_linux.sh --reel <reel-dir>`. Blender, DaVinci Resolve and the Instagram stats stay on the creator's Mac.

## Core Principles

1. **Discover before committing (`directing.md`).** Brainstorm surprising physical/analogous/impossible pictures in a fresh context *before* choosing tools or layout. Pick on **mute-test clarity**, **screenshot surprise**, and **motion spectacle**.
2. **Copy what the creator references (`creator-references.md`).** Reference videos are a spec: every named mechanic maps to a node and appears on screen, or the creator is told why not. Use real footage and photos for proof moments, not only drawings.
3. **Lock the look on pixels (`styles/README.md`).** Never default to a hardcoded dark wireframe template. Render 2–3 contrasting **style frames** in code before building all acts, and validate beat progression on a **key-frame board** (plus a rough **animatic** when meaning lives in motion).
4. **Full-bleed world + UI-safe core (`motion-craft.md`).** Fill 100% of `1080×1920` with a soft gradient ground, fog, and light (no hard horizon lines or dark bands) so the bottom third is never a dead black slab. Keep the background sparse and calm (a few faint shafts, a few small embers or bokeh) so the hero is the only strong focal point. Keep focal text, labels, and hero faces inside the UI-safe core (`x 80–940, y 240–1260`; captions at `y 1290–1470`).
5. **Physical weight and continuous motion (`kit/remotion/`).** Every beat has a visible event on its key word, powered by springs, anticipation, slam-and-recoil, staggered part flight, `Stage` lighting, `Shutter` motion blur, and `Camera` movement. Motion serves one focal point per beat: a calm, uncluttered stage is correct, and busy backgrounds are not added to make a scene look "active".
6. **Event-synced sound (`audio-craft.md`).** Scenes export `EVENTS[]` from their exact animation constants. Sound binds to contact frames using real foley samples first and musical-key `designed.py` synthesis second.
8. **The creator approves every scene's picture before it is built (`planning.md` §2a).** Each distinct scene (every new set piece, object or camera world in the beat-by-beat pictures) gets one real, final-fidelity proof frame during `plan`, shown to the creator on a numbered board. Only approved scenes get nodes. A rejected scene is re-concepted from the viewer's question, not patched. A picture that was only described in words (`DISCOVERY.md`) has not been approved. A builder never decides a scene's look.
7. **Automate hygiene; review craft (`reviewing.md`).** `pipe3 check` and `pipe3 inspect` verify contracts, frame counts, flicker, and safe zones. Human/agent reviews judge **mute comprehension, one clear focal point, and fidelity to the approved style frame**. There is no motion-density score: never add background movement to satisfy a metric. **Each node gets exactly one review**; the pass that answers it marks the node done. Later tweaks come from the creator directly, never from another review.
9. **Reuse and real assets before primitives (`assets-and-reuse.md`).** Before anyone builds a set piece, search what earlier reels built (`pipe3 lib search`) and CC0 models, HDRIs and scanned surfaces (`pipe3 assets search`). Build in code only what does not exist: abstract systems, cutaways, UI. Register components another reel could use, and record what each cut used at delivery.

## Optional: Channel Character

**Off unless the creator asks** ("with the character"). A code-drawn presenter shown full screen for about a second, only when a line has no better picture than someone saying it: at most 3 moments, about 5 % of runtime. When it is on, read `references/character.md` before `discover`, `plan`, and building or reviewing any act with a moment.

## The Node Folder

```
nodes/<id>/
  prompt.md           self-contained node brief
  image_prompt.md     optional AI start-image reference prompt
  start_image.png     creator-supplied reference image
  standin_prompt.md   optional placeholder brief for human-tool nodes
  worked_1.md         concise build summary (files, events, tested checks)
  review_1.md         the node's only review: verdict + numbered fixes (R1…)
  worked_2.md         fix pass answering review_1 → node is done (no second review)
  worked_3.md …       later creator-requested fixes; the node stays done
  stills/             extracted frames, temporal strips, safe-zone overlays
```

## Modes

Take the mode from the command or request (`/reel-pipeline-3 start`, `discover`, `style`, `plan`, `work <id>`, `inspect <id>`, `review <id>`, `status`, `revise <what>`, `learn`). If unclear, run `rp3 status` and ask.

### `start <dir>`: intake and word-exact timing
1. Set up the folder (default `productions/<slug>`): `pipe3 init <dir> --title "<title>"`.
2. Copy script to `scripts/script.txt` and voiceover to `assets/vo/vo_source.<ext>`, then `pipe3 check script` and `pipe3 check vo`.
3. Run `pipeline/prompts/timing.md` (`pipe3 beats --list` → `pipeline/beat_map.yaml` → `pipe3 beats`). Flag runtime over 90 s and check the script against `references/lessons.md` §1–2 (plain surprising first line, one object through the reel, mid re-hook, callback ending, no recap) before discovery.

### `discover`: picture ideation and hook lock
Read `references/directing.md` and `references/lessons.md`. Read `references/creator-references.md`. Run `pipeline/prompts/discover.md` (fresh-context picture brainstorm + clarity/surprise/spectacle picker), select 2–3 distinct candidate visual styles from `styles/`, write `pipeline/DISCOVERY.md`, and **stop** with a clear recommendation for the creator to pick the concept and style candidates.

### `style`: rendered style frames before planning
Read the chosen packs in `styles/` and `references/motion-craft.md`. Scaffold minimal `remotion/` + `$SKILL/kit/remotion/` and render 2–3 contrasting `1080×1920` style frames of the hero/hook beat (plus 270×480 phone thumbnails) into `reports/style_frames/`, assemble a comparison sheet via `pipe3 board`, and **stop** for the creator to lock the look.

### `plan`: scene frames first, then the world-first act graph and prompts
Follow `references/planning.md` and `references/creator-references.md` (`pipeline/prompts/plan.md`; write `pipeline/REFERENCE_MAP.md`). Plan runs in **two stops**:

**Plan A: scene proof frames (creator approves every scene).** List every scene from the picked pictures in `pipeline/SCENES.md` (scene number, beats, time, the one picture, what must read on mute, and its source: a library component, a fetched CC0 asset, or new; see `assets-and-reuse.md` §1). Render **one real, final-fidelity `1080×1920` proof frame per scene** (the key-word moment, mid-action; two frames for a morph or match-cut) into `pipeline/scene_frames/<scene>.png`, using the locked style and the real world/kit code, and assemble a numbered board (`pipe3 board`). **Stop.** The creator answers per scene: approve / change / drop / re-concept. Copy each approved frame to `pipeline/approved_frames/<scene>.png` and record the verdict in `SCENES.md`. A rejected scene is re-concepted from the viewer's question and re-shown; it is never patched into a different-but-similar frame, and it never moves forward unapproved. See `planning.md` §2a.

**Plan B: graph and prompts (only after every scene is approved or dropped).** Group beats into cohesive **Acts** sharing `setup.world` (`Stage`, materials, camera spine, shared props), write `pipeline/PLAN.md` (with the Scene Frames table), `pipeline/graph.yaml`, `pipeline/film_rules.md`, `pipeline/interfaces.md`, `nodes/INDEX.md`, and self-contained `nodes/<id>/prompt.md` files that list the approved frames of their scenes under `Required External Context`. Run `pipe3 validate` and `rp3 status`. **Stop** and present the act/node plan and creator tasks. Build nothing without approval.

### `work <id>`: build one node
Run only when requested for `<id>`.
1. Read `nodes/<id>/prompt.md` and verify `Required External Context` files exist (`start_image.png` may be skipped if creator says so). **Every scene in this node must have its approved frame in `pipeline/approved_frames/`; if one is missing, STOP and tell the creator (do not build from the text description).** Build to match the approved frame (composition, camera, scale of set pieces against the background, materials). Then pick the pass:
   - **First pass** (no `worked_1.md`): build from the prompt.
   - **Fix pass** (`review_1.md` is REVISE/BLOCKED and has no answering worked file): resolve every numbered item. This pass marks the node **done**; it is not reviewed again.
   - **Creator fix** (node already done, creator asks for a change, often in a new session): do exactly what the creator asked, keeping what the review listed under `Keep`. The node stays done. Don't widen the scope or re-review.
2. Build only `<id>`'s deliverables in `graph.yaml` using the `kit/` motion & world primitives (and `kit/assets` for fetched models, HDRIs and surfaces) and exporting `EVENTS[]`.
3. Render, then run `pipe3 check <id>`, `pipe3 inspect <id>`. Read the extracted stills and temporal strip; fix clutter, off-beat timing, or a missing focal point; re-render. A fix pass or creator fix must still leave `pipe3 check` with zero FAILs.
4. Write concise `nodes/<id>/worked_<N>.md` from `templates/node/worked.md`, naming what it answers (`review_1.md` or the creator's request), and run `rp3 sync`. Never review your own work.

### `inspect <id>`
- `pipe3 inspect <id>`: extracts first/last/key-word frames, a 30-frame fastest-second temporal strip, a 270×480 phone thumbnail, and a UI safe-zone overlay, plus measures flicker and dead-void %.

### `review <id>`: the node's one visual and craft review
Each node is reviewed **once**. If `nodes/<id>/review_1.md` (or any `review_N.md`) already exists, don't review again: say the node had its review and is done (or waits on its fix pass), and that the creator can ask for specific fixes with `work <id>`.

Otherwise read `references/reviewing.md`. Run `pipe3 check <id>` and `pipe3 inspect <id>` first. Look at the stills and temporal strip, run a captionless mute-test check, compare against the locked style frame, and write `nodes/<id>/review_1.md` (plus `rp3 sync`). Because there is no second round, list every fix the node needs now, in priority order. If this session wrote `<id>`'s files, recommend a fresh session or `reel-reviewer`.

### `status` / `revise <what>` / `learn`
- `status`: `rp3 status`: node table, verdicts, runnable nodes, and creator tasks.
- `revise <what>`: update `graph.yaml`, `film_rules.md`, or `interfaces.md`, prepend `> Plan change (<date>): <what changed>` to affected `prompt.md` files, and `pipe3 validate`.
- `learn`: after shipping, ask the creator to run (or allow you to run) `ig-stats`, then read `analytics/ig_latest.csv`; once the reel's numbers are in, update `references/lessons.md` with creator approval: add it to the evidence table only if it performed well (state its views), and drop any pattern a well-performing reel contradicts. Never add lessons from reels that did not perform. and register the reel's reusable components (`pipe3 lib register`, `assets-and-reuse.md` §4).

## Rules

- **No scene is built without an approved frame.** A scene's frame is approved by the creator, in the plan phase, on a real render. Descriptions in `DISCOVERY.md` are not approvals. Speed or "necessary fixes only" instructions never mean accepting a hero set piece the builder itself reports as weak: surface it to the creator instead.
- **Never start node execution autonomously.** Only build or review a node when the creator explicitly asks for that node.
- **Every prompt stands alone.** External chats see only `prompt.md` and `Required External Context`: paste exact frame numbers from `pipe3 frames`, full `film_rules.md`, and verbatim signatures from `interfaces.md`.
- **One owner per file.** Each node edits only its listed `outputs` in `graph.yaml`.
- **Done means visual + measured proof.** A PASS requires passing `pipe3 check`, inspected stills and temporal strips, and mute verification.
- **One review, then done.** A node is done when `review_1` is PASS, or when the worked pass answering its REVISE/BLOCKED items lands. `rp3` refuses a second review. Creator-requested fixes after that stay done and need no review.
- **Never fabricate.** Real objects, dates, stats, and sources require verified provenance; mark missing data `[[SOURCE NEEDED]]`. No watermarks or paid API assumptions.
- **Don't hardcode models or effort.** Leave model selection to the creator.

## Reference Index

| Path | When to read |
|---|---|
| `references/creator-analysis.md` | `discover`, `style`, `plan`, `review`: `@speedy_devv` & `@charles.zhengg` craft breakdown |
| `references/creator-references.md` | `start`, `discover`, `style`, `plan`, `review`: copy creator-supplied reference mechanics literally; use real footage where it beats a drawing |
| `references/character.md` | **Only if the creator turned the character on:** when to use it, budget, staging, build code, checks |
| `references/directing.md` | `discover` and `plan`: brainstorm, picker, hooks, acts, key-frame board/animatic, optional presenter compositing |
| `references/motion-craft.md` | `style`, `plan`, `work`: springs, 3D mechanics, cameras, typography, framing |
| `references/planning.md` | `plan`: tool routing, `setup.world`, interfaces, self-contained prompt authoring |
| `references/audio-craft.md` | `plan`, `work` (`sound`, `assembly`): foley catalog, `designed.py`, `EVENTS[]`, `-14 LUFS` mix |
| `references/reviewing.md` | `review`, `assembly`: automated hygiene vs creative review, mute test, look-bar |
| `references/graph.md` | `plan`, `revise`: `graph.yaml` format, output checks, `pipe3` / `rp3` commands |
| `references/harness-api.md` | `plan` / `work` (Blender only): Blender 5 shot-script API |
| `references/lessons.md` | `discover`, `plan`, `review`: what the two reels that worked (Broken Glass 230k, Absolute Hot 56k) have in common |
| `styles/README.md` | `discover`, `style`: picking and locking visual style packs |
| `references/assets-and-reuse.md` | `plan`, `work`, `learn`: reuse earlier reels' components (`pipe3 lib`), fetch CC0 models/HDRIs/surfaces (`pipe3 assets`), load them with `kit/assets` |
