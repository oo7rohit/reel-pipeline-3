#!/usr/bin/env bash
# reel-pipeline-3 on Linux (Claude Code cloud sessions). See LINUX.md.
#
#   scripts/setup_linux.sh               base: ffmpeg + Python env with CPU torch
#   scripts/setup_linux.sh --reel DIR    base + only what DIR/pipeline/graph.yaml needs
#   scripts/setup_linux.sh --all         base + every optional tool
#   --dry-run                            print what would be installed; install nothing
#
# Never installed here: Blender, DaVinci Resolve, the Instagram stats script.
# Those stay on the creator's Mac.
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
REEL=""
ALL=0
DRY=0
KINDS=""

usage() { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --reel)    REEL="${2:?--reel needs a folder}"; shift 2 ;;
    --all)     ALL=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

say() { printf '[setup_linux] %s\n' "$*"; }
run() {
  if [ "$DRY" = 1 ]; then printf '[dry-run] %s\n' "$*"; else "$@"; fi
}

if [ "$DRY" = 0 ] && [ "$(uname -s)" != "Linux" ]; then
  echo "This script is for Linux. On macOS use scripts/setup.sh." >&2
  exit 1
fi

if [ -n "$REEL" ]; then
  [ -d "$REEL" ] || { echo "no such reel folder: $REEL" >&2; exit 1; }
  REEL="$(cd "$REEL" && pwd -P)"
fi

# Read the node kinds the reel's plan names, one per line. No plan yet = base only.
if [ -n "$REEL" ] && [ -f "$REEL/pipeline/graph.yaml" ]; then
  command -v python3 >/dev/null 2>&1 || { echo "python3 is needed to read the plan" >&2; exit 1; }
  KINDS="$(python3 - "$REEL/pipeline/graph.yaml" <<'PY'
import re, sys
kinds = set()
for raw in open(sys.argv[1], encoding="utf-8"):
    line = re.sub(r"\s+#.*$", "", raw)  # drop trailing comments
    m = re.match(r"\s*kind:\s*([a-z_]+)\s*$", line)
    if m:
        kinds.add(m.group(1))
print("\n".join(sorted(kinds)))
PY
)"
  say "plan kinds: $(printf '%s' "$KINDS" | tr '\n' ' ')"
elif [ -n "$REEL" ]; then
  say "no $REEL/pipeline/graph.yaml yet: base tools only. Run this again after planning."
fi

has_kind() {
  case $'\n'"$KINDS"$'\n' in
    *$'\n'"$1"$'\n'*) return 0 ;;
  esac
  return 1
}
want() { # true if the plan (or --all) needs any of the given kinds
  [ "$ALL" = 1 ] && return 0
  local k
  for k in "$@"; do has_kind "$k" && return 0; done
  return 1
}

NEED_NODE=0
NEED_MANIM=0
NEED_RCLONE=0
want remotion threejs setup setup_world dataviz && NEED_NODE=1
want manim && NEED_MANIM=1
if [ -n "${RCLONE_CONFIG_GDRIVE_TOKEN:-}" ]; then NEED_RCLONE=1; fi

# Notices for kinds that run elsewhere.
if has_kind blender || has_kind blender_scene; then
  say "LOCAL: Blender nodes run on the creator's Mac. Nothing is installed here for them."
fi
if has_kind ai_video || has_kind ai_image; then
  say "AI video/image clips come from the creator's chat tools, not from this setup."
fi
if has_kind timing; then
  say "timing: whisper-cli and the MMS alignment model are not installed here. Run 'pipe3 beats' on the Mac and commit assets/vo/beats.json, or see LINUX.md."
fi

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then SUDO="sudo"; fi

apt_install() {
  if [ "$DRY" = 1 ]; then printf '[dry-run] apt-get install (missing packages only): %s\n' "$*"; return 0; fi
  local p missing=()
  for p in "$@"; do dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p"); done
  if [ "${#missing[@]}" -eq 0 ]; then return 0; fi
  say "apt: ${missing[*]}"
  $SUDO apt-get update -qq
  $SUDO apt-get install -y -qq "${missing[@]}"
}

pip_install() {
  if command -v uv >/dev/null 2>&1; then
    run uv pip install -q --python "$SKILL_DIR/.venv/bin/python" "$@"
  else
    run "$SKILL_DIR/.venv/bin/python" -m pip install -q "$@"
  fi
}

setup_python() {
  local py="$SKILL_DIR/.venv/bin/python"
  if [ ! -x "$py" ] || ! "$py" -c "import sys" >/dev/null 2>&1; then
    if command -v uv >/dev/null 2>&1; then
      run uv venv --clear "$SKILL_DIR/.venv" --python 3.12 -q || run uv venv --clear "$SKILL_DIR/.venv" -q
    else
      apt_install python3-venv
      run python3 -m venv "$SKILL_DIR/.venv"
    fi
  fi
  # CPU torch. The default Linux wheel pulls several GB of CUDA libraries a cloud VM cannot use.
  pip_install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchaudio==2.11.1 \
    || { say "CPU torch index failed; using default (large) torch wheels"; pip_install torch==2.15.0 torchaudio==2.11.1; }
  pip_install -r "$SKILL_DIR/scripts/requirements.txt"
}

setup_manim() {
  apt_install libcairo2-dev libpango1.0-dev pkg-config
  pip_install "manim>=0.19,<0.20"
}

setup_node() {
  command -v node >/dev/null 2>&1 || apt_install nodejs npm
  if [ "$DRY" = 1 ]; then return 0; fi
  local major
  major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
  if [ "$major" -lt 18 ]; then
    echo "Remotion needs Node 18 or newer; found $(node -v 2>/dev/null || echo none). Install Node 20 LTS on the environment image, then rerun." >&2
    exit 1
  fi
  if [ -n "$REEL" ] && [ -f "$REEL/remotion/package.json" ]; then
    (cd "$REEL/remotion" && if [ -f package-lock.json ]; then npm ci; else npm install; fi)
  else
    say "remotion/ is not scaffolded yet. After the setup.remotion node runs: npm install --prefix <reel>/remotion"
  fi
}

setup_rclone() {
  command -v rclone >/dev/null 2>&1 || apt_install rclone
  if [ "$DRY" = 0 ]; then
    if rclone about gdrive: >/dev/null 2>&1; then
      say "Google Drive: remote 'gdrive' works"
    else
      say "Google Drive: remote 'gdrive' failed. Check RCLONE_CONFIG_GDRIVE_* in the environment (LINUX.md)."
    fi
  fi
}

say "base: ffmpeg and Python env"
if ! command -v ffmpeg >/dev/null 2>&1; then apt_install ffmpeg; fi
setup_python

if [ "$NEED_MANIM" = 1 ]; then
  say "plan needs manim"
  setup_manim
fi
if [ "$NEED_NODE" = 1 ]; then
  say "plan needs Remotion (Node)"
  setup_node
fi
if [ "$NEED_RCLONE" = 1 ]; then
  say "Google Drive env vars found: installing rclone"
  setup_rclone
fi

if [ "$DRY" = 0 ]; then
  command -v ffmpeg >/dev/null 2>&1 || say "WARNING: ffmpeg is still missing"
  say "done. Python: $SKILL_DIR/.venv/bin/python"
else
  say "dry run finished. Nothing was installed."
fi
