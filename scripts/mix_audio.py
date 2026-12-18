#!/usr/bin/env python3
"""Event-synced audio mixer & two-pass -14 LUFS master for reel-pipeline-3.

Combines:
  - assets/vo/vo_full.wav (speech reference)
  - assets/music/bed.wav (optional music bed, ducked via phrase-merged VO windows)
  - out/audio/events.json (exported from ActNN.events.ts via `pipe3 events`)
  - assets/sfx/cue_sheet.yaml (mapping event id/kind -> file or variants, gain_db, pan,
    pitch_semitones, pitch_var, fade_in, fade_out, max_dur)

Outputs `out/audio/mix_master.wav` (48 kHz, 24-bit stereo, -14 LUFS integrated, <= -1.5 dBTP),
plus two stems in the same folder for hand editing in a DAW/NLE:
  - `<master>_music_bed.wav`: the bed exactly as placed in the master (gain, ducking, fades)
  - `<master>_sfx.wav`: every placed SFX at its timestamp, pan, pitch and gain
Stems are full-length, start at 0 s, and carry the same make-up gain the master got, so
VO + music_bed + sfx lines up with the master (the master also has a peak limiter, the stems
do not). They are 32-bit float WAV so they never clip.
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeline import Reel, find_reel, tool, PipelineError  # noqa: E402

SR = 48000
SKILL_DIR = Path(__file__).resolve().parent.parent


def _run_ff(cmd, what, text=True):
    try:
        return subprocess.run(cmd, capture_output=True, text=text, check=True)
    except subprocess.CalledProcessError as e:
        err = e.stderr if isinstance(e.stderr, str) else (e.stderr or b"").decode(errors="replace")
        raise PipelineError(f"{what} failed: {err.strip() or f'exit {e.returncode}'}") from e
    except OSError as e:
        raise PipelineError(f"{what} failed: {e}") from e


def _decode_stereo(ff, path):
    raw = _run_ff(
        [ff, "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
        f"ffmpeg decode ({Path(path).name})",
        text=False,
    ).stdout
    if not raw:
        return np.zeros((0, 2), dtype=np.float32)
    return np.frombuffer(raw, "<f4").reshape(-1, 2).copy()


def _write_wav(ff, arr, path, codec="pcm_s24le"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = (np.clip(arr, -1.0, 1.0) if codec != "pcm_f32le" else arr).astype("<f4")
    with tempfile.NamedTemporaryFile(suffix=".f32", delete=False) as tf:
        tf.write(clipped.tobytes())
        tmp = Path(tf.name)
    try:
        _run_ff(
            [
                ff, "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", str(tmp),
                "-c:a", codec, str(path),
            ],
            f"ffmpeg write ({path.name})",
        )
    finally:
        tmp.unlink(missing_ok=True)


def _ebur128(ff, path):
    err = _run_ff(
        [ff, "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        f"ffmpeg ebur128 ({Path(path).name})",
    ).stderr
    tail = err[err.rfind("Summary:"):]
    out = {}
    for key, label in (("I:", "I"), ("LRA:", "LRA"), ("Peak:", "peak")):
        if key in tail:
            try:
                out[label] = float(tail.split(key)[1].split()[0])
            except ValueError:
                pass
    return out


def _pan_stereo(arr, pan):
    if pan is None or float(pan) == 0.0:
        return arr
    p = max(-1.0, min(1.0, float(pan)))
    ang = (p + 1.0) * math.pi / 4.0
    mono = arr.mean(axis=1) if arr.ndim == 2 else arr
    return np.stack([mono * math.cos(ang), mono * math.sin(ang)], axis=1)


def _pitch_shift(arr, semitones):
    if not semitones or abs(float(semitones)) < 1e-4 or len(arr) < 4:
        return arr
    rate = 2.0 ** (float(semitones) / 12.0)
    n_out = max(2, int(round(len(arr) / rate)))
    x_old = np.arange(len(arr), dtype=np.float64)
    x_new = np.linspace(0.0, len(arr) - 1, n_out, dtype=np.float64)
    left = np.interp(x_new, x_old, arr[:, 0])
    right = np.interp(x_new, x_old, arr[:, 1])
    return np.stack([left, right], axis=1).astype(np.float32)


def _fade(arr, fi=0.004, fo=0.02):
    out = arr.copy()
    na = min(len(out), int(round(fi * SR)))
    nr = min(len(out), int(round(fo * SR)))
    if na > 0:
        r = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, na, dtype=np.float32))
        out[:na] *= r[:, None]
    if nr > 0:
        r = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, nr, dtype=np.float32))[::-1]
        out[-nr:] *= r[:, None]
    return out


def _phrase_duck_curve(n_samples, beats_data, merge_gap_s=0.45, duck_db=-18.0, bed_db=-8.0):
    """Build smooth per-sample gain for music bed using phrase-merged VO intervals (zero pumping)."""
    intervals = []
    for b in (beats_data or {}).get("beats", {}).values():
        ws = b.get("words") or []
        if ws:
            intervals.append([float(ws[0]["start"]), float(ws[-1]["end"])])
    intervals.sort()
    merged = []
    for s, e in intervals:
        if merged and s - merged[-1][1] <= merge_gap_s:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])

    hi = 10 ** (bed_db / 20.0)
    lo = 10 ** ((bed_db + duck_db) / 20.0)
    env = np.full(n_samples, hi, dtype=np.float32)
    att = int(0.12 * SR)
    rel = int(0.35 * SR)
    for s, e in merged:
        i0 = max(0, int(round(s * SR)) - int(0.06 * SR))
        i1 = min(n_samples, int(round(e * SR)) + int(0.06 * SR))
        env[i0:i1] = lo
        if i0 > 0:
            a0 = max(0, i0 - att)
            if i0 > a0:
                t = np.linspace(0, 1, i0 - a0, dtype=np.float32)
                env[a0:i0] = np.minimum(env[a0:i0], hi + (lo - hi) * (0.5 - 0.5 * np.cos(math.pi * t)))
        if i1 < n_samples:
            r1 = min(n_samples, i1 + rel)
            if r1 > i1:
                t = np.linspace(0, 1, r1 - i1, dtype=np.float32)
                ramp = lo + (hi - lo) * (0.5 - 0.5 * np.cos(math.pi * t))
                env[i1:r1] = np.minimum(env[i1:r1], ramp)
    return env


def _resolve_sfx(root, fname):
    p0 = Path(fname)
    if p0.is_absolute():
        return p0 if p0.is_file() else None
    repo = root.parent.parent
    roots = [
        root,
        root / "assets" / "sfx",
        root / "assets" / "sfx" / "designed",
        SKILL_DIR / "kit" / "audio" / "sfx",
        SKILL_DIR / "kit" / "audio" / "designed",
        *( [Path(os.environ["REEL_SFX_DIR"])] if os.environ.get("REEL_SFX_DIR") else [] ),
        repo / "skills" / "video-edit" / "assets" / "sfx",
        repo / "skills" / "cstack" / "skills" / "video-edit" / "assets" / "sfx",
        Path.cwd() / "skills" / "video-edit" / "assets" / "sfx",
        Path.cwd() / "skills" / "cstack" / "skills" / "video-edit" / "assets" / "sfx",
        SKILL_DIR.parent / "video-edit" / "assets" / "sfx",
        SKILL_DIR.parent / "cstack" / "skills" / "video-edit" / "assets" / "sfx",
        Path.home() / ".agents" / "skills" / "video-edit" / "assets" / "sfx",
    ]
    for base in roots:
        p = base / fname
        try:
            if p.exists() and p.is_file():
                return p
        except OSError:
            continue
    return None


def _resolve_reel_path(root, raw_path, default_rel):
    if not raw_path:
        return root / default_rel
    p = Path(raw_path).expanduser()
    if p.is_absolute() or p.exists():
        return p
    return root / p


def _deterministic_jitter(key, count, span):
    if not span:
        return 0.0
    digest = hashlib.sha256(f"{key}:{count}".encode()).digest()
    u = int.from_bytes(digest[:4], "big") / 4294967295.0
    return (u * 2.0 - 1.0) * float(span)


def mix(root, cue_path=None, events_path=None, out_path=None, target_lufs=-14.0):
    ff = tool("ffmpeg")
    if not ff:
        raise PipelineError("ffmpeg not found")
    vo_path = root / "assets" / "vo" / "vo_full.wav"
    if not vo_path.exists():
        raise PipelineError(f"missing {vo_path.relative_to(root)}")
    beats_path = root / "assets" / "vo" / "beats.json"
    if beats_path.exists():
        try:
            beats_data = json.loads(beats_path.read_text())
        except ValueError as e:
            raise PipelineError(f"invalid JSON in {beats_path.relative_to(root)}: {e}") from e
        if not isinstance(beats_data, dict):
            raise PipelineError(f"{beats_path.relative_to(root)} must be a JSON object")
    else:
        beats_data = None

    vo = _decode_stereo(ff, vo_path)
    fps = float((beats_data or {}).get("fps", 30))
    total_s = float((beats_data or {}).get("total_s", len(vo) / SR))
    n_samples = max(len(vo), int(round((total_s + 0.6) * SR)))
    mix_buf = np.zeros((n_samples, 2), dtype=np.float32)
    mix_buf[:len(vo)] += vo
    bed_buf = np.zeros((n_samples, 2), dtype=np.float32)
    sfx_buf = np.zeros((n_samples, 2), dtype=np.float32)
    has_bed = False

    # Music bed with phrase-merged ducking
    bed_path = root / "assets" / "music" / "bed.wav"
    cue_file = _resolve_reel_path(root, cue_path, "assets/sfx/cue_sheet.yaml")
    if cue_file.exists():
        try:
            cue_cfg = yaml.safe_load(cue_file.read_text()) or {}
        except yaml.YAMLError as e:
            raise PipelineError(f"invalid YAML in {cue_file}: {e}") from e
        if not isinstance(cue_cfg, dict):
            raise PipelineError(f"{cue_file} must be a YAML mapping")
    else:
        cue_cfg = {}

    if bed_path.exists():
        bed = _decode_stereo(ff, bed_path)
        if len(bed) > 0:
            if len(bed) < n_samples:
                reps = math.ceil(n_samples / len(bed))
                bed = np.tile(bed, (reps, 1))
            bed = bed[:n_samples]
            bed_db = float(cue_cfg.get("bed_gain_db", -10.0))
            duck_db = float(cue_cfg.get("bed_duck_db", -12.0))
            env = _phrase_duck_curve(n_samples, beats_data, duck_db=duck_db, bed_db=bed_db)
            bed_buf += _fade(bed * env[:, None], fi=0.05, fo=0.6)
            has_bed = True

    # Event-synced SFX
    ev_file = _resolve_reel_path(root, events_path, "out/audio/events.json")
    warnings = []
    if not ev_file.exists():
        warnings.append(f"events file not found ({ev_file}); run `pipe3 events` first if SFX events exist")
        events = []
    else:
        try:
            events = json.loads(ev_file.read_text())
        except ValueError as e:
            raise PipelineError(f"invalid JSON in {ev_file}: {e}") from e
        if not isinstance(events, list):
            raise PipelineError(f"{ev_file} must be a JSON array")
    cues_map = cue_cfg.get("cues") or {}
    kinds_map = cue_cfg.get("kinds") or {}
    sfx_cache = {}
    placed = []
    missing_sfx = []
    seen_counts = {}

    for ev in events:
        eid = ev.get("id", "")
        kind = ev.get("kind", "")
        raw_spec = cues_map.get(eid) or kinds_map.get(kind)
        if not raw_spec:
            continue
        spec = {"file": raw_spec} if isinstance(raw_spec, str) else dict(raw_spec)
        cue_key = eid if eid in cues_map else f"kind:{kind}"
        hit_idx = seen_counts.get(cue_key, 0)
        seen_counts[cue_key] = hit_idx + 1

        variants = spec.get("variants")
        if isinstance(variants, list) and variants:
            chosen = variants[hit_idx % len(variants)]
            if isinstance(chosen, str):
                spec["file"] = chosen
            elif isinstance(chosen, dict):
                spec.update(chosen)

        fname = spec.get("file")
        if not fname:
            continue
        sfx_p = _resolve_sfx(root, fname)
        if not sfx_p:
            missing_sfx.append((eid, fname))
            continue
        if sfx_p not in sfx_cache:
            sfx_cache[sfx_p] = _decode_stereo(ff, sfx_p)
        clip = sfx_cache[sfx_p]
        if len(clip) == 0:
            continue

        semitones = float(spec.get("pitch_semitones", 0.0) or 0.0)
        pitch_var = float(spec.get("pitch_var", 0.0) or 0.0)
        if pitch_var and hit_idx > 0:
            semitones += _deterministic_jitter(cue_key, hit_idx, pitch_var)
        clip = _pitch_shift(clip, semitones)

        max_dur = spec.get("max_dur")
        if max_dur:
            clip = clip[:int(round(float(max_dur) * SR))]
        gain = 10 ** (float(spec.get("gain_db", -6.0)) / 20.0)
        pan = spec.get("pan") if spec.get("pan") is not None else ev.get("x")
        clip = _fade(
            _pan_stereo(clip, pan) * gain,
            fi=float(spec.get("fade_in", 0.003)),
            fo=float(spec.get("fade_out", 0.025)),
        )
        delay_frames = float(spec.get("offset_frames", 0.0) or 0.0)
        at_idx = max(0, int(round(((float(ev.get("fr", 0)) + delay_frames) / fps) * SR)))
        end_idx = min(n_samples, at_idx + len(clip))
        if end_idx > at_idx:
            sfx_buf[at_idx:end_idx] += clip[:end_idx - at_idx]
            placed.append((eid, round(at_idx / SR, 3), sfx_p.name))

    out_wav = Path(out_path).expanduser() if (out_path and Path(out_path).expanduser().is_absolute()) else (
        root / (out_path or "out/audio/mix_master.wav")
    )
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    mix_buf += bed_buf + sfx_buf
    raw_wav = out_wav.with_name(out_wav.stem + "_pre.wav")
    _write_wav(ff, mix_buf, raw_wav)

    try:
        # Two-pass loudnorm + true-peak-safe limiter (skip linear loudnorm if track is pure silence)
        p1 = _run_ff(
            [ff, "-hide_banner", "-nostats", "-i", str(raw_wav), "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
            "ffmpeg loudnorm pass 1",
        ).stderr
        try:
            m = json.loads(p1[p1.rindex("{"):p1.rindex("}") + 1])
        except ValueError as e:
            raise PipelineError(f"ffmpeg loudnorm produced unreadable stats: {e}") from e
        is_silent = str(m.get("input_i", "")).strip() == "-inf"
        pre_i = None if is_silent else float(m["input_i"])
        if is_silent:
            warnings.append("audio buffer is completely silent; skipping loudnorm pass")
            _run_ff(
                [ff, "-v", "error", "-y", "-i", str(raw_wav), "-c:a", "pcm_s24le", str(out_wav)],
                "ffmpeg audio copy",
            )
        else:
            af = (
                f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11:linear=true:"
                f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
                f"measured_thresh={m['input_thresh']}:offset={m['target_offset']},"
                f"aresample=192000,alimiter=limit=0.82:attack=1:release=50:level=false:latency=1,aresample=48000"
            )
            _run_ff(
                [ff, "-v", "error", "-y", "-i", str(raw_wav), "-af", af, "-c:a", "pcm_s24le", str(out_wav)],
                "ffmpeg loudnorm pass 2",
            )
    finally:
        raw_wav.unlink(missing_ok=True)
    stats = _ebur128(ff, out_wav)

    # Stems for hand editing: same make-up gain as the master, no limiter, float so nothing clips.
    # loudnorm in linear mode applies one static gain, target - measured; reuse it.
    makeup = 1.0 if pre_i is None else 10 ** ((target_lufs - pre_i) / 20.0)
    stems = {}
    for name, buf, present in (("music_bed", bed_buf, has_bed), ("sfx", sfx_buf, bool(placed))):
        stem_wav = out_wav.with_name(f"{out_wav.stem}_{name}.wav")
        if present:
            _write_wav(ff, buf * makeup, stem_wav, codec="pcm_f32le")
            stems[name] = str(stem_wav)
        else:
            stem_wav.unlink(missing_ok=True)  # never leave a stale stem from an earlier mix
    return {"out": str(out_wav), "placed": len(placed), "missing": missing_sfx, "warnings": warnings,
            "ebur128": stats, "stems": stems}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipe3 mix")
    ap.add_argument("--reel")
    ap.add_argument("--cue")
    ap.add_argument("--events")
    ap.add_argument("--out")
    ap.add_argument("--lufs", type=float, default=-14.0)
    args = ap.parse_args(argv)
    try:
        root = find_reel(args.reel)
        res = mix(root, cue_path=args.cue, events_path=args.events, out_path=args.out, target_lufs=args.lufs)
    except (PipelineError, OSError) as e:
        raise SystemExit(f"error: {e}")
    eb = res["ebur128"]
    out_p = Path(res["out"])
    try:
        disp = str(out_p.resolve().relative_to(root.resolve()))
    except ValueError:
        disp = str(out_p)
    print(f"wrote {disp} · {res['placed']} SFX placed · {eb.get('I')} LUFS, peak {eb.get('peak')} dBTP, LRA {eb.get('LRA')}")
    for name, sp in res["stems"].items():
        try:
            sd = str(Path(sp).resolve().relative_to(root.resolve()))
        except ValueError:
            sd = sp
        print(f"wrote stem {name}: {sd}")
    for w in res["warnings"]:
        print(f"WARN {w}")
    for eid, fname in res["missing"]:
        print(f"WARN missing SFX for event '{eid}': {fname}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
