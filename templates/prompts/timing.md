# Timing: Word Alignment & Retention Audit (`start` mode)

**Needs:** `scripts/script.txt`, `assets/vo/vo_source.*`
**Produces:** `assets/vo/beats.json`, `assets/vo/vo_full.wav`, `pipeline/beat_map.yaml`, `reports/timing.md`

1. Run `pipe3 beats --list` to extract Whisper word timings.
2. Build `pipeline/beat_map.yaml` with clause-level beats (`b01`, `b02`, …), isolating the opening hook (`b01`) and second-beat reaction/escalation (`b02`), plus `caption_fixes` and intentional `gaps`.
3. Run `pipe3 beats` to write `assets/vo/beats.json` and `assets/vo/vo_full.wav`.
4. Write `reports/timing.md` with:
   - The beat table and words-per-second rate
   - Flag if total runtime > 90 s
   - Script retention check (from `references/lessons.md`):
     - Does `b01` (0–3 s) deliver a surprising claim or contradiction immediately?
     - Is `b02` (3–10 s) a short, concrete escalation rather than an abstract lecture?
     - Are there any mid-video recaps before bonus material?
5. Run `pipe3 check timing`, report results to the creator, and stop before `discover`.
