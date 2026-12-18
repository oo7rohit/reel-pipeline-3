# Event-Synced Sound & Audio Mastering

With no presenter on camera, sound sells weight, scale, and cut momentum. In `reel-pipeline-2`, `setup.sound` guessed SFX timestamps from `PLAN.md` before scenes existed and synthesized everything as raw sine beeps. In `reel-pipeline-3`, **visual constants drive audio timestamps** and **real foley comes first**.

## 1. Two-Stage Sound Pipeline

### Stage A (`setup.sound`, after `timing`)
1. **Select or craft the music bed (`assets/music/bed.wav`)**:
   - Match the pacing arc: subtle pulse in the opening hook, tension lift at the 8–15 s re-hook, dynamic energy through the climax, clean resolution tail.
   - Instrumental only, 48 kHz, measured integrated LUFS logged in `worked_N.md`.
2. **Build the Sound Palette (`assets/sfx/sound_palette.md` + `assets/sfx/*.wav`)**:
   - **Priority 1 — Real on-disk recordings first:** Search `assets/sfx/`, the bundled 17-clip starter library (`$SKILL/kit/audio/sfx/catalog.json`), and workspace foley libraries (such as `skills/cstack/skills/video-edit/assets/sfx/` or free CC0 Freesound recordings logged in `assets/LICENSES.md`). Real clicks, camera shutters, mechanical relays, paper snaps, and deep air whooshes outperform bare oscillator beeps.
   - **Priority 2 — Layered DSP (`kit/audio/designed.py` + `dsp.py`):** Use synthesized stems (`sub_drop`, `riser`, `data_chatter`, `radio_pulse`, `chime`, `scramble`, `dive`, `telegraph` — `dsp.cue()` resolves phrases against `assets/vo/beats.json`) tuned to the music bed's musical key (e.g. F minor by default) for sci-fi/digital/data moments that real recordings cannot cover. Label synthetic cues clearly in `cue_sheet.yaml`.
   - **Priority 3 — Creator recording (`asset` node):** If the reel shows a recognizable real machine sound that free sources lack, mark it as a human `asset` node.

### Stage B (During visual acts & `assembly`)
1. **Export `EVENTS[]` from scene animation constants (`src/lib/events.ts`):**
   Every visual act (`ActNN.tsx` + `ActNN.events.ts`) exports `EVENTS: SoundEvent[]` (`{id, fr, dur?, what, x?}` where `fr` is the exact contact/slam frame—e.g. `arrive(move)` or `wordFrame(...)`—not the start of a slow approach, and `x` is `-1..1` horizontal screen position).
2. **Dump & bind (`pipe3 events` → `assets/sfx/cue_sheet.yaml` → `pipe3 mix`):**
   - `pipe3 events` collects every act's `EVENTS[]` into `out/audio/events.json`.
   - `assets/sfx/cue_sheet.yaml` maps `event_id` (or `kinds:` fallback) → `{file, variants?, gain_db, pan?, pitch_semitones?, pitch_var?, offset_frames?, fade_in?, fade_out?, max_dur?}`.
   - `pipe3 mix` (`scripts/mix_audio.py`) renders `out/audio/mix_master.wav`, and beside it two stems the creator edits by hand: `out/audio/mix_master_music_bed.wav` (the bed as placed: gain, ducking, fades) and `out/audio/mix_master_sfx.wav` (every placed SFX at its time, pan, pitch and gain). Both are full-length from 0 s, carry the master's make-up gain, and are 32-bit float (no limiter, so they never clip). Laid in an editor with `assets/vo/vo_full.wav` at 0 s, the three tracks rebuild the mix. A stem with nothing in it (no bed, no placed SFX) is not written, and a stale one is removed.
   - **Always deliver the stems with the master.** The creator often likes some parts of the sound and not others, and fixes those by hand rather than by describing them to an agent. Point to the stem paths when reporting a mix; do not merge, delete or overwrite them with a single file.

## 2. Mixing Rules (Measured via `ebur128`)

- **Preserve vocal dynamics:** Keep `vo_full.wav` natural (80 Hz high-pass, gentle static gain, no aggressive brickwall compression that flattens speech LRA).
- **Phrase-merged music ducking:** Compute the VO loudness envelope and merge gaps shorter than ~0.45 s so the bed ducks cleanly per spoken phrase (`-16` to `-20` dB relative to VO), rising smoothly into silent beats instead of pumping between syllables.
- **Avoid masking key words:** Place transient hits (`thud`, `click`, `whoosh`) on visual contact or slightly ahead of heavy consonants, and stereo-pan UI/spatial cues using `event.x` (`-0.7..+0.7`) so speech stays centered and clear.
- **Vary repeated cues:** Never trigger the exact same transient back-to-back without subtle variation—use `variants: [...]` rotation or `pitch_var: 1.5` (deterministic semitone variation across repeat hits) in `cue_sheet.yaml`.
- **Mastering spec:** Two-pass linear `loudnorm` + gentle lookahead peak limiter (`limit=0.82`) targeting **−14.0 LUFS (±0.5) integrated**, **true peak ≤ −1.5 dBTP**, verified with `ffmpeg -af ebur128=peak=true`.
