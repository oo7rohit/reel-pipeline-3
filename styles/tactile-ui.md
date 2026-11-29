# Style Pack: Tactile UI & Kinetic Cutaway (`@speedy_devv`)

Suited to consumer tech, software systems, everyday devices, and snappy explainers where physical X-rays meet Apple/Linear-grade interactive UI.

## Visual Signature

- **Rich layered surfaces, never bare black:** Use `<StudioBackdrop>` (`src/kit/TactileUI.tsx`) for a dark slate/charcoal gradient with radial studio glow behind the focal device + dot or blueprint grid + subtle vignette, or switch to bright architectural off-white/cream studio tokens when light-mode UI fits the story.
- **Authentic hardware & UI craft:** Use `<DeviceFrame>` (real device bezels, corner radii, side buttons, Dynamic Island, glass sheen, X-ray trace mode), `<GlassCard>` (`backdropFilter`, `1px` specular rim, elevation shadow), `<LeaderPin>` technical callouts, electrode/trace grids, live numeric readouts (`countUp`), and tactile button presses.
- **Integrated kinetic hook & callouts:** Bold geometric sans headlines (`Inter` / `Plus Jakarta Sans` / `Space Grotesk` weight 800) building word-by-word or line-by-line right in the scene during `0.0–1.5 s`, paired with mono technical badges (`JetBrains Mono`) and animated `<LeaderPin>` callouts.

## Motion Grammar

- **Crisp spring pops (`motion2d.ts` `spring2d`, `pop`):** Cards, layers, and badges snap in over `8–14` frames (`freq: 2.8–3.3, damp: 0.58–0.66`), slightly translating (`+28px → 0`) and scaling (`0.92 → 1.0`).
- **2.5D camera continuity (`<CameraHtml>` / `<LayerHtml>` or `<Camera>` / `<Layer>`):** Never hold a locked-off flat SVG. Use `<CameraHtml>` + `<LayerHtml depth={0.35 | 1.0 | 1.3}>` (or `<Camera2D>`/`<Layer2D>`) when rendering HTML glassmorphic cards (`backdropFilter`), `<canvas>`, and `<KineticHook>`, with gentle continuous zoom pushes, whip-pans (`whip2d`), subtle handheld micro-drift (`0.25`), and impact `shake2d` synced to kinetic slams.
- **Exploded layer reveals & live micro-states:** Split a phone/card/system along Z or Y in staggered waves (`stagger2d`); highlight active signal paths with `<SignalPath>` / `drawPath()` (animated glow stroke + traveling pulse dot); roll numbers dynamically (`countUp`).
- **Continuous micro-life:** Every second has multiple moving elements (pulse waves, shifting cursor/finger targets, reactive meters, parallax particles).

## Anti-Patterns to Reject

- Thin 4 px wireframe rectangles floating alone on flat `#0B0F17`.
- Generic icons inside colored circles standing in for real UI or hardware.
- Static bottom captions carrying all visual energy while the top 60% sits frozen.
