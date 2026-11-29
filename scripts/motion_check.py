#!/usr/bin/env python3
"""Motion density, dead-void, and temporal flicker diagnosis for reel-pipeline-3.

Measures a rendered video clip or full export on:
  - separate moving objects/blobs per frame (median across seconds)
  - share of seconds with <= 2 movers or near-zero change (holds / dead stretches)
  - 2-second picture correlation change
  - dead-void percentage (uniform flat dark/monotone area per frame)
  - luminance flicker jumps (1-2 frame brightness spikes)

Optionally compares against a reference `--bar REF.mp4` (e.g. a speedy_devv or charles.zhengg reel),
or evaluates against calibrated viral motion thresholds when `--bar` is omitted.
Writes consecutive-frame contact strips (`still-XXXXs.jpg`) for any flagged static second.
"""
import argparse
import json
import shutil
import subprocess
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

try:
    from scipy import ndimage as _nd
except ImportError:
    _nd = None


def _ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if Path(cand).exists():
            return cand
    raise SystemExit("ffmpeg not found")


def _box_blur(arr, passes=2):
    out = arr.astype(np.float32, copy=True)
    for _ in range(passes):
        p = np.pad(out, ((1, 1), (1, 1)), mode="edge")
        out = (
            p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:]
            + p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:]
            + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]
        ) / 9.0
    return out


def _binary_open_3x3(mask):
    if _nd is not None:
        return _nd.binary_opening(mask)
    h, w = mask.shape
    p = np.pad(mask, ((1, 1), (1, 1)), mode="constant", constant_values=False)
    eroded = (
        p[:-2, :-2] & p[:-2, 1:-1] & p[:-2, 2:]
        & p[1:-1, :-2] & p[1:-1, 1:-1] & p[1:-1, 2:]
        & p[2:, :-2] & p[2:, 1:-1] & p[2:, 2:]
    )
    q = np.pad(eroded, ((1, 1), (1, 1)), mode="constant", constant_values=False)
    dilated = (
        q[:-2, :-2] | q[:-2, 1:-1] | q[:-2, 2:]
        | q[1:-1, :-2] | q[1:-1, 1:-1] | q[1:-1, 2:]
        | q[2:, :-2] | q[2:, 1:-1] | q[2:, 2:]
    )
    return dilated[:h, :w]


def _count_components_min_area(mask, min_area=8):
    if _nd is not None:
        lab, n = _nd.label(mask)
        if not n:
            return 0
        sizes = np.asarray(_nd.sum(mask, lab, range(1, n + 1)))
        return int((sizes >= min_area).sum())
    h, w = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    ys, xs = np.nonzero(mask)
    count = 0
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if visited[y0, x0]:
            continue
        q = deque([(y0, x0)])
        visited[y0, x0] = True
        area = 0
        while q:
            y, x = q.popleft()
            area += 1
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    q.append((ny, nx))
        if area >= min_area:
            count += 1
    return count


def _dead_void_fraction(frame):
    """Share of pixels that are spatially flat (low 3x3 gradient) and near uniform background tone."""
    gx = np.abs(np.diff(frame, axis=1, prepend=frame[:, :1]))
    gy = np.abs(np.diff(frame, axis=0, prepend=frame[:1, :]))
    grad = gx + gy
    # Flat void: very low local gradient AND near-pitch-black (<20) or flat monotone background fill
    bg_val = float(np.median(frame))
    flat_dark = (grad < 1.2) & (frame < 20.0)
    flat_bg = (grad < 1.2) & (np.abs(frame - bg_val) < 3.0)
    return float(np.mean(flat_dark | flat_bg))


