# Lessons from Past Reels
**purpose first, smooth handoffs, one clear place to look.**

## Audience & Retention (`findings.md`)

1. **Frame 0 decides distribution (`Shazam` 58.2% skip vs `Vande Bharat` 33.7% skip):** Establishing shots ("You're in a packed pub") bleed 48% of viewers by 3 s. *Rule:* Frame 0 is the subject + core surprise already moving, with kinetic headline text starting by `0.5 s`.
2. **Long abstract second sentences bleed 3–10 s (`Tap & Pay` −23 pts, `Shazam` −25 pts vs `Vande Bharat` −18 pts):** *Rule:* Beat 2 is a short concrete reaction or visual escalation ("Wait—Japan?") paired with a visible scale/state change.
3. **Mid-video recaps trigger exits (`Tap & Pay` dropped 20% → 13% at 60–75 s):** *Rule:* Zero recap before bonus material; move straight from payoff to closing callback/stake.
4. **Runtime ≤ 90 s:** `start` flags audio over 90 s before discovery starts.


 **Purpose in the first beat, not at 15–20 s (`Shannon`):** A surprising claim in 3 s (rule 1) is not the same as a viewer knowing *what this video is for*. Shannon opened on hook text and a wall of tiles, and viewers only worked out the point (why surprise = information = compressibility) after 15–20 s. *Rule:* The opening line must say, in plain words, what the viewer will understand by the end ("By the end you'll know why a boring year compresses to 159 bytes and a surprising one doesn't"), shown in the very first frames. Write it as a one-sentence **Purpose line** in `pipeline/PLAN.md` and check frame 0–3 s against it. If a stranger can't state the purpose after 5 s with sound on, the hook failed, however punchy it is.


## Visual Craft & Pipeline (`reel-pipeline-2` Post-Mortem)

5. **Hardcoded dark wireframe templates make every reel look like flat slides (`NavIC`, `Two Generals`, `Trembling`):** *Rule:* Never default to `#0B0F17` + 4 px boxes. Run `discover` + render 2–3 contrasting **style frames** (`style`) and lock the look on pixels before planning acts.
6. **Literal node prompts produce bare primitives (`NavIC` yellow cube satellite, `Vande Bharat` padlock icon):** *Rule:* Fresh-context brainstorm (`picture-brainstormer`) first; require modelled bevels/housings/textures, real UI layouts, or true physical mechanisms.
7. **Isolated 14-step fragmentation kills continuity and creates dead bottom thirds:** *Rule:* Group beats into 3–5 continuous **Acts** sharing `setup.world` (`Stage`, PMREM lighting, fog, shared props, camera poses). Fill 100% of `1080×1920` while keeping focal text/labels inside the UI-safe core (`x 80–940, y 240–1260`).
8. **Banning springs/overshoot makes 2D and UI look dead (`Trembling` `S04`–`S11`):** *Rule:* Use `kit/` physics (`spring2d`/`pop`, `move({antic, lock})`, `stagger`, `hinge`, `spin`, `Shutter` motion blur, `<CameraHtml>`/`<Camera>` parallax, `TactileUI`) and audit every render with `pipe3 motion`.
9. **5-round clerical reviews burn effort without improving pixels (`Trembling/s03` took 5 rounds over citation lines while shipping an empty dark bottom third):** *Rule:* Scripts (`pipe3 check`, `pipe3 inspect`, `pipe3 motion`) handle mechanical verification. Reviewers judge **Mute Test, Visual Density, Look-Bar, and Motion Weight**—in one review per node; the fix pass that answers it marks the node done, and later tweaks come from the creator directly.
10. **Pre-animation SFX guessing drifts off contact frames; raw sine beeps sound cheap:** *Rule:* Export `EVENTS[]` directly from scene animation constants (`pipe3 events`) and bind real foley first + musical-key `designed.py` stems (`pipe3 mix`).
11. **Technical lessons still active:**
    - Never use `Math.random()`, `Date`, or `useFrame` clocks in Remotion/three.js (use seeded noise + `useCurrentFrame()`).
    - Tone-map once; use `ThreeCanvas` from `kit/` so frame 0 after mount is never blank; wrap screen-space passes with NaN clamping (`Shutter` does this).
    - No AI imagery or AI video for specific real objects, people, dates, or logos; no exact static frame seams against AI video clips (use dissolves or fast cuts via `conform`); inspect all four corners for watermarks.
    - Check claims on **rendered pixels/props**, not source-code fallback strings.
