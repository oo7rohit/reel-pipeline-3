#!/usr/bin/env python3
"""reel-pipeline-3 CLI (`pipe3`): graph validation, timing frames, automated output/motion checks,
visual inspection bundles, storyboard sheets, event extraction, audio mixing, Blender kit/configs.
"""
import argparse
import datetime as dt
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is missing. Run scripts/setup.sh once.")

SKILL_DIR = Path(__file__).resolve().parent.parent
GRAPH_REL = "pipeline/graph.yaml"
STATUS_REL = "pipeline/status"
EVENTS_REL = "pipeline/events.log"
TRASH_REL = "pipeline/replaced"

STATES = ("pending", "running", "review", "done", "stand_in", "failed")
EXECUTORS = ("ai", "human")
MODES = ("block", "stand_in")
KINDS = (
    "intake", "timing", "discover", "style", "plan", "gate", "setup", "setup_world",
    "remotion", "manim", "threejs", "dataviz", "hook", "blender", "blender_scene",
    "ai_video", "ai_image", "conform", "stock", "sound", "music", "assembly",
    "qa", "mix", "export", "review", "asset", "decision", "other",
)
CHECKS = ("exists", "file", "json", "image", "video", "audio", "png_sequence", "anchors")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

DISPLAY = {
    "done": "done", "stand_in": "stand-in", "running": "running", "review": "review",
    "failed": "failed", "stale": "stale", "ready": "ready", "your_turn": "your turn", "blocked": "blocked",
}


class PipelineError(Exception):
    pass


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def rnd(x):
    return int(math.floor(x + 0.5))


def opt(cfg, key, default):
    """Config value, or the default when the key is missing or left blank in YAML."""
    v = cfg.get(key)
    return default if v is None or v == "" else v


def tool(name):
    for cand in (shutil.which(name), f"/opt/homebrew/bin/{name}", f"/usr/local/bin/{name}"):
        if cand and os.path.exists(cand):
            return cand
    return None


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp_", suffix=".json")
    with os.fdopen(fd, "w") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def find_reel(start=None):
    if start:
        root = Path(start).expanduser().resolve()
        if not (root / GRAPH_REL).exists():
            raise PipelineError(f"{root} has no {GRAPH_REL}")
        return root
    env = os.environ.get("REEL_DIR")
    if env:
        return find_reel(env)
    here = Path.cwd().resolve()
    for p in (here, *here.parents):
        if (p / GRAPH_REL).exists():
            return p
    raise PipelineError(f"No {GRAPH_REL} here or above {here}. Pass --reel DIR or run `pipe3 init`.")


