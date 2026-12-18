# Planning a Reel (`plan`)

The planner translates `pipeline/DISCOVERY.md` and the locked style frame (`reports/style_frames/`) into a cohesive production graph (`pipeline/graph.yaml`), shared contracts (`pipeline/film_rules.md`, `pipeline/interfaces.md`), and self-contained node prompts (`nodes/<id>/prompt.md`).

Read `references/lessons.md` first. The planner **only plans**—it writes plan files, validates `graph.yaml`, and stops.

## 1. Tool Selection (Unified Composition First)

Prefer fewer, deeper components inside a shared Remotion project over hopping across disconnected tools:

| Picture Need | Tool (`kind`) | Route | Why |
|---|---|---|---|
| Tactile UI, kinetic hooks, layered 2D explainers, parallax plates, photo/footage treatments, master cut | `remotion` | `claude-code` (hero/dense) or `either` (self-contained cards/overlays) | Fast iteration, spring physics, `<CameraHtml>`/`<Camera>` (`Camera2D`), `TactileUI`, direct `EVENTS[]` export |
| Interactive charts, counts, maps, comparisons | `dataviz` (`remotion` + d3) | `either` or `claude-code` | Exact sourced data bound to VO frames |
| 3D worlds, cutaways, micro/macro cameras, particle systems, procedural hardware, shaders | `threejs` (`remotion` + `@remotion/three` + `Stage` + `motion/`) | `claude-code` | Frame-exact sync, `Shutter` blur, HDR bloom, zero human Blender bottleneck |
| Real-world objects the viewer recognises (furniture, tools, vehicles, rooms, food), real surfaces (wood, metal, concrete), photographic light | `threejs` + `kit/assets` (`<Model>`, `<PbrMaterial>`, `<Stage hdri>`) from `pipe3 lib use` or `pipe3 assets get` (CC0) | `claude-code` | Real fidelity from the first frame; procedural modelling stays for abstract or invented things (`assets-and-reuse.md`) |
| Presenter (`face-on`) + 3D/CG composite (hybrid talking-head + world/UI inserts) | `remotion` + `threejs` + camera plate (`asset`) | `claude-code` + `creator` | Requires pre-planned framing, matched light/color wrap, lifted CG blacks, hair-edge temporal checks (`directing.md` §5) |
| Pure mathematical transformations, equation morphs, geometric constructions that benefit from Manim CE | `manim` (usually `--transparent` ProRes 4444 inset over Remotion stage) | `either` or `claude-code` | Composite over the shared stage instead of cutting to flat black |
| Glass, glowing tubes, light paths, refraction, practical-light night scenes that a `cpp-3d-styles` study already renders well (`assets-and-reuse.md` §2a) | `cpp` (adapted C++ shot in `cpp/`, rendered natively at 1080×1920 to an MP4 plate, composited in Remotion with `<OffthreadVideo>` + kit type) | `claude-code` | Ray-traced glass and glow beyond three.js; about 0.3–1 s per frame; text and captions stay in Remotion |
| Bespoke photoreal hardware, fluid/cloth sims, complex CAD assemblies code cannot match | `blender_scene` / `blender` | `chat+harness` (**human**) | Use sparingly (max 3–5 shots); block motion in `Stage` or animatic first |
| Atmospheric transition or live-action texture unbuildable in code | `ai_video` + `conform` / `ai_image` | `creator` + `claude-code` | Never for factual objects/people/brands; 1–2 max per reel |
| Real places, devices, dated history, real SFX | `stock` (`setup.sourcing`) / `sound` (`setup.sound`) | `claude-code` (creator if paid/account) | Free verified licences only (`LICENSES.md`) |

## 2. Node Architecture (Acts + Shared World)

Avoid the v2 anti-pattern of 15 tiny 3-second nodes clearing to black. Plan around:

