# Reviewing a Node (`review`)

A review evaluates `nodes/<id>/worked_1.md` and writes `nodes/<id>/review_1.md`. **Each node gets exactly one review.** Reviewers never edit node code and never rubber-stamp without inspecting real rendered pixels.

**Principle:** Separate **automated hygiene** (run by scripts in seconds) from **creative/visual craft** (judged by a fresh eye). Never repeat the `reel-pipeline-2` mistake of spending 5 review rounds arguing over line-number citations or trivial pixel thresholds while shipping dead empty frames. That is why there is one review, not a loop.

If a `review_N.md` already exists for the node, stop: the node had its review. Tell the creator it is done (or waiting on its fix pass) and that they can ask for specific fixes with `work <id>`.

## 1. Automated Gate (Run First)

Before judging craft, execute from the reel folder:

1. `pipe3 check <id>` — validates file existence, `ffprobe` resolution/fps/exact frame counts, JSON keys, anchor files.
2. `pipe3 inspect <id>` — renders/extracts into `nodes/<id>/stills/inspect/`:
   - First frame, last frame, and every key-word frame (`+6` frames after word onset)
   - Fastest-1-second temporal contact strip (`30` consecutive frames tiled `6×5`)
   - `270×480` phone thumbnail of frame 0 / hero frame
   - Safe-zone overlay (`top <220`, `bottom >1500`, `right rail x>930 y>1080`, `captions 1290–1470`)
   - Automated measurements: frame-to-frame luminance flicker (`YAVG`) and **dead-void %** (flat uniform background area)
3. For Remotion code nodes: `cd remotion && npx tsc --noEmit`.

If an automated script fails (`FAIL`), report the exact failure cleanly as `R1`. If running in an external chat without shell access, mark un-run automated checks `UNVERIFIED` and request the `pipe3 inspect` / `pipe3 check` output.

## 2. Visual & Craft Checks (Where Reviewer Judgment Lives)

Read every extracted PNG in `nodes/<id>/stills/inspect/` and judge:

| Check | Pass Standard | Typical Failure to Catch (`REVISE`) |
|---|---|---|
| **1. Mute Test** | Viewing the key-word stills in order with zero sound or captions clearly tells the physical cause-and-effect story. | Static text labels carrying the explanation; generic icons; viewer can't tell what changed. |
| **2. Look-Bar & Style Match** | Matches the locked style frame (`reports/style_frames/`) in lighting, palette roles, material richness, and depth. | Bare primitive cubes/circles; flat unlit geometry; drifting off the locked color hierarchy. |
| **3. Full-Bleed Composition** | World/atmosphere/depth layers fill `1080×1920` edge-to-edge; focal text/labels sit cleanly inside the safe core without right-rail or caption collisions. | Giant dead black bottom third (>35% uniform void); focal labels clipped by `x>930, y>1080` or `y>1500`. |
| **4. Motion Quality** | Motion that exists is weighted (springs, anticipation, follow-through) and serves the focal point. A calm stage is fine; there is no density quota. Zero teleport/flicker glitches. | Linear robotic slides; sudden 1-frame texture/shadow pops; background motion that competes with the hero. |
| **5. Timing & Event Sync** | Key visual hits land on their `wordFrame` (or 1–3 frames early), labels hold ≥24 frames, and `EVENTS[]` exports match visible contact frames. | Actions happening 10+ frames late; SFX event timestamps hard-coded instead of derived. |
| **6. Claims & Honesty** | Rendered text and imagery obey `film_rules.md` claim limits; no watermarks, fabricated data, or leftover `[[SOURCE NEEDED]]`. | AI imagery representing a named real model/brand; unverified stats on screen. |
| **7. Seams & Contracts** | Entry/exit frames align with `interfaces.md` and neighbouring acts (exact hand-off or planned dissolve/cut); `Lane` respects `graph.yaml` ownership. | Mid-motion freeze on an exact handoff; edited shared files outside node ownership. |
| **10. Reference Fidelity & Real Footage** (`creator-references.md`) | Every mechanic in `pipeline/REFERENCE_MAP.md` mapped to this node is visibly present, matching the reference still (layout, callout style, ruler, ring). Real footage appears where the plan called for it, graded to the theme, licensed in `LICENSES.md`. | A named mechanic reduced to a generic label or dropped silently; a planned real-footage moment replaced by a drawing without telling the creator. |
| **11. Approved-frame fidelity** (`planning.md` §2a) | For each scene in the node, the node's key still sits beside `pipeline/approved_frames/<scene>.png` and matches composition, camera, set-piece scale against the background, materials and light. | A set piece rebuilt at a different size or position than the approved frame (a giant switch on a board where the approved frame had a small switch in the scene); the picture simplified into a flat sheet or disc. Absent or drifted means `REVISE`. |
| **8. One Focal Point** (`lessons.md` rule 11) | At every key-word still, one element is clearly the brightest/most active thing, the voice names it as it becomes the focus, and a cue (highlight, ring, leader, camera push, dimmed rest) lands on it within ~0.2 s. Focus travels old→new on screen. A first-time viewer at `270×480` would know where to look. | Several things moving or lit at once; a new element popping up away from the old focus; label or highlight lands after the voice moved on; more than one new element per beat. |
| **9. Purpose Up Front** (`lessons.md` rules 2–3; opening node only) | Within the first 3 s (frames and voice) the viewer can state what the video will explain. The `PLAN.md` Purpose line is visible or spoken in plain words. | Strong hook but no stated purpose; the point only emerges after ~15 s. |

If the act has a channel-character moment, also run `character.md` §6.

## 3. Verdict Rules (One Review, Then Done)

- **PASS:** Automated checks pass (no `FAIL`), Mute Test reads cleanly, Look-Bar and Full-Bleed Density hold, and no unaddressed claim/safe-zone/seam defects remain. (Minor non-visual code style quirks go in `Notes`, never `REVISE`.) The node is done.
- **REVISE:** Specific, actionable visual/motion/contract defects (`R1`, `R2`…) each naming what is wrong, exact frame/file, expected fix, and how to verify. There is no second round, so list **every** fix the node needs now, most important first, and make each one checkable by the worker alone. Always list `Keep:` so fixes preserve what already works.
- **BLOCKED:** External input missing or upstream plan contradiction. Put concrete options and a clear recommendation under `For the creator`.

## 4. After the Review

- The worked pass that answers `review_1` (`worked_2.md`) resolves every `R` item, re-runs `pipe3 check` / `pipe3 inspect`, and **marks the node done**. Nobody reviews it again; `rp3 pack --review` and `rp3 apply` refuse a second review.
- After that, the creator asks for any further tweaks directly, usually in a new session (`work <id>` plus what to change). Each lands as the next `worked_N.md`; the node stays done.
