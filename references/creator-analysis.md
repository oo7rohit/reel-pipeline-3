# Creator Craft Analysis & `reel-pipeline-2` Post-Mortem

This reference distills **how `@speedy_devv` (Hugues Bouissonnié) and `@charles.zhengg` (Charles Zheng / `cstack`) engineer high-retention 9:16 explainers**, diagnoses **why `reel-pipeline-2` and earlier workspace reels fell short of that bar**, and maps every lesson directly to `reel-pipeline-3` primitives and workflow gates.

---

## 1. `@speedy_devv` (Hugues Bouissonnié) — Tactile UI & Programmatic Cutaway Craft

`@speedy_devv` replaces timeline keyframing and generative AI filler with **code-built Remotion scenes** (React + SVG + HTML/CSS + canvas) where hardware cutaways, live UI states, kinetic typography, and micro-SFX react frame-by-frame to voice timing.

### Core Craft Mechanics
1. **Rich layered surfaces—never a flat dark void:**
   - Even dark-mode explainers sit on a multi-layered studio stage: radial key glow behind the focal subject, a subtle dot-matrix or architectural blueprint grid, secondary ambient colour falloff, and light grain (`StudioBackdrop` in `src/kit/TactileUI.tsx`). Every pixel of `1080×1920` feels intentional.
2. **Authentic hardware bezels & glassmorphic Z-stacks:**
   - Devices and software panels carry true industrial proportions: rounded chassis bezels, Dynamic Island/camera notches, side hardware buttons, metallic edge hairlines (`1px solid rgba(255,255,255,0.14)`), `backdropFilter` frosted glass cards (`GlassCard`), diagonal specular glass reflections (`DeviceFrame`), and internal electrode/PCB/component layers revealed by animated X-ray peel-aways.
   - Generic icons inside coloured circles are rejected in favour of real UI rows, live numeric counters (`countUp`), and working micro-controls.
3. **Signal path drawing & live state transitions:**
   - Explanations move visually along actual signal paths (`SignalPath` / `drawPath` in `src/lib/motion2d.ts`): strokes draw on along rounded PCB/wire waypoints with an outer glow bloom and a traveling pulse bead, triggering `LeaderPin` callout tags (`>= 30 px` mono/sans pills) and state flips as the signal arrives.
4. **Word-by-word kinetic hooks integrated into the scene:**
   - Rather than pushing all narration into bottom subtitles while the upper frame slowly drifts, Frame 0 opens on the active hero object paired within `0.0–0.5 s` with bold (`84–144 px`) kinetic words building in sync with speech (`KineticHook`), spotlighting the focal keyword in the single hot accent colour (`C.accent`). Assembly captions (`TieredCaptions`) automatically suppress (`hideBeats`) during kinetic-hook beats so words never double up.
5. **2.5D camera continuity & crisp damped springs:**
   - Scenes never sit inside a static SVG box. `<CameraHtml>` + `<LayerHtml depth={0.3 | 1.0 | 1.3}>` (or `<Camera>` / `<Layer>` for pure SVG) separate backdrop, hero mechanism, and foreground blur/accents.
   - Continuous slow `handheld` micro-drift (`0.2–0.4`), whip transitions (`whip2d`), crisp damped springs (`spring2d` / `pop` with ~4–8% overshoot—never robotic cubic-only slides and never cartoon jelly), `stagger2d` radial/row ripples, and `shake2d` impact recoil give 2D interfaces physical inertia.
6. **Micro-SFX on every UI & state flip:**
   - Every card pop, toggle, signal arrival, counter snap, and zoom whip triggers a clean tactile micro-sound (screen tap, relay click, soft pop, air whoosh) derived from exported `EVENTS[]` and panned by screen X.

---

## 2. `@charles.zhengg` (Charles Zheng / `cstack`) — Visual Directing, Physical 3D & Quantitative Audits

