# Lessons: what the reels that worked have in common

Reset 2026-12-17. Only two reels have performed well, so only they count as evidence:

| Reel | Posted | Views | Reach | Likes | Comments | Shares | Saves | Avg watch | Length | Look | Production |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **Broken Glass** | 2026-12-16 | **231,933** | 153,248 | 18,847 | 399 | **11,841** (5.1% of views) | 1,373 | 40.2 s (52%) | 76.8 s | `realistic-3d`: one warm dark studio, a real-looking glass | `productions/broken_glass/` |
| **Absolute Hot** | 2026-12-04 | **55,737** | 39,068 | 2,169 | 23 | 88 | 260 | 48.6 s (47%) | 103 s | `luminous-3d` variant, 2D in Remotion: one luminous dark world | `productions/absolute_hot/` |

The other 17 reels: 196–6,126 views, 0–65 shares, average watch 12–39 s. Numbers from the Instagram API on 2026-12-17 (`analytics/ig_latest.csv`; refresh with `python3 analytics/ig_stats.py`, which reads the token from Keychain).

What the numbers add: **Broken Glass spread by shares** (11,841 shares, more than half its likes); Absolute Hot spread without them (88 shares) and held viewers longest in seconds. So there are two routes so far: a reel people send to someone (Broken Glass's ending is personal: "But her coming back? Zero."), and a reel people watch through (Absolute Hot's climb).

These are traits the two share, read from their scripts and plans. With two reels and one day of numbers, they are **patterns to start from, not proven causes**. Test them, and when a new reel performs well or badly, update this file with `learn`.

## 1. Topic and hook

1. **An everyday object plus a question people half-know.** A steel coin and "nothing is colder than −273°C"; a broken glass and "it can't unbreak". The viewer already knows half of it; the reel gives the other half.
2. **The first line states a surprising true thing plainly.** "Physics never banned a broken glass from fixing itself." / "Is there an absolute hot?" No setup, no scenery, no sourcing.
3. **Frame 0 is the hero object already moving, and the hook words build on it.** Shards flying back into the glass; a frosted coin in a cold world. The hook line builds word by word from frame 0, with the key words in the accent colour.

## 2. Structure

4. **One object carries the whole reel.** The coin is heated through every stage; the glass breaks, is sealed, becomes the pixel cup and returns as atoms. The viewer follows one thing, not a list of facts.
5. **A plain question re-hooks the middle, then the answer is something real.** "Sounds theoretical, right? Humans actually built it." (CERN, ~46 s) and "It should stay broken forever, right?", answered by a real computed scramble that snaps back at move 25 (~29–45 s). The answer is shown, not described.
6. **The proof is real, not a drawing of a claim.** The cat map is the actual 101×101 computation, every frame; the temperature ladder is one gauge climbing through real figures. Each gives one screenshot moment (the cup snapping back; the gauge hitting the ceiling).
7. **The ending calls back to the hook in its own words, with a human twist.** "Physics never banned it… But her coming back? Zero." / "…which makes minus 273 feel pretty cozy." In Broken Glass the twist turned physics into something about a person, and that reel was shared 11,841 times: aim for a last line someone would send to a friend. The last frame can loop to frame 0.
8. **No recap before the end.** Neither reel summarises mid-way; they go from payoff to callback.
9. **Length was not the limit.** Absolute Hot ran 103 s. Flag anything over 90 s to the creator, but do not cut good material only for length.

## 3. Picture

10. **One locked look, one continuous world, few acts.** 4 acts (Broken Glass) and 8 acts (Absolute Hot), each in one world with continuous seams. No cuts back to blank slides.
11. **Colour has one meaning.** Amber is energy in Broken Glass; the accent's hue is the temperature in Absolute Hot. The eye knows what to follow.
12. **A persistent anchor where the story is a climb.** Absolute Hot's left-edge heat gauge made every jump read as one climb.
13. **The creator's own touch.** The channel character on the rhetorical question and the punchline (Absolute Hot); the creator's pencil drawing for the last line (Broken Glass).

## 4. Process that produced them

14. **Style frames locked on pixels before planning** (both).
15. **Every scene approved by the creator as a rendered frame before it was built** (Broken Glass, `planning.md` §2a). Builders matched the approved frame; nothing was redesigned after approval.
16. **Claims fixed before the build.** Each reel's `film_rules.md` lists exactly which figures may appear on screen and how they are spelled; the fact-check changed a scene (the glass must break *inside* the sealed box) before it was built.
17. **Reference mechanics copied literally** (`creator-references.md`, written after Absolute Hot).
