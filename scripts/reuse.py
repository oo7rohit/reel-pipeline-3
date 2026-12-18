#!/usr/bin/env python3
"""pipe3 lib: reuse hero components and 3D assets across reels through the asset library.

  pipe3 lib search phone                      what earlier reels already built (code, models, sets)
  pipe3 lib show <id>                         versions, where it was used, the creator's notes
  pipe3 lib use <id>[@version]                copy a component (or 3D asset) into this reel, pinned
  pipe3 lib register remotion/src/world/Phone.tsx --id phone-device --title "Phone" \\
      --use "a modelled phone; props: screen, tilt, glow" --preview-entry PhonePreview --frame 40
                                              snapshot a component another reel will reuse
  pipe3 lib record --cut v1                   at delivery: record which versions the cut used

A registered component is a self-contained mini Remotion project (the kit, lib, the component, the
files it imports and loads, and one preview entry). The library re-renders that preview in a clean copy to
prove it works. `use` copies back only the component's own files; the new reel's kit supplies the rest.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import libclient  # noqa: E402

KIND_DIR = {"models": "models", "hdris": "hdri", "textures": "textures"}
SHARED = ["package.json", "tsconfig.json", "remotion.config.ts", "src/index.ts", "src/Root.tsx", "src/lib", "src/kit"]
IMPORT_RE = re.compile(r"""(?:import|export)[^'"]*?from\s+['"](\.{1,2}/[^'"]+)['"]|import\(\s*['"](\.{1,2}/[^'"]+)['"]\s*\)""")
ASSET_RE = re.compile(r"""['"`](assets/[^'"`]+)['"`]""")
TS_EXT = (".tsx", ".ts", ".jsx", ".js", ".json")


class ReuseError(RuntimeError):
    pass


def find_reel(arg):
    from pipeline import find_reel as fr
    return fr(arg)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def need_library() -> None:
    ok, why = libclient.available()
    if not ok:
        raise ReuseError(
            f"no asset library ({why}). Create one once: "
            "`python3 ~/.claude/skills/asset-library/scripts/library.py init <folder>` and write "
            "Root: `<folder>` in ~/.asset-library/profile.md")


# ---------- search / show ----------

def cmd_search(args) -> int:
    need_library()
    cmd = ["search", *args.query, "--limit", str(args.limit)]
    if args.kind:
        cmd += ["--kind", args.kind]
    if args.unused_in:
        cmd += ["--unused-in", args.unused_in]
    data = libclient.run(*cmd, check=False)
    rows = data.get("assets") if isinstance(data, dict) else None
    if rows is None:
        print(json.dumps(data, indent=2))
        return 0 if data.get("ok", True) else 1
    if not rows:
        print("nothing in the library matches; build it new (and register it if another reel could use it).")
        return 0
    for r in rows:
        print(f"{r.get('id', '?'):36} {r.get('kind', ''):9} {r.get('title', '')}")
        if r.get("planned_use"):
            print(f"{'':36} {r['planned_use'][:110]}")
    print("\nDetails: `pipe3 lib show <id>`; copy into this reel: `pipe3 lib use <id>`.")
    return 0


def cmd_show(args) -> int:
    need_library()
    info = libclient.show(args.id)
    if not info:
        raise ReuseError(f"no library asset {args.id!r}")
    print(json.dumps(info, indent=2, ensure_ascii=False))
    return 0


# ---------- register ----------

def _resolve_import(src_root: Path, base: Path, spec: str) -> Path | None:
    target = (base.parent / spec).resolve()
    cands = [target] + [target.with_name(target.name + e) for e in TS_EXT] + [target / f"index{e}" for e in TS_EXT]
    if target.suffix in (".js",):  # TS files imported with a .js suffix
        cands.insert(0, target.with_suffix(".ts"))
        cands.insert(0, target.with_suffix(".tsx"))
    for c in cands:
        if c.is_file() and src_root in c.parents:
            return c
    return None


def import_closure(remotion: Path, entries: list[Path]) -> tuple[set[Path], set[str]]:
    """Local files the entries import (outside kit/ and lib/, which every reel has), and public asset paths they load."""
    remotion = remotion.resolve()  # symlinked folders (/tmp, iCloud) must compare equal
    src = remotion / "src"
    shared = [src / "kit", src / "lib"]
    seen: set[Path] = set()
    assets: set[str] = set()
    todo = [e.resolve() for e in entries]
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        text = f.read_text(errors="replace")
        assets.update(m for m in ASSET_RE.findall(text))
        for a, b in IMPORT_RE.findall(text):
            dep = _resolve_import(src, f, a or b)
            if dep and not any(s in dep.parents for s in shared):
                todo.append(dep)
    return seen, assets


def _public_paths(remotion: Path, refs: set[str]) -> list[str]:
    """Folders under public/ that hold the referenced asset files (a glTF needs its .bin and textures)."""
    out = set()
    for ref in refs:
        p = remotion / "public" / ref
        if p.exists():
            folder = p if p.is_dir() else p.parent
            out.add(folder.relative_to(remotion).as_posix())
    return sorted(out)


def _npm_deps(remotion: Path) -> list[str]:
    try:
        pkg = json.loads((remotion / "package.json").read_text())
    except (OSError, json.JSONDecodeError):
        return []
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    keep = ("three", "remotion", "@remotion/three", "@react-three/fiber", "react")
    return [f"npm:{k}@{v}" for k, v in sorted(deps.items()) if k in keep]


def cmd_register(args) -> int:
    need_library()
    reel = find_reel(args.reel)
    remotion = reel / "remotion"
    comp = (reel / args.component).resolve() if not Path(args.component).is_absolute() else Path(args.component)
    if not comp.is_file() or remotion not in comp.parents:
        raise ReuseError(f"{args.component} is not a file inside {remotion}")
    if not (remotion / "node_modules").exists():
        raise ReuseError("remotion/node_modules is missing: run `npm install` in remotion/ first")
    previews = list((remotion / "src" / "previews").glob("*.entry.tsx"))
    entry_file = next((p for p in previews if re.search(rf"id:\s*['\"]{re.escape(args.preview_entry)}['\"]", p.read_text())), None)
    if not entry_file:
        raise ReuseError(f"no src/previews/*.entry.tsx declares id '{args.preview_entry}'. Write one that shows the component alone "
                         "with its props at typical values, then register again.")
    closure, asset_refs = import_closure(remotion, [comp, entry_file])
    own = sorted(p.relative_to(remotion.resolve()).as_posix() for p in closure)
    public = _public_paths(remotion, asset_refs)

    out_dir = remotion / "out" / "lib" / args.id
    out_dir.mkdir(parents=True, exist_ok=True)
    preview = out_dir / "preview.png"
    print(f"rendering {args.preview_entry} frame {args.frame} for the library preview ...")
    r = subprocess.run(["npx", "remotion", "still", "src/index.ts", args.preview_entry, str(preview),
                        f"--frame={args.frame}", "--gl=angle", "--log=error"], cwd=remotion, capture_output=True, text=True)
    if r.returncode or not preview.is_file():
        raise ReuseError(f"preview render failed:\n{(r.stderr or r.stdout)[-1500:]}")
    reuse = {"component_files": [p for p in own if p != entry_file.relative_to(remotion).as_posix()],
             "preview_entry": entry_file.relative_to(remotion).as_posix(), "preview_id": args.preview_entry,
             "public": public, "registered_from": reel.name, "date": date.today().isoformat(),
             "props": args.use}
    (out_dir / "reuse.json").write_text(json.dumps(reuse, indent=2) + "\n")

    files = [*SHARED, *own, *public, f"out/lib/{args.id}/reuse.json", f"out/lib/{args.id}/preview.png"]
    files = [f for f in dict.fromkeys(files) if (remotion / f).exists()]
    check = f"npx remotion still src/index.ts {args.preview_entry} \"$TMPDIR/lib-check.png\" --frame={args.frame} --gl=angle --log=error"
    cmd = ["register", "--kind", "code", "--id", args.id, "--entry", comp.relative_to(remotion).as_posix(),
           "--source", str(remotion), "--files", *files, "--example", reuse["preview_entry"],
           "--preview", f"out/lib/{args.id}/preview.png", "--project", reel.name,
           "--validate-setup", 'ln -s "$RP3_NODE_MODULES" node_modules', "--validate-env", "RP3_NODE_MODULES",
           "--validate-command", check]
    if args.title:
        cmd += ["--title", args.title]
    if args.use:
        cmd += ["--planned-use", args.use]
    if args.tags:
        cmd += ["--tags", args.tags]
    for d in _npm_deps(remotion):
        cmd += ["--dependency", d]
    if args.dimensions:
        cmd += ["--dimensions", args.dimensions]
    import os
    os.environ["RP3_NODE_MODULES"] = str((remotion / "node_modules").resolve())
    data = libclient.run(*cmd, check=False)
    if data.get("ok") is False:
        raise ReuseError(f"{data.get('error')}: {data.get('hint', '')}\n{json.dumps(data.get('validation_run', {}), indent=2)[:1500]}")
    print(f"registered {args.id}@{data.get('short')} ({data.get('status')}, validation {data.get('validation')})")
    print(f"  files: {', '.join(own)}" + (f"; public: {', '.join(public)}" if public else ""))
    return 0


# ---------- use ----------

def _bundle_dir(asset_id: str, want: str | None) -> tuple[Path, dict]:
    info = libclient.show(asset_id)
    if not info:
        raise ReuseError(f"no library asset {asset_id!r} (`pipe3 lib search`)")
    vers = info.get("versions") or []
    if want:
        vers = [v for v in vers if v["version"].startswith(want) or v.get("short") == want]
        if not vers:
            raise ReuseError(f"{asset_id} has no version {want}")
    ver = libclient.latest_version({"versions": vers})
    if not ver or "dir" not in ver:
        raise ReuseError(f"{asset_id} is not a bundle (media files come in through `pipe3 assets` or by path)")
    if ver.get("validation") == "failed":
        print(f"warning: {asset_id}@{ver['short']} failed its validation; check `pipe3 lib show {asset_id}`", file=sys.stderr)
    return libclient.root() / ver["dir"] / "files", ver


def _reuse_log(reel: Path) -> Path:
    return reel / "pipeline" / "reuse.json"


def cmd_use(args) -> int:
    need_library()
    reel = find_reel(args.reel)
    remotion = reel / "remotion"
    asset_id, _, want = args.ref.partition("@")
    files_dir, ver = _bundle_dir(asset_id, want or None)
    copied: dict[str, str] = {}

    asset_meta = files_dir / "asset.json"
    reuse_meta = next(iter(files_dir.glob("out/lib/*/reuse.json")), None)
    if asset_meta.is_file():  # a 3D asset (model, HDRI, texture set)
        meta = json.loads(asset_meta.read_text())
        dest = remotion / "public" / "assets" / KIND_DIR.get(meta.get("kind"), "models") / (args.name or meta.get("id") or asset_id)
        if dest.exists() and not args.force:
            raise ReuseError(f"{dest.relative_to(reel)} exists; pass --force or --name")
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(files_dir, dest)
        for p in dest.rglob("*"):
            if p.is_file():
                copied[p.relative_to(reel).as_posix()] = sha(p)
        sys.path.insert(0, str(Path(__file__).parent))
        import assets as assets_mod
        rows = [r for r in assets_mod.load_manifest(reel) if r.get("dir") != dest.relative_to(reel).as_posix()]
        rows.append({"id": meta.get("id"), "source": meta.get("source"), "kind": meta.get("kind"), "res": meta.get("res"),
                      "dir": dest.relative_to(reel).as_posix(), "entry": meta.get("entry"), "page": meta.get("page"),
                      "license": meta.get("license"), "authors": meta.get("authors"), "dims_m": meta.get("dims_m"),
                      "library_id": asset_id, "artifact_version": ver["version"], "fetched": date.today().isoformat()})
        assets_mod.save_manifest(reel, rows)
        print(f"copied {asset_id}@{ver['short']} into {dest.relative_to(reel)}/ (entry {meta.get('entry')})")
    elif reuse_meta:  # a component
        meta = json.loads(reuse_meta.read_text())
        wanted = [*meta.get("component_files", []), meta["preview_entry"]]
        if not remotion.is_dir():
            raise ReuseError("this reel has no remotion/ yet: scaffold it (setup.remotion / style) first")
        clashes = [f for f in wanted if (remotion / f).exists() and sha(remotion / f) != sha(files_dir / f)]
        if clashes and not args.force:
            raise ReuseError(f"these files already exist and differ: {', '.join(clashes)} (pass --force to overwrite)")
        for f in wanted:
            dst = remotion / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(files_dir / f, dst)
            copied[dst.relative_to(reel).as_posix()] = sha(dst)
        for folder in meta.get("public", []):
            src = files_dir / folder
            if src.is_dir():
                shutil.copytree(src, remotion / folder, dirs_exist_ok=True)
                for p in (remotion / folder).rglob("*"):
                    if p.is_file():
                        copied[p.relative_to(reel).as_posix()] = sha(p)
        print(f"copied {asset_id}@{ver['short']}: {', '.join(wanted)}")
        print(f"  props: {meta.get('props') or '(see the component)'}; preview: {meta['preview_id']}")
        kit_diff = [f for f in ("src/kit/Stage.tsx", "src/kit/three-canvas.tsx") if (files_dir / f).is_file()
                    and (remotion / f).is_file() and sha(files_dir / f) != sha(remotion / f)]
        if kit_diff:
            print(f"  note: this reel's kit differs from the one it was built with ({', '.join(kit_diff)}); "
                  "render its preview to confirm it still looks right")
    else:
        raise ReuseError(f"{asset_id} has neither asset.json nor out/lib/*/reuse.json; copy what you need by hand from {files_dir}")

    log = _reuse_log(reel)
    rows = json.loads(log.read_text()) if log.is_file() else []
    rows = [r for r in rows if r["id"] != asset_id]
    rows.append({"id": asset_id, "kind": "asset" if asset_meta.is_file() else "component",
                 "artifact_version": ver["version"], "short": ver["short"], "files": copied,
                 "copied": date.today().isoformat()})
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(rows, indent=2) + "\n")
    return 0


