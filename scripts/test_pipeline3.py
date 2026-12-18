#!/usr/bin/env python3
"""Unit & end-to-end verification suite for reel-pipeline-3 CLI, TypeScript helpers, and audio kit."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

SKILL = Path(__file__).resolve().parent.parent
PIPE3 = str(SKILL / "bin" / "pipe3")
RP3 = str(SKILL / "bin" / "rp3")


def run(cmd, cwd=None, env=None, check=True):
    merged_env = None
    if env:
        merged_env = dict(os.environ)
        merged_env.update(env)
    r = subprocess.run(cmd, cwd=cwd, env=merged_env, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise AssertionError(
            f"Command failed ({r.returncode}): {' '.join(cmd)}\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"
        )
    return r


def test_ts_modules():
    node = run(["node", "--version"]).stdout.strip()
    print("Node:", node)
    run(["node", "--experimental-strip-types", str(SKILL / "kit" / "remotion" / "src" / "lib" / "beats.test.ts")])
    print("PASS: beats.test.ts")
    run(["node", "--experimental-strip-types", str(SKILL / "kit" / "remotion" / "src" / "lib" / "motion2d.test.ts")])
    print("PASS: motion2d.test.ts")


def test_audio_kit_integrity():
    sfx_dir = SKILL / "kit" / "audio" / "sfx"
    cat = json.loads((sfx_dir / "catalog.json").read_text())
    assert len(cat) > 0
    for row in cat:
        p = sfx_dir / row["file"]
        assert p.is_file(), f"catalog.json entry missing on disk: {row['file']}"
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        assert h == row["sha256"], f"SHA mismatch for {row['file']}"
    with tempfile.TemporaryDirectory(prefix="rp3_designed_") as td:
        run([sys.executable, str(SKILL / "kit" / "audio" / "designed.py"), td])
        wavs = list(Path(td).glob("*.wav"))
        assert len(wavs) == 32, f"expected 32 designed stems, got {len(wavs)}"
    print(f"PASS: audio kit ({len(cat)} catalog SFX verified, 32 designed.py stems generated)")


def test_end_to_end():
    with tempfile.TemporaryDirectory(prefix="rp3_test_") as td:
        reel = Path(td) / "demo_reel"

        # 1. pipe3 init
        run([PIPE3, "init", str(reel), "--title", "Touchscreen Demo"])
        for rel in (
            "pipeline/graph.yaml",
            "pipeline/beat_map.yaml",
            "shared/style_tokens.json",
            "pipeline/prompts/discover.md",
            "pipeline/prompts/plan.md",
            "reports/style_frames",
            "renders/remotion",
        ):
            assert (reel / rel).exists(), f"missing {rel}"

        # 2. Script + synthetic VO + beats
        (reel / "scripts" / "script.txt").write_text("Your phone ignores plastic. Yet a finger wakes it.")
        run([
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=2.5",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=0.5",
            "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1",
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s24le",
            str(reel / "assets" / "vo" / "vo_source.wav"),
        ])
        beats = {
            "fps": 30,
            "total_s": 3.0,
            "gaps": [],
            "beats": {
                "b01": {
                    "text": "Your phone ignores plastic.",
                    "start": 0.0,
                    "end": 1.5,
                    "words": [
                        {"w": "Your", "start": 0.05, "end": 0.25},
                        {"w": "phone", "start": 0.26, "end": 0.55},
                        {"w": "ignores", "start": 0.56, "end": 0.95},
                        {"w": "plastic.", "start": 0.96, "end": 1.45},
                    ],
                },
                "b02": {
                    "text": "Yet a finger wakes it.",
                    "start": 1.5,
                    "end": 3.0,
                    "words": [
                        {"w": "Yet", "start": 1.55, "end": 1.75},
                        {"w": "a", "start": 1.76, "end": 1.85},
                        {"w": "finger", "start": 1.86, "end": 2.25},
                        {"w": "wakes", "start": 2.26, "end": 2.65},
                        {"w": "it.", "start": 2.66, "end": 2.95},
                    ],
                },
            },
        }
        (reel / "assets" / "vo" / "beats.json").write_text(json.dumps(beats, indent=2))
        shutil.copy(reel / "assets" / "vo" / "vo_source.wav", reel / "assets" / "vo" / "vo_full.wav")
        (reel / "reports").mkdir(parents=True, exist_ok=True)
        (reel / "reports" / "timing.md").write_text("# Timing report\n")

        # Verify dsp.cue() resolves phrases against assets/vo/beats.json
        cue_check = run(
            [
                sys.executable, "-c",
                f"import sys; sys.path.insert(0, '{SKILL / 'kit' / 'audio'}'); "
                f"import dsp; assert abs(dsp.cue('ignores', root='{reel}') - 0.56) < 1e-6; "
                f"assert abs(dsp.cue_end('wakes it', root='{reel}') - 2.95) < 1e-6; print('dsp cue ok')",
            ]
        ).stdout
        assert "dsp cue ok" in cue_check

        # 3. Extend graph.yaml with acts, sound, and empty needs: check
        g = yaml.safe_load((reel / "pipeline" / "graph.yaml").read_text())
        g["nodes"].extend([
            {
                "id": "act01.hook",
                "title": "Act 1 (Hook)",
                "executor": "ai",
                "kind": "threejs",
                "route": "claude-code",
                "beats": ["b01", "b02"],
                "needs": ["timing"],
                "prompt": "nodes/act01.hook/prompt.md",
                "outputs": [
                    {"path": "remotion/src/steps/Act01.tsx", "check": "file"},
                    {"path": "remotion/src/steps/Act01.events.ts", "check": "file"},
                    {"path": "renders/three/act01.mp4", "check": "video", "frames": "auto"},
                ],
            },
            {
                "id": "setup.sound",
                "title": "Sound setup",
                "executor": "ai",
                "kind": "sound",
                "route": "claude-code",
                "needs": ["timing"],
                "prompt": "nodes/setup.sound/prompt.md",
                "outputs": [
                    {"path": "assets/sfx/cue_sheet.yaml", "check": "file"},
                    {"path": "assets/music/bed.wav", "check": "audio"},
                ],
            },
        ])
        (reel / "pipeline" / "graph.yaml").write_text(yaml.safe_dump(g, sort_keys=False))
        for nid in ("act01.hook", "setup.sound"):
            (reel / "nodes" / nid).mkdir(parents=True, exist_ok=True)
            (reel / "nodes" / nid / "prompt.md").write_text(
                f"# Node `{nid}`\n\n## Required External Context\n"
                f"- `nodes/{nid}/start_image.png` — reference still (reply \"skip\" if none)\n"
            )

        val = run([PIPE3, "--reel", str(reel), "validate"])
        assert "0 error(s), 0 warning(s)" in val.stdout, val.stdout

        # Test negative validation: duplicate output owner
        g_bad = yaml.safe_load((reel / "pipeline" / "graph.yaml").read_text())
        g_bad["nodes"].append({
            "id": "dup.node",
            "title": "Dup",
            "executor": "ai",
            "kind": "remotion",
            "needs": None,
            "prompt": "nodes/act01.hook/prompt.md",
            "outputs": [{"path": "remotion/src/steps/Act01.tsx", "check": "file"}],
        })
        bad_path = reel / "pipeline" / "graph.yaml"
        orig_yaml = bad_path.read_text()
        bad_path.write_text(yaml.safe_dump(g_bad, sort_keys=False))
        r_bad = run([PIPE3, "--reel", str(reel), "validate"], check=False)
        assert r_bad.returncode == 1 and "already owned" in r_bad.stdout
        bad_path.write_text(orig_yaml)

        # 4. pipe3 frames (must report BOTH 1-based clip f and 0-based vo f)
        fr_out = run([PIPE3, "--reel", str(reel), "frames", "act01.hook"]).stdout
        assert "120 frames" in fr_out and "clip f" in fr_out and "vo f" in fr_out and "ignores" in fr_out, fr_out

        # 5. rp3 status / pack (with skip reference exit 0) / apply (refusal + safe write)
        st = run([RP3, "--reel", str(reel), "status"]).stdout
        assert "act01.hook" in st and "can run now:" in st
        run([RP3, "--reel", str(reel), "pack", "act01.hook"])
        assert (reel / "nodes" / "act01.hook" / "pack" / "00_prompt.md").exists()

        # Copy kit lib into reel/remotion/src/lib with reel's beats.json so Act01.events.ts imports wordFrame from ../lib/beats!
        (reel / "remotion" / "src" / "lib").mkdir(parents=True, exist_ok=True)
        for fn in ("events.ts", "beats.ts"):
            shutil.copy(SKILL / "kit" / "remotion" / "src" / "lib" / fn, reel / "remotion" / "src" / "lib" / fn)
        shutil.copy(reel / "assets" / "vo" / "beats.json", reel / "remotion" / "src" / "lib" / "beats.json")

        reply = Path(td) / "reply.md"
        reply.write_text(
            "### FILE: remotion/src/steps/Act01.tsx\n```tsx\nexport const Act01 = () => null;\n```\n\n"
            "### FILE: remotion/src/steps/Act01.events.ts\n```ts\n"
            "import {wordFrame} from '../lib/beats';\n"
            "import {eventAt, type SoundEvent} from '../lib/events';\n"
            "export const ACT01_EVENTS: SoundEvent[] = [\n"
            "  eventAt('hook_slam', wordFrame('b01', 'ignores'), 'plastic ignores finger', {x: -0.2, kind: 'hit'}),\n"
            "  eventAt('ui_pop', wordFrame('b02', 'wakes'), 'capacitance grid wakes', {kind: 'ui'}),\n"
            "  eventAt('ui_pop_2', wordFrame('b02', 'wakes') + 4, 'second pulse', {kind: 'ui'}),\n"
            "];\n```\n\n"
            "### FILE: unauthorized/hack.ts\n```ts\nexport const x = 1;\n```\n\n"
            "### FILE: nodes/act01.hook/worked_1.md\n````markdown\n# worked_1: `act01.hook`\nDone.\n````\n"
        )
        r_refuse = run([RP3, "--reel", str(reel), "apply", "act01.hook", str(reply), "--write"], check=False)
        assert r_refuse.returncode == 1 and "REFUSE  unauthorized/hack.ts" in r_refuse.stdout
        assert not (reel / "unauthorized" / "hack.ts").exists()

        run([RP3, "--reel", str(reel), "apply", "act01.hook", str(reply), "--write", "--skip-refused"])
        assert (reel / "remotion" / "src" / "steps" / "Act01.events.ts").exists()
        assert (reel / "nodes" / "act01.hook" / "worked_1.md").exists()

        # 6. Render two synthetic test videos: dead void vs lively animated full-bleed
        dead_vid = Path(td) / "dead_void.mp4"
        run([
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=#0B0F17:s=540x960:r=30:d=3",
            "-vf", "drawbox=x=180:y=200:w=180:h=180:color=#FF9F1C:t=fill",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(dead_vid),
        ])
        r_dead = run([PIPE3, "--reel", str(reel), "motion", str(dead_vid)], check=False)
        assert r_dead.returncode == 1, f"Expected dead_void to fail motion_check, got: {r_dead.stdout}"

        live_vid = reel / "renders" / "three" / "act01.mp4"
        live_vid.parent.mkdir(parents=True, exist_ok=True)
        run([
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "life=s=270x480:r=30:mold=10:life_color=#22D3EE:death_color=#151B26",
            "-t", "4.0",
            "-vf", "scale=1080:1920:flags=neighbor,eq=brightness=0.12:saturation=1.4",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(live_vid),
        ])
        assert "PASS" in run([PIPE3, "--reel", str(reel), "check", "act01.hook"]).stdout
        assert "PASS" in run([PIPE3, "--reel", str(reel), "motion", "act01.hook"]).stdout

        # 7. pipe3 inspect (verifies first, last, thumb_vo0_270x480.png for hook with g0 < 0, >12 custom keyframes, plus short 10f & 1f videos) + board
        run([PIPE3, "--reel", str(reel), "inspect", "act01.hook"])
        insp_dir = reel / "nodes" / "act01.hook" / "stills" / "inspect"
        for fn in ("sheet_keyframes.png", "sheet_temporal_1s.png", "safe_zones.png", "thumb_f000_270x480.png", "thumb_vo0_270x480.png", "inspect.json"):
            assert (insp_dir / fn).exists(), f"missing inspect artifact {fn}"
        insp_info = json.loads((insp_dir / "inspect.json").read_text())
        last_idx = insp_info["frames"] - 1
        assert 0 in insp_info["keyframes"] and last_idx in insp_info["keyframes"], insp_info["keyframes"]
        assert (insp_dir / f"kf_{last_idx:04d}.png").exists(), f"missing last keyframe kf_{last_idx:04d}.png"
        # Verify >12 custom keyframes still preserves first (0) and last (last_idx)
        many_out = Path(td) / "many_kfs"
        run([PIPE3, "--reel", str(reel), "inspect", str(live_vid), "--out", str(many_out), "--keyframes", "2,8,14,20,26,32,38,44,50,56,62,68,74,80"])
        many_info = json.loads((many_out / "inspect.json").read_text())
        assert 0 in many_info["keyframes"] and last_idx in many_info["keyframes"] and len(many_info["keyframes"]) <= 12, many_info["keyframes"]
        assert (many_out / f"kf_{last_idx:04d}.png").exists(), "missing last keyframe under >12 custom keyframes"
        for nf in (10, 1):
            short_vid = Path(td) / f"short_{nf}f.mp4"
            run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=540x960:r=30", "-frames:v", str(nf), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(short_vid)])
            run([PIPE3, "--reel", str(reel), "inspect", str(short_vid), "--out", str(Path(td) / f"short_insp_{nf}")])
        board_out = reel / "reports" / "style_frames" / "board.png"
        run([PIPE3, "--reel", str(reel), "board", str(board_out), "--title", "Style Test", f"{insp_dir / 'thumb_vo0_270x480.png'}|Style A"])
        assert board_out.exists()

        # 7.5. pipe3 conform (video + dissolve to PNG on reel grid)
        clip_src = Path(td) / "raw_ai.mp4"
        end_png = Path(td) / "end_card.png"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=540x960:r=24:d=1.2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip_src)])
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=#1F2937:s=540x960", "-frames:v", "1", str(end_png)])
        conform_cfg = {
            "fps": 30, "size": [540, 960], "frames": 30, "out": "renders/ai/conformed.mp4",
            "sources": {"a": {"video": str(clip_src)}, "b": {"image": str(end_png)}},
            "segments": [
                {"frames": [0, 19], "show": {"source": "a", "from": 0, "speed": 1.0}},
                {"frames": [20, 29], "dissolve": [{"source": "a", "speed": 1.0}, {"source": "b", "from": 0}]},
            ],
        }
        (reel / "conform_test.json").write_text(json.dumps(conform_cfg))
        c_out = run([PIPE3, "--reel", str(reel), "conform", "conform_test.json"]).stdout
        assert "30 frames 540x960 30 fps" in c_out and (reel / "renders" / "ai" / "conformed.mp4").exists(), c_out

        # 8. pipe3 events (extensionless beats import without node_modules!) + pipe3 mix edge cases
        (reel / "remotion" / "package.json").write_text('{"name":"test","type":"module"}\n')
        # Verify missing events warning on pipe3 mix before pipe3 events
        pre_mix = run([PIPE3, "--reel", str(reel), "mix"]).stdout
        assert "WARN events file not found" in pre_mix, pre_mix

        ev_out = run([PIPE3, "--reel", str(reel), "events"]).stdout
        assert "extracted 3 events" in ev_out, ev_out
        evs = json.loads((reel / "out" / "audio" / "events.json").read_text())
        assert len(evs) == 3 and evs[0]["id"] == "hook_slam" and evs[0]["fr"] == 17, evs
        assert evs[1]["fr"] == 68 and evs[2]["fr"] == 72

        empty_reel = Path(td) / "empty_reel"
        run([PIPE3, "init", str(empty_reel), "--title", "Empty"])
        r_no_ev = run([PIPE3, "--reel", str(empty_reel), "events"], check=False)
        assert r_no_ev.returncode == 2 and "no *.events.ts files found" in r_no_ev.stderr

        # Generate bed + test variants + pitch_var + external --out + ebur128 compliance
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=110:duration=4.0", "-ar", "48000", "-ac", "2", str(reel / "assets" / "music" / "bed.wav")])
        (reel / "assets" / "sfx" / "cue_sheet.yaml").write_text(
            "bed_gain_db: -12\nbed_duck_db: -14\n"
            "cues:\n"
            "  hook_slam: {file: punch-impact.wav, gain_db: -4, pitch_semitones: -2}\n"
            "kinds:\n"
            "  ui: {variants: [click-accent.wav, pop-soft.flac], pitch_var: 1.5, gain_db: -6}\n"
        )
        ext_out = Path(td) / "external_mix.wav"
        mix_out = run([PIPE3, "--reel", str(reel), "mix", "--out", str(ext_out)]).stdout
        assert "3 SFX placed" in mix_out and "LUFS" in mix_out and ext_out.exists(), mix_out
        # Check ebur128 limits
        sys.path.insert(0, str(SKILL / "scripts"))
        import mix_audio  # noqa: E402
        stats = mix_audio._ebur128(shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg", ext_out)
        assert -15.0 <= stats["I"] <= -13.0, stats
        assert stats["peak"] <= -1.49, stats
        # Stems sit beside the master, same length, so they line up in an editor
        bed_stem = ext_out.with_name("external_mix_music_bed.wav")
        sfx_stem = ext_out.with_name("external_mix_sfx.wav")
        assert bed_stem.exists() and sfx_stem.exists() and "wrote stem music_bed" in mix_out, mix_out
        ff_bin = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
        n_master = len(mix_audio._decode_stereo(ff_bin, ext_out))
        assert len(mix_audio._decode_stereo(ff_bin, bed_stem)) == n_master
        assert len(mix_audio._decode_stereo(ff_bin, sfx_stem)) == n_master

        # Also test missing bed + missing SFX warning
        (reel / "assets" / "music" / "bed.wav").unlink()
        (reel / "assets" / "sfx" / "cue_sheet.yaml").write_text(
            "cues:\n  hook_slam: {file: click-accent.wav, gain_db: -4}\nkinds:\n  ui: {file: definitely_missing_sfx.wav}\n"
        )
        mix_nobed = run([PIPE3, "--reel", str(reel), "mix"], cwd="/tmp").stdout
        assert "1 SFX placed" in mix_nobed and "WARN missing SFX for event 'ui_pop': definitely_missing_sfx.wav" in mix_nobed, mix_nobed
        assert (reel / "out" / "audio" / "mix_master_sfx.wav").exists()
        assert not (reel / "out" / "audio" / "mix_master_music_bed.wav").exists(), "no bed -> no bed stem"

        # 9. rp3 apply dry-run vs --write backup + PASS review + pack --review + validate cycle detection
        reply2 = Path(td) / "reply2.md"
        reply2.write_text("### FILE: remotion/src/steps/Act01.tsx\n```tsx\nexport const Act01 = () => 42;\n```\n")
        dry = run([RP3, "--reel", str(reel), "apply", "act01.hook", str(reply2)]).stdout
        assert "Dry run" in dry and "export const Act01 = () => null" in (reel / "remotion" / "src" / "steps" / "Act01.tsx").read_text()
        run([RP3, "--reel", str(reel), "apply", "act01.hook", str(reply2), "--write"])
        assert "42" in (reel / "remotion" / "src" / "steps" / "Act01.tsx").read_text()
        replaced_hits = list((reel / "nodes" / "act01.hook" / "replaced").rglob("Act01.tsx"))
        assert len(replaced_hits) == 1 and "null" in replaced_hits[0].read_text()

        # pack --review before review exists
        run([RP3, "--reel", str(reel), "pack", "act01.hook", "--review"])
        assert (reel / "nodes" / "act01.hook" / "pack" / "00_review_prompt.md").exists()

        # One review per node: review_1 REVISE -> fix -> worked_2 is done, with no second review
        def act_state():
            st_all = json.loads(run([RP3, "--reel", str(reel), "status", "--json"]).stdout)
            return next(x for x in st_all if x["id"] == "act01.hook")

        rev_ok = Path(td) / "rev1.md"
        rev_ok.write_text("### FILE: nodes/act01.hook/review_1.md\n```markdown\n**Verdict:** REVISE\n\n1. **R1:** slam earlier.\n```\n")
        run([RP3, "--reel", str(reel), "apply", "act01.hook", str(rev_ok), "--write"])
        act_st = act_state()
        assert act_st["state"] == "fix" and act_st["verdict"] == "REVISE", act_st

        fix_reply = Path(td) / "fix1.md"
        fix_reply.write_text(
            "### FILE: remotion/src/steps/Act01.tsx\n```tsx\nexport const Act01 = () => 43;\n```\n"
            "### FILE: nodes/act01.hook/worked_2.md\n```markdown\n# worked_2\nR1 fixed.\n```\n"
        )
        run([RP3, "--reel", str(reel), "apply", "act01.hook", str(fix_reply), "--write"])
        act_st = act_state()
        assert act_st["state"] == "done" and act_st["worked"] == 2 and act_st["review"] == 1, act_st
        board_st = json.loads((reel / "pipeline" / "status" / "act01.hook.json").read_text())
        assert board_st["state"] == "done" and board_st["note"] == "review_1 fixed in worked_2", board_st
        assert board_st["report"] == "nodes/act01.hook/worked_2.md", board_st
        version_after_fix = board_st["version"]

        r_pack_rev2 = run([RP3, "--reel", str(reel), "pack", "act01.hook", "--review"], check=False)
        assert r_pack_rev2.returncode == 2 and "already had its one review" in r_pack_rev2.stderr, r_pack_rev2.stderr

        rev_bad = Path(td) / "rev2.md"
        rev_bad.write_text("### FILE: nodes/act01.hook/review_2.md\n```markdown\nVerdict: PASS\n```\n")
        r_rev_bad = run([RP3, "--reel", str(reel), "apply", "act01.hook", str(rev_bad), "--write"], check=False)
        assert r_rev_bad.returncode == 1 and "already had its one review" in r_rev_bad.stdout, r_rev_bad.stdout
        assert not (reel / "nodes" / "act01.hook" / "review_2.md").exists()

        # A later creator-requested fix lands as worked_3, stays done, and bumps the board version
        creator_fix = Path(td) / "fix2.md"
        creator_fix.write_text(
            "### FILE: remotion/src/steps/Act01.tsx\n```tsx\nexport const Act01 = () => 44;\n```\n"
            "### FILE: nodes/act01.hook/worked_3.md\n```markdown\n# worked_3\nCreator asked for a warmer rim light.\n```\n"
        )
        run([RP3, "--reel", str(reel), "apply", "act01.hook", str(creator_fix), "--write"])
        act_st = act_state()
        assert act_st["state"] == "done" and act_st["worked"] == 3, act_st
        board_st = json.loads((reel / "pipeline" / "status" / "act01.hook.json").read_text())
        assert board_st["version"] == version_after_fix + 1 and board_st["report"] == "nodes/act01.hook/worked_3.md", board_st

        # Cycle detection + --help
        g_cyc = yaml.safe_load(orig_yaml)
        for n in g_cyc["nodes"]:
            if n["id"] == "timing":
                n["needs"].append("act01.hook")
        bad_path.write_text(yaml.safe_dump(g_cyc, sort_keys=False))
        r_cyc = run([PIPE3, "--reel", str(reel), "validate"], check=False)
        assert r_cyc.returncode == 1 and "cycle" in r_cyc.stdout.lower(), r_cyc.stdout
        bad_path.write_text(orig_yaml)

        hlp = run([PIPE3, "--help"]).stdout
        for subcmd in ("beats", "conform", "mix", "board", "inspect", "motion", "events"):
            assert subcmd in hlp, f"missing {subcmd} in pipe3 --help"

        print("PASS: full end-to-end pipe3 / rp3 integration & edge-case suite")


def test_regressions_and_edge_cases():
    sys.path.insert(0, str(SKILL / "scripts"))
    import nodes as N  # noqa: E402
    import pipeline as P  # noqa: E402
    import inspect_render as IR  # noqa: E402

    with tempfile.TemporaryDirectory(prefix="rp3_reg_") as td:
        root = Path(td)

        # 1. verdict() heading-style & ambiguous/rubric edge cases + review_prompt.md contract
        v_cases = [
            ("**Verdict:** PASS\n", "PASS"),
            ("**Verdict:** PASS — Automated checks clean; no need to revise.\n", "PASS"),
            ("**Verdict:** REVISE — cannot pass mute test\n", "REVISE"),
            ("Verdict from previous round was REVISE.\n\n**Verdict:** PASS\n", "PASS"),
            ("## Verdict\nPASS\n", "PASS"),
            ("## Verdict\n### PASS\n", "PASS"),
            ("## Verdict\n\n- **PASS**\n", "PASS"),
            ("## Verdict\n- **PASS** — see Automated Hygiene (no REVISE items)\n", "PASS"),
            ("## Verdict\n- **PASS:** Automated checks clean; no need to REVISE.\n", "PASS"),
            ("**Verdict**\nREVISE\n", "REVISE"),
            ("**Verdict:**\nBLOCKED\n", "BLOCKED"),
            ("## Verdict\nREVISE\n\nFirst pass was blocked by UI overlap.\n", "REVISE"),
            ("Verdict notes: see below.\n\n## Verdict\nPASS\n", "PASS"),
            ("## Verdict\n- **PASS:** clean\n- **REVISE:** items\n- **BLOCKED:** missing\n", "?"),
            ("**Verdict:** {{PASS / REVISE / BLOCKED}}\n\n## Automated Hygiene\n| check | PASS |\n", "?"),
            ("**Verdict:** {{PASS}}\n", "?"),
            ("**Verdict:**\n**Reviewed in:** Claude Code (first pass)\n", "?"),
        ]
        for idx, (txt, want) in enumerate(v_cases):
            vp = root / f"rev_case_{idx}.md"
            vp.write_text(txt)
            got = N.verdict(vp)
            assert got == want, f"verdict case {idx} expected {want!r}, got {got!r}:\n{txt}"
        rev_prompt_txt = (SKILL / "templates" / "review_prompt.md").read_text()
        assert "**Verdict:** PASS" in rev_prompt_txt and "REVISE" in rev_prompt_txt and "BLOCKED" in rev_prompt_txt

        # 2. pipe3 init with quotes, colons, hashes, unicode line-seps in title and reel folder name
        tricky_reel = root / "reel: #1"
        run([PIPE3, "init", str(tricky_reel), "--title", 'The "Cache" Problem: #1 \u2028v2'])
        tricky_g = yaml.safe_load((tricky_reel / "pipeline" / "graph.yaml").read_text())
        assert tricky_g["reel"] == "reel: #1", tricky_g
        assert tricky_g["title"] == 'The "Cache" Problem: #1 \u2028v2', tricky_g
        run([PIPE3, "--reel", str(tricky_reel), "validate"])
        run([RP3, "--reel", str(tricky_reel), "status"])

        # 3. rp3 status is strictly read-only (does not create pipeline/status/*.json or events.log)
        status_jsons = list((tricky_reel / "pipeline" / "status").glob("*.json"))
        assert not status_jsons and not (tricky_reel / "pipeline" / "events.log").exists()
        # Add a tracked node with prompt.md and verify rp3 status still does not write status json or events.log
        tricky_g["nodes"].append({
            "id": "act01.hook", "title": "Hook", "executor": "ai", "kind": "remotion",
            "needs": [], "prompt": "nodes/act01.hook/prompt.md",
            "outputs": [{"path": "remotion/src/steps/Act01.tsx", "check": "file"}],
        })
        (tricky_reel / "pipeline" / "graph.yaml").write_text(yaml.safe_dump(tricky_g, sort_keys=False))
        (tricky_reel / "nodes" / "act01.hook").mkdir(parents=True, exist_ok=True)
        (tricky_reel / "nodes" / "act01.hook" / "prompt.md").write_text("# Hook\n")
        run([RP3, "--reel", str(tricky_reel), "status"])
        assert not list((tricky_reel / "pipeline" / "status").glob("*.json"))
        assert not (tricky_reel / "pipeline" / "events.log").exists()

        # 4. pipe3 deliver --file when source == destination (in-place + pattern + failure safety)
        vo_wav = tricky_reel / "assets" / "vo" / "vo_source.wav"
        run([
            "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=0.4",
            "-ar", "48000", "-ac", "1", str(vo_wav),
        ])
        vo_mp3 = tricky_reel / "assets" / "vo" / "vo_source.mp3"
        vo_mp3.write_bytes(b"stale")
        (tricky_reel / "scripts" / "script.txt").write_text("Hello world.")
        run([PIPE3, "--reel", str(tricky_reel), "deliver", "script", "--file", str(tricky_reel / "scripts" / "script.txt")])
        assert (tricky_reel / "scripts" / "script.txt").read_text() == "Hello world."
        assert not list((tricky_reel / "pipeline" / "replaced" / "script").glob("*"))
        run([PIPE3, "--reel", str(tricky_reel), "deliver", "vo", "--file", str(vo_wav)])
        assert vo_wav.exists() and not vo_mp3.exists()
        assert len(list((tricky_reel / "pipeline" / "replaced" / "vo").glob("*vo_source.mp3"))) == 1
        # In-place deliver that fails checks must not move the user's file into replaced/rejected
        empty_script = tricky_reel / "scripts" / "script.txt"
        empty_script.write_text("")
        r_fail_deliv = run([PIPE3, "--reel", str(tricky_reel), "deliver", "script", "--file", str(empty_script)], check=False)
        assert r_fail_deliv.returncode == 1
        assert empty_script.exists() and not list((tricky_reel / "pipeline" / "replaced" / "script").glob("*rejected*"))

        # 5. rp3 apply: refuse truncated replies unless --skip-problems, guard unreviewed worked_N, heading verdict review
        steps_dir = tricky_reel / "remotion" / "src" / "steps"
        steps_dir.mkdir(parents=True, exist_ok=True)
        (steps_dir / "Act01.tsx").write_text("export const Act01 = () => 'orig';\n")
        trunc_reply = root / "trunc.md"
        trunc_reply.write_text(
            "### FILE: remotion/src/steps/Act01.tsx\n```tsx\nexport const Act01 = () => 'new';\n```\n\n"
            "### FILE: nodes/act01.hook/worked_1.md\n```markdown\n# truncated mid-reply\n"
        )
        r_trunc = run([RP3, "--reel", str(tricky_reel), "apply", "act01.hook", str(trunc_reply), "--write"], check=False)
        assert r_trunc.returncode == 1 and "PROBLEM" in r_trunc.stdout
        assert "'orig'" in (steps_dir / "Act01.tsx").read_text()
        assert not (tricky_reel / "nodes" / "act01.hook" / "worked_1.md").exists()

        # Opting in via --skip-problems writes the valid file
        run([RP3, "--reel", str(tricky_reel), "apply", "act01.hook", str(trunc_reply), "--write", "--skip-problems"])
        assert "'new'" in (steps_dir / "Act01.tsx").read_text()

        # Apply valid worked_1.md, then second worked reply while worked_1 is unreviewed must refuse
        w1_reply = root / "w1.md"
        w1_reply.write_text("### FILE: nodes/act01.hook/worked_1.md\n```markdown\n# worked_1\nDone.\n```\n")
        run([RP3, "--reel", str(tricky_reel), "apply", "act01.hook", str(w1_reply), "--write"])
        w2_reply = root / "w2.md"
        w2_reply.write_text(
            "### FILE: remotion/src/steps/Act01.tsx\n```tsx\nexport const Act01 = () => 'v2';\n```\n"
            "### FILE: nodes/act01.hook/worked_2.md\n```markdown\n# worked_2\nAgain.\n```\n"
        )
        r_w2 = run([RP3, "--reel", str(tricky_reel), "apply", "act01.hook", str(w2_reply), "--write"], check=False)
        assert r_w2.returncode == 1 and "still unreviewed" in r_w2.stdout
        assert "'new'" in (steps_dir / "Act01.tsx").read_text()
        assert not (tricky_reel / "nodes" / "act01.hook" / "worked_2.md").exists()

        # Combined problems + refused + worked_N alongside deliverables refuses cleanly
        combo_reply = root / "combo.md"
        combo_reply.write_text(
            "### FILE: remotion/src/steps/Act01.tsx\n```tsx\nexport const Act01 = () => 'combo';\n```\n"
            "### FILE: nodes/act01.hook/worked_2.md\n```markdown\n# w2\n```\n"
            "### FILE: remotion/src/steps/Missing.ts\n```ts\nexport const x =\n"
        )
        r_combo = run([RP3, "--reel", str(tricky_reel), "apply", "act01.hook", str(combo_reply), "--write"], check=False)
        assert r_combo.returncode == 1 and "REFUSE" in r_combo.stdout and "PROBLEM" in r_combo.stdout
        assert "'new'" in (steps_dir / "Act01.tsx").read_text()

        # Apply heading-style review_1.md and confirm state becomes done
        rev_heading = root / "rev_heading.md"
        rev_heading.write_text("### FILE: nodes/act01.hook/review_1.md\n```markdown\n## Verdict\n- **PASS**\n```\n")
        run([RP3, "--reel", str(tricky_reel), "apply", "act01.hook", str(rev_heading), "--write"])
        st_j = json.loads(run([RP3, "--reel", str(tricky_reel), "status", "--json"]).stdout)
        assert next(x for x in st_j if x["id"] == "act01.hook")["state"] == "done"

        # 6. sync_board version bump when node rebuilt between syncs (creator fix worked_2 after its one review)
        tricky_g["nodes"].append({
            "id": "act02.body", "title": "Body", "executor": "ai", "kind": "remotion",
            "needs": ["act01.hook"], "prompt": "nodes/act02.body/prompt.md",
            "outputs": [{"path": "remotion/src/steps/Act02.tsx", "check": "file"}],
        })
        (tricky_reel / "pipeline" / "graph.yaml").write_text(yaml.safe_dump(tricky_g, sort_keys=False))
        (tricky_reel / "nodes" / "act02.body").mkdir(parents=True, exist_ok=True)
        (tricky_reel / "nodes" / "act02.body" / "prompt.md").write_text("# Body\n")
        (tricky_reel / "nodes" / "act02.body" / "worked_1.md").write_text("# w1\n")
        (tricky_reel / "nodes" / "act02.body" / "review_1.md").write_text("**Verdict:** PASS\n")
        run([RP3, "--reel", str(tricky_reel), "sync"])
        # Now rebuild act01.hook completely between syncs
        (tricky_reel / "nodes" / "act01.hook" / "worked_2.md").write_text("# w2\n")
        run([RP3, "--reel", str(tricky_reel), "sync"])
        nxt = json.loads(run([PIPE3, "--reel", str(tricky_reel), "next", "--json"]).stdout)
        assert "act02.body" in nxt["rerun"], nxt

        # 7. rp3 pack blocks paths outside reel/skill folder (home/abs/parent/symlink/globs)
        outside_secret = root / "outside_secret.txt"
        outside_secret.write_text("TOP_SECRET_CREDENTIAL")
        (tricky_reel / "nodes" / "act01.hook" / "leak_link.txt").symlink_to(outside_secret)
        (tricky_reel / "nodes" / "act01.hook" / "prompt.md").write_text(
            "# Hook\n\n## Required External Context\n"
            f"- `~/.aws/credentials` — poisoned home path\n"
            f"- `{outside_secret}` — poisoned abs path\n"
            "- `../../outside_secret.txt` — poisoned traversal\n"
            "- `../*` — poisoned parent glob\n"
            "- `nodes/act01.hook/leak_link.txt` — poisoned symlink\n"
        )
        r_pack = run([RP3, "--reel", str(tricky_reel), "pack", "act01.hook"], check=False)
        assert r_pack.returncode == 1 and "BLOCKED" in r_pack.stderr
        pack_dir = tricky_reel / "nodes" / "act01.hook" / "pack"
        manifest_txt = (pack_dir / "MANIFEST.md").read_text()
        assert "BLOCKED" in manifest_txt and "../*" in manifest_txt
        assert sorted(f.name for f in pack_dir.iterdir()) == ["00_prompt.md", "MANIFEST.md"]

        # 8. pipe3 events: console.log -> stderr + Easing.bezier/ease/interpolate/spring shim + esbuild branch + preserve events.json
        (tricky_reel / "remotion" / "package.json").write_text('{"name":"evtest","type":"module"}\n')
        (tricky_reel / "remotion" / "src" / "lib").mkdir(parents=True, exist_ok=True)
        (tricky_reel / "remotion" / "src" / "lib" / "helper.ts").write_text(
            "import {Easing, interpolate, spring} from 'remotion';\n"
            "console.log('debug: loading helper');\n"
            "const ease = Easing.bezier(0.45, 0, 0.55, 1);\n"
            "export const calcFr = () => Math.round(interpolate(0.5, [0, 1], [10, 30], {easing: ease}));\n"
            "export const bezVal = () => Easing.bezier(0.2, 0.8, 0.2, 1)(0.25);\n"
            "export const sprVal = () => spring({frame: 10, fps: 30, from: 0, to: 100});\n"
        )
        ev_file = steps_dir / "Act01.events.ts"
        ev_file.write_text(
            "import {calcFr, bezVal, sprVal} from '../lib/helper';\n"
            "export const EVENTS = [{id: 'shim_hit', fr: calcFr(), b: bezVal(), s: sprVal(), what: 'test'}];\n"
        )
        ev_r = run([PIPE3, "--reel", str(tricky_reel), "events"])
        assert "extracted 1 events" in ev_r.stdout and "debug: loading helper" in ev_r.stderr
        assert "WARN: remotion shim uses approximated interpolate()" in ev_r.stderr, ev_r.stderr
        assert "WARN: remotion shim uses approximated spring()" in ev_r.stderr, ev_r.stderr
        good_json = (tricky_reel / "out" / "audio" / "events.json").read_text()
        ev_row = json.loads(good_json)[0]
        assert ev_row["fr"] == 20 and ev_row["b"] > 0.35 and 0 < ev_row["s"] < 150, ev_row
        # Also exercise the esbuild branch in cmd_events with a simulated esbuild wrapper
        esb_bin = tricky_reel / "remotion" / "node_modules" / ".bin" / "esbuild"
        esb_bin.parent.mkdir(parents=True, exist_ok=True)
        esb_bin.write_text(
            f"#!{sys.executable}\n"
            "import json, re, sys\n"
            "from pathlib import Path\n"
            "src = Path(sys.argv[1])\n"
            "args = dict(a.split('=', 1) for a in sys.argv[2:] if '=' in a)\n"
            "assert '--bundle' in sys.argv and '--platform=node' in sys.argv and '--format=esm' in sys.argv\n"
            "assert '--banner:js' in args and '--alias:remotion' in args\n"
            "shim = args['--alias:remotion']\n"
            "helper = (src.parent.parent / 'lib' / 'helper.ts').read_text()\n"
            "helper = re.sub(r\"from 'remotion'\", f'from {json.dumps(Path(shim).as_uri())}', helper)\n"
            "out_dir = Path(args['--outfile']).parent\n"
            "(out_dir / 'helper_esb.mjs').write_text(helper)\n"
            "ev_txt = src.read_text().replace('../lib/helper', './helper_esb.mjs')\n"
            "Path(args['--outfile']).write_text(args['--banner:js'] + '\\n' + ev_txt)\n"
        )
        esb_bin.chmod(0o755)
        ev_esb = run([PIPE3, "--reel", str(tricky_reel), "events"])
        assert "extracted 1 events" in ev_esb.stdout and "debug: loading helper" in ev_esb.stderr
        shutil.rmtree(tricky_reel / "remotion" / "node_modules")
        # Now corrupt stdout via process.stdout.write and verify events.json is NOT overwritten
        ev_file.write_text("process.stdout.write('NOT_JSON\\n');\nexport const EVENTS = [];\n")
        r_bad_ev = run([PIPE3, "--reel", str(tricky_reel), "events"], check=False)
        assert r_bad_ev.returncode == 2 and "invalid JSON" in r_bad_ev.stderr
        assert (tricky_reel / "out" / "audio" / "events.json").read_text() == good_json

        # 9. symlinked bin/pipe3 & bin/rp3 wrappers + pinned requirements.txt + broken .venv repair
        sym_dir = root / "symbin"
        sym_dir.mkdir()
        sym_pipe = sym_dir / "pipe3"
        sym_rp = sym_dir / "rp3"
        sym_pipe.symlink_to(SKILL / "bin" / "pipe3")
        sym_rp.symlink_to(os.path.relpath(SKILL / "bin" / "rp3", sym_dir.resolve()))
        assert "usage:" in run([str(sym_pipe), "--help"]).stdout.lower()
        assert "usage:" in run([str(sym_rp), "--help"]).stdout.lower()
        req_lines = [ln.strip() for ln in (SKILL / "scripts" / "requirements.txt").read_text().splitlines() if ln.strip() and not ln.startswith("#")]
        assert req_lines and all("==" in ln for ln in req_lines), req_lines

        # Test half-built/corrupt .venv repair via symlinked wrapper (using temp copy of skill wrappers + requirements)
        if shutil.which("uv"):
            fake_skill = root / "fake_skill"
            (fake_skill / "bin").mkdir(parents=True)
            (fake_skill / "scripts").mkdir(parents=True)
            for relp in ("bin/pipe3", "scripts/setup.sh", "scripts/requirements.txt"):
                shutil.copy2(SKILL / relp, fake_skill / relp)
            (fake_skill / "scripts" / "pipeline.py").write_text("import yaml, numpy, scipy, PIL\nprint('repaired_ok')\n")
            run(["uv", "venv", str(fake_skill / ".venv"), "--python", "3.12", "-q"])
            (fake_skill / ".venv" / "pyvenv.cfg").unlink()  # corrupt existing .venv dir
            (fake_skill / ".venv" / "bin" / "python").unlink()
            (fake_skill / ".venv" / "bin" / "python").write_text("#!/bin/sh\nexit 1\n")
            (fake_skill / ".venv" / "bin" / "python").chmod(0o755)
            fake_sym = root / "fake_pipe3_link"
            fake_sym.symlink_to(fake_skill / "bin" / "pipe3")
            rep_r = run([str(fake_sym)])
            assert "repaired_ok" in rep_r.stdout, rep_r.stdout

        # 10. pipe3 motion --bar missing/empty/cwd-relative + missing reference_bar warn + 0/0 r_frame_rate + corrupt media + malformed YAML/JSON
        vid = root / "clip.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "life=s=108x192:r=10", "-t", "2", "-c:v", "libx264", str(vid)])
        r_bar = run([PIPE3, "--reel", str(tricky_reel), "motion", str(vid), "--bar", "missing_bar.mp4"], check=False)
        assert r_bar.returncode == 2 and "reference bar not found" in r_bar.stderr
        r_bar_empty = run([PIPE3, "--reel", str(tricky_reel), "motion", str(vid), "--bar", ""], check=False)
        assert r_bar_empty.returncode == 2 and "reference bar path is empty" in r_bar_empty.stderr
        # cwd-relative --bar when cwd != reel.root
        r_bar_cwd = run([PIPE3, "--reel", str(tricky_reel), "motion", str(vid), "--bar", "clip.mp4"], cwd=str(root), check=False)
        assert r_bar_cwd.returncode in (0, 1) and "Traceback" not in r_bar_cwd.stderr
        # Missing reference_bar in graph.yaml emits warning to stderr
        tg2 = yaml.safe_load((tricky_reel / "pipeline" / "graph.yaml").read_text())
        tg2["reference_bar"] = "assets/reference/missing_ref.mp4"
        (tricky_reel / "pipeline" / "graph.yaml").write_text(yaml.safe_dump(tg2, sort_keys=False))
        r_ref_warn = run([PIPE3, "--reel", str(tricky_reel), "motion", str(vid)], check=False)
        assert "WARN reference_bar not found" in r_ref_warn.stderr, r_ref_warn.stderr
        del tg2["reference_bar"]
        (tricky_reel / "pipeline" / "graph.yaml").write_text(yaml.safe_dump(tg2, sort_keys=False))

        # Corrupt video produces clean error (no traceback) across inspect, motion, and standalone inspect_render.py
        bad_vid = root / "corrupt.mp4"
        bad_vid.write_text("not a video")
        r_insp_bad = run([PIPE3, "--reel", str(tricky_reel), "inspect", str(bad_vid)], check=False)
        assert r_insp_bad.returncode == 2 and "Traceback" not in r_insp_bad.stderr
        r_mot_bad = run([PIPE3, "--reel", str(tricky_reel), "motion", str(bad_vid)], check=False)
        assert r_mot_bad.returncode == 2 and "Traceback" not in r_mot_bad.stderr
        r_ir_bad = run([sys.executable, str(SKILL / "scripts" / "inspect_render.py"), str(bad_vid), "--out", str(root / "ir_bad")], check=False)
        assert r_ir_bad.returncode != 0 and "Traceback" not in r_ir_bad.stderr

        # Mock ffprobe returning 0/0 r_frame_rate (with avg_frame_rate fallback and 0/0 total failure)
        assert IR._parse_fps is P._parse_fps
        assert P._parse_fps("0/0") == 0.0 and P._parse_fps("0/0", "30/1") == 30.0
        assert IR._parse_fps("0/0") == 0.0 and IR._parse_fps("0/0", "24000/1001") > 23.9
        fake_bin_fall = root / "fake_ff_fallback"
        fake_bin_fall.mkdir()
        real_ffmpeg = shutil.which("ffmpeg")
        real_ffprobe = shutil.which("ffprobe")
        (fake_bin_fall / "ffmpeg").symlink_to(real_ffmpeg)
        (fake_bin_fall / "ffprobe").write_text(
            f"#!{sys.executable}\n"
            "import json, subprocess, sys\n"
            f"r = subprocess.run([{json.dumps(real_ffprobe)}, *sys.argv[1:]], capture_output=True, text=True)\n"
            "d = json.loads(r.stdout or '{}')\n"
            "for s in d.get('streams', []):\n"
            "    if 'r_frame_rate' in s: s['r_frame_rate'] = '0/0'\n"
            "print(json.dumps(d))\n"
        )
        (fake_bin_fall / "ffprobe").chmod(0o755)
        path_fall = f"{fake_bin_fall}:{os.environ['PATH']}"
        # pipe3 inspect & conform with r_frame_rate='0/0' and valid avg_frame_rate
        r_insp_0 = run([PIPE3, "--reel", str(tricky_reel), "inspect", str(vid), "--out", str(root / "insp0")], env={"PATH": path_fall})
        assert "10.0fps" in r_insp_0.stdout, r_insp_0.stdout
        (tricky_reel / "c0.json").write_text(json.dumps({
            "fps": 10, "size": [108, 192], "frames": 5, "out": "renders/ai/c0.mp4",
            "sources": {"a": {"video": str(vid)}},
            "segments": [{"frames": [0, 4], "show": {"source": "a", "from": 0}}],
        }))
        r_conf_0 = run([PIPE3, "--reel", str(tricky_reel), "conform", "c0.json"], env={"PATH": path_fall})
        assert "5 frames" in r_conf_0.stdout, r_conf_0.stdout
        # Now mock ffprobe returning 0/0 for BOTH r_frame_rate and avg_frame_rate -> clean failure, no ZeroDivisionError
        fake_bin_zero = root / "fake_ff_zero"
        fake_bin_zero.mkdir()
        (fake_bin_zero / "ffmpeg").symlink_to(real_ffmpeg)
        (fake_bin_zero / "ffprobe").write_text(
            f"#!{sys.executable}\n"
            "import json, subprocess, sys\n"
            f"r = subprocess.run([{json.dumps(real_ffprobe)}, *sys.argv[1:]], capture_output=True, text=True)\n"
            "d = json.loads(r.stdout or '{}')\n"
            "for s in d.get('streams', []):\n"
            "    if 'r_frame_rate' in s: s['r_frame_rate'] = '0/0'\n"
            "    if 'avg_frame_rate' in s: s['avg_frame_rate'] = '0/0'\n"
            "print(json.dumps(d))\n"
        )
        (fake_bin_zero / "ffprobe").chmod(0o755)
        path_zero = f"{fake_bin_zero}:{os.environ['PATH']}"
        r_insp_zz = run([PIPE3, "--reel", str(tricky_reel), "inspect", str(vid), "--out", str(root / "inspzz")], env={"PATH": path_zero}, check=False)
        assert r_insp_zz.returncode == 2 and "ZeroDivisionError" not in r_insp_zz.stderr and "Traceback" not in r_insp_zz.stderr
        r_conf_zz = run([PIPE3, "--reel", str(tricky_reel), "conform", "c0.json"], env={"PATH": path_zero}, check=False)
        assert r_conf_zz.returncode != 0 and "ZeroDivisionError" not in r_conf_zz.stderr and "Traceback" not in r_conf_zz.stderr

        (tricky_reel / "pipeline" / "graph.yaml").write_text("nodes: [broken\n")
        r_yaml = run([PIPE3, "--reel", str(tricky_reel), "validate"], check=False)
        assert r_yaml.returncode == 2 and "Traceback" not in r_yaml.stderr and "error:" in r_yaml.stderr
        r_yaml_rp3 = run([RP3, "--reel", str(tricky_reel), "status"], check=False)
        assert r_yaml_rp3.returncode == 2 and "Traceback" not in r_yaml_rp3.stderr and "error:" in r_yaml_rp3.stderr

        print("PASS: all regression & edge-case tests")


def test_open_and_minor_fixes():
    sys.path.insert(0, str(SKILL / "scripts"))
    import conform_ai as CA  # noqa: E402

    with tempfile.TemporaryDirectory(prefix="rp3_fix_") as td:
        root = Path(td)
        reel = root / "fix_reel"
        run([PIPE3, "init", str(reel), "--title", "Fix Regression"])

        # 1. Human node under nodes/ delivered/approved via pipe3 stays done across rp3 sync & rp3 apply
        (reel / "scripts" / "script.txt").write_text("Script.")
        g = yaml.safe_load((reel / "pipeline" / "graph.yaml").read_text())
        g["nodes"].extend([
            {
                "id": "h.asset", "title": "Human asset", "executor": "human", "kind": "asset",
                "needs": [], "packet": "nodes/h.asset/prompt.md",
                "outputs": [{"path": "assets/images/h.txt", "check": "file"}],
            },
            {
                "id": "h.gate", "title": "Human gate", "executor": "human", "kind": "decision",
                "gate": True, "needs": [], "packet": "nodes/h.gate/prompt.md",
            },
            {
                "id": "h.standin", "title": "Human standin", "executor": "human", "kind": "ai_video",
                "mode": "stand_in", "stand_in": "nodes/h.standin/standin_prompt.md",
                "needs": [], "packet": "nodes/h.standin/prompt.md",
                "outputs": [{"path": "assets/images/stand.txt", "check": "file"}],
            },
            {
                "id": "a.after", "title": "AI downstream", "executor": "ai", "kind": "remotion",
                "needs": ["h.asset", "h.gate", "h.standin"], "prompt": "nodes/a.after/prompt.md",
                "outputs": [{"path": "remotion/src/steps/After.tsx", "check": "file"}],
            },
        ])
        (reel / "pipeline" / "graph.yaml").write_text(yaml.safe_dump(g, sort_keys=False))
        for nid in ("h.asset", "h.gate", "h.standin", "a.after"):
            (reel / "nodes" / nid).mkdir(parents=True, exist_ok=True)
            (reel / "nodes" / nid / "prompt.md").write_text(f"# {nid}\n\n## Required External Context\n- None — fully self-contained.\n")
        (reel / "nodes" / "h.standin" / "standin_prompt.md").write_text("# Standin\n")
        (reel / "nodes" / "h.standin" / "standin_worked.md").write_text("# Standin done\n")
        run([RP3, "--reel", str(reel), "sync"])

        src_asset = root / "asset_src.txt"
        src_asset.write_text("delivered asset")
        src_stand = root / "stand_src.txt"
        src_stand.write_text("real delivered asset")
        run([PIPE3, "--reel", str(reel), "deliver", "h.asset", "--file", str(src_asset), "--note", "uploaded asset"])
        run([PIPE3, "--reel", str(reel), "approve", "h.gate", "--note", "looks good"])
        run([PIPE3, "--reel", str(reel), "deliver", "h.standin", "--file", str(src_stand), "--note", "real shot"])

        # rp3 status recognizes human deliveries and unblocks a.after
        rp_st = json.loads(run([RP3, "--reel", str(reel), "status", "--json"]).stdout)
        rp_map = {x["id"]: x for x in rp_st}
        for hid in ("h.asset", "h.gate", "h.standin"):
            assert rp_map[hid]["state"] == "done", rp_map[hid]
        assert rp_map["a.after"]["state"] == "to do" and not rp_map["a.after"]["waits_on"], rp_map["a.after"]

        # rp3 sync does NOT revert human deliveries
        sync_out = run([RP3, "--reel", str(reel), "sync"]).stdout
        assert "0 node(s) updated" in sync_out, sync_out
        for hid in ("h.asset", "h.gate", "h.standin"):
            st_json = json.loads((reel / "pipeline" / "status" / f"{hid}.json").read_text())
            assert st_json["state"] == "done" and st_json["by"] == "human", (hid, st_json)

        # rp3 apply on another AI node (which calls sync_board globally) also keeps human nodes done
        ai_reply = root / "ai_reply.md"
        ai_reply.write_text(
            "### FILE: remotion/src/steps/After.tsx\n```tsx\nexport const After = () => 1;\n```\n"
            "### FILE: nodes/a.after/worked_1.md\n```markdown\n# worked_1\n```\n"
        )
        run([RP3, "--reel", str(reel), "apply", "a.after", str(ai_reply), "--write"])
        p_st = {x["id"]: x for x in json.loads(run([PIPE3, "--reel", str(reel), "status", "--json"]).stdout)}
        for hid in ("h.asset", "h.gate", "h.standin"):
            assert p_st[hid]["state"] == "done", (hid, p_st[hid])
            st_json = json.loads((reel / "pipeline" / "status" / f"{hid}.json").read_text())
            assert st_json["state"] == "done" and st_json["by"] == "human", (hid, st_json)

        # Resetting human node allows rp3 sync / status to treat it as pending / to do again
        run([PIPE3, "--reel", str(reel), "reset", "h.asset"])
        rp_after_reset = {x["id"]: x for x in json.loads(run([RP3, "--reel", str(reel), "status", "--json"]).stdout)}
        assert rp_after_reset["h.asset"]["state"] == "to do", rp_after_reset["h.asset"]

        # 2. Events shim: measureSpring, random, interpolateColors, useVideoConfig, useCurrentFrame must throw loudly
        (reel / "remotion" / "package.json").write_text('{"name":"shimtest","type":"module"}\n')
        steps_dir = reel / "remotion" / "src" / "steps"
        steps_dir.mkdir(parents=True, exist_ok=True)
        ev_out_file = reel / "out" / "audio" / "events.json"
        (steps_dir / "Good.events.ts").write_text("export const EVENTS = [{id: 'ok', fr: 12, what: 'baseline'}];\n")
        run([PIPE3, "--reel", str(reel), "events"])
        baseline_ev = ev_out_file.read_text()

        for fn_name, call_expr in (
            ("measureSpring", "measureSpring({fps: 60})"),
            ("random", "Math.round(random('seed-a') * 100)"),
            ("interpolateColors", "interpolateColors(0.5, [0, 1], ['#000', '#fff'])"),
            ("useVideoConfig", "useVideoConfig().fps"),
            ("useCurrentFrame", "useCurrentFrame()"),
        ):
            (steps_dir / "Good.events.ts").write_text(
                f"import {{{fn_name}}} from 'remotion';\n"
                f"export const EVENTS = [{{id: 'bad', val: {call_expr}, fr: 0, what: 'x'}}];\n"
            )
            r_ev_fail = run([PIPE3, "--reel", str(reel), "events"], check=False)
            assert r_ev_fail.returncode == 2, f"{fn_name} should fail pipe3 events, got {r_ev_fail.returncode}"
            assert fn_name in r_ev_fail.stderr, r_ev_fail.stderr
            assert ev_out_file.read_text() == baseline_ev

        # Unused Remotion import emits no shim warning; spring() & interpolate() each warn individually on stderr
        (steps_dir / "Good.events.ts").write_text(
            "import {spring, measureSpring} from 'remotion';\n"
            "export const EVENTS = [{id: 'pure', fr: 8, what: 'pure'}];\n"
        )
        r_pure = run([PIPE3, "--reel", str(reel), "events"])
        assert "WARN:" not in r_pure.stderr, r_pure.stderr

        (steps_dir / "Good.events.ts").write_text(
            "import {spring} from 'remotion';\n"
            "export const EVENTS = [{id: 's', fr: Math.round(spring({frame: 5, fps: 30, to: 10})), what: 'spring'}];\n"
        )
        r_spr = run([PIPE3, "--reel", str(reel), "events"])
        assert "WARN: remotion shim uses approximated spring()" in r_spr.stderr and "interpolate()" not in r_spr.stderr, r_spr.stderr

        (steps_dir / "Good.events.ts").write_text(
            "import {interpolate} from 'remotion';\n"
            "export const EVENTS = [{id: 'i', fr: Math.round(interpolate(0.5, [0, 1], [0, 20])), what: 'interp'}];\n"
        )
        r_int = run([PIPE3, "--reel", str(reel), "events"])
        assert "WARN: remotion shim uses approximated interpolate()" in r_int.stderr and "spring()" not in r_int.stderr, r_int.stderr

        # 3. rp3 pack deduplicates file listed both directly and through its folder, and avoids double cap counting
        pack_dir_src = reel / "assets" / "pack_dup"
        pack_dir_src.mkdir(parents=True, exist_ok=True)
        (pack_dir_src / "fine.txt").write_text("hello fine\n")
        # Two 18 MB sparse files (36 MB total <= 50 MB cap, whereas 18+18+18 = 54 MB > 50 MB if fine/big counted twice!)
        with open(pack_dir_src / "big1.bin", "wb") as fh:
            fh.truncate(18 * 1024 * 1024)
        with open(pack_dir_src / "big2.bin", "wb") as fh:
            fh.truncate(18 * 1024 * 1024)
        (reel / "nodes" / "a.after" / "prompt.md").write_text(
            "# a.after\n\n## Required External Context\n"
            "- `assets/pack_dup/fine.txt` — direct fine\n"
            "- `assets/pack_dup/big1.bin` — direct 18MB\n"
            "- `assets/pack_dup` — folder containing fine.txt, big1.bin, big2.bin\n"
            "- `assets/pack_dup/fine.txt` — duplicate direct fine\n"
        )
        r_pk = run([RP3, "--reel", str(reel), "pack", "a.after"])
        assert r_pk.returncode == 0, r_pk.stderr
        pk_dest = reel / "nodes" / "a.after" / "pack"
        copied_fines = [p for p in pk_dest.iterdir() if "fine.txt" in p.name]
        copied_big1 = [p for p in pk_dest.iterdir() if "big1.bin" in p.name]
        assert len(copied_fines) == 1 and len(copied_big1) == 1, [p.name for p in pk_dest.iterdir()]
        manifest_lines = (pk_dest / "MANIFEST.md").read_text().splitlines()
        assert sum("assets/pack_dup/fine.txt" in ln for ln in manifest_lines) == 1
        assert sum("assets/pack_dup/big1.bin" in ln for ln in manifest_lines) == 1

        # Blank graph key (`fps:` left empty) falls back to its default instead of crashing every command with TypeError
        graph_before_blank = (reel / "pipeline" / "graph.yaml").read_text()
        g_blank = yaml.safe_load(graph_before_blank)
        g_blank["fps"] = None
        (reel / "pipeline" / "graph.yaml").write_text(yaml.safe_dump(g_blank, sort_keys=False))
        r_blank_graph = run([PIPE3, "--reel", str(reel), "status"], check=False)
        assert r_blank_graph.returncode == 0 and "Traceback" not in r_blank_graph.stderr, r_blank_graph.stderr
        (reel / "pipeline" / "graph.yaml").write_text(graph_before_blank)

        # 4. pipe3 status on a node missing executor fails cleanly (no KeyError / Traceback), while validate reports it
        g_no_ex = yaml.safe_load((reel / "pipeline" / "graph.yaml").read_text())
        g_no_ex["nodes"].append({
            "id": "no.exec", "title": "Missing executor", "kind": "remotion", "needs": [],
            "prompt": "nodes/a.after/prompt.md",
        })
        (reel / "pipeline" / "graph.yaml").write_text(yaml.safe_dump(g_no_ex, sort_keys=False))
        r_val_ex = run([PIPE3, "--reel", str(reel), "validate"], check=False)
        assert r_val_ex.returncode == 1 and "executor must be 'ai' or 'human'" in r_val_ex.stdout
        for sub in ("status", "next", "queue", "dot"):
            r_sub = run([PIPE3, "--reel", str(reel), sub], check=False)
            assert r_sub.returncode == 2 and "KeyError" not in r_sub.stderr and "Traceback" not in r_sub.stderr, (sub, r_sub.stderr)
            assert "executor must be 'ai' or 'human'" in r_sub.stderr, r_sub.stderr

        # 5. mix, beats, conform clean errors (no Traceback) on ffmpeg/ffprobe failures + missing whisper_model
        bad_vo = reel / "assets" / "vo" / "vo_full.wav"
        bad_vo.write_text("not audio")
        r_mix_bad = run([PIPE3, "--reel", str(reel), "mix"], check=False)
        assert r_mix_bad.returncode != 0 and "Traceback" not in r_mix_bad.stderr, r_mix_bad.stderr

        # Corrupt vo_source with valid whisper_words.json + beat_map.yaml -> clean error in pipe3 beats
        (reel / "assets" / "vo" / "vo_source.wav").write_text("not audio")
        (reel / "assets" / "vo" / "whisper_words.json").write_text(json.dumps({
            "transcription": [{"tokens": [{"text": " hello", "offsets": {"from": 0, "to": 300}}]}]
        }))
        (reel / "pipeline" / "beat_map.yaml").write_text(
            "audio: assets/vo/vo_source.*\nwords: assets/vo/whisper_words.json\nbeats:\n  b01: hello\n"
        )
        r_beats_bad = run([PIPE3, "--reel", str(reel), "beats"], check=False)
        assert r_beats_bad.returncode != 0 and "Traceback" not in r_beats_bad.stderr, r_beats_bad.stderr

        # Missing/empty/directory whisper_model in beat_map.yaml must not resolve Path("") to CWD
        (reel / "assets" / "vo" / "whisper_words.json").unlink()
        fake_w = root / "fake_whisper_bin"
        fake_w.mkdir()
        (fake_w / "whisper-cli").write_text("#!/bin/sh\necho SHOULD_NOT_RUN_WHISPER >&2\nexit 1\n")
        (fake_w / "whisper-cli").chmod(0o755)
        (fake_w / "ffmpeg").symlink_to(shutil.which("ffmpeg"))
        for wm_line in ("", 'whisper_model: ""\n', "whisper_model: .\n"):
            (reel / "pipeline" / "beat_map.yaml").write_text(
                f"audio: assets/vo/vo_source.*\nwords: assets/vo/whisper_words.json\n{wm_line}beats:\n  b01: hello\n"
            )
            r_wmodel = run(
                [PIPE3, "--reel", str(reel), "beats", "--list"],
                env={"PATH": f"{fake_w}:{os.environ['PATH']}"},
                check=False,
            )
            assert r_wmodel.returncode != 0 and "SHOULD_NOT_RUN_WHISPER" not in r_wmodel.stderr, (wm_line, r_wmodel.stderr)
            assert ("whisper_model" in r_wmodel.stderr or "whisper model not found" in r_wmodel.stderr), r_wmodel.stderr

        # A blank `words:` key falls back to the default words path instead of crashing on Path / None
        (reel / "pipeline" / "beat_map.yaml").write_text(
            "audio: assets/vo/vo_source.*\nwords:\nwhisper_model: .\nbeats:\n  b01: hello\n"
        )
        r_blank_words = run(
            [PIPE3, "--reel", str(reel), "beats", "--list"],
            env={"PATH": f"{fake_w}:{os.environ['PATH']}"},
            check=False,
        )
        assert r_blank_words.returncode != 0 and "Traceback" not in r_blank_words.stderr, r_blank_words.stderr
        assert "whisper model not found" in r_blank_words.stderr, r_blank_words.stderr

        # Corrupt video in conform + failing ffmpeg after valid ffprobe across mix, beats, conform
        bad_clip = root / "bad_clip.mp4"
        bad_clip.write_text("not video")
        (reel / "conform_bad.json").write_text(json.dumps({
            "fps": 30, "size": [108, 192], "frames": 5, "out": "renders/ai/bad.mp4",
            "sources": {"a": {"video": str(bad_clip)}},
            "segments": [{"frames": [0, 4], "show": {"source": "a", "from": 0}}],
        }))
        r_conf_bad = run([PIPE3, "--reel", str(reel), "conform", "conform_bad.json"], check=False)
        assert r_conf_bad.returncode != 0 and "Traceback" not in r_conf_bad.stderr, r_conf_bad.stderr

        good_clip = root / "stream_clip.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=108x192:r=30:d=1.5", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(good_clip)])
        good_wav = reel / "assets" / "vo" / "vo_source.wav"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=0.8", "-ar", "48000", "-ac", "1", str(good_wav)])
        shutil.copy2(good_wav, reel / "assets" / "vo" / "vo_full.wav")
        (reel / "assets" / "vo" / "whisper_words.json").write_text(json.dumps({
            "transcription": [{"tokens": [
                {"text": " hello", "offsets": {"from": 50, "to": 300}},
                {"text": " world", "offsets": {"from": 400, "to": 700}},
            ]}]
        }))
        (reel / "pipeline" / "beat_map.yaml").write_text(
            "audio: assets/vo/vo_source.*\nwords: assets/vo/whisper_words.json\n"
            "beats:\n  b01: hello\n  b02: world\ngaps:\n  - {beat: g1, after: b01, seconds: 0.4}\n"
        )
        fake_ff_fail = root / "fake_ff_fail"
        fake_ff_fail.mkdir()
        (fake_ff_fail / "ffprobe").symlink_to(shutil.which("ffprobe"))
        (fake_ff_fail / "ffmpeg").write_text("#!/bin/sh\necho MOCK_FFMPEG_FAIL >&2\nexit 1\n")
        (fake_ff_fail / "ffmpeg").chmod(0o755)
        fail_env = {"PATH": f"{fake_ff_fail}:{os.environ['PATH']}"}

        r_mix_ff = run([PIPE3, "--reel", str(reel), "mix"], env=fail_env, check=False)
        assert r_mix_ff.returncode != 0 and "Traceback" not in r_mix_ff.stderr and "MOCK_FFMPEG_FAIL" in r_mix_ff.stderr, r_mix_ff.stderr
        r_beats_ff = run([PIPE3, "--reel", str(reel), "beats"], env=fail_env, check=False)
        assert r_beats_ff.returncode != 0 and "Traceback" not in r_beats_ff.stderr and "MOCK_FFMPEG_FAIL" in r_beats_ff.stderr, r_beats_ff.stderr
        # Also test beats loudnorm failure (no gaps)
        (reel / "pipeline" / "beat_map.yaml").write_text(
            "audio: assets/vo/vo_source.*\nwords: assets/vo/whisper_words.json\nbeats:\n  b01: hello\n"
        )
        r_beats_ln = run([PIPE3, "--reel", str(reel), "beats"], env=fail_env, check=False)
        assert r_beats_ln.returncode != 0 and "Traceback" not in r_beats_ln.stderr and "MOCK_FFMPEG_FAIL" in r_beats_ln.stderr, r_beats_ln.stderr

        # Blank numeric and path keys fall back to defaults instead of raising TypeError on int(None) or Path / None
        (reel / "pipeline" / "beat_map.yaml").write_text(
            "audio: assets/vo/vo_source.*\nwords: assets/vo/whisper_words.json\nfps:\nlead_s:\ntarget_lufs:\n"
            "out_wav:\nout_beats:\nbeats:\n  b01: hello\n"
        )
        r_blank_keys = run([PIPE3, "--reel", str(reel), "beats"], check=False)
        assert r_blank_keys.returncode == 0 and "Traceback" not in r_blank_keys.stderr, r_blank_keys.stderr
        assert (reel / "assets" / "vo" / "beats.json").exists(), r_blank_keys.stdout

        # Test conform when ffprobe omits nb_frames (triggers -count_frames fallback without decoding frames to RAM)
        fake_no_nb = root / "fake_no_nb"
        fake_no_nb.mkdir()
        (fake_no_nb / "ffmpeg").symlink_to(shutil.which("ffmpeg"))
        (fake_no_nb / "ffprobe").write_text(
            f"#!{sys.executable}\n"
            "import json, subprocess, sys\n"
            f"r = subprocess.run([{json.dumps(shutil.which('ffprobe'))}, *sys.argv[1:]], capture_output=True, text=True)\n"
            "d = json.loads(r.stdout or '{}')\n"
            "for s in d.get('streams', []):\n"
            "    s.pop('nb_frames', None)\n"
            "print(json.dumps(d))\n"
        )
        (fake_no_nb / "ffprobe").chmod(0o755)
        (reel / "conform_seek.json").write_text(json.dumps({
            "fps": 30, "size": [108, 192], "frames": 20, "out": "renders/ai/seek.mp4",
            "sources": {"a": {"video": str(good_clip)}},
            "segments": [
                {"frames": [0, 9], "show": {"source": "a", "from": 15, "speed": 1.0}},
                {"frames": [10, 19], "show": {"source": "a", "from": 2, "speed": 1.0}},
            ],
        }))
        r_conf_nb = run([PIPE3, "--reel", str(reel), "conform", "conform_seek.json"], env={"PATH": f"{fake_no_nb}:{os.environ['PATH']}"})
        assert "20 frames" in r_conf_nb.stdout, r_conf_nb.stdout
        r_conf_ff = run([PIPE3, "--reel", str(reel), "conform", "conform_seek.json"], env=fail_env, check=False)
        assert r_conf_ff.returncode != 0 and "Traceback" not in r_conf_ff.stderr and "MOCK_FFMPEG_FAIL" in r_conf_ff.stderr, r_conf_ff.stderr

        # Streaming conform: cache stays bounded (<= MAX_FRAME_CACHE) even across 35 frames + backward seek
        src_obj = CA.Source(reel, "stream", {"video": str(good_clip)}, [108, 192], 30)
        try:
            assert not hasattr(src_obj, "frames")
            for idx in range(0, 35, 3):
                _ = src_obj.at(float(idx))
                assert len(src_obj._frame_cache) <= CA.MAX_FRAME_CACHE
            # Backward seek still works accurately
            f2 = src_obj.at(2.0)
            assert f2.shape == (192, 108, 3)
            assert len(src_obj._frame_cache) <= CA.MAX_FRAME_CACHE
        finally:
            src_obj.close()

        # End-to-end conform with forward + backward segment on streaming Source
        r_seek = run([PIPE3, "--reel", str(reel), "conform", "conform_seek.json"])
        assert "20 frames 108x192 30 fps" in r_seek.stdout and (reel / "renders" / "ai" / "seek.mp4").exists()

        # Forced alignment token expansion + punctuation end-time isolation + --realign
        import build_beats as BB
        assert BB._word_to_fa_tokens("15") == ["fifteen"]
        assert BB._word_to_fa_tokens("24") == ["twenty", "four"]
        assert BB._word_to_fa_tokens("100%") == ["one", "hundred", "percent"]
        assert BB._word_to_fa_tokens("AirTag.") == ["airtag"]
        assert BB._word_to_fa_tokens("...") == ["*"]
        punct_json = reel / "assets" / "vo" / "punct_words.json"
        punct_json.write_text(json.dumps({
            "transcription": [{"tokens": [
                {"text": " you", "offsets": {"from": 2650, "to": 2780}},
                {"text": ".", "offsets": {"from": 2870, "to": 3020}},
            ]}]
        }))
        loaded_punct = BB.load_words(punct_json)
        assert loaded_punct == [{"w": "you.", "start": 2.65, "end": 2.78}], loaded_punct
        r_realign = run([PIPE3, "--reel", str(reel), "beats", "--list", "--realign"], check=False)
        assert r_realign.returncode == 0 and "realigned words" in r_realign.stdout, (r_realign.stdout, r_realign.stderr)
        realigned_data = json.loads((reel / "assets" / "vo" / "whisper_words.json").read_text())
        assert realigned_data.get("aligned") == "mms_fa" and len(realigned_data.get("words", [])) == 2

        print("PASS: open & minor fixes regression suite")


def test_assets_and_reuse_offline():
    """pipe3 assets / pipe3 lib helpers that need no network and no library."""
    import tempfile
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import assets
    import reuse
    for bad in ("../x.bin", "/etc/passwd", "a/../../b", ""):
        try:
            assets._safe_rel(bad)
        except assets.AssetError:
            continue
        raise AssertionError(f"unsafe path accepted: {bad!r}")
    assert assets._safe_rel("textures/a_diff_1k.jpg") == "textures/a_diff_1k.jpg"
    assert assets.lib_id({"source": "polyhaven", "id": "ArmChair_01", "res": "1k"}) == "polyhaven-armchair_01-1k"
    with tempfile.TemporaryDirectory() as td:
        rem = Path(td) / "remotion"
        for rel, text in {
            "src/world/Thing.tsx": "import {Model} from '../kit/assets';\nimport {Part} from './Part';\n"
                                   "export const T = () => <Model src=\"assets/models/x/x.glb\" />;",
            "src/world/Part.tsx": "import {C} from '../lib/tokens';\nexport const Part = () => null;",
            "src/kit/assets/index.ts": "export {};",
            "src/lib/tokens.ts": "export const C = {};",
            "public/assets/models/x/x.glb": "glb",
        }.items():
            f = rem / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
        closure, refs = reuse.import_closure(rem, [rem / "src/world/Thing.tsx"])
        names = sorted(p.relative_to(rem.resolve()).as_posix() for p in closure)
        assert names == ["src/world/Part.tsx", "src/world/Thing.tsx"], names  # kit/ and lib/ are shared, not bundled
        assert refs == {"assets/models/x/x.glb"}, refs
        assert reuse._public_paths(rem, refs) == ["public/assets/models/x"]
    r = subprocess.run([str(SKILL / "bin" / "pipe3"), "assets", "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "pipe3 assets" in r.stdout, r.stderr
    r = subprocess.run([str(SKILL / "bin" / "pipe3"), "lib", "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "pipe3 lib" in r.stdout, r.stderr
    print("PASS: assets / lib offline helpers")


if __name__ == "__main__":
    test_ts_modules()
    test_audio_kit_integrity()
    test_end_to_end()
    test_regressions_and_edge_cases()
    test_open_and_minor_fixes()
    test_assets_and_reuse_offline()
