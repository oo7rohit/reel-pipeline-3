# Bundled Starter Sound Effects

17 starter effects with [catalog.json](catalog.json) listing tags, duration, suggested use, source, SHA-256, and rights status.
- **12 CC0 Freesound clips (`.flac`)**: `CC0 1.0` public domain (`electric-zap`, `glass-ting`, `impact-deep`, `padlock-close`, `padlock-open`, `pop-soft`, `relay-click`, `screen-tap`, `servo-arm`, `tile-clicks`, `whoosh-deep`, `whoosh-fast`).
- **5 UI/impact WAV clips (`.wav`)**: extracted from public creator SFX packs (`click-accent`, `pop-accent`, `punch-impact`, `short-whoosh`, `swish-whoosh`) with `creator_invites_reuse; underlying_sound_license_unverified`—verify commercial clearance or swap with CC0 / `designed.py` stems before commercial distribution.

Additional SFX can be sourced into the reel's `assets/sfx/`, synthesized via `kit/audio/designed.py` (`python3 kit/audio/designed.py`), or resolved from `$REEL_SFX_DIR` / `cstack/skills/video-edit/assets/sfx/` when installed.
