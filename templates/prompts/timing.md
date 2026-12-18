# Timing: Word Alignment & Retention Audit (`start` mode)

**Needs:** `scripts/script.txt`, `assets/vo/vo_source.*`
**Produces:** `assets/vo/beats.json`, `assets/vo/vo_full.wav`, `pipeline/beat_map.yaml`, `reports/timing.md`

1. Run `pipe3 beats --list` to extract Whisper word timings.
2. Build `pipeline/beat_map.yaml` with clause-level beats (`b01`, `b02`, …), isolating the opening hook (`b01`) and second-beat reaction/escalation (`b02`), plus `caption_fixes` and intentional `gaps`.
3. Run `pipe3 beats` to write `assets/vo/beats.json` and `assets/vo/vo_full.wav`.
4. Write `reports/timing.md` with:
   - The beat table and words-per-second rate
   - Flag if total runtime > 90 s (tell the creator; Absolute Hot worked at 103 s, so do not cut only for length)
   - Script check against `references/lessons.md` §1–2:
     - Does `b01` (0–3 s) state a surprising true thing about an everyday object plainly?
     - Does one object carry the whole script?
     - Is there a plain-question re-hook in the middle, answered by something real?
     - Does the last line call back to the hook in its own words? Any mid-video recap?
5. Run `pipe3 check timing`, report results to the creator, and stop before `discover`.
