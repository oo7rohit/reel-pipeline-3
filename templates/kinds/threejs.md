<!--
Kind: threejs (3D Acts inside Remotion using Stage + Shutter + motion kit).
-->
Build `remotion/src/steps/{{ACT}}.tsx` (+ `{{ACT}}.scene.ts` if large), `remotion/src/steps/{{ACT}}.events.ts`, and `remotion/src/previews/{{ACT}}.entry.tsx`, rendering ProRes 422 HQ to `renders/three/{{act}}.mov` (exactly `{{N}}` frames).

- **Stage & Shutter (`src/world/StagePreset.tsx` + `src/kit/motion/shutter.tsx`):** Render inside `ReelStage` (never bare black canvas). Use `samples = samplesFor(pixelSpeed(cam, vo))` during fast moves, HDR `UnrealBloomPass` (`threshold >= 1.0`), `soft` DOF background layer where foreground/hero separates from backdrop, and single `NeutralToneMapping`.
- **Modelled detail & physical light:** Build beveled housings, recessed screens, connectors, cables, or layered internals with procedural roughness/normal maps. Emissive accents light neighbouring geometry via real `PointLight`s.
- **Real assets (`src/kit/assets/`):** Place fetched or library models with `<Model src fit anchor />` (metres, Y up; animation via `clip` + `time={vo / FPS}`), scanned surfaces with `<PbrMaterial dir />`, and photographed light with `<Stage hdri={{...}}>`. Files live under `remotion/public/assets/`; never load them with drei `useGLTF`/`useLoader`.
- **Motion kit (`src/kit/motion/`):** Choreograph parts with `move({antic, lock})`, `plan()`/`fly()`/`explode()`, `hinge()`, `spin()`, `screw()`, `energy(fr, hits)` lag curves, and `budget()`-capped ballistic `burst()`/`streaks()`/`ring()` punctuation (4–12 frames on physical hits).
- **Continuous camera:** Animate `rig()` / `orbit()` / `aim()` with log-space `mm` zooms, `whip` transitions, and trauma² `shake()` on impacts.
- **Determinism:** Pure function of `vo` / `frame`. Zero `Math.random()`, `Date`, or `useFrame` clocks. Verify 2 renders of a hero frame share identical MD5.
- **Event export (`{{ACT}}.events.ts`):** Pure module (no React/three/DOM) exporting `{{ACT}}_EVENTS: SoundEvent[]` from exact `arrive(m)` / `wordFrame()` constants.
- **Render & Inspect:**
  ```sh
  npx remotion render src/index.ts {{ACT}}Preview ../renders/three/{{act}}.mov --codec=prores --prores-profile=hq
  pipe3 check {{NODE}} && pipe3 inspect {{NODE}}
  ```