Grounded in the `cstack` skills (`animated-video`, `video-edit`, `video-script`), `@charles.zhengg`'s bar treats programmatic animation as **short-form filmmaking**, separating unconstrained directing from mechanical rendering and measuring motion/audio mathematically.

### Core Craft Mechanics
1. **Fresh-context picture brainstorm + separate picker (`directing.md`):**
   - A fresh brainstormer (`picture-brainstormer.md`) sees **only** the script beats and user claim rules—zero mention of Remotion, Three.js, Blender, or past palettes—so tool defaults never shrink the visual imagination.
   - A separate picker judges candidates on **Mute-Test Clarity** (cause-and-effect readable with zero sound), **Screenshot Surprise** (is there a frame worth pausing/sharing?), and **Motion Spectacle** (many parts transforming in depth and light vs one box drifting).
2. **Style-frame lock → Key-frame board → Rough animatic:**
   - Never animate 1,500+ frames on an untested visual template. Render 2–3 genuinely contrasting `1080×1920` style frames (`style` mode) + `270×480` phone thumbnails and lock the look on pixels first.
   - Next, build a **key-frame board** (`pipe3 board` — one rendered still per beat across the timeline) to verify visual progression and mute comprehension. Where a beat's meaning lives strictly in movement rather than static poses, render a fast rough-shape **animatic** over the VO before investing in final 3D materials and post-processing.
3. **Physical 3D `Stage` lighting, horizon & optics (`Stage.tsx`, `shutter.tsx`, `finish.tsx`):**
   - **Zero dead-black void:** `Stage` combines a screen-space `Ground` gradient shader (`rise` warm/cool bounce + lit `horizon` band), exponential depth fog (`fogExp2`), procedural `PMREMGenerator` environment reflection strips so dark metals catch specular rims, and near-lens bokeh `puffs` / `nearBlur` filling the bottom periphery (`y 1260–1920`).
   - **Real camera shutter & single tone-map:** `Shutter` accumulates `blurSamples(pixelSpeed(...))` sub-frame renders with Halton sub-pixel jitter for true motion blur + supersampling, runs linear-light `UnrealBloomPass` (`threshold >= 1.0`, sanitizing `NaN`/`Inf` pixels), blurs a dedicated half-res `soft` DOF background layer, and applies tone mapping exactly once. `Finish` adds frame-shifted film grain so dark gradients do not band under Instagram H.264 recompression.
4. **Mechanical weight, anticipation & staggered reaction lag (`kit/motion/`):**
   - `move({antic, lock})` gives assemblies wind-up anticipation (`antic`) and either a spring lock-in slam (`lock`) or a dead surface stop (`outP: 1`) paired with `kick()` host recoil.
   - `timeline()` adds brief 1–3 frame hit-stops on major impacts; `energy(fr, hits)` ripples reactions outward in staggered lags (`energy(fr)` primary, `energy(fr - 3)` secondary panels/lights, `energy(fr - 8)` ambient field).
   - `parts.ts` (`plan`/`fly`/`explode`) moves multi-part assemblies along staggered Bezier lanes around neighbours; `mech.ts` (`hinge`, `unfold`, `spin`, `screw`, `latch`, `piston`, `gear`) drives authentic mechanisms; `budget()` caps 4–12 frame `physics.ts` sparks and `fx.ts` shockwaves so effects never bury the hero.
5. **Event-synced sound (`EVENTS[]`, foley-first, `designed.py`, `-14 LUFS`):**
   - Visual acts export `EVENTS[]` directly from their animation constants (`wordFrame`, `arrive(m)`), keeping `*.events.ts` free of React/Three/DOM imports (`pipe3 events`).
   - Real foley recordings come first (`kit/audio/sfx/` + free CC0 libraries); musical-key DSP synthesis (`kit/audio/designed.py` in F minor + `dsp.cue()`) fills sci-fi/data cues.
   - `mix_audio.py` (`pipe3 mix`) preserves vocal LRA dynamics, stereo-pans SFX via `event.x`, avoids back-to-back identical hits via `variants` / `pitch_var`, applies phrase-merged VO ducking (`0.45 s` merge gap so the music bed breathes between sentences instead of pumping between syllables), and hits **−14.0 LUFS** (`<= −1.5 dBTP`).
