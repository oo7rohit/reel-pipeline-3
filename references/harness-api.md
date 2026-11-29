# Blender Harness API (Blender 5.x)

Attached to every Blender node (`scene.blender`, `sNN.blender`). The creator runs the script locally via `$SKILL/scripts/shot`; the harness owns resolution, fps, render settings, color transform, glow, anchor export, and continuity checks.

## Script Entry Points

Never set `scene.frame_start/end`, resolution, engine, or output paths, and never call `bpy.ops.render`.

```python
import bpy

def build(ctx):      # required: objects, materials, camera, ANCHOR_ empties
    ...

def animate(ctx):    # optional: keyframes timed via ctx.frame("word")
    ...

def views(ctx):      # scene scripts only: cameras to show in `shot scene preview`
    return ["CAM_WIDE", "CAM_CLOSE"]
```

## CLI Commands (Run from Reel Folder)

```sh
shot sNN check      # fast build + anchor/safe-zone/clipping checks (seconds)
shot sNN preview    # checks + half-res key frames + contact sheet (--at N adds frame N)
shot sNN render     # full PNG sequence, ProRes .mov, anchors JSON, handoff pose/still
shot sNN open       # open built scene in Blender GUI
shot scene preview  # preview scene.py cameras
```

## `ctx` Reference

- **Attributes:** `ctx.shot`, `ctx.role` (`"scene"` / `"shot"`), `ctx.fps`, `ctx.width`, `ctx.height`, `ctx.frames`, `ctx.first`, `ctx.last`, `ctx.beat_start`, `ctx.beat_end`, `ctx.words`, `ctx.narration`, `ctx.colors`, `ctx.handoff_in` (`{pose, still}`), `ctx.store`, `ctx.scene_module`, `ctx.scene`.
- **Timing:** `ctx.frame(word, n=1)`, `ctx.seconds(s)`. Fire events on word frame or up to 3 frames early; hold new labels ≥24 frames.
- **Materials & Colors:**
  - `ctx.color(name_or_hex, alpha=1)` — linear RGBA from `style_tokens.json`
  - `ctx.material(name, color="surface", roughness=0.5, metallic=0, emission=None, strength=0, alpha=1)`
  - `ctx.emission_material(name, color, strength=1.0)` — keep bright emissions ≤ `1.2` so bloom doesn't clip hues
  - `ctx.strength_socket(material)`, `ctx.assign(obj, material)`
- **Objects & Anchors:** `ctx.link(obj)`, `ctx.empty(name, location, parent=None)`, `ctx.anchor(name, location, parent=None)` (exports 2D pixel coords `[x, y, visible]` to `sNN_anchors.json`).
- **Camera & Motion:**
  - `ctx.camera(name, lens=35, location=(0,-10,2), target=None)`, `ctx.aim(obj, target)`, `ctx.aim_of(cam)`
  - Always animate camera **location** and **aim** (`ctx.aim_of(cam)`), never Euler angles.
  - `ctx.key(target, data_path, frame, value=None, index=-1, ease="inout")` (`ease`: `"inout"`, `"out"`, `"in"`, `"linear"`, `"constant"`, `"bezier"`).
  - `ctx.keys(...)`, `ctx.hide(obj, frame, hidden=True)`, `ctx.fcurves(id)` (Blender 5 layered-action safe), `ctx.pose(cam)`, `ctx.apply_pose(cam, pose, frame=None)`, `ctx.log(msg)`.

## Visual Bar for Blender Shots

- **Blender earns its cost only when it beats code 3D:** intricate multi-part hardware, realistic materials (`AgX` view transform + `raytracing: true` in EEVEE Next or Cycles), physical bevels, surface roughness noise, and real depth of field (`cam.data.dof.use_dof = True`).
- **Full-bleed environment:** Ground planes, subtle haze/world lighting, and framing must fill `1080×1920` cleanly while keeping `ANCHOR_*` points and focal silhouettes inside the UI-safe core (`x 80–940, y 240–1260`).
- **No static plates:** Keep camera, internal parts, or lighting evolving throughout every beat—never freeze on a wide shot while the narrator talks.
