"""EXAMPLE ONLY: a made-up shot that shows how a shot script uses the harness API.
Nothing here belongs to your reel; your shot is described in its shot card.

Its pretend narration: "Power runs down the cable into the device, and the core lights up."
The camera eases in on the device while energy travels the cable; the lid opens as the energy
arrives on «device», and the core lights on «core». Two label anchors are exported for the overlays.

Rules this follows (they apply to every shot):
- Only build(ctx) and animate(ctx). No render settings, frame ranges or file paths.
- Timing comes from ctx.frame("word"): the shot card lists every narration word with its frame.
- Camera moves animate the camera location and its aim, never Euler angles.
- Glow strength stays at or below about 1.2, or bright colours clip.
- Scene objects are looked up by name; shared animation goes through the scene's helpers.
"""
import bpy


def build(ctx):
    ctx.anchor("Cable_label_pt", location=(-1.4, 0, 0.3))                               # on the cable, near the device
    ctx.anchor("Core_label_pt", location=(0, 0, 0.3), parent=bpy.data.objects["Core"])   # moves with the core
    cam = ctx.camera("CAM_SHOT", lens=35, location=(4, -12, 5), target=(-0.6, 0, 0.4))
    if ctx.handoff_in["pose"]:            # this shot continues exactly from the previous one
        ctx.apply_pose(cam, ctx.handoff_in["pose"])


def animate(ctx):
    scene = ctx.scene_module               # helpers defined in the scene script
    cam = ctx.scene.camera
    aim = ctx.aim_of(cam)
    f_start = ctx.beat_start               # the narration starts
    f_device = ctx.frame("device")         # energy arrives, lid opens
    f_core = ctx.frame("core")             # the core lights up

    # camera: hold, then ease in to a close 3/4 view of the device, then drift
    ctx.key(cam, "location", f_start)
    ctx.key(aim, "location", f_start)
    ctx.key(cam, "location", f_device, (3.4, -7.2, 3.2))
    ctx.key(aim, "location", f_device, (-0.2, 0, 0.5))
    ctx.key(cam, "location", ctx.last, (3.2, -6.9, 3.1), ease="linear")

    scene.run_energy(ctx, f_start, f_device)
    scene.open_lid(ctx, 0.0, f_device - 6)
    scene.open_lid(ctx, 1.0, f_device + 12)
    scene.set_glow(ctx, "Core", 0.0, f_core - 1, ease="constant")  # off until the word
    scene.set_glow(ctx, "Core", 1.2, f_core + 8)
    ctx.log(f"energy arrives f{f_device}, core lights f{f_core}")
