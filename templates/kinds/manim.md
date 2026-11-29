<!--
Kind: manim (transparent overlay or dedicated math/geometry sequence).
-->
Write `manim/{{sNN}}_{{name}}.py` (Manim CE 0.19) rendering `renders/manim/{{sNN}}.mov` (1080×1920, 30 fps, exact length `{{N}}` frames).

- **Prefer `--transparent` ProRes 4444** (`-c:v prores_ks -profile:v 4444 -pix_fmt yuva444p10le`) so Remotion composites the mathematical animation cleanly over the shared atmospheric `<Stage>`, `<StudioBackdrop>`, or `<CameraHtml>`/`<Camera>` backdrop rather than cutting to flat black.
- **Units & safe core:** `config.frame_width = 9`, `config.frame_height = 16`, keep focal elements in `x ∈ [-3.8, 3.4]`, `y ∈ [-2.5, 6.0]`.
- **Timing constants:** Derive every `run_time` / `wait` from top-level frame constants `t(f) = (f - 1) / 30` and verify exact frame count via `ffprobe -count_frames`.
- **Render & inspect:** `pipe3 check {{NODE}} && pipe3 inspect {{NODE}}`.
