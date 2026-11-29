# review_{{N}}: `{{NODE}}` (of worked_{{N}})

**Verdict:** {{PASS / REVISE / BLOCKED}}
**Reviewed in:** {{Claude Code (fresh / reel-reviewer) / external chat}} · **Date:** {{YYYY-MM-DD}}
**Evidence inspected:** {{pipe3 check, pipe3 inspect stills, pipe3 motion report, style frame comparison}}

## Prior items (from review_{{N-1}})
| Item | Resolved in pixels/code? | Notes |
|---|---|---|
| {{first review: none}} | | |

## Automated Hygiene
| Check | Result | Summary |
|---|---|---|
| `pipe3 check {{NODE}}` | {{PASS/FAIL/UNVERIFIED}} | {{…}} |
| `pipe3 motion {{NODE}}` | {{PASS/FAIL/UNVERIFIED/N/A}} | {{movers/sec, still %, dead-void %, flicker}} |
| Typecheck / Lane | {{PASS/FAIL/UNVERIFIED}} | {{…}} |

## Craft & Visual Review
| Check | Verdict | Visual Evidence (Frame / Observation) |
|---|---|---|
| Mute test | {{PASS/REVISE}} | {{…}} |
| Look-bar vs style frame | {{PASS/REVISE}} | {{…}} |
| Full-bleed & safe core | {{PASS/REVISE}} | {{…}} |
| Motion density & weight | {{PASS/REVISE}} | {{…}} |
| Timing & `EVENTS[]` sync | {{PASS/REVISE}} | {{…}} |
| Claims & seams | {{PASS/REVISE}} | {{…}} |

## Revision items
1. **R1: {{short title}}.** {{Visual/motion/contract defect, where (frame/file), expected fix, how to verify.}}

## Keep
- {{what already works well and must not regress}}

## For the creator
- {{escalations after 2 rounds or creator-only decisions; or "none"}}
