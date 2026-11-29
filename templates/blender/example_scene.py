"""EXAMPLE ONLY: a made-up scene that shows how a scene script uses the harness API.
Nothing here belongs to your reel; your scene is described in the kit and the scene card.

A scene script builds the world every shot starts from: objects at real scale (metres, Z up),
materials from the style colour names, and stable object names that shot scripts look up. It can
also define helper functions that every shot calls (ctx.scene_module.<helper>), so shared things
animate the same way everywhere. It never sets render settings, frame ranges or output paths.

Run it alone with:  shot scene preview   (one still per camera returned by views()).
"""
import math

import bpy


def box(ctx, name, size, location, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    ctx.assign(ob, material)
    return ob


def tube(ctx, name, points, radius, material):
    """A cable as a bevelled curve. Animating bevel_factor_end makes a lit band travel along it."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 3
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1.0)
    ob = bpy.data.objects.new(name, cu)
    ctx.link(ob)
    cu.materials.append(material)
    return ob


def build(ctx):
    surface = ctx.material("Housing", "surface", roughness=0.55)
    dim = ctx.material("CableDim", "line", roughness=0.4)
    energy = ctx.emission_material("Energy", "accent", strength=1.0)  # bright colours clip above ~1.3
    core = ctx.material("Core", "line", roughness=0.4, emission="accent", strength=0.0)

    box(ctx, "Ground", (40, 40, 0.1), (0, 0, -0.05), ctx.material("Ground", "bg", roughness=1.0))
    device = box(ctx, "Device", (1.6, 1.2, 1.0), (0, 0, 0.5), ctx.material("DeviceBody", "surface", alpha=0.5))
    box(ctx, "Core", (0.6, 0.5, 0.5), (0, 0, 0.55), core)

    # the lid hinges on its back edge: a pivot empty at the hinge, the lid parented to it
    hinge = ctx.empty("Lid_Hinge", (0, 0.6, 1.0))
    lid = box(ctx, "Lid", (1.6, 1.2, 0.08), (0, -0.6, 0.04), surface)
    lid.parent = hinge

    path = [(-8, 0, 0.15), (-3, 0, 0.15), (-0.8, 0, 0.4)]
    tube(ctx, "Cable", path, 0.05, dim)
    lit = tube(ctx, "CablePulse", path, 0.07, energy)
    lit.data.bevel_factor_end = 0.0  # 0 = dark, 1 = lit all the way to the device

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (0.9, 0.2, 0.6)
    ctx.link(sun)

    ctx.camera("CAM_WIDE", lens=35, location=(6, -9, 4), target=device)


def views(ctx):
    """Cameras for the scene preview: proof that names, scale and look are right."""
    return ["CAM_WIDE"]


# ---------------------------------------------------------------- helpers shots call
def run_energy(ctx, start, end):
    """The lit band travels the cable from `start` to `end` (frames), at constant speed."""
    cu = bpy.data.objects["CablePulse"].data
    ctx.key(cu, "bevel_factor_end", start, 0.0, ease="linear")
    ctx.key(cu, "bevel_factor_end", end, 1.0)


def set_glow(ctx, material, strength, frame, ease="out"):
    """Key a material's glow (strength 0 to about 1.2)."""
    ctx.key(ctx.strength_socket(bpy.data.materials[material]), "default_value", frame, strength, ease=ease)


def open_lid(ctx, amount, frame, ease="inout"):
    """Key the lid: 0 closed, 1 open (110 degrees)."""
    hinge = bpy.data.objects["Lid_Hinge"]
    ctx.key(hinge, "rotation_euler", frame, (math.radians(-110) * amount, 0, 0), ease=ease)
