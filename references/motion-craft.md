# Motion & Visual Craft (`@speedy_devv` + `@charles.zhengg`)

This document defines the physical, visual, and kinetic bar for every node. Reading these rules replaces guesswork with repeatable engineering primitives in `kit/remotion/`.

## 1. Full-Bleed 1080×1920 Staging & UI-Safe Core

A common failure in v2 reels was shrinking visuals inside `x 60–960, y 240–1260`, leaving 40–70% of the frame as dead flat `#0B0F17` black and shifting compositions off-center.

- **Full-bleed world (100% canvas coverage):** Background atmosphere, gradient sky/ground (`Stage` `Ground` shader with `rise` and `horizon`), grid/blueprint textures, lighting falloff, depth-layered props, and near-lens bokeh MUST span the full `1080×1920` canvas edge-to-edge.
- **Instagram Reels UI-Safe Core:** Keep critical readable text, labels, faces, and essential subject silhouettes clear of platform overlays:
  - Top bar obscured: `y < 220`
  - Bottom description/audio obscured: `y > 1500`
  - Right engagement rail obscured: `x > 930` when `y > 1080`
  - Caption band (reserved when assembly captions are visible): `y 1290–1470`
  - **Centered Focal Core:** Center primary subjects and upper/mid UI horizontally within `x 80–1000` (`center = 540`) above `y = 1080`, and keep lower-mid labels/cards inside `x 80–900, y 240–1260` so nothing clips behind the right rail.
- **Foreground & depth layers fill the periphery:** Place out-of-focus foreground edges, light spill, bokeh particles, or extended floor/tracks into `y 1260–1920` and `y 0–220` so the frame reads cinematic without hiding readable information.

## 2. Physics, Weight, and Secondary Motion

Real motion has mass, anticipation, and settle—never uniform cubic slides.

### In 3D (`kit/remotion/src/kit/motion/`)
- **Anticipation & Lock-In (`time.ts` `move()`):** Give key arrivals wind-up (`antic: 0.06–0.12`, `anticDur: 4–8` frames) and either a damped slam (`lock: {freq, damp}`) for snapping parts or a dead stop (`outP: 1`) for heavy floor impacts paired with host recoil (`kick()`).
- **Speed Ramps (`ramp()`, `whip`):** Slow start → rapid middle → crisp settle. Use `whip` (`inP: 4, outP: 4`) for 7–12 frame snap camera transitions or fast mechanical throws.
- **Hit-Stop & Energy Curves (`timeline()`, `energy()`):** Use 1–3 frame hit-stops (`timeline`) on major physical impacts only. Drive scene reaction with `energy(fr, hits)` in staggered lags:
  - Primary hit reaction: `energy(fr)`
  - Secondary panels/lights: `energy(fr - 3)`
  - Ambient field/glow pulse: `0.3 + 0.7 * energy(fr - 8)`
- **Multi-Part Staggered Flight (`parts.ts` `plan()`, `fly()`, `explode()`):** Exploded hardware or assembling components never move as one solid rigid box. `plan()` gives every piece its own staggered delay, duration variance, curved Bezier lane away from neighbours, seeded tumble, and arrival wobble.
- **Engineered Secondary Mechanics (`mech.ts`):** Use `hinge()` (gravity-accelerated swing + stop bounce), `unfold()`, `spin()` (smooth integral of RPM), `screw()` (sinks while turning + bottom-out kick), `latch()`, `piston()`, and `gear()`.
- **Punctuation VFX (`physics.ts`, `fx.ts`, `budget.ts`):** Sparks, shockwave `ring()`/`shell()`, `streaks()`, `puffs()`, and lit `chunks` debris last 4–12 frames on actual contact events and pass through `budget()` so particles never obscure the hero.

### In 2D / UI / Kinetic Typography (`src/lib/motion2d.ts`, `src/kit/TactileUI.tsx`, `src/kit/camera2d.tsx`, `src/kit/KineticType.tsx`)
- **Tactile springs (`spring2d`, `pop`):** UI cards, chips, device layers, and icons enter with crisp damped springs (`freq: 2.8–3.3, damp: 0.58–0.68`, roughly equivalent to `damping: 14–18, stiffness: 180–240`) and subtle Y/scale travel—clean physical pop without cartoonish jelly wobble.
- **Layered 2D camera (`camera2d.tsx`):** Never hold a locked-off flat SVG. Use `<CameraHtml>` + `<LayerHtml depth={...}>` (aliased as `<Camera2D>`/`<Layer2D>`) for HTML/CSS glassmorphic UI (`backdropFilter`) and `<canvas>` scenes, or `<Camera>` + `<Layer depth={...}>` for pure SVG diagrams (`0.3` atmospheric backdrop, `1.0` main diagram/UI, `1.3` foreground blurred accents), with gentle `handheld` drift (`0.25–0.4`), speed-ramped zooms, and `shake2d`.
- **Tactile UI & signal primitives (`src/kit/TactileUI.tsx`):** Never stage 2D scenes on dead `#0B0F17` black—anchor on `<StudioBackdrop>` (radial studio key/secondary glow + dot or blueprint grid), frame hardware in `<DeviceFrame>` (bezel, buttons, island, glass sheen, X-ray trace mode), elevate UI in `<GlassCard>`, annotate with `<LeaderPin>`, and animate glowing traces + traveling signal pulses via `<SignalPath>` / `drawPath()`.
- **Word-by-word kinetic hooks (`KineticHook` in `KineticType.tsx`):** Pair Frame-0 action with bold `84–144 px` words entering on their `wordFrame` (`pop` / `slam` / `pill` mode), highlighting focal keywords in `C.accent`—and suppress duplicate `<TieredCaptions>` on those beats via `hideBeats`.
- **Staggered UI Choreography (`stagger2d`):** Lists, electrode grids, waveform bars, and card stacks enter in radial/directional waves (`2–4` frame offsets), never all popping on the same frame.
- **Diegetic Real Interfaces:** Draw authentic layered cards (subtle inner hairline borders `1px solid rgba(255,255,255,0.12)`, surface elevation, glass highlights, real hardware proportions, animated numeric counters `countUp()`, directional leader lines) rather than bare flat boxes.

