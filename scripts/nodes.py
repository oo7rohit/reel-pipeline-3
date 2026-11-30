#!/usr/bin/env python3
"""rp3: node folder management for reel-pipeline-3 (status, pack, apply, sync)."""
import argparse
import datetime as dt
import fnmatch
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline as P  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
NUM_RE = re.compile(r"^(worked|review)_(\d+)\.md$")
VERDICTS = ("PASS", "REVISE", "BLOCKED")
MAX_PACK_BYTES = 20 * 1024 * 1024
MAX_PACK_TOTAL_BYTES = 50 * 1024 * 1024
TEXT_SUFFIXES = {
    ".md", ".txt", ".py", ".ts", ".tsx", ".js", ".mjs", ".mts", ".json", ".yaml", ".yml",
    ".css", ".html", ".glsl", ".frag", ".vert", ".csv", ".svg",
}


def ndir(reel, nid):
    return reel.root / "nodes" / nid


def numbered(d, kind):
    out = {}
    if d.is_dir():
        for p in d.iterdir():
            m = NUM_RE.match(p.name)
            if m and m.group(1) == kind:
                out[int(m.group(2))] = p
    return out


VERDICT_HEADING_RE = re.compile(r"^\s*#{1,6}\s+[*_`]*verdict[*_`]*\s*(?:[:\-—–]\s*(.*)|(\(.*))?$", re.I)
VERDICT_COLON_RE = re.compile(r"^\s*(?:[-*+]\s+)?[*_`]*verdict[*_`]*\s*:\s*[*_`]*\s*(.*)$", re.I)
VERDICT_LABEL_RE = re.compile(
    r"^\s*(?:[-*+]\s+)?(?:\*{2}|_{2})verdict(?:\*{2}|_{2})\s*(?:[-—–]\s*)?(.*)$|^\s*verdict\s*(?:[-—–]\s*(.*))?$",
    re.I,
)
VERDICT_SUB_RE = re.compile(r"^\s*(?:[-*+>]\s+)?[*_`]*\b(PASS|REVISE|BLOCKED)\b", re.I)
VERDICT_SUB_HEAD_RE = re.compile(r"^\s*#{1,6}\s+[*_`]*\b(PASS|REVISE|BLOCKED)\b[*_`]*\s*(?:[:\-—–].*)?$", re.I)
VERDICT_CHOICE_RE = re.compile(r"\b(PASS|REVISE|BLOCKED)\b\s*(?:/|\||\bor\b)\s*[*_`]*\b(PASS|REVISE|BLOCKED)\b", re.I)
VERDICT_TMPL_RE = re.compile(r"\{\{[^}]*\b(?:PASS|REVISE|BLOCKED)\b[^}]*\}\}", re.I)
VERDICT_UPPER_RE = re.compile(r"\b(PASS|REVISE|BLOCKED)\b")
SECTION_END_RE = re.compile(r"^\s*(?:#{1,6}\s|[-*_]{3,}\s*$|\*\*[A-Za-z][^*:]*:\*\*|\*\*[A-Za-z][^*:]*\*\*\s*:)")


def _match_verdict_header(line):
    for rx in (VERDICT_HEADING_RE, VERDICT_COLON_RE, VERDICT_LABEL_RE):
        m = rx.match(line)
        if m:
            for g in m.groups():
                if g is not None:
                    return g.strip()
            return ""
    return None


def _parse_inline_verdict(tail):
    if not tail:
        return None
    if VERDICT_TMPL_RE.search(tail) or VERDICT_CHOICE_RE.search(tail):
        return "?"
    upper = set(VERDICT_UPPER_RE.findall(tail))
    if len(upper) > 1:
        return "?"
    lm = re.match(r"^\s*[*_`]*\b(PASS|REVISE|BLOCKED)\b", tail, re.I)
    if lm:
        v = lm.group(1).upper()
        if upper and upper != {v}:
            return "?"
        return v
    if len(upper) == 1:
        return upper.pop()
    return None


