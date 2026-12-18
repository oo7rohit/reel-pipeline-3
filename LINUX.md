# reel-pipeline-3 on Linux (Claude Code cloud sessions)

Use this when a reel is built in a Claude Code cloud session instead of on the Mac. The session runs on a Linux VM with a fresh checkout of this repo. Nothing from your Mac exists there unless it was pushed or sent in the chat.

Status: written without a Linux test run. The first cloud session should check each step in this guide and fix what breaks.

## What runs where

| Piece | Cloud (Linux) | Mac (local) |
|---|---|---|
| Script, timing, plan, prompts, node reviews | yes | yes |
| Remotion stage builds and renders (`kind: remotion`, `threejs`, `setup`, `setup_world`, `dataviz`) | yes, after `setup_linux.sh --reel` | yes |
| Manim overlays (`kind: manim`) | yes, only if the plan has one | yes |
| Sound mix, conform, assembly, QA (`sound`, `conform`, `assembly`) | yes | yes |
| Stock and CC0 assets (`stock`, `asset`) | yes (needs network) | yes |
| Timing and word alignment (`pipe3 beats`, needs whisper-cli) | **no**: run on the Mac and commit `beats.json` | yes |
| Blender (`blender`, `blender_scene`, the `shot` harness) | **no**: creator runs it | yes |
| AI video and image clips (`ai_video`, `ai_image`) | **no**: creator's chat tools | yes |
| DaVinci Resolve (video-edit skill) | **no** | yes |
| Instagram stats (`analytics/ig_stats.py`, Keychain token) | **no** | yes |
| Instagram posting, final approvals | **no**: creator | yes |

Blender, DaVinci Resolve and the Instagram stats script stay on the Mac. `setup_linux.sh` never installs them.

## One-time setup (the cloud environment)

1. Connect the GitHub repo `oo7rohit/reel-pipeline-3`. Keep the environment private: anyone who can use it can read its variables.
2. Setup script: `scripts/setup_linux.sh`. This installs the base tools only: ffmpeg and a Python environment with CPU torch. The environment's setup script is cached, so the per-reel step below runs inside each session.
3. Network access: the setup needs network for pip, npm, apt and the PyTorch index. The default for a new environment is Trusted. Check that it allows these hosts.
4. Environment variables: none are needed. Do not put a Google Drive token here. See "Google Drive" below.

Cloud environments have no separate secrets store. Values are readable by anyone using the environment. There is no safe place for a Google Drive token in a cloud session, so none is used.

## Per reel

1. The reel folder is `reels/<slug>/` in this repo. Create it with `pipe3 init reels/<slug> --title "<title>"`. Git commits only code, text config and asset metadata; see "What gets committed" at the end.
2. Plan the reel as usual. Plan-only tools come after planning, because the plan says which tools a reel uses.
3. Install what the plan needs:

   ```bash
   scripts/setup_linux.sh --reel reels/<slug>
   ```

   Add `--dry-run` to print the decisions without installing. Add `--all` to install every optional tool (not Blender).

4. Run `pipe3` from the repo root afterwards. Do not run `pipe3` before step 2 or 3: if its venv check fails, it runs `scripts/setup.sh`, which installs CUDA torch (several GB) that a cloud VM cannot use.

What the script installs, by plan kind:

| Plan has | Installs |
|---|---|
| always | ffmpeg, Python env (`.venv`), CPU torch, `scripts/requirements.txt` |
| `manim` | `manim` 0.19.x (pip), cairo and pango headers (apt) |
| `remotion`, `threejs`, `setup`, `setup_world`, `dataviz` | Node (must be 18+), then `npm install` in `<reel>/remotion/` once it exists |
| `blender`, `blender_scene` | nothing (prints a notice: runs on the Mac) |
| `ai_video`, `ai_image` | nothing (prints a notice) |
| `timing` | nothing (prints a notice: whisper-cli is not built here) |

Remotion's first render downloads its own headless Chrome. If it fails with a missing shared library, install the packages it names with apt and rerun.

## Google Drive

No Google Drive token goes into a cloud session. There is no safe place to keep one there.

The Google Drive connector still works in a session. Claude can save and read small files in your Drive. The file contents pass through the chat, so large files do not fit: voiceover audio, approved frames and final videos are too large for it.

## What a cloud session works on

A cloud session works on one or a few nodes of a reel, not the whole video. It does not need the voiceover audio.

- **Code, plan and prompts:** from GitHub with the checkout.
- **Timings:** from GitHub. `assets/vo/beats.json` and `pipeline/beat_map.yaml` are committed as text, so the session has the word timings it needs.
- **Approved frames and other node inputs:** the orchestrator that starts the session sends them in as input. The node's prompt lists its required files. If one is missing, the session stops and tells you.

## Getting results back

**At the end of every node run, Claude sends the node's video output in the chat itself.** Keep it to about 30 MB, the size that has worked in the chat. If the output is larger, Claude compresses it first.

| What | Route |
|---|---|
| Node video output | Sent in the chat at the end, compressed to about 30 MB. |
| Stills and previews | Sent in the chat, compressed. |
| Code, scripts, reports, prompts | Commit and push a branch, then open a PR. Pull with `git fetch origin <branch>`. |

Anything not pushed or sent in the chat is lost when the session ends.

## Known gaps

- **Timing.** `pipe3 beats` needs whisper-cli and the MMS alignment model. The setup does not build them. Run timing on the Mac and commit its outputs.
- **Blender.** Its scene and shot scripts still use Mac paths (`/Applications/Blender.app`, `/Users/rohitagrawal/...`). The creator runs Blender on the Mac.
- **Hard-coded paths.** Many scripts in the reel folders use `/Users/rohitagrawal/...` or `/opt/homebrew/bin/ffmpeg`. Those break on Linux. Use relative paths or `PATH` lookups.
- **Renders.** Remotion scripts pass `--gl=angle`, which was set for the Mac. It may need changing on Linux. Test a single still first: `npx remotion still <entry> out.png --frame=0`.
- **GPU.** The cloud VM has no GPU that this setup uses. Renders are CPU renders.

## What gets committed

Each reel lives in `reels/<slug>/` in this repo. Git tracks:
- code and scripts: `.py`, `.ts`, `.tsx`, `.js`, `.mjs`, `.sh`, `.css`
- text config and prompts: `.md`, `.txt`, `.yaml`, `.yml`, `.json`, including `pipeline/graph.yaml`, the node prompts and the plan
- asset metadata: source and licence notes for downloaded assets (`SOURCES.md`, `LICENSES.md`, manifests)

Git does not track:
- binary files: images, audio, video, fonts, 3D models, HDRIs, `.blend` files
- downloaded asset files. Their metadata is committed, and the session fetches the file again when a node needs it.
- generated output and dependencies: `out/`, `renders/`, `stills/`, `pipeline/status/`, `node_modules/`, `.venv/`, `media_*/`

These rules are in `.gitignore`. A file type that is not on the list is ignored by default. If a new text type is needed, add it to `.gitignore`.

The voiceover audio is not in git, and cloud sessions do not need it. They use the timings in `assets/vo/beats.json`, which is committed.