## 3. 3D Lighting, Materials, Camera & Shutter

When building 3D in Three.js (`Stage.tsx` + `Shutter`), avoid the "flat glowing primitive on black" trap:

- **Model real structure:** Every hero device needs bevels, housings, chamfers, ports, layered internal boards/traces, or procedural canvas roughness/normal maps (`realism/noise.ts`). Never ship a bare `BoxGeometry` or raw `SphereGeometry` as a finished hero asset. For a real-world object the viewer will recognise, start from a library component or a fetched CC0 model (`<Model>`), and put scanned surfaces (`<PbrMaterial>`) on code-built geometry (`assets-and-reuse.md`).
- **Physical lighting:** Light scenes via a custom `PMREMGenerator` environment (`Environment` in `Stage.tsx`) + directional key + colored rim light + emissive objects carrying real `PointLight` bounce so light physically spills onto neighbours. For metal, glass and glossy plastic that must read as real, light with a photographed HDRI (`<Stage hdri={...}>`); the Stage keeps its ground, fog and palette.
- **One brightest focus per shot:** Keep environment surfaces dark/controlled enough that only the focal subject or active signal triggers HDR bloom (`UnrealBloomPass`, threshold `>= 1.0`, tone-mapped once via `NeutralToneMapping` or `ACESFilmicToneMapping`).
- **Real camera lens & motion blur:** Use `camera.ts` (`rig()`, `orbit()`, `aim()`, log-space focal length `mm`, trauma² `shake()`). Pair fast moves with `Shutter` (`samples = blurSamples(pixelSpeed(cam, fr))`, `shutter = 0.25–0.35`) and `soft={{layer: BG_LAYER, px: 11}}` for genuine background depth of field.
- **Pure-function determinism:** Zero `Math.random()`, zero `Date`, zero `useFrame` mutable clocks. Every render frame `fr` must reproduce bit-identically as a still.
- **No blank or broken frames:** use `ThreeCanvas` from `kit/` so frame 0 after mount is never blank; wrap screen-space passes with NaN clamping (`Shutter` does this).
- **AI imagery limits:** no AI images or AI video for specific real objects, people, dates or logos; no exact static frame seams against AI clips (dissolve or fast-cut via `conform`); check all four corners for watermarks.
- **Check claims on rendered pixels**, not on fallback strings in the source code.

## 4. Typography & Caption Integration

- **Two-tier typographic system:**
  1. **Scene-integrated kinetic type** (hooks, giant stats, physical callouts, device readouts): sized bold (`84–150 px` headlines), animated per word or character on the exact VO frame, allowed to sit behind/beside foreground 3D layers or respond to camera shake.
  2. **Assembly / narration captions:** concise sense units (2–4 words, <= 24 chars), high-contrast legibility (`6 px` backdrop stroke or soft pill scrim), centered in `y 1290–1470`—**automatically suppressed** on beats where scene kinetic type already carries the narration (`hideBeats`).
- **Reading hygiene:** Hold newly introduced labels >= 24 frames (0.8 s). Clear outgoing text cleanly before incoming text overlaps it. Never set UI text below `30 px` at `1080` width.

## 5. Motion Serves the Focus (No Density Quota)

There is no motion-density score. Keep the stage calm and let motion go where the eye should go:
- **Every beat triggers on its key word** (or 1–3 frames before for anticipation).
- **While the narrator explains, move the thing being explained** (zoom push, part highlight, value count-up, one secondary ripple), not the background.
- **Backgrounds stay sparse:** a few faint shafts, a few small slow embers or bokeh dots, no large drifting particles, no pulsing glows, no stage camera push unless a beat calls for it. If a still frame looks busy at `270×480`, remove background motion first.
- A still hold is fine when the voice carries the beat. Never add movement only to avoid a quiet second.