def verdict(path):
    lines = path.read_text(errors="replace").splitlines()
    i = 0
    while i < len(lines):
        tail = _match_verdict_header(lines[i].strip())
        if tail is None:
            i += 1
            continue
        inline = _parse_inline_verdict(tail)
        if inline is not None:
            return inline
        lead_found, upper_found = set(), set()
        j = i + 1
        while j < len(lines):
            sub = lines[j]
            j += 1
            if not sub.strip():
                continue
            lm = VERDICT_SUB_HEAD_RE.match(sub) or VERDICT_SUB_RE.match(sub)
            if lm:
                if VERDICT_TMPL_RE.search(sub) or VERDICT_CHOICE_RE.search(sub):
                    return "?"
                lead_found.add(lm.group(1).upper())
                head_part = sub.split(":", 1)[0]
                if "/" in head_part or "|" in head_part:
                    lead_found.update(VERDICT_UPPER_RE.findall(head_part))
                continue
            if SECTION_END_RE.match(sub):
                j -= 1
                break
            if VERDICT_TMPL_RE.search(sub) or VERDICT_CHOICE_RE.search(sub):
                return "?"
            upper_found.update(VERDICT_UPPER_RE.findall(sub))
        cand = lead_found or upper_found
        if len(cand) == 1:
            return cand.pop()
        if len(cand) > 1:
            return "?"
        i = j
    return "?"


def tracked(node):
    p = node.get("prompt") or node.get("packet") or ""
    return str(p).startswith("nodes/")


def state(reel, nid):
    node = reel.nodes[nid]
    d = ndir(reel, nid)
    info = {
        "id": nid, "kind": node.get("kind", ""), "route": node.get("route", ""),
        "who": "you" if node.get("executor") == "human" else "model",
        "title": node.get("title", ""), "worked": 0, "review": 0, "verdict": "", "notes": [],
    }
    if not tracked(node):
        res = reel.check(nid) if node.get("outputs") else []
        ok = not any(r["level"] == "FAIL" for r in res)
        info["state"] = "done" if ok else "missing"
        info["next"] = "-" if ok else "/reel-pipeline-3 start"
        return info
    w, r = numbered(d, "worked"), numbered(d, "review")
    W, R = max(w, default=0), max(r, default=0)
    info["worked"], info["review"] = W, R
    st = reel.status(nid)
    if node.get("executor") == "human" and st.get("state") == "done" and st.get("by") == "human":
        info["state"], info["next"] = "done", "-"
        return info
    if not (d / "prompt.md").exists():
        info["state"] = "no prompt"
        info["next"] = f"/reel-pipeline-3 plan writes nodes/{nid}/prompt.md"
        return info
    if (d / "image_prompt.md").exists() and not list(d.glob("start_image.*")):
        info["notes"].append("start image optional")
    if R > W:
        info["state"] = "check files"
        info["next"] = f"review_{R}.md has no worked_{R}.md"
    elif W == 0:
        if (d / "standin_worked.md").exists():
            info["state"] = "stand-in"
            info["next"] = "deliver real asset to replace stand-in"
        else:
            info["state"] = "to do"
            info["next"] = (
                f"yours: nodes/{nid}/prompt.md" if node.get("executor") == "human"
                else f"/reel-pipeline-3 work {nid}  or  rp3 pack {nid}"
            )
    elif R == 0:
        info["state"] = "to review"
        info["next"] = f"/reel-pipeline-3 review {nid}  or  rp3 pack {nid} --review"
    elif W > R:
        # One review per node: the pass that answers it (and any later creator fix) is done, never re-reviewed.
        info["verdict"] = verdict(r[R])
        info["state"], info["next"] = "done", "-"
    else:
        v = verdict(r[R])
        info["verdict"] = v
        if v == "PASS":
            info["state"], info["next"] = "done", "-"
        elif v == "REVISE":
            info["state"] = "fix"
            info["next"] = f"worked_{W + 1} answers review_{R}, then done: /reel-pipeline-3 work {nid}"
        elif v == "BLOCKED":
            info["state"], info["next"] = "blocked", f"see review_{R}.md 'For the creator'"
        else:
            info["state"], info["next"] = "check files", f"review_{R}.md missing readable Verdict"
    return info


def all_states(reel):
    try:
        order = reel.topo()
    except P.PipelineError:
        order = list(reel.order)
    states = {nid: state(reel, nid) for nid in order}
    for nid in order:
        s = states[nid]
        waits, prov = [], []
        for need in reel.nodes[nid]["needs"]:
            ns = states.get(need, {}).get("state")
            if ns == "stand-in" and reel.nodes[nid].get("executor") == "ai":
                prov.append(need)
            elif ns != "done":
                waits.append(need)
        s["waits_on"], s["on_stand_in"] = waits, prov
        if s["state"] == "to do" and waits:
            s["state"] = "waiting"
            s["next"] = "needs " + ", ".join(waits) + " PASS"
        elif s["state"] == "stand-in" and waits:
            s["next"] = "stand-in ready; real needs " + ", ".join(waits)
    return order, states


