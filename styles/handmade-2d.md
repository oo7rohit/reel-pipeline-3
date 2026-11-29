# Style Pack: Handmade 2D

Suited to personal stories, playful conceptual analogies, warmth, and illustrated character or object fables.

## Visual Signature

- **Visible handcraft in the geometry:** Drawn via `<canvas>` or perturbed SVG paths with subtle seeded irregularity in strokes and silhouettes, procedural paper grain texture generated once (`useMemo`) and reused, and warm cohesive palette with one directional light casting consistent soft shadows across paper layers.
- **Layered depth:** Foreground silhouettes, mid-ground actors/props, and textured backdrop layers separated via `<Camera>` + `<Layer depth={...}>` (pure SVG) or `<CameraHtml>` + `<LayerHtml depth={...}>` (canvas/mixed) parallax.

## Motion Grammar

- **Hold-frame boil on twos/threes:** Re-jitter outlines deterministically every `2–3` frames (`Math.floor(frame / 2)`) using seeded noise so drawings breathe with stop-motion life without random flicker across re-renders.
- **Squash, anticipation & follow-through:** Give entrances physical wind-up and crisp spring settle (`motion2d.ts`).

## Anti-Patterns to Reject

- Applying a paper-noise PNG overlay on top of sterile geometric vectors.
- Characters or illustrations standing frozen on screen for >1.5 s while the voice narrates.