def readout(path, fps=10, w=108, h=192):
    try:
        raw = subprocess.run(
            [_ffmpeg(), "-v", "error", "-i", str(path), "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
            capture_output=True,
            check=True,
        ).stdout
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"ffmpeg failed reading {path}: {(e.stderr or b'').decode(errors='replace').strip()}") from e
    if not raw:
        raise RuntimeError(f"no video frames decoded from {path}")
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
    smoothed = np.stack([_nd.gaussian_filter(f, 1.0) if _nd is not None else _box_blur(f, 1) for f in fr])
    n_secs = len(smoothed) // fps
    rows = []
    for s in range(max(1, n_secs)):
        i0 = max(0, s * fps - 1)
        i1 = min(len(smoothed), (s + 1) * fps)
        seg = smoothed[i0:i1]
        if len(seg) < 2:
            continue
        d = np.abs(np.diff(seg, axis=0))
        movers = []
        for k in d:
            thr = max(5.0, float(np.percentile(k, 90)))
            m = _binary_open_3x3(k > thr)
            movers.append(_count_components_min_area(m, min_area=6))
        a = smoothed[max(0, (s - 1) * fps)]
        b = smoothed[min(len(smoothed) - 1, (s + 1) * fps)]
        a0, b0 = a - a.mean(), b - b.mean()
        corr = float((a0 * b0).sum() / np.sqrt((a0 * a0).sum() * (b0 * b0).sum() + 1e-9))
        void_frac = float(np.mean([_dead_void_fraction(f) for f in fr[s * fps:min(len(fr), (s + 1) * fps)]]))
        yavg_jumps = float(np.max(np.abs(np.diff(seg.mean(axis=(1, 2)))))) if len(seg) > 2 else 0.0
        rows.append((s, float(np.median(movers)), float(d.mean()), float(1.0 - corr), void_frac, yavg_jumps))
    return np.array(rows, dtype=np.float64)


def write_strip(video_path, sec, out_path):
    r = subprocess.run(
        [
            _ffmpeg(), "-v", "error", "-y", "-ss", str(sec), "-t", "1", "-i", str(video_path),
            "-vf", "fps=6,scale=180:-1,tile=6x1", "-frames:v", "1", str(out_path),
        ],
        capture_output=True, text=True,
    )
    if r.returncode != 0 or not Path(out_path).exists():
        # Tail edge fallback: retry slightly earlier in case clip ended just short of sec+1
        subprocess.run(
            [
                _ffmpeg(), "-v", "error", "-y", "-ss", str(max(0.0, float(sec) - 0.3)), "-t", "1", "-i", str(video_path),
                "-vf", "fps=6,scale=180:-1,tile=6x1", "-frames:v", "1", str(out_path),
            ],
            check=False,
        )


