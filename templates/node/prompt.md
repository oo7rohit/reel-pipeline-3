<!--
Template for nodes/<id>/prompt.md (reel-pipeline-3).
Paste Required External Context first, full film_rules.md in section 4, exact interfaces in section 8,
and templates/kinds/<kind>.md into section 9. Must stand alone for external chats.
-->
# Node `{{NODE}}`: {{TITLE}}

## Required External Context

{{List every needed file relative to the reel root, e.g.:
- `pipeline/approved_frames/{{scene}}.png` — **one per scene in this node: the creator-approved proof frame. Build to match it (composition, camera, scale of set pieces against the background, materials). Missing = STOP.**
- `reports/style_frames/{{CHOSEN}}.png` — the locked visual style frame (match its lighting, contrast, material density, and palette roles)
- `remotion/src/world/index.ts` — shared world components and poses (made by `setup.world`; import, don't edit)
- `nodes/{{NODE}}/start_image.png` — optional reference still (reply "skip" if none)
- Reference frames for this node's mechanics from `pipeline/REFERENCE_MAP.md` (`assets/reference/...`). Copy each mapped mechanic as it appears in the reference, adapting only colour and type to the locked style.
Or: `- None — fully self-contained.`}}

> Before doing any work, check whether all items listed under `Required External Context` were provided in this conversation. If anything is missing, STOP and ask the user to supply the missing items first.

Fix passes also need: `nodes/{{NODE}}/review_1.md` (the node's only review; answering it marks the node done) or the creator's fix request, plus the current files it names.

---

**Reel:** "{{REEL TITLE}}" · folder `productions/{{REEL}}`
**Tool:** {{TOOL}} · **Kind:** {{kind}} · **Suggested route:** {{claude-code / either / chat+harness / creator}}
**Beats:** {{b01–b03}} · {{0.00–9.20}} s · **{{N}} frames** at 30 fps (including 15-frame handles where applicable)

## 1. Your job

{{What this node builds, where it sits in the continuous world/camera spine, and what a muted viewer learns from it.}}

## 2. Deliverables (the only files that are yours)

| Path | What | Check |
|---|---|---|
| `{{path}}` | {{description}} | {{file / video, N frames, 1080×1920, 30 fps}} |

Write complete files. Create or edit nothing outside this table.

## 3. Where you are running

- **With repo & shell (Claude Code):** Implement, render, run `pipe3 check {{NODE}}`, `pipe3 inspect {{NODE}}`, inspect the PNG stills and temporal strip, fix visual/kinetic flaws, and re-render.
- **In an external chat:** Output complete runnable files under `### FILE: <path>` headings. Leave `Tested` as `not run`; never invent render outputs.

## 4. The film (rules pasted in full)

{{Paste pipeline/film_rules.md in full.}}

## 5. Timing & Word Frames

**Narration:** "{{word-for-word narration}}"

- Clip frames **1–{{N}}** (clip frame 1 = VO frame {{G0}}; clip frame = VO frame − {{G0 − 1}}).
- Narration runs VO frames **{{VO_START}}–{{VO_END}}** (clip frames **{{BEAT_START}}–{{BEAT_END}}**). Keep continuous ambient/camera life through any handles; start no new hero action inside handles.

| Word | VO Frame (`wordFrame` / `EVENTS[]`) | Clip Frame (1-based) | | Word | VO Frame | Clip Frame |
|---|---|---|---|---|---|---|
| {{word}} | {{vo_f}} | {{clip_f}} | | {{word}} | {{vo_f}} | {{clip_f}} |

- Trigger key visual hits on the word's frame (or 1–3 frames early for wind-up anticipation). Hold new labels ≥ 24 frames.
- Remotion Acts drive visuals via `useVoFrame(win)` (`src/lib/vo.ts`) + `wordFrame()` (`src/lib/beats.ts`), and export `EVENTS` (`ActNN.events.ts`) using **0-based VO frames** (`wordFrame()`). Blender (`ctx.frame()`) and Manim use **1-based clip frames**.

## 6. Visual & Motion Choreography

**Mute test:** {{what happens visually with zero sound}}

| Phase / Word | Frame | Camera & World State | Physical Action & Secondary Motion | Sound Event (`EVENTS[]`) |
|---|---|---|---|---|
| Entry | 1 | {{exact pose, lighting, layers}} | {{motion already active}} | — |
| **«{{word}}»** | {{f}} | {{camera push/whip/orbit}} | {{spring/part-flight/hinge/value change}} | `{{event_id}}` |
| Exit | {{N}} | {{closing pose / handoff}} | {{settled or continuous motion}} | — |

## 7. Seams & Continuity

- **In:** {{from `node`, exact pose / dissolve / cut}}
- **Out:** {{to `node`, exact pose / dissolve / cut; state cut frame if crossing beat boundary}}

## 8. Interfaces

**Use (import, don't edit):**
```ts
{{verbatim Use signatures from pipeline/interfaces.md}}
```

{{**Provide (implement exactly):**
```ts
{{verbatim Provide signatures from pipeline/interfaces.md}}
```}}

## 9. The work: {{KIND}}

{{Paste filled templates/kinds/<kind>.md (+ templates/kinds/hook.md if hook).}}

## 10. Constraints

- {{claim limits for this node}}
- Full-bleed 1080×1920 atmosphere/depth (no empty dark bottom third); focal text/labels inside UI-safe core (`x 80–940, y 240–1260`; upper centered `x 80–1000` above `y 1080`; captions `y 1290–1470` clear).
- Pure deterministic functions of `frame` (zero `Math.random()`, `Date`, `useFrame` clocks).

## 11. Done when (Visual + Executable)

- [ ] `pipe3 check {{NODE}}` passes (`0` FAILs).
- [ ] `pipe3 inspect {{NODE}}` stills and 30-frame temporal strip show full-bleed depth, crisp look-bar match against `reports/style_frames/`, and zero clipped labels.
- [ ] Stills and temporal strip show one clear focal point, a calm background, and zero unexplained flicker.
- [ ] **Approved-frame fidelity:** the node's key still for each scene, put beside `pipeline/approved_frames/<scene>.png`, matches composition, camera, set-piece scale and light.
- [ ] Mute test reads cleanly across every key-word still; `EVENTS[]` match visible contacts.

## 12. How to verify

```sh
{{render command}}
pipe3 check {{NODE}}
pipe3 inspect {{NODE}}
```

---

## Hand back

Reply with every deliverable as a **whole file** under `### FILE: <path>` headings (use four-backtick fences around markdown files containing triple backticks). Include `### FILE: nodes/{{NODE}}/worked_N.md` last, using `$SKILL/templates/node/worked.md`.
