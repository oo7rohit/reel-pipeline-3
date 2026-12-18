# reel-pipeline-3 on Linux (Claude Code cloud sessions)

Use this when a reel is built in a Claude Code cloud session instead of on the Mac. The session runs on a Linux VM with a fresh checkout of this repo. Nothing from your Mac exists there unless it was pushed or uploaded.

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
3. Network access: the setup needs network for pip, npm, apt, the PyTorch index and Google Drive. The default for a new environment is Trusted. Check that it allows these hosts.
4. Environment variables (`.env` format, one `KEY=value` per line). None are needed for the base install. Add the Google Drive ones below if you want Drive.

Cloud environments have no separate secrets store. Values are readable by anyone using the environment, so do not share the environment.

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
| `RCLONE_CONFIG_GDRIVE_TOKEN` set | rclone (apt), then checks `gdrive:` |
| `blender`, `blender_scene` | nothing (prints a notice: runs on the Mac) |
| `ai_video`, `ai_image` | nothing (prints a notice) |
| `timing` | nothing (prints a notice: whisper-cli is not built here) |

Remotion's first render downloads its own headless Chrome. If it fails with a missing shared library, install the packages it names with apt and rerun.

## Google Drive

A cloud session cannot be reached from outside: there is no SSH. Files leave a session in two ways only: through git (small files), or by uploading them to a service the session can reach. Google Drive is that service. There are two ways to connect it. Try Option A first.

### Option A: the Google Drive connector (try first)

1. In claude.ai, open Settings → Connectors (or the + menu in the chat box). Add **Google Drive**, sign in with your Google account, and allow access.
2. Start a new cloud session on this repo and ask: "List my 5 most recent Google Drive files." Check that the names match your Drive.
3. If it lists your files, ask it to upload a small test file, then look for that file at drive.google.com.
4. If the session says it has no Drive tools, use Option B. Connectors do not always reach cloud sessions.

Use the connector only for small text files. Its file contents pass through the chat, which cannot hold large audio or images. Use Option B for those.

### Option B: rclone, with a token in the environment variables

Steps 1 and 2 happen on your Mac. Step 3 happens in the cloud environment settings. Do them in this order.

**Step 1: on your Mac, connect Google Drive to rclone (once)**

```bash
brew install rclone
rclone config
```

Answer the prompts:
- `n` (new remote)
- name: `gdrive`
- storage type: `drive` (Google Drive)
- client_id: press Enter (blank)
- client_secret: press Enter (blank)
- scope: `1` (full access)
- root_folder_id: press Enter (blank)
- service_account_file: press Enter (blank)
- Edit advanced config: `n`
- Use auto config: `y`. A browser opens. Sign in and click Allow.
- Configure as a team drive: `n`. Confirm with `y`, then `q` to quit.

**Step 2: on your Mac, find the token**

```bash
rclone config file                 # shows where the config file is
grep '^token' ~/.config/rclone/rclone.conf
```

The second command prints one line that starts with `token = {"access_token":...`. Copy everything after `token = `. Do not paste it into a chat. It works like a password.

**Step 3: in the cloud environment settings, add three variables**

Open the cloud environment you use for this repo, and find its environment variables box. The box takes one `KEY=value` per line. Add these three lines, and put the token from step 2 inside the single quotes:

```
RCLONE_CONFIG_GDRIVE_TYPE=drive
RCLONE_CONFIG_GDRIVE_SCOPE=drive
RCLONE_CONFIG_GDRIVE_TOKEN='paste the token from step 2 here'
```

Save. Each session reads these variables when it starts, so start a new session after you save.

**Step 4: test it**

In a new session, run:

```bash
rclone about gdrive:
```

Or run `scripts/setup_linux.sh --reel <dir>`, which runs the same check. Seeing your Drive storage totals means it works.

**Using it**

Upload from the cloud session:

```bash
rclone copy out/navic_ig.mp4 gdrive:reel-pipeline/navic/ --progress
```

Download to your Mac: the simplest way is to open drive.google.com and download the file. Or, with rclone on the Mac (same setup as step 1):

```bash
rclone copy gdrive:reel-pipeline/navic/ ./out --progress
```

**Things to know**
- The token gives access to your whole Drive. Keep the cloud environment private, and only upload into `reel-pipeline/`.
- If the connection stops working after about a week, your Google OAuth app may be in "Testing" status, where tokens expire after 7 days. Repeat step 1, then update the variable in step 3.

## Getting results back

| Size | Route |
|---|---|
| Scripts, reports, PNG stills, small MP4s (well under 50 MB) | Commit and push a branch, then open a PR. Pull with `git fetch origin <branch>`. |
| Final masters (146 MB to 2 GB here) | Upload to Google Drive (connector, or rclone), then download it on the Mac. GitHub rejects single files over 100 MB. |
| Approved frames, voiceover audio and other files git does not track | Not committed. Upload with rclone to Google Drive; see "Files git does not track". |

Anything not pushed or uploaded is lost when the session ends.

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

The voiceover audio and the approved scene frames are not in git. They live in Google Drive. See "Files git does not track" below.

## Files git does not track

The voiceover audio (`assets/vo/`) and the approved scene frames (`pipeline/approved_frames/`) are large binary files. They go to Google Drive, in the same layout as the repo, under `reel-pipeline/<slug>/`. Use rclone for them (Option B above), not the connector.

Both sides need the rclone setup from Option B. The Mac uses its own rclone config. The cloud session uses the environment variables from Option B, step 3.

On the Mac, from the repo root, after the audio and frames are approved:

```bash
rclone copy reels/<slug>/assets/vo gdrive:reel-pipeline/<slug>/assets/vo --progress
rclone copy reels/<slug>/pipeline/approved_frames gdrive:reel-pipeline/<slug>/pipeline/approved_frames --progress
```

In the cloud session, before building nodes that need them:

```bash
rclone copy gdrive:reel-pipeline/<slug>/assets/vo reels/<slug>/assets/vo --progress
rclone copy gdrive:reel-pipeline/<slug>/pipeline/approved_frames reels/<slug>/pipeline/approved_frames --progress
```

`rclone copy` only adds and updates files. It does not delete anything, on either side.
