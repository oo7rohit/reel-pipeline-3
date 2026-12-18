# Style Pack: Luminous 3D (`@charles.zhengg`)

Suited to invisible systems, physics, networks, microchips, signal processing, and micro-to-macro engineering explainers.

## Visual Signature

- **Atmospheric `Stage` (`kit/remotion/src/kit/Stage.tsx`):** Never render on a flat black void. Use the screen-space `Ground` shader (`rise` warm/cool scatter + lit `horizon` band), exponential fog (`fogExp2`) matching `fogColor`, a custom `PMREMGenerator` environment so dark metallic housings reflect subtle light strips (or a dim studio HDRI via `<Stage hdri>` when housings must read as real metal), and soft near-lens bokeh `puffs`.
- **Colour hierarchy (one hot accent):** Deep low-saturation atmospheric ground; **one primary accent** (e.g. gold/amber or electric cyan) carries what the viewer follows and lights its surroundings; secondary system colours carry distinct semantic roles.
- **Modelled physical assemblies:** Real bevels, housings, panel seams, cables, pins, and procedural canvas roughness/normal maps (`realism/noise.ts`). Never ship bare untextured boxes or spheres as hero hardware.
- **Optical depth & Shutter finish:** Use `Shutter` sub-frame motion blur (`blurSamples(pixelSpeed(...))`), `soft` half-res Gaussian background DOF layer (`BG_LAYER`), HDR linear-light `UnrealBloomPass` (threshold `>= 1.0` so only genuine emitters bloom), single `NeutralToneMapping`, and subtle `Finish` grain (prevents dark-gradient banding under Instagram compression).

## Motion Grammar

- **Continuous camera journeys (`camera.ts` `rig()`, `orbit()`):** Fly through apertures, swoop from macro hero close-ups to system-wide overviews, log-space focal length zooms (`35 mm → 85 mm`), speed-ramped `whip` transitions, and trauma² `shake()` on physical hits.
- **Engineered transformation (`parts.ts`, `mech.ts`, `time.ts`):** Components disassemble along staggered Bezier lanes (`plan/fly`), hinges swing and bounce (`hinge`), rotors spin smoothly (`spin`), bolts seat with recoil (`screw`, `latch`), and `energy(fr, hits)` ripples outward across primary, secondary (`fr - 3`), and ambient (`fr - 8`) layers.
- **Punctuation VFX (`physics.ts`, `fx.ts`, `budget.ts`):** Ballistic sparks, shockwave `ring()`/`shell()`, and velocity `streaks()` last 4–12 frames on physical contact and fade automatically via `budget()` when crossing the hero silhouette.

## Anti-Patterns to Reject

- Glowing shapes floating over empty dark ground with a blank bottom third (`y 1260–1920`).
- Bare `BoxGeometry`/`SphereGeometry` primitives without bevels, detail, or environment reflections.
- Constant slow drift without event-locked mechanical beats. Also avoid busy backgrounds: keep shafts faint, embers and bokeh few and small, with no big drifting motes or pulsing glows.