class Reel:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.graph_path = self.root / GRAPH_REL
        self.status_dir = self.root / STATUS_REL
        try:
            loaded = yaml.safe_load(self.graph_path.read_text())
        except yaml.YAMLError as e:
            raise PipelineError(f"invalid YAML in {self.rel(self.graph_path)}: {e}") from e
        if loaded is not None and not isinstance(loaded, dict):
            raise PipelineError(f"{self.rel(self.graph_path)} must be a YAML mapping")
        self.graph = loaded or {}
        self.nodes = {}
        self.order = []
        raw_nodes = self.graph.get("nodes") or []
        if not isinstance(raw_nodes, list):
            raise PipelineError(f"{self.rel(self.graph_path)}: `nodes` must be a list")
        for n in raw_nodes:
            if not isinstance(n, dict):
                raise PipelineError(f"{self.rel(self.graph_path)}: every node entry must be a mapping")
            nid = n.get("id")
            if nid in self.nodes:
                raise PipelineError(f"duplicate node id '{nid}'")
            n["needs"] = n.get("needs") or []
            n["outputs"] = n.get("outputs") or []
            self.nodes[nid] = n
            self.order.append(nid)
        self.fps = int(opt(self.graph, "fps", 30))
        self.size = list(opt(self.graph, "size", [1080, 1920]))
        self.handles = int(opt(self.graph, "handles", 15))
        self._beats = None
        self._status = {}
        self._memo = {}

    def path(self, rel):
        p = Path(os.path.expanduser(str(rel)))
        return p if p.is_absolute() else self.root / p

    def rel(self, p):
        try:
            return str(Path(p).resolve().relative_to(self.root))
        except ValueError:
            return str(p)

    @property
    def beats_file(self):
        return self.path(opt(self.graph, "beats_file", "assets/vo/beats.json"))

    def beats(self, required=True):
        if self._beats is None:
            if not self.beats_file.exists():
                if required:
                    raise PipelineError(f"{self.rel(self.beats_file)} does not exist yet (run `timing`)")
                return None
            try:
                data = json.loads(self.beats_file.read_text())
            except ValueError as e:
                raise PipelineError(f"invalid JSON in {self.rel(self.beats_file)}: {e}") from e
            if not isinstance(data, dict):
                raise PipelineError(f"{self.rel(self.beats_file)} must be a JSON object")
            self._beats = data
        return self._beats

    def clip_range(self, node):
        bl = node.get("blender") or {}
        beats = node.get("beats") or []
        start = end = None
        if beats:
            b = self.beats()["beats"]
            missing = [x for x in beats if x not in b]
            if missing:
                raise PipelineError(f"{node['id']}: beats {missing} not in {self.rel(self.beats_file)}")
            start = rnd(b[beats[0]]["start"] * self.fps) - self.handles
            end = rnd(b[beats[-1]]["end"] * self.fps) + self.handles
        if bl.get("start") is not None:
            start = int(bl["start"])
        n = int(bl["frames"]) if bl.get("frames") is not None else (None if start is None or end is None else end - start)
        if start is None or n is None:
            raise PipelineError(f"{node['id']}: specify `beats`, or blender.start and blender.frames")
        return start, n

    def resolve_frames(self, node, spec):
        if spec is None or isinstance(spec, int):
            return spec
        beats = node.get("beats") or []
        if spec == "auto":
            return self.clip_range(node)[1]
        if spec == "beats":
            if not beats:
                raise PipelineError(f"{node['id']}: frames 'beats' needs `beats` on the node")
            b = self.beats()["beats"]
            return rnd(b[beats[-1]]["end"] * self.fps) - rnd(b[beats[0]]["start"] * self.fps)
        raise PipelineError(f"{node['id']}: frames must be int, 'auto', or 'beats', not {spec!r}")

    def status(self, nid):
        if nid not in self._status:
            p = self.status_dir / f"{nid}.json"
            if p.exists():
                try:
                    st = json.loads(p.read_text())
                except ValueError as e:
                    raise PipelineError(f"invalid JSON in {self.rel(p)}: {e}") from e
                if not isinstance(st, dict):
                    raise PipelineError(f"{self.rel(p)} must be a JSON object")
            else:
                st = {}
            st.setdefault("id", nid)
            st.setdefault("state", "pending")
            st.setdefault("version", 0)
            st.setdefault("built_from", {})
            st.setdefault("history", [])
            self._status[nid] = st
        return self._status[nid]

    def _write_status(self, nid, st):
        atomic_write_json(self.status_dir / f"{nid}.json", st)
        self._status[nid] = st
        self._memo.clear()

    def event(self, nid, state, note="", by=""):
        line = json.dumps({"t": now(), "id": nid, "state": state, "note": note or "", "by": by or ""}, ensure_ascii=False)
        p = self.root / EVENTS_REL
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(line + "\n")

    def events(self, n=30):
        p = self.root / EVENTS_REL
        if not p.exists():
            return []
        try:
            return [json.loads(x) for x in p.read_text().splitlines()[-n:] if x.strip()]
        except ValueError as e:
            raise PipelineError(f"invalid JSON in {EVENTS_REL}: {e}") from e

    def children(self, nid):
        return [m for m in self.order if nid in self.nodes[m]["needs"]]

    def descendants(self, nid):
        seen, stack = set(), [nid]
        while stack:
            for c in self.children(stack.pop()):
                if c not in seen:
                    seen.add(c)
                    stack.append(c)
        return seen

    def ancestors(self, nid):
        seen, stack = set(), [nid]
        while stack:
            for p in self.nodes[stack.pop()]["needs"]:
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        return seen

    def topo(self):
        indeg = {n: len(self.nodes[n]["needs"]) for n in self.order}
        out, ready = [], [n for n in self.order if indeg[n] == 0]
        while ready:
            n = ready.pop(0)
            out.append(n)
            for c in self.children(n):
                indeg[c] -= 1
                if indeg[c] == 0:
                    ready.append(c)
        if len(out) != len(self.order):
            cyc = [n for n in self.order if n not in out]
            raise PipelineError(f"cycle among: {', '.join(cyc)}")
        return out

    def staleness_needs(self, nid, state=None):
        node = self.nodes[nid]
        state = state or self.status(nid)["state"]
        return node.get("stand_in_needs", []) if state == "stand_in" else node["needs"]

    def snapshot(self, nid, state):
        return {n: self.status(n)["version"] for n in self.staleness_needs(nid, state)}

    def stale_reasons(self, nid):
        st = self.status(nid)
        if st["state"] not in ("done", "stand_in", "review"):
            return []
        bf = st.get("built_from") or {}
        out = []
        for n in self.staleness_needs(nid):
            if n not in bf:
                out.append(f"{n} added after build")
            elif self.status(n)["version"] != bf[n]:
                out.append(f"{n} updated (v{bf[n]} -> v{self.status(n)['version']})")
        return out

    def _executor(self, nid):
        ex = self.nodes[nid].get("executor")
        if ex not in EXECUTORS:
            raise PipelineError(f"{nid}: executor must be 'ai' or 'human' (run `pipe3 validate`)")
        return ex

    def effective(self, nid):
        key = ("eff", nid)
        if key in self._memo:
            return self._memo[key]
        ex = self._executor(nid)
        st = self.status(nid)["state"]
        if st in ("done", "stand_in", "review") and self.stale_reasons(nid):
            eff = "stale"
        elif st != "pending":
            eff = st
        elif self.unmet(nid):
            eff = "blocked"
        else:
            eff = "ready" if ex == "ai" else "your_turn"
        self._memo[key] = eff
        return eff

    def satisfied(self, need, real_only):
        eff = self.effective(need)
        return eff == "done" or (eff == "stand_in" and not real_only)

    def unmet(self, nid):
        real_only = self._executor(nid) == "human"
        return [n for n in self.nodes[nid]["needs"] if not self.satisfied(n, real_only)]

    def provisional(self, nid):
        key = ("prov", nid)
        if key not in self._memo:
            self._memo[key] = any(self.status(a)["state"] == "stand_in" for a in self.ancestors(nid))
        return self._memo[key]

    def standin_wanted(self, nid):
        node = self.nodes[nid]
        if self._executor(nid) != "human" or node.get("mode", "block") != "stand_in":
            return False
        st = self.status(nid)["state"]
        eff = self.effective(nid)
        if st in ("pending", "failed") or (st == "stand_in" and eff == "stale"):
            gates = [a for a in self.ancestors(nid) if self.nodes[a].get("gate")]
            if any(self.effective(g) != "done" for g in gates):
                return False
            return all(self.satisfied(n, False) for n in node.get("stand_in_needs", []))
        return False

    def set_state(self, nid, state, note=None, progress=None, report=None, stills=None, by=None, check=True):
        if nid not in self.nodes:
            raise PipelineError(f"no node '{nid}'")
        if state not in STATES:
            raise PipelineError(f"state must be one of {', '.join(STATES)}")
        node = self.nodes[nid]
        ex = self._executor(nid)
        st = json.loads(json.dumps(self.status(nid)))
        prev = st["state"]
        if state == "stand_in" and node.get("mode") != "stand_in":
            raise PipelineError(f"{nid} is not mode: stand_in")
        if state in ("done", "stand_in") and check and node["outputs"]:
            results = self.check(nid)
            bad = [r for r in results if r["level"] == "FAIL"]
            if bad:
                raise PipelineError(f"{nid}: output checks failed:\n" + format_checks(results))
        if state == "running":
            st["built_from"] = self.snapshot(nid, state)
            st["progress"] = progress if progress is not None else 0.0
        elif state in ("done", "stand_in"):
            if state == "stand_in" or ex == "human" or prev not in ("running", "review"):
                st["built_from"] = self.snapshot(nid, state)
            st["version"] = int(st.get("version", 0)) + 1
            st["progress"] = 1.0
        elif state == "pending":
            st["built_from"], st["progress"] = {}, None
        if progress is not None and state != "running":
            st["progress"] = progress
        st.update(state=state, updated=now(), by=by or ("human" if ex == "human" and state == "done" else st.get("by", "agent")))
        if note is not None:
            st["note"] = note
        if report:
            st["report"] = report
        if stills:
            st["stills"] = list(stills)
        st["history"] = (st.get("history") or [])[-49:] + [{"t": st["updated"], "state": state, "note": note or ""}]
        self._write_status(nid, st)
        self.event(nid, state, note, by)
        return st

    def update_progress(self, nid, progress=None, note=None):
        st = json.loads(json.dumps(self.status(nid)))
        if progress is not None:
            st["progress"] = progress
        if note is not None:
            st["note"] = note
        st["updated"] = now()
        self._write_status(nid, st)

    def reset(self, nid, down=False, note="reset"):
        targets = [nid] + ([d for d in self.topo() if d in self.descendants(nid)] if down else [])
        changed = []
        for t in targets:
            if self.status(t)["state"] != "pending":
                self.set_state(t, "pending", note=note, check=False)
                changed.append(t)
        return changed

    def deliver(self, nid, src=None, output=0, note=None):
        node = self.nodes.get(nid)
        if node is None:
            raise PipelineError(f"no node '{nid}'")
        if self._executor(nid) != "human":
            raise PipelineError(f"{nid} is an AI node")
        unmet = self.unmet(nid)
        replaced, dest, moved, same = [], None, [], False
        if src:
            if not node["outputs"]:
                raise PipelineError(f"{nid} has no outputs")
            if output < 0 or output >= len(node["outputs"]):
                raise PipelineError(f"{nid}: output index {output} out of range (0..{len(node['outputs']) - 1})")
            out = node["outputs"][output]
            srcp = Path(src).expanduser().resolve()
            if not srcp.exists():
                raise PipelineError(f"{src} does not exist")
            dest = self.path(out["path"])
            if is_pattern(out["path"]):
                if not out["path"].endswith(".*"):
                    raise PipelineError(f"output {out['path']} is a pattern")
                dest = dest.with_name(dest.name[:-2] + srcp.suffix)
                same = srcp == dest.resolve()
                old = [Path(p) for p in glob.glob(str(self.path(out["path"]))) if Path(p).resolve() != srcp]
            else:
                same = srcp == dest.resolve()
                old = [] if same else ([dest] if dest.exists() else [])
            moved = [(o, self._move_aside(nid, o)) for o in old]
            replaced = [self.rel(k) for _, k in moved]
            if not same:
                dest.parent.mkdir(parents=True, exist_ok=True)
                if srcp.is_dir():
                    shutil.copytree(srcp, dest)
                else:
                    shutil.copy2(srcp, dest)
        results = self.check(nid) if node["outputs"] else []
        if any(r["level"] == "FAIL" for r in results):
            if dest is not None and not same:
                rejected = self._move_aside(nid, dest, tag="rejected")
                for orig, kept in moved:
                    shutil.move(str(kept), str(orig))
                return {"ok": False, "checks": results, "replaced": [], "unmet": unmet,
                        "rejected": self.rel(rejected), "restored": bool(moved)}
            for orig, kept in moved:
                shutil.move(str(kept), str(orig))
            return {"ok": False, "checks": results, "replaced": [], "unmet": unmet}
        before = {c: self.effective(c) for c in self.descendants(nid)}
        self.set_state(nid, "done", note=note or "delivered", by="human", check=False)
        after = {c: self.effective(c) for c in before}
        return {
            "ok": True, "checks": results, "replaced": replaced, "unmet": unmet,
            "now_stale": [c for c in after if after[c] == "stale" and before[c] != "stale"],
            "now_ready": [c for c in after if after[c] in ("ready", "your_turn") and before[c] not in ("ready", "your_turn")],
        }

    def _move_aside(self, nid, dest, tag="previous"):
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        trash_dir = self.root / TRASH_REL / nid
        keep = trash_dir / f"{stamp}_{tag}_{dest.name}"
        idx = 1
        while keep.exists():
            keep = trash_dir / f"{stamp}_{tag}_{idx}_{dest.name}"
            idx += 1
        keep.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dest), str(keep))
        return keep

    def check(self, nid, which=None):
        node = self.nodes[nid]
        results = []
        for i, out in enumerate(node["outputs"]):
            if which is not None and i != which:
                continue
            try:
                results.extend(self._check_one(node, out))
            except PipelineError as e:
                results.append({"level": "FAIL", "path": out.get("path", "?"), "msg": str(e)})
        return results

    def _check_one(self, node, out):
        kind = out.get("check", "exists")
        rel = out["path"]
        p = self.path(rel)
        R = lambda level, msg: {"level": level, "path": rel, "msg": msg}  # noqa: E731
        if kind == "exists":
            hits = glob.glob(str(p))
            return [R("PASS", f"{len(hits)} match(es)") if hits else R("FAIL", "missing")]
        if is_pattern(rel):
            hits = sorted(glob.glob(str(p)))
            if len(hits) != 1:
                return [R("FAIL", "missing" if not hits else f"{len(hits)} matches")]
            p = Path(hits[0])
        if kind != "png_sequence" and not p.exists():
            return [R("FAIL", "missing")]
        want_frames = self.resolve_frames(node, out.get("frames"))
        want_size = None if out.get("size") == "any" else list(out.get("size") or self.size)
        res = []
        if kind == "file":
            res.append(R("PASS", f"{p.stat().st_size} bytes") if p.stat().st_size > 0 else R("FAIL", "empty file"))
        elif kind == "json":
            try:
                data = json.loads(p.read_text())
            except ValueError as e:
                return [R("FAIL", f"invalid JSON: {e}")]
            miss = [k for k in out.get("keys", []) if k not in data]
            res.append(R("FAIL", f"missing keys {miss}") if miss else R("PASS", "valid JSON"))
        elif kind == "image":
            w, h = image_size(p)
            ok = want_size is None or [w, h] == want_size
            res.append(R("PASS" if ok else "FAIL", f"{w}x{h}" + ("" if ok else f", expected {want_size[0]}x{want_size[1]}")))
        elif kind == "audio":
            info = ffprobe(p)
            dur = float(info.get("format", {}).get("duration", 0) or 0)
            has = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
            if not has:
                res.append(R("FAIL", "no audio stream"))
            elif out.get("min_seconds") and dur < float(out["min_seconds"]):
                res.append(R("FAIL", f"{dur:.2f}s < {out['min_seconds']}s"))
            else:
                res.append(R("PASS", f"{dur:.2f}s"))
        elif kind == "video":
            res.extend(self._check_video(p, out, want_frames, want_size, R))
        elif kind == "png_sequence":
            res.extend(self._check_sequence(p, out, want_frames, want_size, R))
        elif kind == "anchors":
            res.extend(self._check_anchors(p, out, want_frames, R))
        else:
            res.append(R("FAIL", f"unknown check '{kind}'"))
        return res

    def _check_video(self, p, out, want_frames, want_size, R):
        info = ffprobe(p, count=True)
        vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
        if not vs:
            return [R("FAIL", "no video stream")]
        s = vs[0]
        res = []
        w, h = int(s.get("width", 0)), int(s.get("height", 0))
        fps = _parse_fps(s.get("r_frame_rate"), s.get("avg_frame_rate"))
        frames = int(s.get("nb_frames") or s.get("nb_read_frames") or 0)
        desc = f"{w}x{h} {fps:g}fps {frames}f {s.get('codec_name')} {s.get('pix_fmt')}"
        if want_size is not None and [w, h] != want_size:
            res.append(R("FAIL", f"{desc}: expected {want_size[0]}x{want_size[1]}"))
        want_fps = out.get("fps", self.fps)
        if want_fps != "any" and abs(fps - float(want_fps)) > 0.01:
            res.append(R("FAIL", f"{desc}: expected {want_fps} fps"))
        if want_frames is not None and frames != want_frames:
            res.append(R("FAIL", f"{desc}: expected {want_frames} frames"))
        if out.get("frames_min") and frames < int(out["frames_min"]):
            res.append(R("FAIL", f"{desc}: min {out['frames_min']} frames"))
        if out.get("alpha") and "a" not in (s.get("pix_fmt") or "").replace("yuv", "").replace("p", ""):
            res.append(R("FAIL", f"{desc}: needs alpha channel"))
        return res or [R("PASS", desc)]

    def _check_sequence(self, p, out, want_frames, want_size, R):
        if not p.is_dir():
            return [R("FAIL", "folder missing")]
        nums = sorted(int(f[:-4]) for f in os.listdir(p) if re.fullmatch(r"\d{4,}\.png", f))
        if not nums:
            return [R("FAIL", "no ####.png frames")]
        start = int(out.get("start", 1))
        res = []
        if nums[0] != start:
            res.append(R("FAIL", f"first frame {nums[0]:04d}, expected {start:04d}"))
        gaps = sorted(set(range(nums[0], nums[-1] + 1)) - set(nums))
        if gaps:
            res.append(R("FAIL", f"missing frames {gaps[:8]}"))
        if want_frames is not None and len(nums) != want_frames:
            res.append(R("FAIL", f"{len(nums)} frames, expected {want_frames}"))
        if want_size is not None:
            for n in (nums[0], nums[-1]):
                w, h = image_size(p / f"{n:04d}.png")
                if [w, h] != want_size:
                    res.append(R("FAIL", f"frame {n:04d} is {w}x{h}"))
                    break
        return res or [R("PASS", f"{len(nums)} frames {nums[0]:04d}–{nums[-1]:04d}")]

    def _check_anchors(self, p, out, want_frames, R):
        try:
            data = json.loads(p.read_text())
        except ValueError as e:
            return [R("FAIL", f"invalid JSON: {e}")]
        res = []
        start = int(out.get("start", 1))
        if want_frames is not None:
            missing = [f for f in range(start, start + want_frames) if str(f) not in data]
            if missing:
                res.append(R("FAIL", f"{len(missing)} frames missing (first {missing[0]})"))
        names = out.get("anchors", [])
        bad = sorted({a for row in data.values() for a in names if a not in row}) if data else names
        if bad:
            res.append(R("FAIL", f"anchors missing: {', '.join(bad)}"))
        hidden = sorted({a for row in data.values() for a, v in row.items() if isinstance(v, list) and len(v) > 2 and not v[2]})
        if hidden:
            res.append(R("WARN", f"leave frame: {', '.join(hidden)}"))
        return res or [R("PASS", f"{len(data)} frames, anchors {', '.join(names) or '(any)'}")]

    def queue(self):
        now_, later = [], []
        for nid in self.topo():
            node = self.nodes[nid]
            if self._executor(nid) != "human":
                continue
            eff = self.effective(nid)
            if eff in ("done", "running", "review"):
                continue
            item = {
                "id": nid, "title": node.get("title", ""), "kind": node.get("kind", ""),
                "packet": node.get("packet"), "state": eff, "unblocks": len(self.descendants(nid)),
                "gate": bool(node.get("gate")), "mode": node.get("mode", "block"),
                "stale": self.stale_reasons(nid) if eff == "stale" else [],
            }
            if eff in ("your_turn", "failed") or (eff in ("stand_in", "stale") and not self.unmet(nid)):
                now_.append(item)
            else:
                item["waiting_on"] = self.unmet(nid)
                later.append(item)
        now_.sort(key=lambda x: (not x["gate"], -x["unblocks"]))
        return now_, later

    def next_actions(self):
        ai_ready, ai_stale, running, review, failed, blocked = [], [], [], [], [], []
        for nid in self.topo():
            eff = self.effective(nid)
            if self._executor(nid) == "ai":
                if eff == "ready":
                    ai_ready.append(nid)
                elif eff == "stale" and not self.unmet(nid):
                    ai_stale.append(nid)
                elif eff == "failed":
                    failed.append(nid)
            if eff == "running":
                running.append(nid)
            elif eff == "review":
                review.append(nid)
            elif eff == "blocked":
                blocked.append(nid)
        standins = [n for n in self.topo() if self.standin_wanted(n)]
        you_now, you_later = self.queue()
        done = [n for n in self.order if self.effective(n) == "done"]
        return {
            "start": ai_ready, "rerun": ai_stale, "build_stand_ins": standins, "running": running,
            "review": review, "failed": failed, "your_queue": you_now, "your_later": you_later,
            "blocked": blocked, "done": len(done), "total": len(self.order), "complete": len(done) == len(self.order),
        }

    def words_in_scene_frames(self, node):
        g0, n = self.clip_range(node)
        out = []
        b = self.beats()["beats"]
        for beat in node.get("beats") or []:
            for w in b[beat]["words"]:
                f = rnd(w["start"] * self.fps) - g0 + 1
                if 1 <= f <= n:
                    item = {"w": w["w"], "frame": f, "beat": beat, "t": w["start"]}
                    if "spoken" in w:
                        item["spoken"] = w["spoken"]
                    out.append(item)
        return out

    def find_video_output(self, nid):
        """Return primary rendered video file for node `nid`, or None."""
        node = self.nodes.get(nid)
        if not node:
            return None
        for out in node.get("outputs") or []:
            if out.get("check") == "video":
                raw = out["path"]
                p = self.path(raw)
                if is_pattern(raw):
                    hits = sorted(glob.glob(str(p)))
                    if hits:
                        return Path(hits[0])
                elif p.exists():
                    return p
        return None

    def shot_config(self, nid):
        node = self.nodes[nid]
        if node.get("kind") not in ("blender", "blender_scene"):
            raise PipelineError(f"{nid} is not a Blender node")
        defaults = self.graph.get("blender_defaults") or {}
        bl = {**defaults, **(node.get("blender") or {})}
        render = {**(defaults.get("render") or {}), **((node.get("blender") or {}).get("render") or {})}
        role = "scene" if node["kind"] == "blender_scene" else "shot"
        shot = bl.get("shot") or nid.split(".")[0]
        tokens_path = self.path(opt(self.graph, "style_tokens", "shared/style_tokens.json"))
        if tokens_path.exists():
            try:
                tokens = json.loads(tokens_path.read_text())
            except ValueError as e:
                raise PipelineError(f"invalid JSON in {self.rel(tokens_path)}: {e}") from e
            if not isinstance(tokens, dict):
                raise PipelineError(f"{self.rel(tokens_path)} must be a JSON object")
        else:
            tokens = {}
        cfg = {
            "harness_version": 2,
            "shot": shot, "node": nid, "role": role, "title": node.get("title", ""),
            "reel_dir": str(self.root), "fps": self.fps, "size": self.size, "handles": self.handles,
            "script": bl.get("script") or (f"blender/{shot}.py" if role == "scene" else f"blender/shots/{shot}.py"),
            "scene_script": None if role == "scene" else bl.get("scene_script"),
            "scene_blend": bl.get("scene_blend"),
            "out_dir": f"renders/blender/{shot}",
            "mov": f"renders/blender/{shot}.mov",
            "anchors_out": f"renders/blender/{shot}_anchors.json",
            "anchors": bl.get("anchors", []),
            "keywords": bl.get("keywords", []),
            "keep_in_frame": bl.get("keep_in_frame", []),
            "handoff_in": bl.get("handoff_in"),
            "handoff_out": bl.get("handoff_out", []),
            "save_blend": bl.get("save_blend"),
            "safe_zone": bl.get("safe_zone") or _safe_zone(tokens),
            "render": {"engine": "eevee", "samples": 24, "alpha": False, "view_transform": "AgX",
                       "shadows": True, "raytracing": True, "motion_blur": False, "max_emission_value": 1.3,
                       "glow": {"threshold": 1.2, "strength": 0.12, "size": 6}, **render},
            "colors": (tokens.get("color") if isinstance(tokens.get("color"), dict) else {}),
            "preview": bl.get("preview") or {},
        }
        if role == "scene":
            cfg.update({"frames": 1, "start_frame_vo": None, "beat_frames": None, "words": []})
        else:
            g0, n = self.clip_range(node)
            beats = node.get("beats") or []
            b = self.beats()["beats"] if beats else {}
            cfg.update({
                "frames": n, "start_frame_vo": g0, "start_s": round(g0 / self.fps, 3),
                "beat_frames": ({"start": rnd(b[beats[0]]["start"] * self.fps) - g0 + 1,
                                 "end": rnd(b[beats[-1]]["end"] * self.fps) - g0 + 1} if beats else None),
                "words": self.words_in_scene_frames(node) if beats else [],
                "narration": " ".join(b[x]["text"] for x in beats) if beats else "",
            })
        return shot, cfg

    def validate(self):
        errors, warns = [], []
        g = self.graph
        for key in ("reel", "nodes"):
            if key not in g:
                errors.append(f"graph: missing top-level '{key}'")
        if not isinstance(self.size, list) or len(self.size) != 2:
            errors.append("graph: size must be [width, height]")
        beats = None
        try:
            beats = self.beats(required=False)
        except (PipelineError, ValueError, OSError) as e:
            errors.append(f"beats file unreadable: {e}")
        owners = {}
        for nid in self.order:
            n = self.nodes[nid]
            where = f"node {nid}"
            if not isinstance(nid, str) or not ID_RE.match(nid):
                errors.append(f"{where}: invalid id")
            if not n.get("title"):
                warns.append(f"{where}: missing title")
            ex = n.get("executor")
            if ex not in EXECUTORS:
                errors.append(f"{where}: executor must be 'ai' or 'human'")
            if n.get("kind") not in KINDS:
                warns.append(f"{where}: unusual kind '{n.get('kind')}'")
            for need in n["needs"]:
                if need not in self.nodes:
                    errors.append(f"{where}: unknown need '{need}'")
                elif need == nid:
                    errors.append(f"{where}: self-dependency")
            if ex == "ai":
                if not n.get("prompt"):
                    errors.append(f"{where}: AI node needs `prompt`")
                elif not self.path(n["prompt"]).exists():
                    warns.append(f"{where}: prompt {n['prompt']} does not exist yet")
                for key in ("mode", "stand_in", "packet", "gate"):
                    if key in n:
                        errors.append(f"{where}: `{key}` is human-only")
            if ex == "human":
                if not n.get("packet") and not n.get("gate"):
                    errors.append(f"{where}: human node needs `packet` or `gate: true`")
                elif n.get("packet") and not self.path(n["packet"]).exists():
                    warns.append(f"{where}: packet {n['packet']} missing")
                mode = n.get("mode", "block")
                if mode not in MODES:
                    errors.append(f"{where}: mode must be 'block' or 'stand_in'")
                if mode == "stand_in":
                    if not n.get("stand_in"):
                        errors.append(f"{where}: stand_in needs `stand_in`")
                    elif not self.path(n["stand_in"]).exists():
                        warns.append(f"{where}: stand_in brief {n['stand_in']} missing")
                    if not n["outputs"]:
                        errors.append(f"{where}: stand_in needs outputs")
                for s in n.get("stand_in_needs", []):
                    if s not in self.nodes:
                        errors.append(f"{where}: unknown stand_in_need '{s}'")
            if "blender" in n and n.get("kind") not in ("blender", "blender_scene"):
                errors.append(f"{where}: `blender` block needs kind blender/blender_scene")
            for b in n.get("beats") or []:
                if beats is not None and b not in beats.get("beats", {}):
                    errors.append(f"{where}: beat '{b}' not in beats.json")
            for i, out in enumerate(n["outputs"]):
                if not isinstance(out, dict) or "path" not in out:
                    errors.append(f"{where}: output {i} needs `path`")
                    continue
                chk = out.get("check", "exists")
                if chk not in CHECKS:
                    errors.append(f"{where}: unknown check '{chk}'")
                fr = out.get("frames")
                if fr is not None and not isinstance(fr, int) and fr not in ("auto", "beats"):
                    errors.append(f"{where}: invalid frames '{fr}'")
                if fr in ("auto", "beats") and not (n.get("beats") or (n.get("blender") or {}).get("frames")):
                    errors.append(f"{where}: frames '{fr}' needs `beats`")
                key = os.path.normpath(out["path"])
                if key in owners:
                    errors.append(f"{where}: output {out['path']} already owned by {owners[key]}")
                owners[key] = nid
        try:
            self.topo()
        except PipelineError as e:
            errors.append(str(e))
        return errors, warns

    def dot(self):
        fill = {"done": "#BBF7D0", "stand_in": "#DDD6FE", "running": "#BFDBFE", "review": "#FDE68A",
                "failed": "#FECACA", "stale": "#FED7AA", "ready": "#FFFFFF", "your_turn": "#FBCFE8", "blocked": "#F3F4F6"}
        lines = ['digraph reel {', '  rankdir=LR; nodesep=0.25; ranksep=0.5;',
                 '  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, color="#64748B"];']
        for nid in self.order:
            n = self.nodes[nid]
            eff = self.effective(nid)
            who = "YOU" if self._executor(nid) == "human" else "AI"
            title = (n.get("title") or "").replace('"', "'")[:34]
            lines.append(f'  "{nid}" [label="{nid}\\n{title}\\n[{who} · {DISPLAY[eff]}]", fillcolor="{fill[eff]}"];')
            for need in n["needs"]:
                lines.append(f'  "{need}" -> "{nid}";')
        lines.append("}")
        return "\n".join(lines)


