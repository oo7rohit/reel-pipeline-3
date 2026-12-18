# The Production Graph (`graph.yaml`) & CLI (`pipe3`, `rp3`)

`pipeline/graph.yaml` maps every node, its dependencies, executor (`ai` or `human`), kind, suggested route, and exact output contracts. Node completion state lives in `nodes/<id>/worked_N.md` and `review_N.md` (synced to `pipeline/status/<id>.json` for optional board viewing via `rp3 sync`).

## 1. Top Level

```yaml
reel: my_reel
title: "My Reel"
fps: 30
size: [1080, 1920]
handles: 15
beats_file: assets/vo/beats.json
style_tokens: shared/style_tokens.json
style_pack: tactile-ui                  # tactile-ui | luminous-3d | realistic-3d | editorial-collage | handmade-2d | custom
blender_defaults:
  scene_script: blender/scene.py
  render: {engine: eevee, samples: 24, view_transform: AgX, shadows: true, raytracing: true}
nodes: [...]
```

## 2. Node Schema

```yaml
- id: act01.hook
  title: "Act 1 (Hook): <what happens>"
  executor: ai                          # ai | human
  kind: threejs                         # setup_world | setup | remotion | threejs | dataviz | manim | blender_scene | blender | ai_video | ai_image | conform | stock | sound | assembly | asset | intake | timing
  route: claude-code                    # claude-code | either | chat+harness | creator
  group: build
  step: "01-03"
  beats: [b01, b02, b03]
  needs: [setup.remotion, setup.world]
  prompt: nodes/act01.hook/prompt.md
  # packet: nodes/s04.blender/prompt.md # human nodes use `packet`
  # mode: stand_in                      # human nodes: block (default) | stand_in
  # stand_in: nodes/s04.blender/standin_prompt.md
  outputs:
    - {path: remotion/src/steps/Act01.tsx, check: file}
    - {path: remotion/src/steps/Act01.events.ts, check: file}
    - {path: remotion/src/previews/Act01.entry.tsx, check: file}
    - {path: renders/three/act01.mov, check: video, frames: auto}
```

Scene approval: the graph carries a `scenes.proof` node and a `scenes.approve` human gate (`gate: true`); every act node lists `scenes.approve` in `needs`, and its prompt names its approved frames (`pipeline/approved_frames/<scene>.png`). See `planning.md` §2a.

Validation rules (`pipe3 validate`):
- Lowercase, unique IDs (`^[a-z0-9][a-z0-9._-]*$`).
- Acyclic dependency graph (`needs`).
- **One owner per file** across all `outputs` (`rp3 apply` refuses writes outside owned outputs).
- AI nodes require `prompt:`; human nodes require `packet:` (or `gate: true`).
- `beats` must exist in `beats.json`.

## 3. Output Checks

| `check` | Verifies | Options |
|---|---|---|
| `exists` | File/glob exists | |
| `file` | Non-empty file | |
| `json` | Valid JSON + required keys | `keys: [...]` |
| `image` | Dimensions | `size: [w, h]` or `any` |
| `video` | `ffprobe` size, fps, exact frames, alpha | `frames: N \| auto \| beats`, `frames_min`, `size`, `fps`, `alpha: true` |
| `audio` | Audio stream present + min seconds | `min_seconds` |
| `png_sequence` | Contiguous `####.png` frames | `frames`, `start` (default 1), `size` |
| `anchors` | Frame-indexed JSON anchor map | `frames`, `anchors: [...]` |

## 4. Commands (`pipe3` and `rp3`)

Run from the reel root (or pass `--reel DIR`).

### `pipe3`
| Command | Purpose |
|---|---|
| `pipe3 init DIR --title T` | Initialize v3 folder structure, starter `graph.yaml`, `beat_map.yaml`, `style_tokens.json`, checklists |
| `pipe3 beats [--list] [--realign]` | Transcribe VO (`whisper-cli`) + align words (`MMS_FA`), or build `beats.json` + `vo_full.wav` |
| `pipe3 frames ID\|BEAT` | Print exact scene frame numbers (clip length, offset, every word frame) |
| `pipe3 validate` | Validate `graph.yaml`, outputs, and cycles |
| `pipe3 status [--json]` | Show effective graph state (`ready`, `your turn`, `blocked`, `stale`, `done`, …) |
| `pipe3 next [--json]` | Machine-readable runnable, stale, stand-in, and creator queues |
| `pipe3 queue [--write]` | Print (or write `pipeline/HUMAN_QUEUE.md`) ordered human tasks |
| `pipe3 set ID STATE` | Manually update a node state (`pending`, `running`, `review`, `done`, `stand_in`, `failed`, `progress`) |
| `pipe3 check ID` | Run all output contract checks for node `ID` |
| `pipe3 deliver ID [--file PATH]` | Deliver and validate a human node's output (bumping version and marking done) |
| `pipe3 approve ID [--note TEXT]` | Approve a human gate or output node as `done` |
| `pipe3 reset ID [--down]` | Reset node `ID` (and optionally its descendants) to `pending` |
| `pipe3 inspect ID [--keyframes F1,F2,...]` | Extract start/end/key-word stills, 30-frame temporal motion strip, 270×480 phone thumb, safe-zone overlay, YAVG flicker & dead-void % into `nodes/ID/stills/inspect/` |
| `pipe3 board OUT.png [--title T] IMG1\|lbl1 ...` | Build labeled contact board for style frames or key-frame beat sheets |
| `pipe3 events` | Collect `EVENTS` from `remotion/src/steps/*.events.ts` into `out/audio/events.json` |
| `pipe3 mix [--cue assets/sfx/cue_sheet.yaml]` | Mix `vo_full.wav`, `bed.wav`, and event-synced SFX with pan + phrase-merged ducking into −14 LUFS `out/audio/mix_master.wav`, plus `mix_master_music_bed.wav` and `mix_master_sfx.wav` stems in the same folder for hand editing |
| `pipe3 conform CONFIG` | Fit AI/external clips to frame grid (`conform_ai.py`) |
| `pipe3 kit [DIR]` / `pipe3 shot-config [ID]` | Prepare Blender kit packets and shot JSON configs |
| `pipe3 dot` | Output Graphviz DOT diagram |
| `pipe3 log [-n N]` | Show recent `pipeline/events.log` entries |

### `rp3`
| Command | Purpose |
|---|---|
| `rp3 status [--json]` | Show node states (`to do`, `waiting`, `to review`, `fix`, `done`, `blocked`), history, runnable nodes, and creator tasks |
| `rp3 pack ID [--review \| --fix \| --standin]` | Copy prompt + external context into `nodes/ID/pack/` for external chats |
| `rp3 apply ID REPLY.md [--write] [--skip-refused] [--skip-problems]` | Apply `### FILE:` blocks from a saved external chat reply safely within node lane |
| `rp3 sync [--dry-run]` | Sync node-folder states into `pipeline/status/<id>.json` |
