"""Thin client for the asset-library skill's CLI (library.py), shared by `pipe3 assets` and `pipe3 lib`.

The library is optional: with no CLI found or no library root configured, `available()` says why and
callers carry on with the reel's own manifests (assets/ASSETS.json, pipeline/reuse.json).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent


def cli_path() -> Path | None:
    cands = []
    if os.environ.get("ASSET_LIBRARY_CLI"):
        cands.append(Path(os.environ["ASSET_LIBRARY_CLI"]).expanduser())
    cands += [
        Path.home() / ".claude/skills/asset-library/scripts/library.py",
        SKILL_DIR.parent / "asset-library/scripts/library.py",
        SKILL_DIR.parent / "cstack/skills/asset-library/scripts/library.py",
    ]
    for c in cands:
        if c.is_file():
            return c
    return None


class LibError(RuntimeError):
    def __init__(self, data: dict):
        self.data = data
        detail = "; ".join(f"{e.get('id', '?')}: {e.get('error')}" for e in data.get("errors", []) if isinstance(e, dict))
        super().__init__(f"{data.get('error', 'asset library error')}" + (f" [{detail}]" if detail else "")
                         + (f" ({data['hint']})" if data.get("hint") else ""))


def run(*args: str, check: bool = True) -> dict:
    cli = cli_path()
    if not cli:
        raise LibError({"error": "asset-library CLI not found", "hint": "set ASSET_LIBRARY_CLI to its scripts/library.py"})
    r = subprocess.run([sys.executable, str(cli), *args], capture_output=True, text=True)
    try:
        data = json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        data = {"ok": False, "error": (r.stderr or r.stdout).strip()[-400:] or "no output"}
    if isinstance(data, dict):
        data.setdefault("ok", r.returncode == 0)
    if check and (r.returncode or (isinstance(data, dict) and data.get("ok") is False)):
        raise LibError(data if isinstance(data, dict) else {"error": str(data)})
    return data


def available() -> tuple[bool, str]:
    """(True, root) when a library is configured and readable, else (False, reason)."""
    if not cli_path():
        return False, "asset-library skill not found"
    try:
        data = run("check", check=False)
    except LibError as e:
        return False, str(e)
    if data.get("ok") is False and "root" in str(data.get("error", "")):
        return False, data.get("error", "no library root")
    return True, str(data.get("root") or os.environ.get("ASSET_LIBRARY_ROOT") or "configured")


def show(asset_id: str) -> dict | None:
    data = run("show", asset_id, check=False)
    if data.get("ok") is False:
        return None
    return data


def root() -> Path:
    """Library root folder (library.py resolves it the same way)."""
    if os.environ.get("ASSET_LIBRARY_ROOT"):
        return Path(os.environ["ASSET_LIBRARY_ROOT"]).expanduser()
    prof = Path.home() / ".asset-library/profile.md"
    if prof.is_file():
        import re
        m = re.search(r"Root:\s*`([^`]+)`", prof.read_text())
        if m:
            return Path(m.group(1)).expanduser()
    raise LibError({"error": "no library root configured"})


def latest_version(info: dict) -> dict | None:
    """Newest version record from `show` output (with its folder), or None."""
    vers = info.get("versions") or []
    if not vers:
        return None
    vers = sorted(vers, key=lambda v: v.get("created_at") or "")
    return vers[-1]
