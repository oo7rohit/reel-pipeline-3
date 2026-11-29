#!/usr/bin/env python3
"""Build beats.json (word timings grouped into beats) and vo_full.wav from the delivered voiceover.

    pipe3 beats --list     recognise words with whisper-cli
    pipe3 beats            build assets/vo/beats.json and assets/vo/vo_full.wav from beat_map.yaml
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeline import find_reel, opt, tool, PipelineError  # noqa: E402


def norm(w):
    return re.sub(r"[^\w'\-%]", "", str(w).lower())


def trail(w):
    m = re.search(r"[^\w%]+$", w)
    return m.group(0) if m else ""


def one(pattern, root, what):
    hits = sorted(glob.glob(str(root / os.path.expanduser(pattern))))
    if len(hits) != 1:
        raise SystemExit(f"{what}: expected one file for {pattern}, found {len(hits)}: {hits}")
    return Path(hits[0])


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def _require_tool(name):
    exe = tool(name)
    if not exe:
        raise SystemExit(f"{name} not found")
    return exe


def recognise(cfg, root, audio, words_path):
    exe = tool("whisper-cli")
    if not exe:
        raise SystemExit("whisper-cli not found (brew install whisper-cpp), or provide the words file yourself")
    raw_model = str(cfg.get("whisper_model") or "").strip()
    if not raw_model:
        raise SystemExit("whisper_model is not set in beat_map.yaml (or provide the words file yourself)")
    model = Path(os.path.expanduser(raw_model)).resolve()
    if not model.is_file():
        raise SystemExit(f"whisper model not found: {model}")
    ff = _require_tool("ffmpeg")
    prompt = ""
    sp = cfg.get("script")
    if sp and (root / sp).exists():
        prompt = " ".join((root / sp).read_text().split())[:600]
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "in.wav"
        r = run([ff, "-v", "error", "-y", "-i", str(audio), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
        if r.returncode:
            raise SystemExit(f"ffmpeg could not read {audio}: {r.stderr.strip() or f'exit {r.returncode}'}")
        words_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [exe, "-m", str(model), "-f", str(wav), "-l", "en", "-ojf", "-of", str(words_path.with_suffix(""))]
        if prompt:
            cmd += ["--prompt", prompt]
        r = run(cmd)
        if r.returncode or not words_path.exists():
            raise SystemExit(f"whisper-cli failed: {r.stderr[-800:]}")
    print(f"recognised words → {words_path.relative_to(root)}")


def load_words(words_path):
    try:
        data = json.loads(words_path.read_text())
    except ValueError as e:
        raise SystemExit(f"error: invalid JSON in {words_path}: {e}")
    words = []
    for seg in data["transcription"]:
        for tok in seg["tokens"]:
            text = tok["text"]
            if text.startswith("[_") or not text.strip():
                continue
            start, end = tok["offsets"]["from"] / 1000, tok["offsets"]["to"] / 1000
            if text.startswith(" ") or not words:
                words.append({"w": text.strip(), "start": start, "end": end})
            else:
                words[-1]["w"] += text
                words[-1]["end"] = max(words[-1]["end"], end)
    return words


def apply_fixes(words, fixes):
    for fx in fixes or []:
        heard = [norm(x) for x in str(fx["heard"]).split()]
        write = str(fx["write"]).split()
        if not heard or not write or len(write) > len(heard):
            raise SystemExit(f"caption fix {fx}: `write` must have <= words of `heard`")
        i, hits = 0, 0
        while i <= len(words) - len(heard):
            if [norm(w["w"]) for w in words[i:i + len(heard)]] != heard:
                i += 1
                continue
            span = words[i:i + len(heard)]
            spoken = " ".join(w["w"] for w in span)
            new = []
            for k, text in enumerate(write):
                last = k == len(write) - 1
                nw = dict(span[k])
                if last:
                    nw["end"] = span[-1]["end"]
                nw["w"] = text + trail(span[-1]["w"] if last else span[k]["w"])
                heard_here = spoken if (last and len(write) < len(heard)) else span[k]["w"]
                if nw["w"] != heard_here:
                    nw["spoken"] = heard_here
                new.append(nw)
            words[i:i + len(heard)] = new
            i += len(new)
            hits += 1
        if not hits:
            print(f"note: caption fix not used (nothing heard as {fx['heard']!r})")
    return words


def find_beats(words, beats):
    normed = [norm(w["w"]) for w in words]
    idx, cursor = {}, 0
    for beat, phrase in beats.items():
        target = [norm(x) for x in str(phrase).split()]
        for i in range(cursor, len(words)):
            if normed[i:i + len(target)] == target:
                idx[beat] = i
                cursor = i + 1
                break
        else:
            near = " ".join(w["w"] for w in words[cursor:cursor + 12])
            raise SystemExit(f"could not find start of {beat}: {phrase!r}. Near: {near} …")
    return idx


def silence_mid(audio, t0, t1):
    ff = _require_tool("ffmpeg")
    r = run([ff, "-hide_banner", "-ss", str(t0), "-t", str(max(0.05, t1 - t0)), "-i", str(audio),
             "-af", "silencedetect=noise=-40dB:d=0.08", "-f", "null", "-"])
    if r.returncode:
        raise SystemExit(f"ffmpeg failed detecting silence in {audio}: {r.stderr.strip() or f'exit {r.returncode}'}")
    log = r.stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    if not starts:
        return round((t0 + t1) / 2, 3)
    s, e = max(zip(starts, ends + [t1 - t0] * (len(starts) - len(ends))), key=lambda p: p[1] - p[0])
    return round(t0 + (s + e) / 2, 3)


def snap_onsets(audio, words, min_s=0.12, before_s=0.1):
    ff = _require_tool("ffmpeg")
    r = run([ff, "-hide_banner", "-i", str(audio),
             "-af", f"silencedetect=noise=-40dB:d={min_s}", "-f", "null", "-"])
    if r.returncode:
        raise SystemExit(f"ffmpeg failed detecting onsets in {audio}: {r.stderr.strip() or f'exit {r.returncode}'}")
    log = r.stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    moved = []
    for i, w in enumerate(words):
        old = w["start"]
        if i == 0 or trail(words[i - 1]["w"]):
            for s, e in zip(starts, ends):
                if s - before_s <= w["start"] < round(e, 3):
                    w["start"] = round(e, 3)
                    break
        elif w["start"] < words[i - 1]["start"]:
            w["start"] = words[i - 1]["start"]
        if w["start"] != old:
            w["end"] = max(w["end"], w["start"])
            moved.append((w["w"], old, w["start"]))
    return moved


def retime(words, fixes):
    moved = []
    for fx in fixes or []:
        cands = [i for i, w in enumerate(words) if norm(w["w"]) == norm(str(fx["word"]))]
        if not cands:
            raise SystemExit(f"retime {fx}: no word {fx['word']!r}")
        i = min(cands, key=lambda k: abs(words[k]["start"] - float(fx["near"])))
        old = words[i]["start"]
        words[i]["start"] = round(float(fx["start"]), 3)
        words[i]["end"] = max(words[i]["end"], words[i]["start"])
        if i > 0 and words[i - 1]["end"] > words[i]["start"]:
            words[i - 1]["end"] = words[i]["start"]
        for w in words[i + 1:]:
            if w["start"] >= words[i]["start"]:
                break
            w["start"] = words[i]["start"]
            w["end"] = max(w["end"], w["start"])
        moved.append((words[i]["w"], old, words[i]["start"]))
    return moved


def build(root, cfg):
    audio = one(opt(cfg,"audio", "assets/vo/vo_source.*"), root, "voiceover")
    words_path = root / opt(cfg,"words", "assets/vo/whisper_words.json")
    if not words_path.exists():
        recognise(cfg, root, audio, words_path)
    words = apply_fixes(load_words(words_path), cfg.get("caption_fixes"))
    if cfg.get("snap_onsets"):
        for w, a, b in snap_onsets(audio, words):
            print(f"snap_onsets: {w:<14} {a:7.3f} -> {b:7.3f}")
    if cfg.get("retime"):
        for w, a, b in retime(words, cfg["retime"]):
            print(f"retime: {w:<14} {a:7.3f} -> {b:7.3f}")
    beats_map = cfg.get("beats") or {}
    if not beats_map:
        raise SystemExit("beat_map.yaml has no beats; run `pipe3 beats --list` and write them")
    order = list(beats_map)
    idx = find_beats(words, beats_map)
    fps = int(opt(cfg,"fps", 30))
    lead = float(opt(cfg,"lead_s", 0.05))
    fp = _require_tool("ffprobe")
    pr = run([fp, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio)])
    if pr.returncode:
        raise SystemExit(f"ffprobe failed on {audio}: {pr.stderr.strip() or f'exit {pr.returncode}'}")
    try:
        duration = float(pr.stdout.strip())
    except ValueError:
        raise SystemExit(f"ffprobe returned invalid duration for {audio}: {pr.stdout.strip()!r}")

    gaps = []
    for g in cfg.get("gaps") or []:
        if g["after"] not in order or g["after"] == order[-1]:
            raise SystemExit(f"gap {g}: `after` invalid")
        nxt = order[order.index(g["after"]) + 1]
        last, first = words[idx[nxt] - 1], words[idx[nxt]]
        split = silence_mid(audio, last["start"], first["end"])
        last["end"] = min(last["end"], split)
        gaps.append({"beat": g["beat"], "after": g["after"], "next": nxt, "seconds": float(g["seconds"]), "at": split})
    gaps.sort(key=lambda g: g["at"])
    for w in words:
        off = sum(g["seconds"] for g in gaps if w["start"] >= g["at"])
        w["start"], w["end"] = round(w["start"] + off, 3), round(w["end"] + off, 3)
    total = round(duration + sum(g["seconds"] for g in gaps), 3)

    beats = {}
    for n, b in enumerate(order):
        ws = words[idx[b]:idx[order[n + 1]] if n + 1 < len(order) else len(words)]
        beats[b] = {"text": " ".join(w["w"] for w in ws), "start": round(max(0.0, ws[0]["start"] - lead), 3), "words": ws}
    for n, b in enumerate(order):
        beats[b]["end"] = beats[order[n + 1]]["start"] if n + 1 < len(order) else total
    for g in gaps:
        start = round(beats[g["after"]]["words"][-1]["end"] + 0.1, 3)
        beats[g["after"]]["end"] = start
        beats[g["beat"]] = {"text": "", "start": start, "end": beats[g["next"]]["start"], "words": []}
    ordered = {b: {"text": beats[b]["text"], "start": beats[b]["start"], "end": beats[b]["end"], "words": beats[b]["words"]}
               for b in sorted(beats, key=lambda k: beats[k]["start"])}

    ff = _require_tool("ffmpeg")
    lufs = float(opt(cfg,"target_lufs", -16))
    lr = run([ff, "-hide_banner", "-i", str(audio), "-af", f"loudnorm=I={lufs}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    if lr.returncode:
        raise SystemExit(f"ffmpeg loudnorm failed on {audio}: {lr.stderr.strip() or f'exit {lr.returncode}'}")
    m_out = lr.stderr
    try:
        m = json.loads(m_out[m_out.rindex("{"):m_out.rindex("}") + 1])
    except ValueError as e:
        raise SystemExit(f"ffmpeg loudnorm returned invalid stats for {audio}: {e}")
    ln = (f"loudnorm=I={lufs}:TP=-1.5:LRA=11:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}")
    fmt = "aformat=sample_rates=48000:channel_layouts=mono"
    parts, labels, t = [], [], 0.0
    for k, g in enumerate(gaps):
        parts.append(f"[0:a]atrim={t}:{g['at']},asetpts=PTS-STARTPTS,{fmt}[a{k}]")
        parts.append(f"anullsrc=r=48000:cl=mono,atrim=0:{g['seconds']},{fmt}[g{k}]")
        labels += [f"[a{k}]", f"[g{k}]"]
        t = g["at"]
    parts.append(f"[0:a]atrim={t},asetpts=PTS-STARTPTS,{fmt}[a{len(gaps)}]")
    labels.append(f"[a{len(gaps)}]")
    filt = ";".join(parts) + f";{''.join(labels)}concat=n={len(labels)}:v=0:a=1,highpass=f=80,{ln},aresample=48000[out]"
    out_wav = root / opt(cfg,"out_wav", "assets/vo/vo_full.wav")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    r = run([ff, "-v", "error", "-y", "-i", str(audio), "-filter_complex", filt, "-map", "[out]", "-ac", "1", "-c:a", "pcm_s24le", str(out_wav)])
    if r.returncode:
        raise SystemExit(f"ffmpeg failed: {r.stderr.strip() or f'exit {r.returncode}'}")

    out = root / opt(cfg,"out_beats", "assets/vo/beats.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "fps": fps, "source_audio": audio.name, "total_s": total,
        "gaps": [{"beat": g["beat"], "after": g["after"], "inserted_at_s": g["at"], "seconds": g["seconds"]} for g in gaps],
        "beats": ordered,
    }, indent=2, ensure_ascii=False))
    print(f"total {total:.2f}s (voiceover {duration:.2f}s + {sum(g['seconds'] for g in gaps):.2f}s of gaps)")
    for b, x in ordered.items():
        print(f"{b:>5}  {x['start']:7.2f} → {x['end']:7.2f}  ({x['end'] - x['start']:5.2f}s)  {x['text'][:70]}")
    print(f"wrote {out.relative_to(root)} and {out_wav.relative_to(root)}")


def list_words(root, cfg):
    audio = one(opt(cfg,"audio", "assets/vo/vo_source.*"), root, "voiceover")
    words_path = root / opt(cfg,"words", "assets/vo/whisper_words.json")
    if not words_path.exists():
        recognise(cfg, root, audio, words_path)
    words = apply_fixes(load_words(words_path), cfg.get("caption_fixes"))
    for i, w in enumerate(words):
        print(f"{i:4}  {w['start']:7.2f}–{w['end']:7.2f}  {w['w']}" + (f"   (heard {w['spoken']!r})" if "spoken" in w else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipe3 beats")
    ap.add_argument("--reel")
    ap.add_argument("--map", default="pipeline/beat_map.yaml")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    try:
        root = find_reel(a.reel)
        cfg = yaml.safe_load((root / a.map).read_text()) or {}
    except (PipelineError, yaml.YAMLError, OSError) as e:
        raise SystemExit(str(e))
    if not isinstance(cfg, dict):
        raise SystemExit(f"{a.map} must be a YAML mapping")
    (list_words if a.list else build)(root, cfg)


if __name__ == "__main__":
    main()