def rel(reel, p):
    try:
        return str(Path(p).resolve().relative_to(reel.root))
    except ValueError:
        return str(p)


def flat(path_str):
    s = str(path_str)
    if s.startswith(("/", "~")):
        s = "/".join(Path(s).parts[-3:])
    return s.replace("/", "__")


BOARD_STATE = {
    "done": "done", "to review": "review", "stand-in": "stand_in", "blocked": "failed",
    "check files": "failed", "to do": "pending", "waiting": "pending", "fix": "pending", "no prompt": "pending",
}


def board_note(s):
    W, R = s["worked"], s["review"]
    notes = {
        "done": f"review_{R} fixed in worked_{W}" if R and W > R else f"PASS in review_{R} (worked_{W})",
        "to review": f"worked_{W} waits for review",
        "fix": f"review_{R} REVISE -> worked_{W + 1}",
        "blocked": f"BLOCKED in review_{R}: creator decision",
        "check files": s["next"],
        "stand-in": "stand-in in place",
        "no prompt": "no prompt.md yet",
    }
    return notes.get(s["state"], "pending")


def _collect_stills(d):
    stills_root = d / "stills"
    if not stills_root.is_dir():
        return []
    insp = stills_root / "inspect"
    seen, out = set(), []
    for folder in ([insp] if insp.is_dir() else []) + [stills_root]:
        for p in sorted(folder.rglob("*.png")):
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                out.append(p)
    return out


def board_files(reel, nid):
    d = ndir(reel, nid)
    w, r = numbered(d, "worked"), numbered(d, "review")
    W, R = max(w, default=0), max(r, default=0)
    report = rel(reel, r[R]) if R and R >= W else rel(reel, w[W]) if W else None
    stills = [rel(reel, p) for p in _collect_stills(d)[:12]]
    return report, stills


def sync_board(reel, order, states, dry_run=False):
    changes = []
    for nid in order:
        if not tracked(reel.nodes[nid]) or states[nid]["state"] not in BOARD_STATE:
            continue
        st = json.loads(json.dumps(reel.status(nid)))
        prev = st.get("state", "pending")
        if reel.nodes[nid].get("executor") == "human" and prev == "done" and st.get("by") == "human":
            continue
        target = BOARD_STATE[states[nid]["state"]]
        note, (report, stills) = board_note(states[nid]), board_files(reel, nid)
        if prev == target and st.get("by") == "human" and st.get("report") == report:
            note = st.get("note") or note
        if (prev, st.get("note"), st.get("report"), st.get("stills") or []) == (target, note, report, stills):
            continue
        rebuilt = target == "done" and prev == "done" and st.get("report") != report
        if target != prev or rebuilt:
            if target == "done":
                st["version"] = int(st.get("version", 0)) + 1
                st["progress"] = 1.0
            if target in ("done", "review", "stand_in"):
                st["built_from"] = reel.snapshot(nid, target)
            elif target == "pending":
                st["built_from"], st["progress"] = {}, None
            st["by"] = "rp3"
            st["history"] = (st.get("history") or [])[-49:] + [{"t": P.now(), "state": target, "note": note}]
        st.update(state=target, note=note, report=report, stills=stills, updated=P.now())
        changes.append((nid, prev, target, note))
        if not dry_run:
            reel._write_status(nid, st)
            if target != prev or rebuilt:
                reel.event(nid, target, note, by="rp3")
    return changes


def cmd_status(reel, args):
    order, states = all_states(reel)
    if args.json:
        print(json.dumps([states[n] for n in order], indent=2))
        return 0
    rows = []
    for nid in order:
        s = states[nid]
        hist = f"w{s['worked']}" + (f" r{s['review']}" if s["review"] else "") + (f" {s['verdict']}" if s["verdict"] else "") if (s["worked"] or s["review"]) else ""
        st = s["state"] + (" (stand-in)" if s.get("on_stand_in") else "")
        rows.append((nid, s["who"], s["route"] or "-", st, hist, s["next"]))
    w = [max(len(r[i]) for r in rows) for i in range(5)] if rows else [4] * 5
    hdr = ("node", "who", "route", "state", "history")
    print("  ".join(h.ljust(w[i]) for i, h in enumerate(hdr)) + "  next")
    for r in rows:
        print("  ".join(r[i].ljust(w[i]) for i in range(5)) + "  " + r[5])
    counts = {}
    for n in order:
        counts[states[n]["state"]] = counts.get(states[n]["state"], 0) + 1
    ready = [n for n in order if states[n]["state"] in ("to do", "fix", "stand-in") and not states[n]["waits_on"]]
    print("\n" + ", ".join(f"{v} {k}" for k, v in counts.items()))
    if ready:
        print("can run now: " + ", ".join(ready))
    return 0


