#!/bin/sh
# One-time setup: private Python environment for reel-pipeline-3 scripts.
set -e
SRC="$0"
while [ -L "$SRC" ]; do
  LINK_DIR="$(cd -P "$(dirname "$SRC")" && pwd -P)"
  SRC="$(readlink "$SRC")"
  case "$SRC" in
    /*) ;;
    *) SRC="$LINK_DIR/$SRC" ;;
  esac
done
DIR="$(cd -P "$(dirname "$SRC")" && cd .. && pwd -P)"
if [ ! -x "$DIR/.venv/bin/python" ] || ! "$DIR/.venv/bin/python" -c "import sys" 2>/dev/null; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --clear "$DIR/.venv" --python 3.12 -q || uv venv --clear "$DIR/.venv" -q
  else
    rm -rf "$DIR/.venv"
    python3 -m venv "$DIR/.venv"
  fi
fi
if command -v uv >/dev/null 2>&1; then
  uv pip install -q --python "$DIR/.venv/bin/python" -r "$DIR/scripts/requirements.txt" || \
    uv pip install -q --offline --python "$DIR/.venv/bin/python" -r "$DIR/scripts/requirements.txt"
else
  "$DIR/.venv/bin/python" -m pip install -q -r "$DIR/scripts/requirements.txt"
fi
echo "reel-pipeline-3 environment ready: $DIR/.venv"
