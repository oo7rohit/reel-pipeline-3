<!--
Kind: assembly (AI, route claude-code).
Composites all Acts/renders, runs event-driven audio mixing (`pipe3 events` + `pipe3 mix`), runs QA, and exports Instagram H.264 + cover.
-->
**Produces:** `remotion/src/Master.tsx`, `remotion/src/previews/Master.entry.tsx`, `out/audio/events.json`, `out/audio/mix_master.wav`, `out/audio/mix_master_music_bed.wav`, `out/audio/mix_master_sfx.wav`, `out/{{REEL}}_master.mov`, `out/{{REEL}}_ig.mp4`, `out/cover.png`, `out/cover_1080x1350.png`, `out/caption_credits.txt`, `out/qa/qa.md`.

1. **Master composition (`Master.tsx`):** `1080×1920`, `30 fps`, length `TOTAL_FRAMES` (`beats.json` end + 0.6 s). Import Remotion Acts directly; place pre-rendered `.mov`/`.mp4` clips via `<OffthreadVideo>` aligned by 15-frame handles or exact cut frames from final `worked_N.md`.
2. **Tiered Captions (`src/kit/KineticType.tsx`):** Derive 2–4 word sense-unit chunks (`<= 24` chars) directly from `beats.json` word frames via `captionChunksFromBeats()` in `src/lib/beats` (or refine word-synced chunks without extending across pauses). Render via `<TieredCaptions fr={fr} chunks={...} hideBeats={[...]} enabled={captions} />` at `y 1290–1470` (`Inter 800`, `56–64 px`, high-opacity contrast pill). **Suppress captions automatically** on beats where scene-integrated `<KineticHook>` / kinetic type already displays the spoken words (`{{HIDE_CAPTION_BEATS}}`). Include a `captions` prop on `Master` so `mute_test` renders clean.
3. **Event-synced Audio (`pipe3 events` → `pipe3 mix`):**
   - Run `pipe3 events` to gather `EVENTS[]` from `remotion/src/steps/*.events.ts` into `out/audio/events.json`.
   - Bind any custom event mappings in `assets/sfx/cue_sheet.yaml` and run `pipe3 mix` to generate `out/audio/mix_master.wav` (phrase-merged VO ducking, stereo panning from `event.x`, −14 LUFS integrated, ≤ −1.5 dBTP). The same run writes the music-bed and SFX stems beside it; keep them and list their paths in the report so the creator can edit the sound by hand.
4. **Render & Mux:** Render `Master` silent ProRes 422 HQ → mux `mix_master.wav` → two-pass H.264 High (`20–26 Mbps`, `yuv420p`, `+faststart`, `AAC 320 kbps 48 kHz`) to `out/{{REEL}}_ig.mp4`. Export `out/cover.png` (and `1080×1350` centre crop).
5. **Automated QA (`out/qa/qa.md`):**
   - `pipe3 inspect assembly`.
   - Verify Frame-0 `270×480` readability, captionless mute-test sheet, safe-zone overlays, OCR/pixel claim check (zero `[[…]]`), seam continuity, AI-clip corner watermark check, `ebur128` loudness, and `assets/LICENSES.md` credits (`out/caption_credits.txt`).
6. **Library record:** `pipe3 lib record --cut <cut>` records every reused component and library asset this cut contains, with its version (skip with a note if no asset library is configured).