def analyze(render, bar=None, shots=None, strips=None, max_void=0.45, min_movers=2.5, max_still_pct=0.25):
    R = readout(render)
    if len(R) == 0:
        return {"ok": False, "summary": "clip too short (<0.2s) to measure motion", "fails": ["no readable seconds"], "metrics": {}}
    med_movers = float(np.median(R[:, 1]))
    few_pct = float((R[:, 1] <= 2).mean())
    still_pct = float((R[:, 2] < 1.6).mean())
    med_ch2s = float(np.median(R[:, 3]))
    mean_void = float(np.mean(R[:, 4]))
    max_void_seen = float(np.max(R[:, 4]))

    metrics = {
        "seconds": int(len(R)),
        "movers_median": round(med_movers, 2),
        "few_movers_pct": round(few_pct * 100, 1),
        "still_pct": round(still_pct * 100, 1),
        "change_2s_median": round(med_ch2s, 3),
        "void_mean_pct": round(mean_void * 100, 1),
        "void_max_pct": round(max_void_seen * 100, 1),
    }

    fails = []
    flagged = []

    if bar is not None:
        if not str(bar).strip() or not Path(bar).is_file():
            raise FileNotFoundError(f"reference bar not found: {bar}")
        B = readout(bar)
        lo_movers = float(np.percentile(B[:, 1], 25))
        b_few = float((B[:, 1] <= 2).mean())
        b_still = float((B[:, 2] < 1.6).mean())
        b_ch = float(np.median(B[:, 3]))
        b_void = float(np.mean(B[:, 4]))
        metrics["bar"] = {
            "name": Path(bar).name,
            "movers_median": round(float(np.median(B[:, 1])), 2),
            "movers_p25": round(lo_movers, 2),
            "few_movers_pct": round(b_few * 100, 1),
            "still_pct": round(b_still * 100, 1),
            "change_2s_median": round(b_ch, 3),
            "void_mean_pct": round(b_void * 100, 1),
        }
        if med_movers < float(np.median(B[:, 1])) * 0.85:
            fails.append(f"movers median {med_movers:.1f} below reference bar {np.median(B[:, 1]):.1f}")
        if few_pct > b_few + 0.05:
            fails.append(f"{few_pct * 100:.0f}% of seconds have <=2 movers (bar {b_few * 100:.0f}%)")
        if mean_void > max(max_void, b_void + 0.12):
            fails.append(f"dead-void mean {mean_void * 100:.1f}% exceeds reference {b_void * 100:.1f}%")
        flagged = [int(r[0]) for r in R if r[1] < lo_movers and r[3] < b_ch]
    else:
        if len(R) >= 2 and med_movers < min_movers:
            fails.append(f"low motion density: median {med_movers:.1f} separate movers/frame (target >= {min_movers})")
        if len(R) >= 3 and still_pct > max_still_pct:
            fails.append(f"too many static holds: {still_pct * 100:.0f}% near-still seconds (target <= {max_still_pct * 100:.0f}%)")
        if mean_void > max_void:
            fails.append(f"excessive dead/flat void: mean {mean_void * 100:.1f}% of frame (target <= {max_void * 100:.0f}%)")
        flagged = [int(r[0]) for r in R if (r[1] <= 1 and r[2] < 1.6) or r[4] > max_void + 0.15]

    for sh in shots or []:
        secs = R[(R[:, 0] * 30 >= sh["from"]) & (R[:, 0] * 30 < sh["to"])]
        if len(secs) and float(np.median(secs[:, 1])) < 1.5 and float(np.mean(secs[:, 2])) < 1.6:
            fails.append(f"{sh['id']}: near-static segment (median movers {np.median(secs[:, 1]):.1f})")

    if flagged:
        metrics["flagged_seconds"] = flagged
        if strips:
            Path(strips).mkdir(parents=True, exist_ok=True)
            for s in flagged[:12]:
                write_strip(render, s, Path(strips) / f"flag-{s:04d}s.jpg")

    return {"ok": len(fails) == 0, "fails": fails, "metrics": metrics}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Motion density & dead-void audit for reel-pipeline-3")
    ap.add_argument("video", help="Rendered video file (.mp4 / .mov)")
    ap.add_argument("--bar", help="Optional reference video (e.g. speedy_devv / charles.zhengg clip)")
    ap.add_argument("--shots", help="Optional JSON [{id, from, to}] in output frames")
    ap.add_argument("--strips", help="Directory to write contact strips of flagged seconds")
    ap.add_argument("--void-max", type=float, default=0.45, help="Max mean dead-void fraction (default 0.45)")
    ap.add_argument("--min-movers", type=float, default=2.5, help="Min median separate movers (default 2.5)")
    ap.add_argument("--max-still", type=float, default=0.25, help="Max share of near-still seconds (default 0.25)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        sh = json.loads(Path(args.shots).read_text()) if args.shots else None
        res = analyze(
            args.video,
            bar=args.bar,
            shots=sh,
            strips=args.strips,
            max_void=args.void_max,
            min_movers=args.min_movers,
            max_still_pct=args.max_still,
        )
    except (ValueError, FileNotFoundError, RuntimeError) as e:
        raise SystemExit(f"error: {e}")
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        m = res["metrics"]
        print(
            f"motion {Path(args.video).name}: {m.get('seconds', 0)}s · "
            f"movers median {m.get('movers_median', 0)} · <=2 movers {m.get('few_movers_pct', 0)}% · "
            f"still {m.get('still_pct', 0)}% · 2s delta {m.get('change_2s_median', 0)} · "
            f"dead void {m.get('void_mean_pct', 0)}% (max {m.get('void_max_pct', 0)}%)"
        )
        if "bar" in m:
            b = m["bar"]
            print(
                f"bar    {b['name']}: movers median {b['movers_median']} (p25 {b['movers_p25']}) · "
                f"<=2 movers {b['few_movers_pct']}% · dead void {b['void_mean_pct']}%"
            )
        if m.get("flagged_seconds"):
            print("flagged seconds:", m["flagged_seconds"])
        for f in res["fails"]:
            print("FAIL", f)
        if res["ok"]:
            print("PASS")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
