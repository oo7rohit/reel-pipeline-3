#!/usr/bin/env python3
"""Visual inspection bundle generator for reel-pipeline-3.

Given a video clip, extracts into `--out DIR`:
  - frame 0, last frame, and keyframe stills (`--keyframes 0,25,60,...`)
  - `sheet_keyframes.png`: labeled grid of keyframes
  - `sheet_temporal_1s.png`: 30 consecutive frames (6x5) around the fastest-motion second
  - `thumb_f000_270x480.png`: 270x480 phone-readability thumbnail of frame 0
  - `safe_zones.png`: keyframes overlaid with Instagram UI obscured zones & safe core box
  - `inspect.json`: resolution, fps, frame count, YAVG min/max/jump, flicker flags, dead-void %
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeline import _parse_fps  # noqa: E402


def _tool(name):
    found = shutil.which(name)
    if found:
        return found
    for cand in (f"/opt/homebrew/bin/{name}", f"/usr/local/bin/{name}"):
        if Path(cand).exists():
            return cand
    raise SystemExit(f"{name} not found")


def probe_video(video):
    try:
        r = subprocess.run(
            [
                _tool("ffprobe"), "-v", "error", "-count_frames", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,nb_read_frames", "-of", "json", str(video),
            ],
            capture_output=True, text=True, check=True,
        )
        streams = (json.loads(r.stdout or "{}").get("streams")) or []
    except (subprocess.CalledProcessError, ValueError) as e:
        raise RuntimeError(f"ffprobe failed on {video}: {e}") from e
    if not streams:
        raise RuntimeError(f"no video stream in {video}")
    st = streams[0]
    fps = _parse_fps(st.get("r_frame_rate"), st.get("avg_frame_rate"))
    if fps <= 0:
        raise RuntimeError(f"invalid or zero frame rate in {video}")
    n_frames = int(st.get("nb_read_frames") or st.get("nb_frames") or 0)
    return int(st["width"]), int(st["height"]), fps, n_frames


def decode_small_gray(video, w=108, h=192):
    raw = subprocess.run(
        [_tool("ffmpeg"), "-v", "error", "-i", str(video), "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    ).stdout
    n = len(raw) // (w * h)
    return np.frombuffer(raw, np.uint8).reshape(n, h, w).astype(np.float32)


def extract_frame(video, frame_idx, out_path):
    subprocess.run(
        [
            _tool("ffmpeg"), "-v", "error", "-y", "-i", str(video),
            "-vf", f"select='eq(n\\,{frame_idx})'", "-frames:v", "1", "-vsync", "vfr", str(out_path),
        ],
        check=True,
    )


def draw_safe_overlay(img):
    im = img.convert("RGBA")
    w, h = im.size
    sx, sy = w / 1080.0, h / 1920.0
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # UI-covered zones (red translucent tint)
    d.rectangle([0, 0, w, int(220 * sy)], fill=(220, 40, 60, 75))                     # top bar
    d.rectangle([0, int(1500 * sy), w, h], fill=(220, 40, 60, 75))                   # bottom UI
    d.rectangle([int(930 * sx), int(1080 * sy), w, int(1500 * sy)], fill=(220, 40, 60, 75))  # right rail
    # Caption band (amber tint)
    d.rectangle([0, int(1290 * sy), int(930 * sx), int(1470 * sy)], fill=(245, 165, 35, 65))
    # UI-safe focal core (cyan outline)
    d.rectangle([int(80 * sx), int(240 * sy), int(940 * sx), int(1260 * sy)], outline=(34, 211, 238, 220), width=max(2, int(4 * sx)))
    return Image.alpha_composite(im, ov).convert("RGB")


def make_grid(pairs, out_path, cols=3, cell_w=360, safe=False):
    if not pairs:
        return
    sample = Image.open(pairs[0][0])
    cell_h = round(cell_w * sample.height / sample.width)
    rows = (len(pairs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * (cell_h + 28)), (18, 22, 30))
    d = ImageDraw.Draw(sheet)
    for i, (p, label) in enumerate(pairs):
        im = Image.open(p)
        if safe:
            im = draw_safe_overlay(im)
        im = im.convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
        x, y = (i % cols) * cell_w, (i // cols) * (cell_h + 28)
        sheet.paste(im, (x, y + 28))
        d.text((x + 8, y + 6), label, fill=(225, 232, 242))
    sheet.save(out_path)


def inspect_video(video, out_dir, keyframes=None, vo0_frame=None):
    video = Path(video)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    w, h, fps, n_frames = probe_video(video)
    if n_frames <= 0:
        raise RuntimeError(f"empty video: {video}")

    gray = decode_small_gray(video)
    n_avail = len(gray)
    yavg = gray.mean(axis=(1, 2))
    diffs = np.abs(np.diff(gray, axis=0)).mean(axis=(1, 2)) if n_avail > 1 else np.zeros(1)
    yjumps = np.abs(np.diff(yavg)) if n_avail > 1 else np.zeros(1)

    # Dead-void per frame (low spatial gradient & pitch-black or uniform flat background)
    gx = np.abs(np.diff(gray, axis=2, prepend=gray[:, :, :1]))
    gy = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1, :]))
    grad = gx + gy
    bg_vals = np.median(gray, axis=(1, 2), keepdims=True)
    void_per_frame = (((grad < 1.2) & (gray < 20.0)) | ((grad < 1.2) & (np.abs(gray - bg_vals) < 3.0))).mean(axis=(1, 2))

    # Fastest 1-second window
    win_len = min(max(1, int(round(fps))), n_avail)
    best_start = 0
    if n_avail > win_len:
        scores = [float(diffs[i:i + win_len - 1].mean()) for i in range(0, n_avail - win_len + 1)]
        best_start = int(np.argmax(scores))

    # Keyframes: always include first (0) and last (n_avail - 1) frames
    if keyframes:
        base = {max(0, min(n_avail - 1, int(k))) for k in keyframes}
        base.update({0, n_avail - 1})
        kfs = sorted(base)
        if len(kfs) > 12:
            mid = [k for k in kfs if k not in (0, n_avail - 1)]
            step = max(1, len(mid) // 10)
            kfs = sorted({0, *mid[::step][:10], n_avail - 1})
    else:
        kfs = sorted({0, n_avail - 1, *[int(round(i * (n_avail - 1) / 5)) for i in range(1, 5)]})

    extracted = []
    for k in kfs:
        fp = out / f"kf_{k:04d}.png"
        extract_frame(video, k, fp)
        extracted.append((fp, f"f{k} ({k / fps:.2f}s)"))

    # 270x480 phone thumbnail of frame 0 (plus VO frame 0 when pre-roll handle shifts it)
    im0 = Image.open(extracted[0][0]).convert("RGB").resize((270, 480), Image.LANCZOS)
    im0.save(out / "thumb_f000_270x480.png")
    outputs = [
        "sheet_keyframes.png",
        "sheet_temporal_1s.png",
        "safe_zones.png",
        "thumb_f000_270x480.png",
    ]
    if vo0_frame is not None and 0 <= vo0_frame < n_avail:
        vo0_png = out / f"kf_{vo0_frame:04d}.png"
        if not vo0_png.exists():
            extract_frame(video, vo0_frame, vo0_png)
        im_vo = Image.open(vo0_png).convert("RGB").resize((270, 480), Image.LANCZOS)
        im_vo.save(out / "thumb_vo0_270x480.png")
        outputs.append("thumb_vo0_270x480.png")

    make_grid(extracted, out / "sheet_keyframes.png", cols=3, cell_w=360, safe=False)
    make_grid(extracted[:6], out / "safe_zones.png", cols=3, cell_w=360, safe=True)

    # 30-frame temporal strip around fastest second
    t_end = min(n_avail - 1, best_start + 29)
    subprocess.run(
        [
            _tool("ffmpeg"), "-v", "error", "-y", "-i", str(video),
            "-vf", f"select='between(n\\,{best_start}\\,{t_end})',scale=240:-1,tile=6x5",
            "-frames:v", "1", "-vsync", "vfr", str(out / "sheet_temporal_1s.png"),
        ],
        check=True,
    )

    # Suspicious single-frame brightness spikes (isolated 1-frame jump > 14 luma levels)
    spike_frames = [int(i + 1) for i in range(len(yjumps)) if yjumps[i] > 14.0]
    info = {
        "video": str(video),
        "size": [w, h],
        "fps": round(fps, 3),
        "frames": n_frames,
        "yavg_min": round(float(yavg.min()), 2),
        "yavg_max": round(float(yavg.max()), 2),
        "max_yavg_jump": round(float(yjumps.max()), 2) if len(yjumps) else 0.0,
        "luma_jump_frames": spike_frames[:15],
        "mean_void_pct": round(float(void_per_frame.mean() * 100), 1),
        "fastest_second_start_frame": best_start,
        "keyframes": kfs,
        "outputs": outputs,
    }
    (out / "inspect.json").write_text(json.dumps(info, indent=2) + "\n")
    return info


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extract inspection stills, temporal strips, safe-zone check, and phone thumb")
    ap.add_argument("video")
    ap.add_argument("--out", required=True, help="Output directory for stills")
    ap.add_argument("--keyframes", help="Comma-separated frame indices")
    args = ap.parse_args(argv)
    try:
        kfs = [int(x) for x in args.keyframes.split(",") if x.strip()] if args.keyframes else None
        info = inspect_video(args.video, args.out, kfs)
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"error: {e}")
    print(
        f"inspect {Path(args.video).name}: {info['size'][0]}x{info['size'][1]} {info['fps']}fps {info['frames']}f · "
        f"void {info['mean_void_pct']}% · max YAVG jump {info['max_yavg_jump']} · "
        f"fastest 1s @ f{info['fastest_second_start_frame']} → {args.out}/"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