def is_pattern(path):
    return any(ch in str(path) for ch in "*?[")


def _safe_zone(tokens):
    v = (tokens.get("safe_zone_px") or {}).get("visual") or {}
    if v:
        return {"x": [v.get("x0", 80), v.get("x1", 940)], "y": [v.get("y0", 240), v.get("y1", 1260)]}
    return {"x": [80, 940], "y": [240, 1260]}


def _parse_fps(rate, fallback=None):
    for cand in (rate, fallback):
        if cand is None or cand == "":
            continue
        s = str(cand).strip()
        if "/" in s:
            num, den = s.split("/", 1)
            try:
                n, d = float(num), float(den)
            except ValueError:
                continue
            if d > 0 and n > 0:
                return n / d
        else:
            try:
                v = float(s)
            except ValueError:
                continue
            if v > 0:
                return v
    return 0.0


def ffprobe(p, count=False):
    exe = tool("ffprobe")
    if not exe:
        raise PipelineError("ffprobe not found")
    cmd = [exe, "-v", "error", "-show_entries",
           "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,pix_fmt:format=duration",
           "-of", "json", str(p)]
    info = json.loads(subprocess.run(cmd, capture_output=True, text=True).stdout or "{}")
    if count:
        vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
        if vs and not vs[0].get("nb_frames"):
            c = subprocess.run([exe, "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                "stream=nb_read_frames", "-of", "json", str(p)], capture_output=True, text=True)
            got = json.loads(c.stdout or "{}").get("streams", [{}])
            vs[0]["nb_read_frames"] = got[0].get("nb_read_frames") if got else None
    return info


def image_size(p):
    from PIL import Image
    with Image.open(p) as im:
        return im.size


def format_checks(results):
    return "\n".join(f"  {r['level']:4}  {r['path']}: {r['msg']}" for r in results) or "  (no outputs declared)"


def _yaml_str(s):
    return (
        json.dumps(s, ensure_ascii=False)
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
        .replace("\u0085", "\\u0085")
    )


def cmd_init(args):
    root = Path(args.dir or ".").expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    for sub in (
        "pipeline/status", "pipeline/prompts", "pipeline/packets", "shared",
        "reports/style_frames", "reports/stills", "assets/vo", "assets/sfx",
        "assets/music", "assets/stock", "assets/archival", "assets/reference",
        "blender/shots", "renders/remotion", "renders/three", "renders/manim", "renders/blender",
        "renders/ai", "out/audio", "out/qa", "nodes", "scripts",
    ):
        (root / sub).mkdir(parents=True, exist_ok=True)
    tpl = SKILL_DIR / "templates"
    made = []
    for src, dest in (
        ("graph.starter.yaml", GRAPH_REL),
        ("beat_map.example.yaml", "pipeline/beat_map.yaml"),
        ("style_tokens.example.json", "shared/style_tokens.json"),
        ("packets/intake.md", "pipeline/packets/intake.md"),
        ("prompts/timing.md", "pipeline/prompts/timing.md"),
        ("prompts/discover.md", "pipeline/prompts/discover.md"),
        ("prompts/plan.md", "pipeline/prompts/plan.md"),
    ):
        d = root / dest
        if d.exists():
            continue
        raw_title = args.title or root.name
        if dest == GRAPH_REL:
            subs = {"{{REEL}}": _yaml_str(root.name), "{{TITLE}}": _yaml_str(raw_title)}
        else:
            subs = {"{{REEL}}": root.name, "{{TITLE}}": raw_title}
        text = re.sub(r"\{\{(REEL|TITLE)\}\}", lambda m: subs[m.group(0)], (tpl / src).read_text())
        d.write_text(text)
        made.append(dest)
    print(f"reel folder: {root}")
    for m in made:
        print(f"  created {m}")
    print("Next: place script in scripts/script.txt and voiceover in assets/vo/, then run timing (`pipe3 beats`).")
    return 0


def cmd_validate(reel, args):
    errors, warns = reel.validate()
    for e in errors:
        print(f"ERROR  {e}")
    for w in warns:
        print(f"WARN   {w}")
    hum = sum(1 for n in reel.nodes.values() if n.get("executor") == "human")
    print(f"{len(reel.order)} nodes ({hum} human, {len(reel.order) - hum} AI): {len(errors)} error(s), {len(warns)} warning(s)")
    return 1 if errors else 0


def cmd_check(reel, args):
    res = reel.check(args.id)
    print(format_checks(res))
    return 1 if any(r["level"] == "FAIL" for r in res) else 0


def cmd_frames(reel, args):
    if args.target in reel.nodes:
        node = reel.nodes[args.target]
        g0, n = reel.clip_range(node)
        print(f"{args.target}: {n} frames (clip 1..{n}); clip frame 1 = VO frame {g0} ({g0 / reel.fps:.3f}s)")
        print(f"handles: {reel.handles} each end; clip f = VO frame - {g0 - 1}")
        print("note: Remotion wordFrame()/useVoFrame()/EVENTS[].fr use 0-based VO frames; Blender ctx.frame()/Manim use 1-based clip frames.")
        if node.get("beats"):
            for w in reel.words_in_scene_frames(node):
                vo_f = rnd(w["t"] * reel.fps)
                sp = f"  (spoken '{w['spoken']}')" if "spoken" in w else ""
                print(f"  clip f{w['frame']:>4}  vo f{vo_f:>4}  {w['t']:7.2f}s  {w['w']}{sp}")
        return 0
    b = reel.beats()["beats"]
    if args.target not in b:
        raise PipelineError(f"'{args.target}' is neither a node nor a beat")
    x = b[args.target]
    s, e = rnd(x["start"] * reel.fps), rnd(x["end"] * reel.fps)
    print(f"{args.target}: {x['start']:.3f}–{x['end']:.3f}s  VO frames {s}–{e}  ({e - s} frames, {e - s + 2 * reel.handles} with handles)")
    return 0


def cmd_inspect(reel, args):
    import inspect_render
    target = Path(args.target)
    vo0_frame = None
    if args.target in reel.nodes:
        nid = args.target
        vid = reel.find_video_output(nid)
        if not vid:
            raise PipelineError(f"{nid} has no rendered video output on disk")
        out_dir = Path(args.out) if args.out else (reel.root / "nodes" / nid / "stills" / "inspect")
        kfs = [int(x) for x in args.keyframes.split(",") if x.strip()] if args.keyframes else None
        if reel.nodes[nid].get("beats") and reel.beats(required=False):
            g0, _ = reel.clip_range(reel.nodes[nid])
            if g0 < 0:
                vo0_frame = -g0
            if kfs is None:
                ws = reel.words_in_scene_frames(reel.nodes[nid])
                extra = [vo0_frame] if vo0_frame is not None else []
                if ws:
                    step = max(1, len(ws) // 6)
                    kfs = sorted({0, *extra, *(max(0, w["frame"] + 5) for w in ws[::step][:6])})
                elif extra:
                    kfs = sorted({0, *extra})
    else:
        vid = target if target.is_absolute() else (reel.root / target)
        if not vid.exists():
            raise PipelineError(f"cannot find video or node '{args.target}'")
        out_dir = Path(args.out) if args.out else (reel.root / "out" / "qa" / f"inspect_{vid.stem}")
        kfs = [int(x) for x in args.keyframes.split(",") if x.strip()] if args.keyframes else None

    try:
        info = inspect_render.inspect_video(vid, out_dir, keyframes=kfs, vo0_frame=vo0_frame)
    except (RuntimeError, subprocess.CalledProcessError, ValueError, OSError) as e:
        raise PipelineError(str(e)) from e
    print(
        f"inspect {vid.name}: {info['size'][0]}x{info['size'][1]} {info['fps']}fps {info['frames']}f · "
        f"void {info['mean_void_pct']}% · max YAVG jump {info['max_yavg_jump']} · "
        f"fastest 1s @ f{info['fastest_second_start_frame']} → {reel.rel(out_dir)}/"
    )
    return 0


def cmd_motion(reel, args):
    import motion_check
    if args.target in reel.nodes:
        nid = args.target
        vid = reel.find_video_output(nid)
        if not vid:
            raise PipelineError(f"{nid} has no rendered video output on disk")
        strips = args.strips or str(reel.root / "nodes" / nid / "stills" / "inspect" / "motion_strips")
    else:
        p = Path(args.target)
        vid = p if p.is_absolute() else (reel.root / p)
        if not vid.exists():
            raise PipelineError(f"cannot find video or node '{args.target}'")
        strips = args.strips or str(reel.root / "out" / "qa" / "motion_strips")

    bar = None
    if args.bar is not None:
        if not args.bar.strip():
            raise PipelineError("reference bar path is empty")
        bp = Path(args.bar).expanduser()
        if bp.is_absolute():
            bar_p = bp
        else:
            reel_cand = reel.root / bp
            bar_p = reel_cand if reel_cand.exists() else bp
        if not bar_p.is_file():
            raise PipelineError(f"reference bar not found: {bar_p}")
        bar = str(bar_p)
    elif reel.graph.get("reference_bar"):
        bp = Path(str(reel.graph["reference_bar"])).expanduser()
        bar_p = bp if bp.is_absolute() else (reel.root / bp)
        if bar_p.is_file():
            bar = str(bar_p)
        else:
            print(f"WARN reference_bar not found: {bar_p} (using default thresholds)", file=sys.stderr)
    try:
        res = motion_check.analyze(
            vid, bar=bar, strips=strips,
            max_void=args.void_max, min_movers=args.min_movers, max_still_pct=args.max_still,
        )
    except (RuntimeError, FileNotFoundError, ValueError, subprocess.CalledProcessError, OSError) as e:
        raise PipelineError(str(e)) from e
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        m = res["metrics"]
        print(
            f"motion {vid.name}: {m.get('seconds', 0)}s · movers median {m.get('movers_median', 0)} · "
            f"<=2 movers {m.get('few_movers_pct', 0)}% · still {m.get('still_pct', 0)}% · "
            f"2s delta {m.get('change_2s_median', 0)} · dead void {m.get('void_mean_pct', 0)}%"
        )
        for f in res["fails"]:
            print("FAIL", f)
        if res["ok"]:
            print("PASS")
    return 0 if res["ok"] else 1


def cmd_events(reel, args):
    steps_dir = reel.root / "remotion" / "src" / "steps"
    files = sorted(steps_dir.glob("*.events.ts")) if steps_dir.is_dir() else []
    if not files:
        raise PipelineError(f"no *.events.ts files found in {reel.rel(steps_dir)}")
    node_exe = tool("node")
    if not node_exe:
        raise PipelineError("node not found")
    remotion_dir = reel.root / "remotion"
    esbuild = remotion_dir / "node_modules" / ".bin" / "esbuild"
    js_loader = (
        "import {pathToFileURL} from 'node:url';\n"
        "console.log = console.error;\n"
        "console.info = console.error;\n"
        "console.debug = console.error;\n"
        "console.dir = console.error;\n"
        "console.table = console.error;\n"
        "const out = [];\n"
        "for (const f of process.argv.slice(1)) {\n"
        "  const m = await import(pathToFileURL(f).href);\n"
        "  for (const [k, v] of Object.entries(m)) {\n"
        "    if (Array.isArray(v) && (k === 'EVENTS' || k.endsWith('_EVENTS'))) out.push(...v);\n"
        "  }\n"
        "}\n"
        "out.sort((a, b) => (a.fr ?? 0) - (b.fr ?? 0) || String(a.id ?? '').localeCompare(String(b.id ?? '')));\n"
        "process.stdout.write(JSON.stringify(out, null, 2) + '\\n');\n"
    )
    rem_shim_src = (
        "const _cubicBezier = (x1, y1, x2, y2) => (t) => {\n"
        "  if (t <= 0) return 0;\n"
        "  if (t >= 1) return 1;\n"
        "  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;\n"
        "  const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;\n"
        "  const sx = (u) => ((ax * u + bx) * u + cx) * u;\n"
        "  const sdx = (u) => (3 * ax * u + 2 * bx) * u + cx;\n"
        "  const sy = (u) => ((ay * u + by) * u + cy) * u;\n"
        "  let u = t;\n"
        "  for (let i = 0; i < 8; i++) {\n"
        "    const d = sdx(u);\n"
        "    if (Math.abs(d) < 1e-6) break;\n"
        "    u -= (sx(u) - t) / d;\n"
        "  }\n"
        "  u = Math.min(1, Math.max(0, u));\n"
        "  if (Math.abs(sx(u) - t) > 1e-5) {\n"
        "    let lo = 0, hi = 1;\n"
        "    u = t;\n"
        "    for (let i = 0; i < 20; i++) {\n"
        "      const x = sx(u);\n"
        "      if (Math.abs(x - t) < 1e-6) break;\n"
        "      if (t > x) lo = u; else hi = u;\n"
        "      u = (lo + hi) / 2;\n"
        "    }\n"
        "  }\n"
        "  return sy(u);\n"
        "};\n"
        "const _bounceOut = (t) => {\n"
        "  if (t < 1 / 2.75) return 7.5625 * t * t;\n"
        "  if (t < 2 / 2.75) { t -= 1.5 / 2.75; return 7.5625 * t * t + 0.75; }\n"
        "  if (t < 2.5 / 2.75) { t -= 2.25 / 2.75; return 7.5625 * t * t + 0.9375; }\n"
        "  t -= 2.625 / 2.75; return 7.5625 * t * t + 0.984375;\n"
        "};\n"
        "const _warned = new Set();\n"
        "const _warnShim = (name) => {\n"
        "  if (_warned.has(name)) return;\n"
        "  _warned.add(name);\n"
        "  console.error(`WARN: remotion shim uses approximated ${name}() during 'pipe3 events'; verify resulting frames or use pure timing constants`);\n"
        "};\n"
        "const _failShim = (name) => () => {\n"
        "  throw new Error(`remotion shim: ${name}() is not available during 'pipe3 events'; compute timing constants in pure TS without Remotion runtime APIs`);\n"
        "};\n"
        "export const useCurrentFrame = _failShim('useCurrentFrame');\n"
        "export const useVideoConfig = _failShim('useVideoConfig');\n"
        "export const random = _failShim('random');\n"
        "export const interpolate = (input, inputRange, outputRange, opts = {}) => {\n"
        "  _warnShim('interpolate');\n"
        "  if (!inputRange?.length || inputRange.length !== outputRange?.length) return 0;\n"
        "  const n = inputRange.length;\n"
        "  const eLeft = opts.extrapolateLeft ?? 'extend';\n"
        "  const eRight = opts.extrapolateRight ?? 'extend';\n"
        "  const ease = opts.easing ?? ((t) => t);\n"
        "  let idx = 0;\n"
        "  if (input <= inputRange[0]) {\n"
        "    if (eLeft === 'clamp') return outputRange[0];\n"
        "    if (eLeft === 'identity') return input;\n"
        "    idx = 0;\n"
        "  } else if (input >= inputRange[n - 1]) {\n"
        "    if (eRight === 'clamp') return outputRange[n - 1];\n"
        "    if (eRight === 'identity') return input;\n"
        "    idx = Math.max(0, n - 2);\n"
        "  } else {\n"
        "    while (idx < n - 2 && input > inputRange[idx + 1]) idx++;\n"
        "  }\n"
        "  const inMin = inputRange[idx], inMax = inputRange[idx + 1] ?? inMin;\n"
        "  const outMin = outputRange[idx], outMax = outputRange[idx + 1] ?? outMin;\n"
        "  if (inMax === inMin) return outMin;\n"
        "  const t = ease((input - inMin) / (inMax - inMin));\n"
        "  return outMin + t * (outMax - outMin);\n"
        "};\n"
        "export const interpolateColors = _failShim('interpolateColors');\n"
        "export const Easing = {\n"
        "  linear: (t) => t,\n"
        "  ease: _cubicBezier(0.42, 0, 1, 1),\n"
        "  quad: (t) => t * t,\n"
        "  cubic: (t) => t * t * t,\n"
        "  poly: (n) => (t) => Math.pow(t, n),\n"
        "  sin: (t) => 1 - Math.cos((t * Math.PI) / 2),\n"
        "  exp: (t) => (t <= 0 ? 0 : Math.pow(2, 10 * (t - 1))),\n"
        "  circle: (t) => 1 - Math.sqrt(Math.max(0, 1 - t * t)),\n"
        "  back: (s = 1.70158) => (t) => t * t * ((s + 1) * t - s),\n"
        "  elastic: (bounciness = 1) => { const p = bounciness * Math.PI; return (t) => 1 - Math.pow(Math.cos((t * Math.PI) / 2), 3) * Math.cos(t * p); },\n"
        "  bounce: (t) => 1 - _bounceOut(1 - t),\n"
        "  bezier: _cubicBezier,\n"
        "  in: (f) => f,\n"
        "  out: (f) => (t) => 1 - f(1 - t),\n"
        "  inOut: (f) => (t) => (t < 0.5 ? f(2 * t) / 2 : 1 - f(2 * (1 - t)) / 2),\n"
        "};\n"
        "export const spring = ({frame = 0, fps = 30, from = 0, to = 1, delay = 0, config = {}} = {}) => {\n"
        "  _warnShim('spring');\n"
        "  const f = frame - delay;\n"
        "  if (f <= 0) return from;\n"
        "  const m = config.mass ?? 1, k = config.stiffness ?? 100, c = config.damping ?? 10;\n"
        "  const t = f / fps, w0 = Math.sqrt(k / m), z = c / (2 * Math.sqrt(k * m));\n"
        "  let val = 1;\n"
        "  if (z < 1) { const wd = w0 * Math.sqrt(1 - z * z); val = 1 - Math.exp(-z * w0 * t) * (Math.cos(wd * t) + (z * w0 / wd) * Math.sin(wd * t)); }\n"
        "  else { val = 1 - Math.exp(-w0 * t) * (1 + w0 * t); }\n"
        "  return from + (to - from) * val;\n"
        "};\n"
        "export const measureSpring = _failShim('measureSpring');\n"
        "export const AbsoluteFill = () => null;\n"
        "export const Sequence = () => null;\n"
        "export const Series = () => null;\n"
        "export const Loop = () => null;\n"
        "export const Freeze = () => null;\n"
        "export const Composition = () => null;\n"
        "export const Img = () => null;\n"
        "export const Audio = () => null;\n"
        "export const Video = () => null;\n"
        "export const OffthreadVideo = () => null;\n"
        "export const staticFile = (p) => p;\n"
        "export const getInputProps = () => ({});\n"
        "export const delayRender = () => 0;\n"
        "export const continueRender = () => {};\n"
        "export const cancelRender = () => {};\n"
        "export const registerRoot = () => {};\n"
    )
    with tempfile.TemporaryDirectory(prefix="rp3_ev_") as td:
        td_path = Path(td)
        rem_shim = td_path / "remotion_shim.mjs"
        rem_shim.write_text(rem_shim_src)
        if esbuild.exists() and os.access(esbuild, os.X_OK):
            targets = []
            banner = "--banner:js=import {createRequire as __cr} from 'node:module'; globalThis.require ??= __cr(import.meta.url);"
            for idx, f in enumerate(files):
                out_mjs = td_path / f"ev_{idx}.mjs"
                b = subprocess.run(
                    [
                        str(esbuild), str(f), "--bundle", "--platform=node", "--format=esm",
                        banner, f"--alias:remotion={rem_shim}", f"--outfile={out_mjs}",
                    ],
                    cwd=str(remotion_dir), capture_output=True, text=True,
                )
                if b.returncode != 0:
                    raise PipelineError(f"esbuild failed for {f.name}:\n{b.stderr.strip()}")
                targets.append(str(out_mjs))
            ev_res = subprocess.run(
                [node_exe, "--input-type=module", "-e", js_loader, *targets],
                cwd=str(remotion_dir), capture_output=True, text=True,
            )
            if ev_res.returncode != 0:
                raise PipelineError(f"evaluating events failed:\n{ev_res.stderr.strip()}")
            if ev_res.stderr:
                sys.stderr.write(ev_res.stderr)
            raw_out = ev_res.stdout
        else:
            # Pure Node 22+ fallback: register resolver supporting extensionless .ts imports and remotion shim
            hook = td_path / "ts_resolve_hook.mjs"
            hook_src = (
                "import fs from 'node:fs';\n"
                "export async function resolve(specifier, context, nextResolve) {\n"
                f"  if (specifier === 'remotion') return {{url: {json.dumps(rem_shim.as_uri())}, shortCircuit: true}};\n"
                "  try { return await nextResolve(specifier, context); } catch (err) {\n"
                "    if (specifier.startsWith('.') && !specifier.endsWith('.ts') && !specifier.endsWith('.json') && context.parentURL) {\n"
                "      for (const sfx of ['.ts', '/index.ts']) {\n"
                "        const cand = new URL(specifier + sfx, context.parentURL);\n"
                "        if (fs.existsSync(cand)) return {url: cand.href, shortCircuit: true};\n"
                "      }\n"
                "    }\n"
                "    throw err;\n"
                "  }\n"
                "}\n"
            )
            hook.write_text(
                "import {register} from 'node:module';\n"
                f"register('data:text/javascript;base64,' + Buffer.from({json.dumps(hook_src)}).toString('base64'));\n"
            )
            cmd = [
                node_exe, "--no-warnings", "--experimental-strip-types",
                "--import", hook.as_uri(), "--input-type=module", "-e", js_loader, *[str(f) for f in files],
            ]
            res = subprocess.run(cmd, cwd=str(remotion_dir), capture_output=True, text=True)
            if res.returncode != 0:
                raise PipelineError(f"failed extracting events:\n{res.stderr.strip()}")
            if res.stderr:
                sys.stderr.write(res.stderr)
            raw_out = res.stdout
    try:
        evs = json.loads(raw_out)
    except ValueError as e:
        raise PipelineError(f"events loader produced invalid JSON: {e}") from e
    if not isinstance(evs, list):
        raise PipelineError("events loader did not produce a JSON array")
    if args.out:
        p_out = Path(args.out).expanduser()
        out_path = p_out if p_out.is_absolute() else (reel.root / p_out)
    else:
        out_path = reel.root / "out" / "audio" / "events.json"
    atomic_write_json(out_path, evs)
    print(f"extracted {len(evs)} events from {len(files)} file(s) → {reel.rel(out_path)}")
    return 0


def cmd_shot_config(reel, args):
    ids = [args.id] if args.id else [i for i in reel.order if reel.nodes[i].get("kind") in ("blender", "blender_scene")]
    for nid in ids:
        shot, cfg = reel.shot_config(nid)
        dest = reel.path(f"blender/shots/{shot}.json")
        atomic_write_json(dest, cfg)
        print(f"{nid}: wrote {reel.rel(dest)} ({cfg['frames']} frames)")
    return 0


def cmd_kit(reel, args):
    dest = reel.root / "pipeline" / "packets" / "blender_kit"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []

    def cp(src, name=None):
        src = Path(src)
        if src.exists():
            shutil.copy2(src, dest / (name or src.name))
            copied.append(name or src.name)

    cp(SKILL_DIR / "references" / "harness-api.md", "01_harness_api.md")
    cp(SKILL_DIR / "templates" / "blender" / "example_scene.py", "02_example_scene.py")
    cp(SKILL_DIR / "templates" / "blender" / "example_shot.py", "03_example_shot.py")
    cp(reel.path(reel.graph.get("style_tokens", "shared/style_tokens.json")), "style_tokens.json")
    for nid in reel.order:
        if reel.nodes[nid].get("kind") == "blender_scene":
            _, cfg = reel.shot_config(nid)
            cp(reel.path(cfg["script"]))
    print(f"Blender kit in {reel.rel(dest)}: {', '.join(copied)}")
    return 0


def cmd_status(reel, args):
    rows = []
    for nid in reel.topo():
        eff = reel.effective(nid)
        st = reel.status(nid)
        rows.append({"id": nid, "who": "YOU" if reel._executor(nid) == "human" else "AI", "state": DISPLAY[eff], "detail": st.get("note", "")})
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    for r in rows:
        print(f"{r['id']:<18} {r['who']:<4} {r['state']:<12} {r['detail'][:70]}")
    return 0


def cmd_next(reel, args):
    print(json.dumps(reel.next_actions(), indent=2))
    return 0


def cmd_queue(reel, args):
    now_, later = reel.queue()
    lines = [f"# Queue: {reel.graph.get('title', reel.root.name)}", ""]
    for i, it in enumerate(now_, 1):
        lines.append(f"{i}. **{it['id']}**: {it['title']} (`{it['packet']}`)")
    if not now_:
        lines.append("No pending creator items.")
    md = "\n".join(lines) + "\n"
    if args.write:
        (reel.root / "pipeline" / "HUMAN_QUEUE.md").write_text(md)
    print(md)
    return 0


def cmd_set(reel, args):
    if args.state == "progress":
        reel.update_progress(args.id, args.progress, args.note)
        return 0
    st = reel.set_state(args.id, args.state, note=args.note, progress=args.progress, report=args.report, stills=args.still, by=args.by, check=not args.no_check)
    print(f"{args.id}: {st['state']} (v{st['version']})")
    return 0


def cmd_deliver(reel, args):
    r = reel.deliver(args.id, args.file, args.output, args.note)
    print(format_checks(r["checks"]))
    return 0 if r["ok"] else 1


def cmd_approve(reel, args):
    node = reel.nodes.get(args.id)
    if not node or reel._executor(args.id) != "human":
        raise PipelineError(f"{args.id} is not a human node")
    reel.set_state(args.id, "done", note=args.note or "approved", by="human")
    print(f"{args.id}: approved")
    return 0


def cmd_reset(reel, args):
    changed = reel.reset(args.id, down=args.down, note=args.note or "reset")
    print("reset:", ", ".join(changed) or "(none)")
    return 0


def cmd_dot(reel, args):
    print(reel.dot())
    return 0


def cmd_log(reel, args):
    for e in reel.events(args.n):
        print(f"{e['t']}  {e['id']:<20} {e['state']:<9} {e.get('note', '')}")
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog="pipe3", description="reel-pipeline-3 graph, timing, inspection, motion audit, and audio mix tool")
    ap.add_argument("--reel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("dir", nargs="?")
    p.add_argument("--title")
    sub.add_parser("validate")
    p = sub.add_parser("status"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("next"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("queue"); p.add_argument("--write", action="store_true")
    p = sub.add_parser("set"); p.add_argument("id"); p.add_argument("state", choices=STATES + ("progress",))
    p.add_argument("--note"); p.add_argument("--progress", type=float); p.add_argument("--report")
    p.add_argument("--still", action="append"); p.add_argument("--by"); p.add_argument("--no-check", action="store_true")
    p = sub.add_parser("check"); p.add_argument("id")
    p = sub.add_parser("deliver"); p.add_argument("id"); p.add_argument("--file"); p.add_argument("--output", type=int, default=0); p.add_argument("--note")
    p = sub.add_parser("approve"); p.add_argument("id"); p.add_argument("--note")
    p = sub.add_parser("reset"); p.add_argument("id"); p.add_argument("--down", action="store_true"); p.add_argument("--note")
    p = sub.add_parser("frames"); p.add_argument("target")
    p = sub.add_parser("inspect"); p.add_argument("target"); p.add_argument("--out"); p.add_argument("--keyframes")
    p = sub.add_parser("motion"); p.add_argument("target"); p.add_argument("--bar"); p.add_argument("--strips")
    p.add_argument("--void-max", type=float, default=0.45); p.add_argument("--min-movers", type=float, default=2.5)
    p.add_argument("--max-still", type=float, default=0.25); p.add_argument("--json", action="store_true")
    p = sub.add_parser("events"); p.add_argument("--out")
    p = sub.add_parser("shot-config"); p.add_argument("id", nargs="?")
    sub.add_parser("kit")
    sub.add_parser("dot")
    p = sub.add_parser("log"); p.add_argument("-n", type=int, default=30)
    sub.add_parser("beats", help="whisper-cli word extraction & beat_map alignment")
    sub.add_parser("conform", help="conform AI/external video clip to reel fps/grid")
    sub.add_parser("mix", help="event-synced SFX + VO-ducked music + -14 LUFS master")
    sub.add_parser("board", help="labeled visual storyboard / style-frame contact board")
    sub.add_parser("assets", help="search/fetch CC0 models, HDRIs and PBR textures into remotion/public/assets")
    sub.add_parser("lib", help="reuse components and assets across reels via the asset library")
    return ap


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    dispatch = {"beats": "build_beats", "conform": "conform_ai", "mix": "mix_audio", "board": "board",
                "assets": "assets", "lib": "reuse"}
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--reel")
    pre_args, rest = pre.parse_known_args(argv)
    if rest and rest[0] in dispatch:
        import importlib
        sub_argv = list(rest[1:])
        if pre_args.reel and rest[0] != "board":
            sub_argv = ["--reel", pre_args.reel] + sub_argv
        return importlib.import_module(dispatch[rest[0]]).main(sub_argv) or 0
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "init":
            return cmd_init(args)
        reel = Reel(find_reel(args.reel))
        fn = globals()["cmd_" + args.cmd.replace("-", "_")]
        return fn(reel, args) or 0
    except (PipelineError, yaml.YAMLError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