def cmd_sync(reel, args):
    order, states = all_states(reel)
    changes = sync_board(reel, order, states, dry_run=args.dry_run)
    for nid, prev, target, note in changes:
        print(f"  {nid:<16} {prev} -> {target:<12} {note}")
    print(f"board: {len(changes)} node(s) {'would update' if args.dry_run else 'updated'}")
    return 0


def required_context(text):
    lines = text.splitlines()
    try:
        i = next(k for k, l in enumerate(lines) if l.strip().lower().startswith("## required external context"))
    except StopIteration:
        return None
    items = []
    for l in lines[i + 1:]:
        s = l.strip()
        if s.startswith(">") or s.startswith("## ") or s == "---":
            break
        if s.startswith("- "):
            if "none" in s.lower() and "self-contained" in s.lower():
                return []
            m = re.search(r"`([^`]+)`", s)
            items.append((m.group(1) if m else None, s[2:]))
    return items


def resolve(reel, path_str):
    p = Path(path_str).expanduser()
    return p if p.is_absolute() else reel.root / p


def in_allowed_roots(reel, p):
    try:
        rp = Path(p).resolve()
    except OSError:
        return False
    return rp.is_relative_to(reel.root) or rp.is_relative_to(SKILL_DIR.resolve())


def owned_text_files(reel, nid):
    out = []
    for o in reel.nodes[nid]["outputs"]:
        for hit in sorted(reel.root.glob(o["path"])) if any(c in o["path"] for c in "*?[") else [reel.path(o["path"])]:
            if hit.is_file() and hit.suffix.lower() in TEXT_SUFFIXES and hit.stat().st_size <= MAX_PACK_BYTES:
                out.append(hit)
    return out