1. **`setup.remotion`**: Scaffolds `remotion/` using `$SKILL/kit/remotion/` (`beats.ts`, `motion2d.ts`, `events.ts`, `preview.ts`, `fonts.ts`, `three-canvas.tsx`, `finish.tsx`, `camera2d.tsx`, `TactileUI.tsx`, `KineticType.tsx`, `Stage.tsx`, `motion/*`, `realism/*`, `assets/*`). If `style` mode already scaffolded `remotion/`, `setup.remotion` finalizes `beats.ts` tests and shared tokens/fonts.
2. **`setup.world`** (recommended whenever ≥2 acts share 3D props, stages, or visual motifs): Implements `remotion/src/world/` (`Stage` preset for this reel, `materials.ts`, `poses.ts` shared handoff camera poses, reusable hero 3D/2D assemblies like `Phone.tsx`, `Chip.tsx`, `MapStage.tsx`). Every Act imports from `world/` so the entire film feels like one world. Pieces the plan sourced from the library or CC0 assets come in first (`pipe3 lib use`, `pipe3 assets get`); `setup.world` builds only what is new and restyles the rest to the locked look.
3. **`setup.sourcing`**: Free stock, archival media, verified data sources (`LICENSES.md`, `SOURCES.md`).
4. **Act Nodes (`act01.hook`, `act02.zoom`, `act03.core`, `act04.payoff`)**: Group 2–5 consecutive beats sharing a space/camera into one Act (`steps/ActNN.tsx`), keeping each file maintainable (~250–450 lines) and exporting `EVENTS: SoundEvent[]` (`steps/ActNN.events.ts`). Before full 3D/shader polish on complex motion beats, validate beat progression with a **key-frame board** (`pipe3 board`) or a rough-shape **animatic** (`directing.md` §4). Split into separate nodes when tools change (`s04.manim` overlay, `s06.blender`) or when an act grows too large for one prompt.
5. **`setup.sound` & Event-Synced Mixing**:
   - `setup.sound` runs early (`needs: [timing]`) to prepare the **music bed** (`assets/music/bed.wav`), map sound categories to **real on-disk samples** (`assets/sfx/` or bundled foley catalog) + **custom pitched `designed.py` stems**, and define the sonic palette (`assets/sfx/sound_palette.md`).
   - During **`assembly`** (after visual acts render and emit `events.json` via `pipe3 events`), `pipe3 mix` binds every `EVENTS[]` item to its exact audio sample, pan `x`, and phrase-merged VO ducking curve!
6. **`assembly`**: Imports all Acts / renders (`<OffthreadVideo>`), composites transparent overlays, applies tiered captions (suppressing beats where scene kinetic type leads), builds/verifies the `-14 LUFS` audio mix (`pipe3 mix`), runs QA checks, and exports `out/<reel>_ig.mp4` + `out/cover.png`.

## 2a. Scene Proof Frames: the creator approves every scene before anything is built (Plan A)

Why this exists: a scene must be judged as an image before it is built as an animation. Written pictures that nobody has seen get built at the wrong size, in the wrong place, or flat. Broken Glass, the best-performing reel, had all 18 scenes approved as frames before any act was built (`productions/broken_glass/pipeline/SCENES.md`).

1. **What a scene is.** Every distinct picture in the beat-by-beat table: each new set piece, object, or camera world (a switch, an eyelid, a stadium, a rain roof, a cup, a heart). Beats that share one picture are one scene. A morph or match-cut between two pictures is two scenes plus (when the transition itself is the idea) one transition frame. Number the scenes `S01, S02, …` in `pipeline/SCENES.md` (beats, time, the one-line picture, the voice word it lands on, what must be readable on mute).
2. **The proof frame.** One real render per scene at final fidelity (`1080×1920`, locked style, real world/kit code, hook text/labels/captions if the scene has them), at the key-word moment, mid-action. It must show the scene **in its world**: the set piece's size, position and light against the actual background, not on a blank stage. No mock-ups, colour sketches, placeholders or "will be better later". If the scene needs a set piece that does not exist yet, first look in the library and CC0 assets (`assets-and-reuse.md` §1; ask the creator before the first download); otherwise build the minimum needed to render this one frame (a `scene.<id>` proof node), at the quality the film will have.
3. **Present, don't defend.** One numbered board (`pipe3 board`, scene number + beats + voice word under each frame) plus a one-line statement of any weakness the builder or planner can see. Weaknesses are shown to the creator, never silently accepted.
4. **Stop for approval.** The creator answers per scene (approve / change / drop / re-concept). Only then copy the frame to `pipeline/approved_frames/<scene>.png` and mark the verdict in `SCENES.md`.
5. **A rejected scene is re-concepted, not patched.** Go back to the viewer's question for that beat, propose a different picture (one line each, 2-3 options if the creator wants a choice), render a new proof frame, show it again. Keep the rejected frame (`pipeline/scene_frames/<scene>_rejected_N.png`).
6. **Gate in the graph.** `scenes.approve` is a human gate (`gate: true`); every act node `needs` it. `setup.world`/`setup.sourcing`/`setup.sound` may run in parallel because the look is already locked in `style`.
7. **Carry the approval forward.** Each act prompt lists its scenes' approved frames under `Required External Context` ("match this frame"). `work` refuses a scene with no approved frame; `review` adds the **Approved-frame fidelity** check (`reviewing.md`).

## 3. Seams & Continuity

