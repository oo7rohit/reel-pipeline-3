<!--
Kind: setup_world (`setup.world`, AI, route claude-code). Paste into section 9 of prompt.md.
Builds the shared atmospheric Stage preset, materials, reusable hero 3D/2D components, and camera handoff poses so every Act feels like one cohesive film.
-->
Build `remotion/src/world/` implementing every signature in `interfaces.md` (`Provide`):

0. **Bring in what the plan sourced first:** `pipe3 lib use <id>` for library components and `pipe3 assets get <id>` for CC0 models, HDRIs and surfaces named in `SCENES.md`/`PLAN.md` (`references/assets-and-reuse.md`). Restyle them to the locked look through props, `material`, and the Stage's light. Build only what is new.

1. **`StagePreset.tsx` (`ReelStage`):** Wraps `src/kit/Stage.tsx` with this reel's locked `StagePalette` (`bg`, `fog`, `zenith`, `warmStrip`, `coolStrip`, `bokeh`), tuned `rise`, lit `horizon` band, default exponential fog, and `nearBlur` / `soft` DOF config matching the approved style frame (`reports/style_frames/`).
2. **`materials.ts`:** Procedural PBR material factories (`MeshStandardMaterial` / `MeshPhysicalMaterial`) and seeded canvas roughness/normal detail maps (from `src/kit/realism/noise.ts`), or scanned surfaces via `<PbrMaterial>` (`src/kit/assets`) where the material must read as a real one (wood, brushed metal, concrete). No bare flat single-color plastic.
3. **`poses.ts`:** Named `StagePose` / 2D `<CameraHtml>` / `<Camera>` handoff presets (`POSE_ACT01_END`, etc.) shared between consecutive Acts.
4. **Shared hero components (`src/world/*.tsx`):** Build the recurring device, UI card, or architectural cutaway with authentic bevels, layers, emissive paths, and props-driven frame/state inputs (`no internal timing`).
5. **`src/previews/World.entry.tsx` (`WorldPreview`):** Renders a multi-angle showcase of `ReelStage` + every shared hero prop at `1080×1920`, inspects stills at `270×480` and full size against the locked style frame.