6. **Quantitative motion bar (`motion_check.py --bar`) & mute test:**
   - Instead of eyeballing single stills, `pipe3 inspect` extracts a 30-frame consecutive temporal strip (`sheet_temporal_1s.png`), `270×480` phone thumb, safe-zone overlay, YAVG flicker jumps, and dead-void %.
   - `pipe3 motion [--bar REF.mp4]` counts separate moving components per second, near-still seconds %, 2-second image correlation delta, and dead-void %, generating frame strips for every dead stretch.
7. **Optional presenter (`face-on`) + CG compositing rules (`cstack/animated-video/references/compositing.md`):**
   - When a reel combines a filmed presenter with 3D/2D worlds (talking-head hook, window backdrop, or AR overlays behind the speaker), plan the camera framing **before** filming (avoid tight chest-up crops that leave only a thin band above the head—ask for a wider shot or switch to full-frame cutaways).
   - Match directional lighting and add colored CG rim/wrap spill onto hair and shoulders; **lift CG blacks** to match the camera plate's measured black floor (crushed `2–4/255` CG blacks against a `~43/255` footage black immediately read as fake green-screen).
   - Keep high-contrast CG away from hairlines and inspect temporal hair-edge stability across a 1-second strip; avoid heavy `>2×` 2D digital zooms into phone footage (cut/whip instead, or shoot wider); trim speaker cuts to eyes-on-lens and cover note-reading pauses with full-frame CG; test one full-size composite beside an untouched plate frame before batching the rest.

---

## 3. Post-Mortem: What Was Lacking in `reel-pipeline-2` & Past Workspace Reels

Evidence measured across Reels #1–#6 (`findings.md`, `CLEANUP_NOTES.md`, `productions/vande_bharat_v4/`, `tap_and_pay/`, `shazam/`, `navic/`, `two_generals/`, `trembling/`) explains why execution quality lagged despite heavy review effort:

### A. Audience & Retention Failures (`findings.md`)
| Reel | Runtime (posted / rendered) | Skip Rate | 3 s | 10 s | 30 s | Avg Watch | What Failed |
|---|---|---|---|---|---|---|---|
| **Shazam** | 83 s / 98.3 s | 58.2% | 52% | 27% | 13% | 13 s (16%) | Slow pub establishing shot; core claim delayed to `13–19 s`; long abstract Beat 2 (`-25 pts` by 10 s); required post-trimming in Edits. |
| **Tap & Pay** | 80 s / 80.3 s | 48.0% | 61% | 38% | 26% | 23 s (29%) | Object shown at `0 s`, but text hook delayed to `~3 s`; abstract Beat 2 (`-23 pts` by 10 s); mid-video recap at `60–75 s` triggered drop (`20% → 13%`). |
| **Vande Bharat** | 87 s / 106.6 s | **33.7%** | **73%** | **55%** | **39%** | **38 s (44%)** | Best opening (subject + spoken claim + word-by-word headline by `0.5 s` + short reaction Beat 2 `-18 pts`), yet still rendered **106.6 s** over the 90 s cap, suffered AI clip watermarks (`s09`/`s21`), missing SFX (`sfx15`), and `-37 LUFS` quiet bed. |

