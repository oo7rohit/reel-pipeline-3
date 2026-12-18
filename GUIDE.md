# Making a reel with reel-pipeline-3

`reel-pipeline-3` upgrades the hybrid node workflow of v2 with the visual directing, style-locking, physics-driven motion kit, and event-synced sound used by top code-animation creators (`@speedy_devv` and `@charles.zhengg`).

## Setup (one-time)

1. Put `pipe3` and `rp3` on your `PATH` (in `~/.zshrc`):
   ```sh
   export PATH="$HOME/.gemini/config/skills/reel-pipeline-3/bin:$PATH"
   # or if running directly from the repo checkout:
   export PATH="/Users/rohitagrawal/projects/social_videos/skills/reel-pipeline-3/bin:$PATH"
   ```
   `pipe3` builds its Python `.venv` automatically on first run (or run `scripts/setup.sh`).
2. Optional fresh reviewer agent: link `agents/reel-reviewer.md` into your agent directory.
3. Asset library (once, for reuse across reels): `python3 ~/.claude/skills/asset-library/scripts/library.py init <folder>`, then put ``Root: `<folder>` `` in `~/.asset-library/profile.md`. Without it, fetching CC0 assets still works, but nothing is shared between reels.

## Optional: the channel character

Add "with the character" to your request at any stage (`start`, `discover`, `plan`, or `revise`). Without it, the pipeline never uses it.

- `discover` proposes up to 3 short moments with the reason for each, and you approve them.
- The character comes from `characters/mascot/`; edit it there. Each reel takes its own copy.
- Rules, budget and code: `references/character.md`.

## End-to-end flow

1. **Start** — `/reel-pipeline-3 start productions/<slug>, script at <path>, voiceover at <path>`
   Sets up the reel, extracts word-exact timestamps (`beats.json`) via Whisper, checks runtime against 90 s, and flags opening-hook pacing risks.
2. **Discover** — `/reel-pipeline-3 discover`
   Runs an unconstrained picture brainstorm + clarity/surprise/spectacle picker so every beat gets an inventive visual metaphor instead of a literal diagram, and recommends 2–3 style packs.
3. **Style** — `/reel-pipeline-3 style`
   Scaffolds `remotion/` + `kit/` and renders actual `1080×1920` style frames of the hero beat (plus 270×480 phone previews) so you lock the visual bar on real pixels before building the reel.
4. **Plan** — `/reel-pipeline-3 plan`
   **Plan A first:** every scene gets one real proof frame on a numbered board and you approve / change / drop / re-concept each one before anything is built. **Plan B** (after all scenes are approved) writes the graph and prompts.
   Groups beats into cohesive **Acts** sharing `setup.world` (atmospheric stage, lighting, camera spine), generates `PLAN.md`, `graph.yaml`, `film_rules.md`, `interfaces.md`, and self-contained `nodes/<id>/prompt.md` files, then stops.
   **Reuse and real assets:** for each set piece, plan checks `pipe3 lib search` (earlier reels' components) and `pipe3 assets search` (CC0 models, HDRIs, scanned surfaces from Poly Haven and ambientCG) before anything is built from scratch. Downloads are listed with `--dry-run` and you are asked first. Details: `references/assets-and-reuse.md`.
5. **Work & Pack** — Build nodes in Claude Code (`/reel-pipeline-3 work <id>`) or pack for an external chat (`rp3 pack <id>` → `rp3 apply <id> reply.md --write`).
   - Hero 3D scenes, `setup.world`, dense Remotion motion, and `assembly` work best in Claude Code because visual quality comes from rendering stills and iterating.
   - Isolated utilities, dataviz, or Manim insets can run cleanly in external chats.
6. **Inspect** — Run `pipe3 inspect <id>` anytime to extract key-word frames, a 30-frame temporal strip, safe-zone overlays, and flicker scans in one command.
7. **Review** — `/reel-pipeline-3 review <id>` (in a fresh session or `reel-reviewer`)
   Focuses on mute-test comprehension, visual density, look-bar match, and motion weight. Each node gets **one review**; the fix pass that answers it (`/reel-pipeline-3 work <id>`) marks the node done.
   Later tweaks: ask for them directly in any session (`/reel-pipeline-3 work <id>` plus what to change). They land as the next `worked_N.md` and the node stays done.
8. **Assembly & Mix** — Renders `Master`, binds SFX automatically to every act's exported `EVENTS[]` via `pipe3 mix` (`mix_audio.py`, which also writes separate music-bed and SFX stems beside the master for hand editing), runs QA, exports `-14 LUFS` H.264 for Instagram Reels, and records which library components and assets the cut used (`pipe3 lib record`).
9. **Learn** — `/reel-pipeline-3 learn` captures analytics and production lessons into `references/lessons.md`, and registers the reel's reusable components (`pipe3 lib register`) so the next reel can start from them.
