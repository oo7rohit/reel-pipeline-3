<!--
Kind: blender (`sNN.blender`, human, route chat+harness).
-->
### Your role

Write `blender/shots/{{SHOT}}.py` (`build(ctx)` and `animate(ctx)`) timed in **frames** via `ctx.frame("word")` (never seconds).

### The loop
1. Write full script using scene objects and `ctx.scene_module.*` helpers.
2. Creator runs `shot {{SHOT}} check` → `shot {{SHOT}} preview` and pastes the report + `contact.png`.
3. Iterate until camera motion, DOF, lighting, and anchors look crisp (`shot {{SHOT}} render` → `RESULT: PASS`).

### Rules
- Animate camera location and `ctx.aim_of(cam)` (never Euler angles); enable camera DOF where macro focus helps.
- Keep `ANCHOR_*` points inside `x 80–940, y 240–1260`; keep bright emission ≤ `1.2`.
- Full-bleed environment and depth across `1080×1920`.

### Shot plan
{{Frames | Camera | Action | Anchors | Hand-offs}}