def cmd_pack(reel, args):
    nid = args.id
    if nid not in reel.nodes:
        raise P.PipelineError(f"no node '{nid}'")
    d = ndir(reel, nid)
    dest = d / "pack"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    dest_res = dest.resolve()
    manifest, missing, blocked, n, total_bytes = [], [], [], [0], [0]
    seen_files, seen_dirs = set(), set()

    def add(src, base=None, why="", first=False):
        src = Path(src)
        if not in_allowed_roots(reel, src):
            blocked.append((str(src), why))
            return
        try:
            src_res = src.resolve()
        except OSError:
            blocked.append((str(src), why))
            return
        if src_res == dest_res or src_res.is_relative_to(dest_res):
            return
        if src.is_dir():
            if src_res in seen_dirs:
                return
            seen_dirs.add(src_res)
            for f in sorted(src.rglob("*")):
                if not in_allowed_roots(reel, f):
                    blocked.append((str(f), why))
                    continue
                if f.is_file():
                    add(f, None, why)
            return
        if src_res in seen_files:
            return
        seen_files.add(src_res)
        if not src.exists():
            missing.append((rel(reel, src), why))
            return
        sz = src.stat().st_size
        if sz > MAX_PACK_BYTES:
            missing.append((rel(reel, src), f"{why} (>20 MB)"))
            return
        if total_bytes[0] + sz > MAX_PACK_TOTAL_BYTES:
            missing.append((rel(reel, src), f"{why} (pack total >{MAX_PACK_TOTAL_BYTES // (1024 * 1024)} MB)"))
            return
        if first:
            name = f"00_{base or src.name}"
        else:
            n[0] += 1
            name = f"{n[0]:02d}_{base or flat(rel(reel, src))}"
        shutil.copy2(src, dest / name)
        total_bytes[0] += sz
        manifest.append((name, rel(reel, src), why))

    w, r = numbered(d, "worked"), numbered(d, "review")
    W, R = max(w, default=0), max(r, default=0)
    if args.review:
        if not W:
            raise P.PipelineError(f"{nid} has no worked_N.md")
        if R:
            raise P.PipelineError(
                f"{nid} already had its one review (review_{R}.md); ask for fixes with `rp3 pack {nid} --fix`"
            )
        add(SKILL_DIR / "templates" / "review_prompt.md", "review_prompt.md", "paste first", first=True)
        add(d / "prompt.md", "prompt.md", "node contract")
        add(w[W], f"worked_{W}.md", "pass under review")
        for f in owned_text_files(reel, nid):
            add(f, why="deliverable")
        (dest / "pipe_check.txt").write_text(f"$ pipe3 check {nid}\n" + P.format_checks(reel.check(nid)) + "\n")
        manifest.append(("pipe_check.txt", f"pipe3 check {nid}", "output contract"))
        stills = _collect_stills(d)
        for s in stills[:40]:
            add(s, why="still")
        if not stills:
            missing.append((f"nodes/{nid}/stills/", "run `pipe3 inspect <id>` first"))
        head = f"Review worked_{W} of {nid}: paste 00_review_prompt.md, attach rest. Save reply, then `rp3 apply {nid} <reply.md> --write`."
    else:
        prompt = d / ("standin_prompt.md" if args.standin else "prompt.md")
        if not prompt.exists():
            raise P.PipelineError(f"{rel(reel, prompt)} missing")
        add(prompt, prompt.name, "paste first", first=True)
        items = required_context(prompt.read_text(errors="replace")) or []
        for path_str, line in items:
            if not path_str:
                missing.append(("?", line))
                continue
            if any(c in path_str for c in "*?["):
                if path_str.startswith(("~", "/")) or ".." in Path(path_str).parts:
                    blocked.append((path_str, line))
                    continue
                hits = sorted(reel.root.glob(path_str))
                if not hits:
                    missing.append((path_str, line))
                for h in hits:
                    add(h, why=line)
            else:
                cand = resolve(reel, path_str)
                if not in_allowed_roots(reel, cand):
                    blocked.append((path_str, line))
                else:
                    add(cand, why=line)
        if args.fix:
            if R and R == W and verdict(r[R]) != "PASS":
                add(r[R], f"review_{R}.md", "review to answer")
            for f in owned_text_files(reel, nid):
                add(f, why="current version")
        head = f"Run {nid}: paste 00_{prompt.name}, attach rest. Save reply, then `rp3 apply {nid} <reply.md> --write`."

    lines = [f"# Pack for `{nid}`", "", head, "", "| File | From | Why |", "|---|---|---|"]
    lines += [f"| `{a}` | `{b}` | {c} |" for a, b, c in manifest]
    if blocked:
        lines += ["", "## BLOCKED (outside reel/skill folder — NOT COPIED)", ""] + [f"- `{a}`: {b}" for a, b in blocked]
        for a, b in blocked:
            print(f"BLOCKED {a}: outside reel/skill folder ({b})", file=sys.stderr)
    if missing:
        lines += ["", "## Missing", ""] + [f"- `{a}`: {b}" for a, b in missing]
    (dest / "MANIFEST.md").write_text("\n".join(lines) + "\n")
    print(f"{rel(reel, dest)}/ ({len(manifest)} files)")
    req_missing = [m for m in missing if "optional" not in m[1].lower() and "skip" not in m[1].lower()]
    return 1 if (blocked or req_missing) else 0


HEAD_RE = re.compile(r"^\s*(?:#{1,6}\s*|\*\*)?\s*FILE\s*:\s*`?([^`*\s]+)`?\s*(?:\*\*)?\s*$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w+.-]*)\s*$")


def parse_reply(text):
    lines = text.splitlines()
    heads = [(i, m.group(1)) for i, l in enumerate(lines) for m in [HEAD_RE.match(l)] if m]
    blocks, problems = [], []
    for k, (i, path) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        j = i + 1
        while j < end and not lines[j].strip():
            j += 1
        m = FENCE_RE.match(lines[j]) if j < end else None
        if not m:
            problems.append(f"{path}: no code block after FILE heading")
            continue
        fence = m.group(1)
        char, size = fence[0], len(fence)
        depth, body, closed = 1, [], False
        for l in lines[j + 1:end]:
            fm = FENCE_RE.match(l)
            if fm and fm.group(1)[0] == char and len(fm.group(1)) >= size:
                if fm.group(2) and size == 3:
                    depth += 1
                else:
                    depth -= 1
                    if depth == 0:
                        closed = True
                        break
            body.append(l)
        if not closed:
            problems.append(f"{path}: unclosed code block")
            continue
        blocks.append((path, "\n".join(body) + "\n"))
    return blocks, problems


def owner_ok(node, path):
    for o in node["outputs"]:
        op = o["path"].rstrip("/")
        if path == op or fnmatch.fnmatch(path, op):
            return True
        if op.endswith(".*") and fnmatch.fnmatch(path, op[:-2] + ".*"):
            return True
        if (o.get("check") == "png_sequence" or "." not in posixpath.basename(op)) and path.startswith(op + "/"):
            return True
    return False