### B. Structural & Visual Pipeline Gaps in `reel-pipeline-2`
1. **No discovery or rendered style-frame lock:** Planners jumped directly from `beats.json` to `PLAN.md`. Without fresh-context picture ideation and rendered pixel style frames, reels defaulted to literal textbook icons (`Vande Bharat` padlock icon, `NavIC` satellite clock icon) or bare geometry (`Trembling` `S04` flat 4px target rings).
2. **Hardcoded `#0B0F17` dark wireframe & banned springs:** `trembling/pipeline/film_rules.md` hardcoded `bg: #0B0F17`, `4px` strokes, and **"No bounce, except kinetic-text slams (<= 6%)"**, leaving `trembling/remotion/src/lib/motion.ts` with zero spring physics—only cubic eases. Placing visuals inside `x 60–960, y 240–1260` on solid `#0B0F17` produced flat slide cards with dead dark bottom thirds (`y 1260–1920`).
3. **12–19 step fragmentation:** `NavIC` split a 99 s reel into **19 steps** across 18+ nodes (`S01`–`S19`, constantly hopping across Remotion, Manim, Manim 3D, and Blender); `Trembling` split into **14 steps** across 13 nodes; `Shazam` had **13 steps** / 17 nodes. Each isolated step reset visual context and encouraged hard cuts back to empty backgrounds instead of continuous camera journeys inside one world.
4. **5-round clerical review paralysis (`trembling/nodes/s03.threejs`):** `review_1.md` through `review_5.md` burned five full sessions auditing whether `S03.tsx` cited line `58–71` vs `59–73`, whether RGB matrix conversion yielded `37.41 dB` (BT.601) vs `36.33 dB` (BT.709) PSNR, and whether a bezel touched `y 1260` on frame 107 vs 108—while **explicitly accepting** a flat bottom third, linear camera segment 1, and absent DOF/motes. Meanwhile, `navic/reports/qa.md` uncovered right-rail caption overlaps (`x 1000..1012 > 930`), 0-frame Whisper word overlaps, and un-checked label sync only at final assembly.
5. **Pre-animation sound guessing & all-synthetic SFX:** `setup.sound` guessed cue timestamps from `PLAN.md` before scenes existed (`vande_bharat_v4` `sfx03` peaked ~1 s before/after the visual pass depending on edit cuts; `sfx15` had no file on disk), and `trembling` synthesized every cue as DSP tones without prioritizing real foley samples or exporting `EVENTS[]` from animation code.
6. **No 2.5D UI/signal kit or motion-density gate:** `v2` had no `<CameraHtml>`, `<StudioBackdrop>`, `<GlassCard>`, `<DeviceFrame>`, or `<SignalPath>` primitives and no `motion_check.py`, allowing low-density static holds and bare slides to pass review.

---

## 4. How `reel-pipeline-3` Closes Every Gap

| `v2` / Past Reel Failure | `v3` Architectural Fix |
|---|---|
| Literal slides straight from `beats.json` | **`discover` mode** (`picture-brainstormer.md` + clarity/surprise/spectacle picker) |
| Hardcoded `#0B0F17` wireframe look | **`style` mode** + 5 distinct `styles/` packs rendered to `1080×1920` + `270×480` & locked via `pipe3 board` |
| 14–19 disconnected step resets | **3–5 continuous Acts** sharing **`setup.world`** (`ReelStage`, `materials.ts`, `poses.ts`, shared props) |
| Dead cubic 2D & empty bottom thirds | **`TactileUI.tsx` + `motion2d.ts` + `camera2d.tsx` + `Stage.tsx` + `Shutter`** (springs, parallax, bevels, horizon/fog, bokeh) |
| Frame-0 establishing shots / late claims | **Mandatory Hook rules (`hook.md`):** Frame 0 moving hero + `<KineticHook>` by `0.5 s` + `270×480` `thumb_vo0` check |
| 5-round clerical review paralysis | **Scripted hygiene (`pipe3 check`, `pipe3 inspect`, `pipe3 motion`)** + **one craft review per node, then done** (`reviewing.md`) |
| Guessed audio timestamps & raw beeps | **Pure `EVENTS[]` exports (`pipe3 events`)** + real foley catalog first + F-minor `designed.py` + phrase-ducked `pipe3 mix` |
