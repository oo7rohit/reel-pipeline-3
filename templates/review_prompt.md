# Craft Review of One Reel Node (External Chat)

Paste with `rp3 pack <id> --review`. Reply ONLY with `### FILE: nodes/<id>/review_N.md` inside a four-backtick ````markdown code block, starting the file with `# review_N: <id> (of worked_N)` and the exact verdict line:

`**Verdict:** PASS` (or `**Verdict:** REVISE` or `**Verdict:** BLOCKED`)

## Required External Context
- `nodes/<id>/prompt.md`
- `nodes/<id>/worked_N.md`
- Deliverable source files for `<id>`
- `pipe3 check <id>` and `pipe3 motion <id>` text outputs
- Stills from `nodes/<id>/stills/inspect/` (keyframes, 30-frame temporal strip, 270×480 phone thumb, safe-zone overlay)
- `reports/style_frames/` locked style frame (if visual node)

> If stills or automated check outputs are missing, mark the affected checks UNVERIFIED rather than guessing.

> This is the node's only review. The pass that answers it marks the node done, with no second review, so list every fix the node needs now, most important first.

## Craft Checks (Judge Pixels, Not Clerical Trivia)
1. **Automated hygiene:** `pipe3 check` + `pipe3 motion` pass (movers/sec, stillness %, dead-void %, flicker).
2. **Mute test:** Key-word stills in sequence tell the physical story without audio or captions.
3. **Look-bar match:** Lighting, materials, depth, palette roles, and typography match the locked style frame.
4. **Full-bleed & safe zones:** World fills 100% of 1080×1920 (no dead bottom third); focal text/labels stay clear of top `<220`, bottom `>1500`, right rail `x>930 y>1080`, captions `1290–1470`.
5. **Motion weight & timing:** Springs/mechanics/camera motion have weight; key hits land on word frames; `EVENTS[]` match visual contacts.
6. **Claims & seams:** `film_rules.md` claims hold on rendered frames; entry/exit seams and `Lane` ownership match contracts.

## Verdict (write `**Verdict:** PASS`, `REVISE`, or `BLOCKED` at the top of `review_N.md`)
- **PASS:** Automated checks clean, mute test and look-bar hold, zero claim/seam defects.
- **REVISE:** Specific visual/motion/contract items `R1`, `R2`… (file/frame + expected fix + verify command). Keep items clear and omit trivial line-citation nitpicks.
- **BLOCKED:** Missing upstream input or a plan contradiction → options and a recommendation under `For the creator`.
