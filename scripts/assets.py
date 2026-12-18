#!/usr/bin/env python3
"""pipe3 assets: find and fetch CC0 3D assets (models, HDRIs, PBR textures) into a reel.

  pipe3 assets search armchair --type models          Poly Haven models matching the words
  pipe3 assets search "rusty metal" --type textures   Poly Haven + ambientCG surfaces
  pipe3 assets get ArmChair_01 --res 1k               download into remotion/public/assets/models/ArmChair_01/
  pipe3 assets get Metal063 --source ambientcg        a texture set from ambientCG
  pipe3 assets get studio_small_09 --dry-run          list files and sizes without downloading
  pipe3 assets list                                   what this reel has fetched

Sources are CC0 (Poly Haven, ambientCG): free for commercial use, no attribution needed. Files go to
remotion/public/assets/<models|hdri|textures>/<id>/ (load them with the kit's <Model>, <Stage hdri>,
<PbrMaterial>), every fetch is logged in assets/ASSETS.json and assets/LICENSES.md, and when an
asset library is configured the asset is registered there (and reused from there next time instead
of downloaded again).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import libclient  # noqa: E402

UA = "reel-pipeline-3-assets/1.0 (CC0 asset fetch for a video pipeline)"
PH_API = "https://api.polyhaven.com"
ACG_API = "https://ambientCG.com/api/v3/assets"
KIND_DIR = {"models": "models", "hdris": "hdri", "textures": "textures"}
PH_TYPES = {"hdris": 0, "textures": 1, "models": 2}
PH_TYPE_NAME = {v: k for k, v in PH_TYPES.items()}
# Poly Haven map key -> kit role (Pbr.tsx). ARM packs AO/rough/metal; when present it replaces them.
PH_MAPS = {"Diffuse": "color", "nor_gl": "normal", "arm": "arm", "Rough": "roughness", "Metal": "metalness",
           "AO": "ao", "Displacement": "displacement", "Opacity": "alpha", "alpha": "alpha", "Emission": "emissive"}
ACG_MAPS = {"Color": "color", "NormalGL": "normal", "Roughness": "roughness", "Metalness": "metalness",
            "AmbientOcclusion": "ao", "Displacement": "displacement", "Opacity": "alpha", "Emission": "emissive"}
IMG_EXT = (".jpg", ".jpeg", ".png")


class AssetError(RuntimeError):
    pass


# ---------- http ----------

def _ssl_context():
    """Verified TLS even where this Python ships without CA certificates (uv/python.org builds)."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for ca in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        if Path(ca).is_file():
            return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


_SSL = _ssl_context()

def _get(url: str, tries: int = 3) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=120, context=_SSL) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and i < tries - 1:
                time.sleep(float(e.headers.get("Retry-After") or 5))
                continue
            raise AssetError(f"HTTP {e.code} for {url}") from e
        except urllib.error.URLError as e:
            if i < tries - 1:
                time.sleep(2)
                continue
            raise AssetError(f"cannot reach {url}: {e.reason}") from e
    raise AssetError(f"giving up on {url}")


def _json(url: str):
    return json.loads(_get(url))


def _human(n: int | float | None) -> str:
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


# ---------- search ----------

