# Style Pack: Editorial Collage

Suited to history, investigative stories, economics, policy, supply chains, and multi-source evidence explainers (Vox / Johnny Harris look).

## Visual Signature

- **Tactile desk & paper stack:** Warm textured paper/cork/archival surface filling `1080×1920`, layered torn/cut newspaper clippings, halftone photography, crisp archival documents, and verified maps.
- **Physical cutouts:** Every clipping carries an off-white/cream paper border, subtle deckled or irregular outline, and soft offset drop shadow scaled to its Z-elevation above the board.
- **Annotation as focus:** Hand-drawn marker circles, highlighter sweeps, red string/pin connections, and typed mono evidence tags in one hot accent color (`red` or `amber`) pointing directly at the proof.

## Motion Grammar

- **Stepped tactile placement (12 fps on twos + smooth 30 fps camera):** Pieces slide, drop, and settle with slight positional overshoot and subtle rotation settle (`spring2d`); marker strokes draw smoothly (`drawPath` / `strokeDashoffset`); pins drop with brief wobble; `<CameraHtml>` (`<Camera2D>`) + `<LayerHtml>` glide continuously across one large assembled evidence board rather than hard-cutting between isolated collages.

## Anti-Patterns to Reject

- Clean flat unshadowed rectangles crossfading like a slide deck.
- Fabricated newspaper headlines or fake outlet screenshots (verify real headlines or render cleanly marked conceptual cards per `film_rules.md`).