# ---------- record ----------

def cmd_record(args) -> int:
    need_library()
    reel = find_reel(args.reel)
    entries = {}
    log = _reuse_log(reel)
    for r in json.loads(log.read_text()) if log.is_file() else []:
        files = [reel / f for f in r["files"]]
        if not any(p.exists() for p in files):
            continue  # copied, then dropped from the cut
        modified = any(p.exists() and sha(p) != h for p, h in zip(files, r["files"].values()))
        entries[r["id"]] = {"id": r["id"], "role": "model" if r.get("kind") == "asset" else "code",
                            "cue": "reused component" if r.get("kind") != "asset" else "3d asset",
                            "artifact_version": r["artifact_version"], "modified": modified}
    import assets as assets_mod
    for r in assets_mod.load_manifest(reel):
        if r.get("library_id") and r.get("artifact_version") and (reel / r["dir"]).exists():
            entries.setdefault(r["library_id"], {"id": r["library_id"], "role": "model", "cue": f"3d {r.get('kind')}",
                                                 "artifact_version": r["artifact_version"], "modified": False})
    decl = {"project": reel.name, "cut": args.cut, "selected": list(entries.values())}
    out = reel / "out" / f"library_uses_{args.cut}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(decl, indent=2) + "\n")
    if not entries:
        print(f"no library components or assets in this cut (wrote {out.relative_to(reel)})")
        return 0
    data = libclient.run("used", "--from", str(out), check=False)
    if data.get("ok") is False:
        detail = "; ".join(f"{e.get('id')}: {e.get('error')}" for e in data.get("errors", []))
        raise ReuseError(f"{data.get('error')}: {detail or data.get('hint', '')}")
    print(f"recorded {len(entries)} use(s) for cut {args.cut}: {', '.join(entries)} ({out.relative_to(reel)})")
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog="pipe3 lib", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query", nargs="*")
    s.add_argument("--kind", choices=["code", "model", "character", "image", "video", "sfx", "music"])
    s.add_argument("--unused-in")
    s.add_argument("--limit", type=int, default=15)
    s = sub.add_parser("show")
    s.add_argument("id")
    s = sub.add_parser("use")
    s.add_argument("ref", help="ID or ID@version")
    s.add_argument("--name", help="folder name for a 3D asset")
    s.add_argument("--force", action="store_true")
    s = sub.add_parser("register")
    s.add_argument("component", help="the component file, e.g. remotion/src/world/Phone.tsx")
    s.add_argument("--id", required=True, help="lowercase id, e.g. phone-device")
    s.add_argument("--title")
    s.add_argument("--use", help="what it draws and its props (required the first time)")
    s.add_argument("--preview-entry", required=True, help="id of a src/previews/*.entry.tsx that shows it alone")
    s.add_argument("--frame", type=int, default=30)
    s.add_argument("--tags")
    s.add_argument("--dimensions", help='JSON, metres, e.g. {"x":0.08,"y":0.16,"z":0.008,"up":"y"}')
    s = sub.add_parser("record")
    s.add_argument("--cut", required=True, help="the cut's name, e.g. v1")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return {"search": cmd_search, "show": cmd_show, "use": cmd_use, "register": cmd_register,
                "record": cmd_record}[args.cmd](args)
    except (ReuseError, libclient.LibError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        if type(e).__name__ == "PipelineError":
            print(f"error: {e}", file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main())
