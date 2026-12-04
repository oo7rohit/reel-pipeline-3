<!--
Template for pipeline/film_rules.md. Filled AFTER `discover` and `style` lock the visual bar.
Pasted IN FULL into section 4 of every node prompt so every prompt stands alone. Keep under ~110 lines.
-->
### The film

- **Topic:** {{one or two sentences}}
- **Format:** 9:16 vertical, 1080×1920, 30 fps, **{{TOTAL}} s**. Audience: tech-curious viewers on Reels/Shorts.
- **Script:** final. Never alter narration wording.
- **Locked style (`{{STYLE_PACK}}`):** {{describe the locked style frame: world/backdrop, lighting, materials, typography, texture, and why it matches `reports/style_frames/`}}

### Visual & Kinetic Standards

1. **The picture explains; the voice confirms.** With the sound off, each beat reads from physical action and cause-and-effect. Real objects, interfaces, and cutaways over bare symbolic icons.
2. **Full-bleed 1080×1920 composition.** Atmosphere, gradient sky/ground, grids, parallax layers, depth-of-field foreground, and light fill 100% of `1080×1920`—never leave an empty black bottom third.
3. **UI-safe focal core:** Keep critical readable labels, text, and focal silhouettes inside `x 80–940, y 240–1260` (upper-half centered `x 80–1000` above `y 1080`; avoid top `<220`, bottom `>1500`, right rail `x>930 & y>1080`, and caption band `y 1290–1470`).
4. **Physical weight & dense motion:** Animate with springs (`spring2d`/`pop`), wind-up anticipation (`anticipate`/`move`), staggered multi-part motion (`stagger2d`/`plan`), secondary mechanics (`hinge`/`spin`/`screw`), camera movement (`<Camera>` / `rig()`), and `Shutter` blur. Avoid static holds > 1.2 s.
5. **Colour has meaning:** Keep colour roles consistent across every Act; one brightest accent leads the eye.
6. **Never fabricate:** No invented numbers, logos, sources, dates, or screenshots of real outlets. Mark missing verified figures `[[SOURCE NEEDED]]`.

### Claim limits (mandatory)

- {{claim → exact on-screen rule}}

### Channel character (delete unless the creator turned it on)

- Moments, and no others: {{act · VO frames · words · pose · expression}}.
- Full screen at `PLACEMENT` from `src/mascot/look`; hard cut in and out; posed from its first frame.
- Behind it: this act's world, blurred and dimmed, nothing else competing. Captions carry on.
- Mouth from `ActNN.mouth.json`. Never change the voiceover. Don't edit `src/mascot/`.

### Palette (`shared/style_tokens.json` — import `C`, never hardcode hexes)

| Token | Hex | Role in this film |
|---|---|---|
| `bg` / `bg_fog` | {{hex}} / {{hex}} | Base stage & atmospheric depth fog |
| `surface` / `surface_hi` | {{hex}} / {{hex}} | Card/device housings and elevated bevels |
| `line` | {{hex}} | Blueprint grids, axes, subtle hairlines |
| `text` / `text_dim` | {{hex}} / {{hex}} | Primary headlines/labels / secondary units & annotations |
| {{accent}} | {{hex}} | {{what the eye follows}} |

### Typography & Timing

- Fonts: `{{FONT_SANS}}` (500 labels, 800 headlines), `{{FONT_MONO}}` (units, callouts). Minimum size `30 px` at `1080` width; hook headlines `84–144 px`.
- Hold every newly introduced label ≥ 24 frames; clear outgoing text before incoming overlaps.
- Timings derive strictly from `assets/vo/beats.json` (`wordFrame`, `beatStart`). Fire key hits on the word frame (or 1–3 frames early for anticipation).
- Export `EVENTS: SoundEvent[]` (`ActNN.events.ts`) from exact animation constants; components never play `<Audio>` directly.

### Environment

- macOS; `ffmpeg` at `/opt/homebrew/bin/ffmpeg`; Node 22 + Remotion (`remotion/`).
- Free/CC licences only, logged in `assets/LICENSES.md`; no watermarks or paid APIs.