def cmd_apply(reel, args):
    nid = args.id
    if nid not in reel.nodes:
        raise P.PipelineError(f"no node '{nid}'")
    node, d = reel.nodes[nid], ndir(reel, nid)
    src = Path(args.reply).expanduser()
    if not src.is_file():
        raise P.PipelineError(f"reply file not found: {src}")
    blocks, problems = parse_reply(src.read_text(errors="replace"))
    if not blocks:
        print("No `### FILE:` blocks found." + ("\n" + "\n".join(problems) if problems else ""))
        return 1
    w, r = numbered(d, "worked"), numbered(d, "review")
    W, R = max(w, default=0), max(r, default=0)
    plan, refused, kinds, saw_history = [], [], set(), False
    for path, content in blocks:
        p = posixpath.normpath(path.strip()[2:] if path.strip().startswith("./") else path.strip())
        base = posixpath.basename(p)
        hist = re.match(r"^(worked|review)_(\d+|N)\.md$", base)
        if hist and posixpath.dirname(p) in ("", f"nodes/{nid}"):
            saw_history = True
            kind = hist.group(1)
            target_n = W + 1 if kind == "worked" else W
            if kind in kinds:
                refused.append((p, f"duplicate {kind} file in reply"))
                continue
            if kind == "review" and R:
                refused.append((p, f"{nid} already had its one review (review_{R}.md)"))
                continue
            if kind == "review" and W == 0:
                refused.append((p, "no worked file to review"))
                continue
            if kind == "worked" and W and not R:
                refused.append((p, f"worked_{W}.md is still unreviewed"))
                continue
            plan.append((f"nodes/{nid}/{kind}_{target_n}.md", content, ""))
            kinds.add(kind)
            continue
        if p == f"nodes/{nid}/standin_worked.md" or (base == "standin_worked.md" and posixpath.dirname(p) == ""):
            plan.append((f"nodes/{nid}/standin_worked.md", content, ""))
            kinds.add("standin")
            continue
        if p.startswith("/") or p.startswith("..") or not owner_ok(node, p):
            refused.append((p, f"not owned by {nid} in graph.yaml"))
            continue
        plan.append((p, content, ""))

    for p, content, _ in plan:
        print(f"  write   {p}")
    for p, why in refused:
        print(f"  REFUSE  {p}: {why}")
    for x in problems:
        print(f"  PROBLEM {x}")
    if not args.write:
        print("\nDry run. Add --write to apply.")
        return 0
    blocked_msgs = []
    if refused and not args.skip_refused:
        blocked_msgs.append("Refused files found. Fix graph.yaml or pass --skip-refused.")
    if problems and not args.skip_problems:
        blocked_msgs.append("Reply has truncated or malformed blocks. Resend or pass --skip-problems.")
    if blocked_msgs:
        print("\n" + "\n".join(blocked_msgs))
        return 1
    stamp = (f"worked_{W + 1}" if "worked" in kinds else f"review_{W}" if "review" in kinds else dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    keep = d / "replaced" / stamp
    for p, content, _ in plan:
        dest = reel.root / p
        if dest.exists() and dest.read_text(errors="replace") != content:
            bk = keep / p
            bk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dest, bk)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content)
    resp = d / "responses"
    resp.mkdir(parents=True, exist_ok=True)
    resp_dest = resp / f"{stamp}{src.suffix or '.md'}"
    if src.resolve() != resp_dest.resolve():
        shutil.copy2(src, resp_dest)
    order, states = all_states(reel)
    sync_board(reel, order, states)
    print(f"Wrote {len(plan)} file(s).")
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog="rp3", description="reel-pipeline-3 node folders: status, pack, apply, sync")
    ap.add_argument("--reel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("pack"); p.add_argument("id")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--review", action="store_true")
    g.add_argument("--fix", action="store_true")
    g.add_argument("--standin", action="store_true")
    p = sub.add_parser("apply"); p.add_argument("id"); p.add_argument("reply")
    p.add_argument("--write", action="store_true"); p.add_argument("--skip-refused", action="store_true")
    p.add_argument("--skip-problems", action="store_true")
    p = sub.add_parser("sync"); p.add_argument("--dry-run", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    try:
        reel = P.Reel(P.find_reel(args.reel))
        return {"status": cmd_status, "pack": cmd_pack, "apply": cmd_apply, "sync": cmd_sync}[args.cmd](reel, args) or 0
    except (P.PipelineError, P.yaml.YAMLError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
