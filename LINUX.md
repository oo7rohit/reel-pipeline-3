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

1. The reel folder must be inside the checkout the session clones. Decide where reel folders live (see "Open decision" at the end).
2. Plan the reel as usual. Plan-only tools come after planning, because the plan says which tools a reel uses.
3. Install what the plan needs:

   ```bash
   scripts/setup_linux.sh --reel productions/<slug>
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

No Google Drive connector is installed in this session, so the route is rclone with the token in environment variables. Use your own Drive, not a shared one.

On your Mac (one time):

```bash
brew install rclone
rclone config            # n (new remote), name: gdrive, type: drive, scope: drive (full access)
```

Finish the browser sign-in. Then open `~/.config/rclone/rclone.conf` and copy the `token` value for `gdrive`. It is a JSON string that includes a refresh token. Treat it as a password.

In the cloud environment, add these lines (quote the token, because it contains quotes and braces):

```
RCLONE_CONFIG_GDRIVE_TYPE=drive
RCLONE_CONFIG_GDRIVE_SCOPE=drive
RCLONE_CONFIG_GDRIVE_TOKEN='{"access_token":"...","refresh_token":"...", ...}'
```

Then start a session and run `scripts/setup_linux.sh --reel <dir>`. It prints whether `gdrive:` works. You can also check by hand with `rclone about gdrive:`.

Things to know:
- **Token expiry.** If your Google OAuth app is in Google's "Testing" status, refresh tokens expire after 7 days. Then you must redo the `rclone config` sign-in and update the variable. Publishing your own OAuth client avoids this.
- **Service accounts do not fit personal Drive.** As far as I know they have no storage quota in a personal My Drive, so uploads fail. Use the OAuth token above.
- **Use a folder.** Upload into a dedicated folder such as `gdrive:reel-pipeline/<slug>/`. Do not point rclone at all of Drive.

Upload from the cloud session, download on the Mac:

```bash
rclone copy out/navic_ig.mp4 gdrive:reel-pipeline/navic/ --progress    # cloud
rclone copy gdrive:reel-pipeline/navic/ ./out --progress               # Mac (same rclone setup)
```

## Getting results back

| Size | Route |
|---|---|
| Scripts, reports, PNG stills, small MP4s (well under 50 MB) | Commit and push a branch, then open a PR. Pull with `git fetch origin <branch>`. |
| Final masters (146 MB to 2 GB here) | Upload to Drive with rclone, then download on the Mac. GitHub rejects single files over 100 MB. |
| Anything the Mac needs to continue | Commit `beats.json`, `whisper_words.json` and approved frames, so the Mac and the cloud see the same state. |

Anything not pushed or uploaded is lost when the session ends.

## Known gaps

- **Timing.** `pipe3 beats` needs whisper-cli and the MMS alignment model. The setup does not build them. Run timing on the Mac and commit its outputs.
- **Blender.** Its scene and shot scripts still use Mac paths (`/Applications/Blender.app`, `/Users/rohitagrawal/...`). The creator runs Blender on the Mac.
- **Hard-coded paths.** Many scripts in the reel folders use `/Users/rohitagrawal/...` or `/opt/homebrew/bin/ffmpeg`. Those break on Linux. Use relative paths or `PATH` lookups.
- **Renders.** Remotion scripts pass `--gl=angle`, which was set for the Mac. It may need changing on Linux. Test a single still first: `npx remotion still <entry> out.png --frame=0`.
- **GPU.** The cloud VM has no GPU that this setup uses. Renders are CPU renders.

## Open decision

Reel folders (`productions/<slug>/`) live in the social_videos folder on the Mac, which is not a git repo. A cloud session can only see what is in the repo it clones. Pick one:

- put reel folders inside this repo under `reels/<slug>/`, or
- make a separate private repo for reels, and clone it next to this one.
