<!--
Kind: sound (node `setup.sound`, AI, route claude-code).
Prepares the music bed, real foley catalog mappings, and musical-key `designed.py` stems.
-->
Produces: `assets/sfx/sound_palette.md`, `assets/sfx/cue_sheet.yaml`, `assets/sfx/*.wav` (48 kHz), `assets/music/bed.wav`.

Read `$SKILL/references/audio-craft.md`.

1. **Music bed (`assets/music/bed.wav`):** Source free CC0/CC-BY instrumental music (log in `assets/LICENSES.md`) or build a textured pulsing bed covering `>= {{TOTAL}} s` with a clear lift at the 8–15 s re-hook and climax. Report integrated LUFS.
2. **Real foley first:** Inspect on-disk SFX catalogs (`$SKILL/kit/audio/sfx/catalog.json`, `$SKILL/../cstack/skills/video-edit/assets/sfx/`, `assets/sfx/`) or source CC0 Freesound clips for physical hits (clicks, mechanical relays, servo whirs, camera shutters, deep whooshes, thuds).
3. **Designed stems (`$SKILL/kit/audio/designed.py`):** Synthesize custom pitched risers, sub-drops, data chatter, radio pulses, or chimes in the music bed's musical key (`key: {{F minor}}`). Label synthetic assets clearly.
4. **Draft `assets/sfx/cue_sheet.yaml`:** Map logical event IDs (`hook_slam`, `whoosh_zoom`, `part_lock`, `ui_pop`, `data_tick`, etc.) to `{file, variants?, gain_db, pitch_semitones?, pitch_var?, max_dur?}` plus default `kinds:` fallbacks so `pipe3 events` + `pipe3 mix` automatically binds every Act's exported `EVENTS[]` to audio with natural variation!
5. **`assets/sfx/sound_palette.md`:** Document available event IDs and categories so visual Act authors name matching `id` and `kind` tags in `ActNN.events.ts`.
