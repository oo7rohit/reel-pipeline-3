<!--
Kind: remotion (Tactile UI, kinetic type, 2.5D parallax, layered SVG/HTML/Canvas Acts).
-->
Build `remotion/src/steps/{{ACT}}.tsx`, `remotion/src/steps/{{ACT}}.events.ts`, and `remotion/src/previews/{{ACT}}.entry.tsx` (`{{ACT}}Preview`, `1080×1920`, `30 fps`, length `{{N}}` frames), rendering ProRes 422 HQ to `renders/remotion/{{act}}.mov` (exactly `{{N}}` frames).

- **Full-bleed world & 2.5D camera:** Never render flat diagrams on an empty `#0B0F17` rectangle. Anchor 2D scenes on `<StudioBackdrop>` (`src/kit/TactileUI.tsx`) and use `<CameraHtml>` + `<LayerHtml>` (aliased `<Camera2D>`/`<Layer2D>`, for HTML/CSS glassmorphic `backdropFilter` UI cards, `<canvas>`, and `<KineticHook>`) or `<Camera>` + `<Layer>` (for pure SVG scenes) from `src/kit/camera2d.tsx` with depth parallax (`0.3` atmospheric backdrop/grid, `1.0` primary mechanism/UI, `1.3` subtle foreground accents), gentle handheld drift (`0.2–0.4`), speed-ramped zooms, and impact `shake2d` on slams.
- **Tactile physics, hardware & kinetic type (`src/lib/motion2d.ts`, `src/kit/TactileUI.tsx`, `src/kit/KineticType.tsx`):** Frame real devices/UI in `<DeviceFrame>` and `<GlassCard>`, annotate with `<LeaderPin>`, draw glowing traces + pulses via `<SignalPath>` / `drawPath()`, and enter elements with `spring2d` / `pop`, `anticipate`, `slam2d`, `stagger2d`, and `countUp`. Use `<KineticHook>` for word-by-word synced openings. Keep every 1-second window visually alive (`pipe3 motion` checks movers/sec and zero dead voids).
- **UI-safe core:** Focal labels, callouts, and hero UI stay inside `x 80–940, y 240–1260` (upper centered `x 80–1000` above `y 1080`; keep `y 1290–1470` free when assembly captions show).
- **Event export (`{{ACT}}.events.ts`):** Pure TS file importing only `beats.ts` & `events.ts` (never `vo.ts`/React/DOM) exporting `export const {{ACT}}_EVENTS: SoundEvent[]` with 0-based VO frames (`wordFrame(...)`). Never play `<Audio>` inside step components.
- **Render & Inspect:**
  ```sh
  npx remotion render src/index.ts {{ACT}}Preview ../renders/remotion/{{act}}.mov --codec=prores --prores-profile=hq
  pipe3 check {{NODE}} && pipe3 inspect {{NODE}} && pipe3 motion {{NODE}}
  ```
