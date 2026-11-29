#!/usr/bin/env python3
"""Conform a delivered AI/external video clip to the reel's frame grid from a JSON config.

    pipe3 conform ai/sNN/conform.json
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeline import Reel, find_reel, tool, PipelineError, _parse_fps  # noqa: E402


def smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


MAX_FRAME_CACHE = 8


def _require_tool(name):
    exe = tool(name)
    if not exe:
        raise SystemExit(f"{name} not found")
    return exe


def _read_exact(stream, n):
    buf = stream.read(n)
    if len(buf) == n or not buf:
        return buf
    chunks = [buf]
    rem = n - len(buf)
    while rem > 0:
        chunk = stream.read(rem)
        if not chunk:
            break
        chunks.append(chunk)
        rem -= len(chunk)
    return b"".join(chunks)


class Source:
    def __init__(self, root, name, spec, size, fps):
        self.name, self.spec, self.size, self.out_fps = name, spec, size, fps
        self.cache = {}
        self._pipe = None
        self._pipe_pos = 0
        self._frame_cache = {}
        self._frame_order = []
        self._last_frame = None
        self._actual_count = None
        if "video" in spec:
            self.kind = "video"
            self.path = root / spec["video"]
            self.w, self.h, self.fps, self._count = self._probe_video()
            self._frame_bytes = self.w * self.h * 3
        elif "image" in spec:
            self.kind = "image"
            self.path = root / spec["image"]
            if not self.path.exists():
                raise SystemExit(f"source {name}: {self.path} does not exist")
            try:
                with Image.open(self.path) as im:
                    self.frames, self.fps = [np.asarray(im.convert("RGB"))], fps
            except OSError as e:
                raise SystemExit(f"source {name}: could not read image {self.path}: {e}")
        elif "sequence" in spec:
            self.kind = "sequence"
            self.pattern = str(root / spec["sequence"])
            self.start = int(spec.get("start", 1))
            self.frames, self.fps = None, fps
        else:
            raise SystemExit(f"source {name}: give video, image or sequence")

    def _probe_video(self):
        if not self.path.exists():
            raise SystemExit(f"source {self.name}: {self.path} does not exist")
        fp = _require_tool("ffprobe")
        _require_tool("ffmpeg")
        r = subprocess.run(
            [fp, "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames", "-of", "json", str(self.path)],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            raise SystemExit(f"source {self.name}: ffprobe failed on {self.path}: {r.stderr.strip() or f'exit {r.returncode}'}")
        try:
            probe = json.loads(r.stdout or "{}")
        except ValueError as e:
            raise SystemExit(f"source {self.name}: invalid ffprobe output for {self.path}: {e}")
        streams = probe.get("streams") or []
        if not streams:
            raise SystemExit(f"source {self.name}: no video stream in {self.path}")
        s = streams[0]
        w, h = int(s.get("width") or 0), int(s.get("height") or 0)
        if w <= 0 or h <= 0:
            raise SystemExit(f"source {self.name}: invalid dimensions {w}x{h} in {self.path}")
        fps = _parse_fps(s.get("r_frame_rate"), s.get("avg_frame_rate"))
        if fps <= 0:
            raise SystemExit(f"source {self.name}: invalid or zero frame rate in {self.path}")
        nb = s.get("nb_frames")
        if nb is None or str(nb).strip() in ("", "N/A", "0"):
            rc = subprocess.run(
                [fp, "-v", "error", "-count_frames", "-select_streams", "v:0",
                 "-show_entries", "stream=nb_read_frames", "-of", "json", str(self.path)],
                capture_output=True, text=True,
            )
            if rc.returncode != 0:
                raise SystemExit(f"source {self.name}: ffprobe frame count failed on {self.path}: {rc.stderr.strip() or f'exit {rc.returncode}'}")
            try:
                c_streams = (json.loads(rc.stdout or "{}").get("streams")) or []
            except ValueError as e:
                raise SystemExit(f"source {self.name}: invalid ffprobe output for {self.path}: {e}")
            nb = c_streams[0].get("nb_read_frames") if c_streams else None
        try:
            n = int(nb)
        except (TypeError, ValueError):
            n = 0
        if n <= 0:
            raise SystemExit(f"source {self.name}: no video frames in {self.path}")
        print(f"source {self.name}: {self.path.name} {w}x{h} {fps:g} fps, {n} frames")
        return w, h, fps, n

    def _open_pipe(self):
        self._close_pipe()
        ff = _require_tool("ffmpeg")
        self._pipe = subprocess.Popen(
            [ff, "-v", "error", "-i", str(self.path), "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self._pipe_pos = 0

    def _close_pipe(self):
        if self._pipe is not None:
            p = self._pipe
            self._pipe = None
            try:
                if p.stdout:
                    p.stdout.close()
            except OSError:
                pass
            try:
                if p.poll() is None:
                    p.terminate()
                    p.wait(timeout=2)
                else:
                    p.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    p.kill()
                    p.wait()
                except OSError:
                    pass
            try:
                if p.stderr:
                    p.stderr.close()
            except OSError:
                pass

    def close(self):
        self._close_pipe()
        self._frame_cache.clear()
        self._frame_order.clear()

    def __del__(self):
        self._close_pipe()

    def _cache_put(self, idx, arr):
        if idx in self._frame_cache:
            self._frame_order.remove(idx)
        elif len(self._frame_order) >= MAX_FRAME_CACHE:
            evict = self._frame_order.pop(0)
            self._frame_cache.pop(evict, None)
        self._frame_cache[idx] = arr
        self._frame_order.append(idx)
        self._last_frame = arr

    def _read_video_frame(self, k):
        k = max(0, min(k, self.count - 1))
        if k in self._frame_cache:
            return self._frame_cache[k]
        if self._pipe is None or k < self._pipe_pos:
            self._open_pipe()
        while self._pipe_pos <= k:
            buf = _read_exact(self._pipe.stdout, self._frame_bytes)
            if len(buf) < self._frame_bytes:
                err = self._pipe.stderr.read().decode(errors="replace").strip() if self._pipe.stderr else ""
                self._pipe.stdout.close()
                if self._pipe.stderr:
                    self._pipe.stderr.close()
                rc = self._pipe.wait()
                self._pipe = None
                if rc != 0 or self._pipe_pos == 0 or len(buf) != 0:
                    raise SystemExit(
                        f"source {self.name}: ffmpeg failed reading {self.path}"
                        + (f": {err}" if err else f" (exit {rc}, incomplete frame at {self._pipe_pos})")
                    )
                self._actual_count = self._pipe_pos
                return self._last_frame
            arr = np.frombuffer(buf, np.uint8).reshape(self.h, self.w, 3)
            idx = self._pipe_pos
            self._pipe_pos += 1
            if k - idx <= MAX_FRAME_CACHE - 1:
                self._cache_put(idx, arr)
            else:
                self._last_frame = arr
        return self._frame_cache[k]

    @property
    def count(self):
        if self.kind == "video":
            return self._actual_count if self._actual_count is not None else self._count
        return len(self.frames) if self.frames is not None else 10 ** 9

    def raw(self, k):
        if self.kind == "image":
            return self.frames[0]
        if self.kind == "sequence":
            p = self.pattern % (self.start + k)
            if p not in self.cache:
                try:
                    with Image.open(p) as im:
                        self.cache = {p: np.asarray(im.convert("RGB"))}
                except OSError as e:
                    raise SystemExit(f"source {self.name}: could not read frame {p}: {e}")
            return self.cache[p]
        return self._read_video_frame(k)

    def fit(self, arr):
        crop = self.spec.get("crop")
        im = Image.fromarray(arr)
        if crop:
            x, y, w, h = crop
            im = im.crop((x, y, x + w, y + h))
        W, H = self.size
        if im.size != (W, H):
            s = max(W / im.width, H / im.height)
            im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
            l, t = (im.width - W) // 2, (im.height - H) // 2
            im = im.crop((l, t, l + W, t + H))
        return np.asarray(im).astype(np.float32)

    def at(self, pos):
        if self.kind == "image":
            return self.fit(self.frames[0])
        i0 = int(math.floor(pos))
        f = pos - i0
        a = self.raw(i0).astype(np.float32)
        if f < 1e-6:
            return self.fit(a.clip(0, 255).astype(np.uint8))
        b = self.raw(i0 + 1).astype(np.float32)
        return self.fit(((1 - f) * a + f * b).clip(0, 255).astype(np.uint8))


def positions(spec, seg, src, last):
    a, b = seg
    n = b - a + 1
    if "at" in spec:
        at = spec["at"]
        p = last.get(spec["source"], 0.0) if at == "last" else float(at)
        return [p] * n
    start = spec.get("from", 0)
    p = last.get(spec["source"], 0.0) if start == "continue" else float(start)
    sp = spec.get("speed", 1.0)
    s0, s1 = (sp, sp) if isinstance(sp, (int, float)) else (float(sp[0]), float(sp[1]))
    ramp = spec.get("ramp", "linear")
    rf = int(spec.get("ramp_frames", max(1, n - 1)))
    cap = float(spec.get("cap", src.count - 1))
    step = src.fps / src.out_fps
    out = []
    for k in range(n):
        out.append(min(p, cap))
        tau = min(k / rf, 1.0)
        e = {"linear": tau, "out": 1 - (1 - tau) ** 2, "in": tau ** 2}[ramp]
        p += (s0 + (s1 - s0) * e) * step
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipe3 conform")
    ap.add_argument("config")
    ap.add_argument("--reel")
    a = ap.parse_args(argv)
    try:
        root = find_reel(a.reel)
        reel = Reel(root)
    except PipelineError as e:
        raise SystemExit(str(e))
    cfg_path = Path(a.config)
    full_cfg = cfg_path if cfg_path.is_absolute() else root / cfg_path
    try:
        cfg = json.loads(full_cfg.read_text())
    except (ValueError, OSError) as e:
        raise SystemExit(f"error: unreadable config {full_cfg}: {e}")
    if not isinstance(cfg, dict):
        raise SystemExit(f"error: {full_cfg} must be a JSON object")
    size = cfg.get("size", reel.size)
    fps = int(cfg.get("fps", reel.fps))
    N = int(cfg["frames"])
    sources = {k: Source(root, k, v, size, fps) for k, v in cfg["sources"].items()}
    segs = cfg["segments"]
    expect = 0
    for s in segs:
        if s["frames"][0] != expect:
            raise SystemExit(f"segments must be contiguous from 0: expected {expect}, got {s['frames']}")
        expect = s["frames"][1] + 1
    if expect != N:
        raise SystemExit(f"segments cover 0..{expect - 1}, frames is {N}")

    out = root / cfg["out"]
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".tmp" + out.suffix)
    ff = _require_tool("ffmpeg")
    codec = (["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"] if cfg.get("codec") == "prores"
             else ["-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "12", "-pix_fmt", "yuv420p",
                   "-movflags", "+faststart"])
    enc = subprocess.Popen([ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                            f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-", "-an", *codec, "-r", str(fps),
                            "-frames:v", str(N), str(tmp)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    last, log = {}, []
    try:
        for s in segs:
            a0, b0 = s["frames"]
            n = b0 - a0 + 1
            if "show" in s:
                sp = s["show"]
                pos = positions(sp, (a0, b0), sources[sp["source"]], last)
                for k in range(n):
                    enc.stdin.write(sources[sp["source"]].at(pos[k]).clip(0, 255).astype(np.uint8).tobytes())
                last[sp["source"]] = pos[-1]
                log.append(f"{a0:4}–{b0:<4} show {sp['source']} pos {pos[0]:.1f} → {pos[-1]:.1f}")
            elif "dissolve" in s:
                fa, fb = s["dissolve"]
                pa = positions(fa, (a0, b0), sources[fa["source"]], last)
                pb = positions(fb, (a0, b0), sources[fb["source"]], last)
                for k in range(n):
                    w = smoothstep((k + 1) / (n + 1))
                    img = (1 - w) * sources[fa["source"]].at(pa[k]) + w * sources[fb["source"]].at(pb[k])
                    enc.stdin.write(img.clip(0, 255).astype(np.uint8).tobytes())
                last[fa["source"]], last[fb["source"]] = pa[-1], pb[-1]
                log.append(f"{a0:4}–{b0:<4} dissolve {fa['source']} → {fb['source']}")
            else:
                raise SystemExit(f"segment {s['frames']}: needs show or dissolve")
        enc.stdin.close()
        err = enc.stderr.read().decode(errors="replace").strip() if enc.stderr else ""
        if enc.stderr:
            enc.stderr.close()
        rc = enc.wait()
        if rc != 0:
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"ffmpeg failed while encoding: {err or f'exit {rc}'}")
    except BrokenPipeError:
        err = enc.stderr.read().decode(errors="replace").strip() if enc.stderr else ""
        if enc.stderr:
            enc.stderr.close()
        enc.wait()
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"ffmpeg failed while encoding: {err or 'broken pipe'}")
    except BaseException:
        if enc.poll() is None:
            try:
                enc.stdin.close()
            except OSError:
                pass
            enc.terminate()
            enc.wait()
        if enc.stderr:
            enc.stderr.close()
        tmp.unlink(missing_ok=True)
        raise
    finally:
        for src in sources.values():
            src.close()
    tmp.replace(out)
    for line in log:
        print(line)
    print(f"wrote {cfg['out']}: {N} frames {size[0]}x{size[1]} {fps} fps")


if __name__ == "__main__":
    main()