**Plan these first, before any visuals
- **Purpose line:** one plain sentence at the top of `PLAN.md` saying what the viewer will understand by the end. It is spoken or shown in the first 3 s.
- **Handoff per beat:** every beat in `graph.yaml`/`PLAN.md` states what carries over from the previous beat's last frame (same object morphing, continuous camera, shared anchor, match-cut). A beat with no carry-over is not accepted; redesign the picture or the transition. Handoffs are planned before the pictures, and a smooth handoff beats a cleverer picture.
- **Focus map:** per beat, name the single element the eye should be on, the voice word that names it, and the cue that lands on it (highlight, ring, leader, camera push, dimming the rest). One new element per beat at most.

- **Within an Act:** Continuous camera (`rig` or `<CameraHtml>`/`<Camera>`) or match-cut motion—zero unmotivated hard cuts to empty ground.
- **Act → Act (shared `setup.world`):** Define shared pose constants in `world/poses.ts` (`POSE_HANDOFF_12`) or continuous zoom-through targets so Act N's last frame matches Act N+1's frame 1 (checked by PSNR / inspection).
- **Blender → Blender:** `handoff_out` (`pose` + `still`) → `handoff_in`.
- **Presenter (`face-on`) → CG / Overlays:** Plan wider camera framing before filming; match light direction and color spill; lift CG blacks to the plate's shadow floor; protect hair edges across moving frames; never punch heavy `>2×` 2D zooms into phone footage (cut/whip instead); trim cuts to eyes-on-lens and test one full-size composite clip first (`directing.md` §5).
- **AI clip → Code:** Dissolve or fast motion whip via `conform`; never fake an exact static frame match.
- **Handles:** Every rendered clip includes `15` frames (`0.5 s`) at both ends (`stepWindow` / `clip_range`) unless inside a single continuous `Master` timeline. State exact cut frames in `worked_N.md` if any transition crosses a beat boundary.

## 4. Interfaces First (`pipeline/interfaces.md`)

Fix every shared signature **before** nodes run:
- `src/lib/beats.ts` (`beatStart`, `beatEnd`, `wordFrame`, `wordsOfBeat`, `stepWindow`, `clipFrames` — pure TS) & `src/lib/vo.ts` (`useVoFrame`)
- `src/lib/tokens.ts` (reads `src/lib/style_tokens.json` locked in `style` mode), `src/lib/fonts.ts` (`loadFonts`), `src/lib/preview.ts` (`PreviewEntry`)
- `src/lib/events.ts` (`SoundEvent` + act event export convention `export const ACTNN_EVENTS: SoundEvent[]`)
- `src/kit/KineticType.tsx` (`KineticHook`, `TieredCaptions`), `src/kit/camera2d.tsx` (`Camera`/`Layer`, `CameraHtml`/`LayerHtml`, `Camera2D`/`Layer2D`), & `src/kit/TactileUI.tsx` (`StudioBackdrop`, `GlassCard`, `DeviceFrame`, `LeaderPin`, `SignalPath`, `drawPath`)
- `src/world/*` exports (exact component props, pose names, material presets)
- `src/steps/ActNN.tsx` (`ActNN`, `ACTNN_WINDOW`, `ACTNN_EVENTS`)

Paste `Provide (implement exactly)` into the owning node's prompt and `Use (import, don't edit)` verbatim into consumer prompts.

## 5. Writing Self-Contained Prompts (`nodes/<id>/prompt.md`)

Start from `templates/node/prompt.md` + `templates/kinds/<kind>.md` (+ `kinds/hook.md` for `act01.hook`):
1. **`Required External Context` first** — list only files actually needed (locked style frame `reports/style_frames/<chosen>.png`, `world/` interface or files, data files, optional `start_image.png`). Keep the verification block verbatim.
2. **Paste, don't point** — paste `film_rules.md` in full, exact `interfaces.md` blocks, and exact `pipe3 frames <id>` word frames as numbers. External chats never run `pipe3 frames`.
3. **Positive visual & motion spec** — specify the full-bleed stage, lighting/depth layers, `EVENTS[]` hit list, spring/physics choreography, and mute-test story beat by beat.
4. **`Done when` is visual + executable** — verify `pipe3 check`, `pipe3 inspect`, and key visual readouts rather than vague "looks good" or brittle line-count demands.

## 6. Validation & Handoff

Before stopping in `plan` mode:
0. Confirm every scene in `SCENES.md` is approved or dropped and has its frame in `pipeline/approved_frames/` (§2a). If not, stop: this is Plan A, not Plan B.
1. Run `pipe3 validate` (zero ERRORs, zero missing-prompt warnings).
2. Run `pipe3 shot-config` and `pipe3 kit` if Blender nodes exist.
3. Grep prompts for broken relative references ("see shared context", "run `pipe3 frames`") and fix.
4. Present: Hook & Style summary, Act/Node table with suggested routes, Creator tasks, Key decisions, and ask for approval.