def _words(q: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", q.lower()) if w]


def search_polyhaven(query: str, kind: str, limit: int) -> list[dict]:
    kinds = list(PH_TYPES) if kind == "all" else [kind]
    words = _words(query)
    rows = []
    for k in kinds:
        data = _json(f"{PH_API}/assets?type={k}")
        for aid, a in data.items():
            hay = " ".join([aid.lower(), a.get("name", "").lower(), *[t.lower() for t in a.get("tags", [])],
                            *[c.lower() for c in a.get("categories", [])]])
            score = sum(1 for w in words if w in hay)
            if words and score < len(words):  # every word must match somewhere
                continue
            dims = a.get("dimensions") or []
            rows.append({
                "source": "polyhaven", "id": aid, "type": k, "name": a.get("name", aid),
                "tags": a.get("tags", [])[:6], "dims_m": [round(d / 1000, 2) for d in dims] if dims else None,
                "downloads": a.get("download_count", 0), "thumbnail": a.get("thumbnail_url"),
                "page": f"https://polyhaven.com/a/{aid}", "score": score,
            })
    rows.sort(key=lambda r: (-r["score"], -r["downloads"]))
    return rows[:limit]


def search_ambientcg(query: str, limit: int) -> list[dict]:
    url = f"{ACG_API}?type=material&q={urllib.parse.quote(query)}&limit={limit}"
    data = _json(url)
    return [{"source": "ambientcg", "id": a["id"], "type": "textures", "name": a["id"], "tags": [],
             "dims_m": None, "downloads": None, "thumbnail": f"https://ambientcg.com/a/{a['id']}",
             "page": f"https://ambientcg.com/a/{a['id']}", "score": 0} for a in data.get("assets", [])]


def cmd_search(args) -> int:
    q = " ".join(args.query)
    rows = []
    if args.source in ("polyhaven", "all"):
        rows += search_polyhaven(q, args.type, args.limit)
    if args.source in ("ambientcg", "all") and args.type in ("textures", "all"):
        rows += search_ambientcg(q, args.limit)
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    if not rows:
        print(f"no CC0 assets match {q!r} ({args.type}). Try fewer or broader words.")
        return 0
    for r in rows:
        dims = " x ".join(f"{d}" for d in r["dims_m"]) + " m" if r["dims_m"] and r["type"] == "models" else ""
        print(f"{r['source']:10} {r['type']:8} {r['id']:32} {dims:20} {', '.join(r['tags'])}")
        print(f"{'':20}{r['page']}")
    print("\nLook at the page (thumbnail) before choosing; then `pipe3 assets get <id> [--source ambientcg]`.")
    return 0


# ---------- plan a download ----------

def _safe_rel(p: str) -> str:
    rel = Path(p)
    if rel.is_absolute() or ".." in rel.parts or not p.strip():
        raise AssetError(f"unsafe path in asset listing: {p!r}")
    return rel.as_posix()


def _pick_format(entry: dict, prefer=("jpg", "png")) -> dict | None:
    for f in prefer:
        if f in entry:
            return entry[f]
    return None


def plan_polyhaven(aid: str, res: str) -> dict:
    try:
        info = _json(f"{PH_API}/info/{aid}")
    except AssetError as e:
        if "HTTP 404" not in str(e):
            raise
        info = None
    if not info or "type" not in info:
        raise AssetError(f"Poly Haven has no asset {aid!r} (ids are case-sensitive: use `pipe3 assets search`)")
    kind = PH_TYPE_NAME[info["type"]]
    files = _json(f"{PH_API}/files/{aid}")
    plan = {"source": "polyhaven", "id": aid, "kind": kind, "name": info.get("name", aid), "res": res,
            "page": f"https://polyhaven.com/a/{aid}", "license": "CC0 1.0",
            "license_url": "https://polyhaven.com/license", "authors": list((info.get("authors") or {}).keys()),
            "tags": info.get("tags", []), "categories": info.get("categories", []),
            "dims_m": [round(d / 1000, 3) for d in info.get("dimensions") or []] or None,
            "files": [], "maps": {}, "entry": None}

    def need_res(table: dict, what: str) -> dict:
        if res not in table:
            raise AssetError(f"{aid}: no {res} {what}; available: {', '.join(sorted(table))}")
        return table[res]

    if kind == "models":
        g = need_res(files["gltf"], "glTF")["gltf"]
        entry = Path(urllib.parse.urlparse(g["url"]).path).name
        plan["entry"] = entry
        plan["files"].append({"path": entry, "url": g["url"], "md5": g.get("md5"), "size": g.get("size")})
        for rel, f in (g.get("include") or {}).items():
            plan["files"].append({"path": _safe_rel(rel), "url": f["url"], "md5": f.get("md5"), "size": f.get("size")})
    elif kind == "hdris":
        h = need_res(files["hdri"], "HDRI")
        f = h.get("hdr") or h.get("exr")
        name = Path(urllib.parse.urlparse(f["url"]).path).name
        plan["entry"] = name
        plan["files"].append({"path": name, "url": f["url"], "md5": f.get("md5"), "size": f.get("size")})
    else:
        roles = {}
        for key, role in PH_MAPS.items():
            if key in files and res in files[key]:
                f = _pick_format(files[key][res])
                if f:
                    roles[role] = f
        if "arm" in roles:
            for r in ("ao", "roughness", "metalness"):
                roles.pop(r, None)
        if "color" not in roles:
            raise AssetError(f"{aid}: no {res} colour map in jpg/png")
        for role, f in roles.items():
            name = Path(urllib.parse.urlparse(f["url"]).path).name
            plan["maps"][role] = name
            plan["files"].append({"path": name, "url": f["url"], "md5": f.get("md5"), "size": f.get("size")})
        plan["entry"] = "material.json"
        if plan["dims_m"] and len(plan["dims_m"]) >= 2:
            plan["size_m"] = plan["dims_m"][:2]
    thumb = info.get("thumbnail_url") or f"https://cdn.polyhaven.com/asset_img/thumbs/{aid}.png"
    plan["thumbnail"] = re.sub(r"\?.*$", "", thumb) + "?width=512&height=512"
    return plan


def plan_ambientcg(aid: str, res: str) -> dict:
    data = _json(f"{ACG_API}?id={urllib.parse.quote(aid)}&include=downloads")
    assets = [a for a in data.get("assets", []) if a.get("id", "").lower() == aid.lower()]
    if not assets:
        raise AssetError(f"ambientCG has no material {aid!r}")
    a = assets[0]
    want = f"{res.upper()}-JPG"
    dl = next((d for d in a.get("downloads", []) if d.get("attributes") == want), None)
    if not dl:
        have = ", ".join(d.get("attributes", "?") for d in a.get("downloads", []))
        raise AssetError(f"{aid}: no {want} download; available: {have}")
    return {"source": "ambientcg", "id": a["id"], "kind": "textures", "name": a["id"], "res": res,
            "page": f"https://ambientcg.com/a/{a['id']}", "license": "CC0 1.0",
            "license_url": "https://docs.ambientcg.com/license/", "authors": ["ambientCG"],
            "tags": [], "categories": [], "dims_m": None, "entry": "material.json", "maps": {},
            "zip": {"url": dl["url"], "size": dl.get("size")}, "files": [], "thumbnail": None}


# ---------- reel + manifests ----------

def find_reel(arg: str | None) -> Path:
    from pipeline import find_reel as fr  # same rules as every other pipe3 command
    return fr(arg)


def manifest_path(reel: Path) -> Path:
    return reel / "assets" / "ASSETS.json"


def load_manifest(reel: Path) -> list[dict]:
    p = manifest_path(reel)
    return json.loads(p.read_text()) if p.is_file() else []


def save_manifest(reel: Path, rows: list[dict]) -> None:
    p = manifest_path(reel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")


def log_license(reel: Path, plan: dict, rel_dir: str) -> None:
    p = reel / "assets" / "LICENSES.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text("# Licences\n\n| File / folder | Source | Author | Licence | Attribution | Date |\n|---|---|---|---|---|---|\n")
    line = (f"| `{rel_dir}` | {plan['page']} | {', '.join(plan['authors']) or '-'} | {plan['license']} "
            f"({plan['license_url']}) | not required | {date.today().isoformat()} |\n")
    text = p.read_text()
    if f"`{rel_dir}`" not in text:
        p.write_text(text + line)


def lib_id(plan: dict) -> str:
    return re.sub(r"[^a-z0-9._-]+", "-", f"{plan['source']}-{plan['id']}-{plan['res']}".lower())


# ---------- fetch ----------

def _download_into(plan: dict, dest: Path) -> list[str]:
    written = []
    if "zip" in plan:
        blob = _get(plan["zip"]["url"])
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for info in z.infolist():
                name = Path(info.filename).name  # flatten: never follow folders inside the archive
                if info.is_dir() or not name.lower().endswith(IMG_EXT):
                    continue
                m = re.search(r"_([A-Za-z]+)\.(jpe?g|png)$", name)
                role = ACG_MAPS.get(m.group(1)) if m else None
                if role is None and name.lower().startswith(plan["id"].lower() + "."):
                    (dest / "preview" ).with_suffix(Path(name).suffix).write_bytes(z.read(info))
                    plan["thumbnail_file"] = "preview" + Path(name).suffix
                    continue
                if not role:
                    continue
                (dest / name).write_bytes(z.read(info))
                plan["maps"][role] = name
                written.append(name)
        if "color" not in plan["maps"]:
            raise AssetError(f"{plan['id']}: the archive had no colour map")
        return written
    for f in plan["files"]:
        out = dest / f["path"]
        out.parent.mkdir(parents=True, exist_ok=True)
        data = _get(f["url"])
        if f.get("md5") and hashlib.md5(data).hexdigest() != f["md5"]:
            raise AssetError(f"checksum mismatch for {f['path']}")
        out.write_bytes(data)
        written.append(f["path"])
    if plan.get("thumbnail"):
        try:
            (dest / "preview.png").write_bytes(_get(plan["thumbnail"]))
            plan["thumbnail_file"] = "preview.png"
        except AssetError:
            pass
    return written


def _ensure_preview(plan: dict, dest: Path) -> str | None:
    if plan.get("thumbnail_file") and (dest / plan["thumbnail_file"]).is_file():
        return plan["thumbnail_file"]
    color = plan.get("maps", {}).get("color")
    if color and (dest / color).is_file():
        try:
            from PIL import Image
            im = Image.open(dest / color)
            im.thumbnail((512, 512))
            im.convert("RGB").save(dest / "preview.jpg", quality=88)
            return "preview.jpg"
        except Exception:  # noqa: BLE001
            return None
    return None


def _usage(plan: dict, rel_dir: str) -> str:
    pub = rel_dir.split("public/", 1)[-1]
    if plan["kind"] == "models":
        dims = plan.get("dims_m") or []
        fit = " fit={{height: %s}}" % dims[2] if len(dims) == 3 else ""
        return '<Model src="%s/%s"%s />' % (pub, plan["entry"], fit)
    if plan["kind"] == "hdris":
        return "<Stage hdri={{src: '%s/%s', intensity: 1, rotation: 0}} ...>" % (pub, plan["entry"])
    return '<PbrMaterial dir="%s" repeat={1} />' % pub


def cmd_get(args) -> int:
    reel = find_reel(args.reel)
    source = args.source
    plan = plan_ambientcg(args.id, args.res) if source == "ambientcg" else plan_polyhaven(args.id, args.res)
    kind_dir = KIND_DIR[plan["kind"]]
    folder = args.name or plan["id"]
    dest = reel / "remotion" / "public" / "assets" / kind_dir / folder
    rel_dir = dest.relative_to(reel).as_posix()
    total = plan["zip"]["size"] if "zip" in plan else sum(f.get("size") or 0 for f in plan["files"])

    use_lib, why = (False, "--no-library") if args.no_library else libclient.available()
    lid = lib_id(plan)
    existing = libclient.show(lid) if use_lib else None

    if args.dry_run:
        print(f"{plan['source']} {plan['kind']} {plan['id']} ({plan['name']}), {plan['res']}, {plan['license']}")
        print(f"  into {rel_dir}/")
        if existing:
            print(f"  already in the asset library as {lid}: would copy it, no download")
        elif "zip" in plan:
            print(f"  {Path(plan['zip']['url']).name if '/' in plan['zip']['url'] else plan['zip']['url']}  {_human(plan['zip']['size'])} (zip; colour/normal/rough/metal/AO maps kept)")
        else:
            for f in plan["files"]:
                print(f"  {f['path']:60} {_human(f.get('size'))}")
        print(f"  total {_human(total)}")
        return 0

    if dest.exists() and any(dest.iterdir()) and not args.force:
        raise AssetError(f"{rel_dir} already has files; pass --force to fetch again or --name for another folder")
    tmp = Path(tempfile.mkdtemp(prefix="pipe3-asset-"))
    version = None
    try:
        if existing:
            ver = libclient.latest_version(existing)
            src = libclient.root() / ver["dir"] / "files"
            shutil.copytree(src, tmp, dirs_exist_ok=True)
            version = ver["version"]
            meta_file = tmp / "asset.json"
            if meta_file.is_file():
                saved = json.loads(meta_file.read_text())
                plan.update({k: saved[k] for k in ("entry", "maps", "dims_m", "size_m") if k in saved})
            print(f"copied {lid}@{ver['short']} from the asset library (no download)")
        else:
            print(f"downloading {plan['id']} ({_human(total)}) ...")
            _download_into(plan, tmp)
            if plan["kind"] == "textures":
                (tmp / "material.json").write_text(json.dumps(
                    {"maps": plan["maps"], "size_m": plan.get("size_m"), "source": plan["page"], "license": plan["license"]},
                    indent=2) + "\n")
            preview = _ensure_preview(plan, tmp)
            meta = {k: plan.get(k) for k in ("source", "id", "kind", "name", "res", "page", "license", "license_url",
                                             "authors", "tags", "dims_m", "size_m", "entry", "maps")}
            meta["preview"] = preview
            (tmp / "asset.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
            if use_lib and preview:
                version = _register(plan, tmp, lid, preview, reel)
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(tmp, dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rows = [r for r in load_manifest(reel) if r.get("dir") != rel_dir]
    rows.append({"id": plan["id"], "source": plan["source"], "kind": plan["kind"], "res": plan["res"],
                 "dir": rel_dir, "entry": plan["entry"], "page": plan["page"], "license": plan["license"],
                 "authors": plan["authors"], "dims_m": plan.get("dims_m"), "library_id": lid if version else None,
                 "artifact_version": version, "fetched": date.today().isoformat()})
    save_manifest(reel, rows)
    log_license(reel, plan, rel_dir)
    print(f"ok: {rel_dir}/ ({plan['license']}, logged in assets/LICENSES.md and assets/ASSETS.json)")
    if not use_lib:
        print(f"  asset library: not used ({why})")
    elif version and not existing:
        print(f"  registered in the asset library as {lid}")
    print(f"  use: {_usage(plan, rel_dir)}")
    return 0


def _register(plan: dict, folder: Path, lid: str, preview: str, reel: Path) -> str | None:
    dims = None
    if plan["kind"] == "models" and plan.get("dims_m") and len(plan["dims_m"]) == 3:
        x, depth, height = plan["dims_m"]  # Poly Haven lists Blender X, Y, Z (Z up)
        dims = json.dumps({"x": x, "y": height, "z": depth, "up": "y"})
    tags = ",".join(["3d", plan["kind"], plan["source"], *plan.get("tags", [])[:10], *plan.get("categories", [])[:4]])
    use = {"models": "a ready 3D model (glTF), real-world scale", "hdris": "HDRI environment light and reflections",
           "textures": "scanned PBR surface (colour/normal/roughness maps) for <PbrMaterial>"}[plan["kind"]]
    cmd = ["register", "--kind", "model", "--id", lid, "--title", f"{plan['name']} ({plan['source']}, {plan['res']})",
           "--source", str(folder), "--entry", plan["entry"], "--files", ".", "--preview", preview,
           "--planned-use", f"{use}: {plan['name']}; tags {', '.join(plan.get('tags', [])[:8])}",
           "--tags", tags, "--origin", plan["page"], "--creator", ", ".join(plan["authors"]) or plan["source"],
           "--rights-status", "verified", "--project", reel.name]
    if dims:
        cmd += ["--dimensions", dims]
    try:
        out = libclient.run(*cmd)
        libclient.run("note", lid, "--kind", "rights", "--text",
                      f"{plan['license']} ({plan['license_url']}); no attribution required", "--source", plan["page"])
        return out.get("version")
    except libclient.LibError as e:
        print(f"  asset library: not registered ({e})", file=sys.stderr)
        return None


def cmd_list(args) -> int:
    reel = find_reel(args.reel)
    rows = load_manifest(reel)
    if not rows:
        print("no fetched 3D assets in this reel (assets/ASSETS.json)")
        return 0
    for r in rows:
        lib = f"  lib {r['library_id']}" if r.get("library_id") else ""
        print(f"{r['kind']:8} {r['source']:10} {r['id']:30} {r['res']:3} {r['dir']}/{r['entry']}{lib}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="pipe3 assets", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="find CC0 models, HDRIs or textures by words")
    s.add_argument("query", nargs="+")
    s.add_argument("--type", choices=["models", "hdris", "textures", "all"], default="all")
    s.add_argument("--source", choices=["polyhaven", "ambientcg", "all"], default="all")
    s.add_argument("--limit", type=int, default=12)
    s.add_argument("--json", action="store_true")
    g = sub.add_parser("get", help="download one asset into remotion/public/assets/")
    g.add_argument("id")
    g.add_argument("--source", choices=["polyhaven", "ambientcg"], default="polyhaven")
    g.add_argument("--res", default="1k", help="1k (default), 2k, 4k")
    g.add_argument("--name", help="folder name (default: the asset id)")
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--force", action="store_true")
    g.add_argument("--no-library", action="store_true", help="don't look in or register with the asset library")
    sub.add_parser("list", help="assets this reel has fetched")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return {"search": cmd_search, "get": cmd_get, "list": cmd_list}[args.cmd](args)
    except (AssetError, libclient.LibError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # pipeline.PipelineError and friends
        if type(e).__name__ == "PipelineError":
            print(f"error: {e}", file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main())
