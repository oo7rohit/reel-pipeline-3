"""reel-pipeline Blender harness: runs a chat-written shot script and owns everything around it.

The shot script only defines what is in the scene and how it moves:

    def build(ctx):    ...   # objects, materials, camera, ANCHOR_ empties
    def animate(ctx):  ...   # keyframes, timed with ctx.frame("word")

The harness sets the frame range, size, fps, colour management, engine and glow; renders; exports
the label anchors and hand-off poses/stills; encodes the .mov; makes a contact sheet; and prints
a PASS/FAIL report written to be pasted back into the chat. The API is documented in
references/harness-api.md (part of the Blender kit).

Run (from the reel folder, through the wrapper):   shot sNN preview   (NN = the step number)
Or directly:
    Blender -b --factory-startup -P harness.py -- /abs/reel/blender/shots/sNN.json --preview

Modes:   --check     build + checks, no render
         --preview   build + checks + key frames at reduced size + contact sheet (default)
         --render    the final render: PNG sequence, .mov, anchors, hand-off files
         --open      (without -b) build the shot in the Blender window to scrub it
Options: --frames A-B  render only these frames (render mode; not a final delivery)
         --scale N     preview size in percent (default 50)
         --at N        also preview frame N (repeatable)
"""
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
import warnings

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ANCHOR_PREFIX = "ANCHOR_"
HARNESS_GLOW = "HARNESS_GLOW"
EASES = {
    "linear": ("LINEAR", None),
    "constant": ("CONSTANT", None),
    "in": ("CUBIC", "EASE_IN"),
    "out": ("CUBIC", "EASE_OUT"),
    "inout": ("CUBIC", "EASE_IN_OUT"),
    "bezier": ("BEZIER", None),
}


class HarnessError(Exception):
    """A mistake in how the shot script uses the harness (shown without a long traceback)."""


# ----------------------------------------------------------------------------------------- report
class Report:
    def __init__(self, cfg, mode):
        self.cfg, self.mode = cfg, mode
        self.lines = []
        self.outputs = []
        self.t0 = time.time()

    def add(self, level, msg):
        self.lines.append((level, msg))
        print(f"[harness] {level:5} {msg}", flush=True)

    def ok(self, msg):
        self.add("PASS", msg)

    def warn(self, msg):
        self.add("WARN", msg)

    def fail(self, msg):
        self.add("FAIL", msg)

    def info(self, msg):
        self.add("INFO", msg)

    def error(self, msg):
        self.add("ERROR", msg)

    @property
    def result(self):
        levels = [x[0] for x in self.lines]
        if "ERROR" in levels:
            return "ERROR"
        if "FAIL" in levels:
            return "FAIL"
        return "PASS"

    def block(self):
        c = self.cfg
        n_warn = sum(1 for x in self.lines if x[0] == "WARN")
        n_fail = sum(1 for x in self.lines if x[0] in ("FAIL", "ERROR"))
        head = [
            "================ PASTE FROM HERE ================",
            f"reel-pipeline-3 harness · shot {c['shot']} ({c['role']}) · mode {self.mode} · Blender {bpy.app.version_string}",
            f"script: {c['script']} (sha {script_sha(c)})",
        ]
        if c["role"] == "shot":
            bf = c.get("beat_frames") or {}
            head.append(f"frames 1–{c['frames']} @ {c['fps']} fps, {c['size'][0]}x{c['size'][1]}"
                        + (f" · narration from f{bf.get('start')} to f{bf.get('end')}" if bf else ""))
        body = [f"{lvl:5} {msg}" for lvl, msg in self.lines]
        tail = [f"RESULT: {self.result} ({n_fail} failing, {n_warn} warning{'s' if n_warn != 1 else ''}) "
                f"in {time.time() - self.t0:.0f}s"]
        if self.outputs:
            tail.append("outputs: " + ", ".join(self.outputs))
        tail.append("================= PASTE TO HERE =================")
        return "\n".join(head + body + tail)

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            json.dump({"shot": self.cfg["shot"], "mode": self.mode, "result": self.result,
                       "blender": bpy.app.version_string, "script_sha": script_sha(self.cfg),
                       "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "lines": self.lines,
                       "outputs": self.outputs}, fh, indent=2)


def script_sha(cfg):
    p = reel_path(cfg, cfg["script"])
    if not os.path.exists(p):
        return "missing"
    with open(p, "rb") as fh:
        return hashlib.sha1(fh.read()).hexdigest()[:8]


def reel_path(cfg, rel):
    if rel is None:
        return None
    rel = os.path.expanduser(str(rel))
    return rel if os.path.isabs(rel) else os.path.join(cfg["reel_dir"], rel)


# ------------------------------------------------------------------------------------- colour
def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(c):
    c = min(max(c, 0.0), 1.0)
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _hex(col, strength):
    """The colour an emission shows on screen (Standard view): channels clip at 1."""
    return "#" + "".join(f"{round(_srgb(col[i] * strength) * 255):02X}" for i in range(3))


def _norm_word(w):
    return re.sub(r"[^\w]", "", str(w).lower())


# --------------------------------------------------------------------------------- the ctx API
class Ctx:
    """What a shot script receives. Documented in references/harness-api.md."""

    def __init__(self, cfg, report):
        self.cfg = cfg
        self._report = report
        self.shot = cfg["shot"]
        self.role = cfg["role"]
        self.fps = cfg["fps"]
        self.width, self.height = cfg["size"]
        self.size = (self.width, self.height)
        self.frames = int(cfg["frames"])
        self.first, self.last = 1, self.frames
        bf = cfg.get("beat_frames") or {}
        self.beat_start = int(bf.get("start", 1))
        self.beat_end = int(bf.get("end", self.frames))
        self.words = [(w["w"], w["frame"]) for w in cfg.get("words", [])]
        self.narration = cfg.get("narration", "")
        self.colors = dict(cfg.get("colors") or {})
        self.store = {}  # shared between the scene script and the shot script
        hi = cfg.get("handoff_in") or {}
        pose = None
        if hi.get("pose") and os.path.exists(reel_path(cfg, hi["pose"])):
            with open(reel_path(cfg, hi["pose"])) as fh:
                pose = json.load(fh)
        elif hi.get("pose"):
            report.warn(f"hand-off pose {hi['pose']} does not exist yet (the previous shot writes it)")
        self.handoff_in = {"pose": pose, "still": reel_path(cfg, hi.get("still")) if hi.get("still") else None}

    # ------------------------------------------------------------ basics
    @property
    def scene(self):
        return bpy.context.scene

    @property
    def scene_module(self):
        """The scene script as a module, so shots can call helpers it defines
        (e.g. ctx.scene_module.set_glow(ctx, "Core", 1.0, frame))."""
        mod = self.store.get("_scene_module")
        if mod is None:
            raise HarnessError("this shot has no scene script (blender_defaults.scene_script)")
        return mod

    def path(self, rel):
        """Absolute path of a file inside the reel folder."""
        return reel_path(self.cfg, rel)

    def log(self, msg):
        """A line in the harness report (use it to explain choices or print measurements)."""
        self._report.info(str(msg))

    def seconds(self, s):
        """Number of frames in s seconds."""
        return int(math.floor(s * self.fps + 0.5))

    def frame(self, word, n=1):
        """Scene frame where a narration word (or phrase) starts; n picks the nth occurrence.
        Case and punctuation are ignored ('1,000' == '1000'). Also: 'start', 'end',
        'beat_start', 'beat_end'."""
        special = {"start": self.first, "first": self.first, "end": self.last, "last": self.last,
                   "beat_start": self.beat_start, "beat_end": self.beat_end}
        if str(word) in special:
            return special[str(word)]
        target = [_norm_word(x) for x in str(word).split()]
        seq = self.cfg.get("words", [])
        hits = []
        for i in range(len(seq)):
            ok = True
            for j, t in enumerate(target):
                if i + j >= len(seq):
                    ok = False
                    break
                w = seq[i + j]
                if t not in (_norm_word(w["w"]), _norm_word(w.get("spoken", ""))):
                    ok = False
                    break
            if ok:
                hits.append(seq[i]["frame"])
        if len(hits) < n:
            listing = ", ".join(f"{w}({f})" for w, f in self.words) or "(this shot has no narration)"
            raise HarnessError(f"ctx.frame({word!r}{', ' + str(n) if n != 1 else ''}): not in this shot's narration. "
                               f"Words and frames: {listing}")
        return hits[n - 1]

    def color(self, name_or_hex, alpha=1.0):
        """Linear RGBA for a style colour name ('accent', 'bg', ...) or '#RRGGBB'. Use for materials."""
        hx = self.colors.get(name_or_hex, name_or_hex)
        if not (isinstance(hx, str) and re.fullmatch(r"#?[0-9a-fA-F]{6}", hx)):
            raise HarnessError(f"ctx.color({name_or_hex!r}): unknown colour. Style colours: {', '.join(self.colors)}")
        hx = hx.lstrip("#")
        return tuple(_lin(int(hx[i:i + 2], 16)) for i in (0, 2, 4)) + (float(alpha),)

    # ------------------------------------------------------------ materials
    def material(self, name, color="surface", roughness=0.5, metallic=0.0, emission=None, strength=0.0, alpha=1.0):
        """A Principled BSDF material (created, or reset if it exists). emission: a colour name or hex;
        strength: emission strength. Bright colours clip above about 1.0-1.3 (amber turns yellow);
        the glow comes from the harness bloom, not from high strength."""
        m = _new_material(name)
        nt = m.node_tree
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.name = "Principled BSDF"
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Base Color"].default_value = self.color(color)
        bsdf.inputs["Roughness"].default_value = float(roughness)
        bsdf.inputs["Metallic"].default_value = float(metallic)
        if emission is not None:
            bsdf.inputs["Emission Color"].default_value = self.color(emission)
            bsdf.inputs["Emission Strength"].default_value = float(strength)
        if alpha < 1.0:
            bsdf.inputs["Alpha"].default_value = float(alpha)
            if hasattr(m, "surface_render_method"):
                m.surface_render_method = "BLENDED"
            elif hasattr(m, "blend_method"):
                m.blend_method = "BLEND"
        return m

    def emission_material(self, name, color, strength=1.0):
        """A pure emission (glowing, unlit) material, e.g. for energy pulses, wires and sparks."""
        m = _new_material(name)
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "Emission"
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        em.inputs["Color"].default_value = self.color(color)
        em.inputs["Strength"].default_value = float(strength)
        return m

    def strength_socket(self, material):
        """The socket to keyframe for a material's glow: ctx.key(ctx.strength_socket(m), 'default_value', f, 2.0)."""
        nt = material.node_tree
        for n in nt.nodes:
            if n.type == "EMISSION":
                return n.inputs["Strength"]
        for n in nt.nodes:
            if n.type == "BSDF_PRINCIPLED":
                return n.inputs["Emission Strength"]
        raise HarnessError(f"material {material.name} has no emission")

    def assign(self, obj, material):
        """Give an object one material (replacing its slots)."""
        obj.data.materials.clear()
        obj.data.materials.append(material)
        return obj

    # ------------------------------------------------------------ objects
    def link(self, obj):
        if obj.name not in self.scene.collection.all_objects:
            self.scene.collection.objects.link(obj)
        return obj

    def empty(self, name, location=(0, 0, 0), parent=None, size=0.2):
        ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
        ob.empty_display_type = "SPHERE"
        ob.empty_display_size = size
        self.link(ob)
        if parent is not None:
            ob.parent = parent
        ob.location = Vector(location)
        return ob

    def anchor(self, name, location=(0, 0, 0), parent=None):
        """A label point. Creates the empty ANCHOR_<name>; its projected pixel position on every
        frame goes to the anchors file that the label overlays read. With parent, location is
        relative to the parent and the anchor moves with it."""
        return self.empty(ANCHOR_PREFIX + name, location, parent, size=0.12)

    def camera(self, name="CAM", lens=35.0, location=(0, -10, 2), target=None):
        """A camera, made the active one. Vertical sensor 24 mm, so `lens` sets the vertical field
        of view. target (object or (x, y, z)) adds a Track To aim: animate the camera location and
        the aim (ctx.aim_of(cam)), never Euler angles, for smooth camera moves."""
        data = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
        data.lens = float(lens)
        data.sensor_fit = "VERTICAL"
        data.sensor_height = 24.0
        data.clip_start, data.clip_end = 0.05, 2000.0
        cam = bpy.data.objects.get(name) or bpy.data.objects.new(name, data)
        cam.data = data
        self.link(cam)
        cam.location = Vector(location)
        self.scene.camera = cam
        if target is not None:
            self.aim(cam, target)
        return cam

    def aim(self, obj, target):
        """Point obj at target (an object or a location) with a Track To constraint. Returns the aim object."""
        if not hasattr(target, "matrix_world"):
            target = self.empty(f"{obj.name}_AIM", target, size=0.3)
        con = obj.constraints.get("AIM") or obj.constraints.new("TRACK_TO")
        con.name = "AIM"
        con.target = target
        con.track_axis = "TRACK_NEGATIVE_Z"
        con.up_axis = "UP_Y"
        return target

    def aim_of(self, obj):
        con = obj.constraints.get("AIM")
        if con is None or con.target is None:
            raise HarnessError(f"{obj.name} has no aim; create it with ctx.camera(..., target=...) or ctx.aim()")
        return con.target

    def hide(self, obj, frame, hidden=True):
        """Show/hide an object from a frame on (keyed, no fade)."""
        obj.hide_render = hidden
        obj.hide_viewport = hidden
        obj.keyframe_insert("hide_render", frame=frame)
        obj.keyframe_insert("hide_viewport", frame=frame)
        self.set_ease(obj, "hide_render", frame, "constant")
        self.set_ease(obj, "hide_viewport", frame, "constant")

    # ------------------------------------------------------------ keyframes
    def key(self, target, data_path, frame, value=None, index=-1, ease="inout"):
        """Set (optionally) and keyframe a property. target: an object, object data, material socket...
        ease is for the motion that LEAVES this key: 'inout' (default, camera moves), 'out'
        (entrances), 'in', 'linear', 'constant' (a hard switch), 'bezier'."""
        if ease not in EASES:
            raise HarnessError(f"ease must be one of {', '.join(EASES)}")
        if value is not None:
            _set_value(target, data_path, value, index)
        try:
            target.keyframe_insert(data_path, index=index, frame=frame)
        except (TypeError, RuntimeError) as e:
            raise HarnessError(f"cannot keyframe {data_path!r} on {getattr(target, 'name', target)}: {e}")
        self.set_ease(target, data_path, frame, ease, index)

    def keys(self, target, data_path, points, index=-1, ease="inout"):
        """Several keys at once: points = [(frame, value), ...]."""
        for f, v in points:
            self.key(target, data_path, f, v, index, ease)

    def set_ease(self, target, data_path, frame, ease, index=-1):
        interp, easing = EASES[ease]
        full = target.path_from_id(data_path) if hasattr(target, "path_from_id") else data_path
        for fc in self.fcurves(target.id_data):
            if fc.data_path != full or (index >= 0 and fc.array_index != index):
                continue
            for kp in fc.keyframe_points:
                if abs(kp.co.x - frame) < 0.5:
                    kp.interpolation = interp
                    if easing:
                        kp.easing = easing

    def fcurves(self, idb):
        """All F-curves animating an ID (object, camera data, node tree ...). Works with the
        layered actions of Blender 4.4+/5.x (action.fcurves no longer exists there)."""
        ad = getattr(idb, "animation_data", None)
        if not ad or not ad.action:
            return []
        act = ad.action
        if hasattr(act, "layers") and len(act.layers):
            slot = getattr(ad, "action_slot", None)
            out = []
            for layer in act.layers:
                for strip in layer.strips:
                    if slot is not None and hasattr(strip, "channelbag"):
                        cb = strip.channelbag(slot)
                        if cb is not None:
                            out.extend(cb.fcurves)
                    elif hasattr(strip, "channelbags"):
                        for cb in strip.channelbags:
                            out.extend(cb.fcurves)
            return out
        return list(getattr(act, "fcurves", []))

    # ------------------------------------------------------------ camera poses (hand-offs)
    def pose(self, cam=None):
        """The camera's evaluated pose as a dict (what hand-offs save)."""
        cam = cam or self.scene.camera
        dg = bpy.context.evaluated_depsgraph_get()
        ev = cam.evaluated_get(dg)
        mw = ev.matrix_world
        d = cam.data
        out = {"location": list(mw.translation), "matrix_world": [list(r) for r in mw],
               "lens": d.lens, "sensor_fit": d.sensor_fit, "sensor_height": d.sensor_height,
               "sensor_width": d.sensor_width, "shift_x": d.shift_x, "shift_y": d.shift_y}
        con = cam.constraints.get("AIM")
        if con is not None and con.target is not None:
            out["aim"] = list(con.target.evaluated_get(dg).matrix_world.translation)
        return out

    def apply_pose(self, cam, pose, frame=None):
        """Put a camera exactly in a saved pose (e.g. ctx.handoff_in['pose']); keyed at frame if given.
        If the camera has an aim and the pose has one, the aim moves too."""
        from mathutils import Matrix
        d = cam.data
        d.lens = pose["lens"]
        d.sensor_fit = pose.get("sensor_fit", d.sensor_fit)
        d.sensor_height = pose.get("sensor_height", d.sensor_height)
        d.sensor_width = pose.get("sensor_width", d.sensor_width)
        d.shift_x, d.shift_y = pose.get("shift_x", 0.0), pose.get("shift_y", 0.0)
        con = cam.constraints.get("AIM")
        if con is not None and con.target is not None and "aim" in pose:
            cam.location = Vector(pose["location"])
            con.target.location = Vector(pose["aim"])
            if frame is not None:
                self.key(con.target, "location", frame)
        else:
            cam.matrix_world = Matrix(pose["matrix_world"])
            if frame is not None:
                self.key(cam, "rotation_euler", frame)
        if frame is not None:
            self.key(cam, "location", frame)
            for p in ("lens", "shift_x", "shift_y"):
                self.key(d, p, frame)


def _new_material(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if m.node_tree is None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            m.use_nodes = True
    return m


def _set_value(target, data_path, value, index):
    if data_path.startswith('["') and data_path.endswith('"]'):
        target[data_path[2:-2]] = value
    elif index is not None and index >= 0:
        getattr(target, data_path)[index] = value
    else:
        setattr(target, data_path, value)


# ------------------------------------------------------------------------------------ scene setup
def clear_scene():
    sc = bpy.context.scene
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in list(sc.collection.children):
        sc.collection.children.unlink(coll)
    sc.world = None
    for w in list(bpy.data.worlds):
        bpy.data.worlds.remove(w)
    try:
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    except TypeError:
        bpy.data.orphans_purge()
    sc.frame_set(1)


def engine_id(name):
    ids = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    want = {"eevee": ["BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"], "cycles": ["CYCLES"],
            "workbench": ["BLENDER_WORKBENCH"]}.get(name, [name])
    for w in want:
        if w in ids:
            return w
    raise HarnessError(f"render engine {name!r} not available here (have {ids})")


def apply_render_settings(cfg, report, mode, scale):
    sc = bpy.context.scene
    r = sc.render
    rc = cfg["render"]
    r.engine = engine_id(rc.get("engine", "eevee"))
    r.resolution_x, r.resolution_y = cfg["size"]
    r.resolution_percentage = 100 if mode == "render" else int(scale)
    r.fps, r.fps_base = int(cfg["fps"]), 1.0
    sc.frame_start, sc.frame_end = 1, int(cfg["frames"])
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA" if rc.get("alpha") else "RGB"
    r.image_settings.color_depth = "8"
    r.film_transparent = bool(rc.get("alpha"))
    r.use_motion_blur = bool(rc.get("motion_blur"))
    vs = sc.view_settings
    try:
        vs.view_transform = rc.get("view_transform", "Standard")
        vs.look = "None"
    except TypeError as e:
        report.warn(f"view transform: {e}")
    vs.exposure, vs.gamma = 0.0, 1.0
    if r.engine.startswith("BLENDER_EEVEE"):
        ev = sc.eevee
        ev.taa_render_samples = int(rc.get("samples", 16))
        for attr, val in (("use_shadows", rc.get("shadows", False)), ("use_raytracing", rc.get("raytracing", False))):
            if hasattr(ev, attr):
                setattr(ev, attr, bool(val))
    elif r.engine == "CYCLES":
        sc.cycles.samples = int(rc.get("samples", 64))
    if sc.world is None:
        w = bpy.data.worlds.new("World")
        sc.world = w
        if w.node_tree is None:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)
                w.use_nodes = True
        bg = w.node_tree.nodes.get("Background") if w.node_tree else None
        if bg is not None and "bg" in cfg.get("colors", {}):
            hx = cfg["colors"]["bg"].lstrip("#")
            bg.inputs["Color"].default_value = tuple(_lin(int(hx[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)
    setup_glow(sc, rc.get("glow"), report)
    for attr in [a for a in dir(r) if a.startswith("use_stamp")]:
        try:
            setattr(r, attr, False)
        except (AttributeError, TypeError):
            pass


def setup_glow(sc, glow, report):
    """Bloom on the rendered image (the style's glow). Skipped if the scene built its own compositor."""
    if not glow:
        return
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        _setup_glow(sc, glow, report)


def _setup_glow(sc, glow, report):
    if hasattr(sc, "compositing_node_group"):  # Blender 5.x
        cur = sc.compositing_node_group
        if cur is not None and cur.name != HARNESS_GLOW:
            report.info(f"the scene has its own compositor ({cur.name}); harness glow skipped")
            return
        ng = bpy.data.node_groups.get(HARNESS_GLOW) or bpy.data.node_groups.new(HARNESS_GLOW, "CompositorNodeTree")
        ng.nodes.clear()
        if not any(i.name == "Image" and i.in_out == "OUTPUT" for i in ng.interface.items_tree):
            ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        _glare(gl, glow)
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], out.inputs["Image"])
        sc.compositing_node_group = ng
    else:  # Blender 4.x
        sc.use_nodes = True
        nt = sc.node_tree
        nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers")
        gl = nt.nodes.new("CompositorNodeGlare")
        comp = nt.nodes.new("CompositorNodeComposite")
        _glare(gl, glow)
        nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
        nt.links.new(gl.outputs["Image"], comp.inputs["Image"])
    sc.render.use_compositing = True


def _glare(gl, glow):
    if "Type" in gl.inputs:  # 5.x: settings are sockets
        gl.inputs["Type"].default_value = "Bloom"
        gl.inputs["Quality"].default_value = "High"
        gl.inputs["Threshold"].default_value = float(glow.get("threshold", 1.2))
        gl.inputs["Strength"].default_value = float(glow.get("strength", 0.12))
        gl.inputs["Size"].default_value = glow.get("size", 6)
    else:
        gl.glare_type = "BLOOM" if "BLOOM" in [e.identifier for e in gl.bl_rna.properties["glare_type"].enum_items] else "FOG_GLOW"
        gl.quality = "HIGH"
        gl.threshold = float(glow.get("threshold", 1.2))
        gl.size = int(glow.get("size", 6))


# ------------------------------------------------------------------------------------ user code
def load_module(cfg, rel, label):
    path = reel_path(cfg, rel)
    if not os.path.exists(path):
        raise HarnessError(f"{label} {rel} does not exist. Save the script there first.")
    spec = importlib.util.spec_from_file_location(f"reel_{label}_{cfg['shot']}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, path


def run_user(report, label, fn, ctx, script_path):
    try:
        fn(ctx)
        return True
    except HarnessError as e:
        line = _user_line(e, script_path)
        report.error(f"{label}: {e}" + (f"  [at {line}]" if line else ""))
    except Exception as e:  # the chat assistant needs the real error text
        line = _user_line(e, script_path)
        report.error(f"{label} raised {type(e).__name__}: {e}" + (f"  [at {line}]" if line else ""))
        tb = traceback.format_exc().strip().splitlines()
        for t in tb[-8:]:
            report.add("TRACE", t)
        if isinstance(e, KeyError) and "not found" in str(e):
            names = sorted(o.name for o in bpy.data.objects)
            report.info(f"objects that exist ({len(names)}): {', '.join(names[:60])}{' …' if len(names) > 60 else ''}")
            report.info(f"materials that exist: {', '.join(sorted(m.name for m in bpy.data.materials)[:40])}")
    return False


def _user_line(exc, script_path):
    for fr in reversed(traceback.extract_tb(exc.__traceback__)):
        if os.path.abspath(fr.filename) == os.path.abspath(script_path):
            return f"{os.path.basename(fr.filename)} line {fr.lineno}: {fr.line}"
    return None


# ------------------------------------------------------------------------------------ checks
def project(sc, cam, co, W, H):
    v = world_to_camera_view(sc, cam, co)
    return v.x * W, (1.0 - v.y) * H, v.z


def anchors(sc):
    return sorted((o for o in sc.objects if o.name.startswith(ANCHOR_PREFIX)), key=lambda o: o.name)


def key_frames(cfg, ctx, report):
    """Frames to preview and check: start, narration start, key words, hand-off frames, end."""
    frames = {1: "start", cfg["frames"]: "end"}
    if cfg["role"] == "shot":
        frames.setdefault(ctx.beat_start, "narration starts")
        frames.setdefault(ctx.beat_end, "narration ends")
        for w in cfg.get("keywords", []) or []:
            try:
                frames[ctx.frame(w)] = f'"{w}"'
            except HarnessError as e:
                report.warn(str(e))
        if not cfg.get("keywords"):
            words = cfg.get("words", [])
            step = max(1, len(words) // 5)
            for w in words[step - 1::step][:5]:
                frames.setdefault(w["frame"], f'"{w["w"]}"')
        for f in (cfg.get("preview") or {}).get("frames", []):
            frames.setdefault(int(f), "requested")
        for h in cfg.get("handoff_out") or []:
            try:
                frames.setdefault(resolve_frame(h.get("frame", "end"), ctx), "hand-off")
            except HarnessError as e:
                report.warn(str(e))
    out = sorted((f, lbl) for f, lbl in frames.items() if 1 <= f <= cfg["frames"])
    return out[:20]


def resolve_frame(spec, ctx):
    if isinstance(spec, int):
        return spec
    s = str(spec)
    if s.startswith("word:"):
        return ctx.frame(s[5:])
    return ctx.frame(s)


def preflight(cfg, ctx, report, frames):
    sc = bpy.context.scene
    cam = sc.camera
    W, H = cfg["size"]
    if cam is None:
        report.fail("no active camera: create one with ctx.camera(...)")
        return False
    report.ok(f"camera: {cam.name} (lens {cam.data.lens:.0f})")
    have = {o.name[len(ANCHOR_PREFIX):]: o for o in anchors(sc)}
    need = cfg.get("anchors") or []
    missing = [a for a in need if a not in have]
    if missing:
        for a in missing:
            report.fail(f"anchor missing: {a}  → add ctx.anchor({a!r}, location=..., parent=...)")
    elif need:
        report.ok(f"anchors present: {', '.join(need)}")
    extra = [a for a in have if a not in need]
    if extra:
        report.info(f"extra anchors (exported too): {', '.join(extra)}")
    sz = cfg.get("safe_zone") or {"x": [80, 940], "y": [240, 1260]}
    max_peak = float(cfg["render"].get("max_emission_value", 1.3))
    outside, offscreen, hot = {}, {}, {}
    keep = [bpy.data.objects.get(n) for n in cfg.get("keep_in_frame") or []]
    for n, ob in zip(cfg.get("keep_in_frame") or [], keep):
        if ob is None:
            report.fail(f"keep_in_frame object {n!r} does not exist")
    for f, _lbl in frames:
        sc.frame_set(f)
        for name, ob in have.items():
            x, y, z = project(sc, cam, ob.matrix_world.translation, W, H)
            if z <= 0 or not (0 <= x <= W and 0 <= y <= H):
                offscreen.setdefault(name, []).append(f)
            elif not (sz["x"][0] <= x <= sz["x"][1] and sz["y"][0] <= y <= sz["y"][1]):
                outside.setdefault(name, (f, f"x {round(x)}, y {round(y)}"))
        for n, ob in zip(cfg.get("keep_in_frame") or [], keep):
            if ob is None:
                continue
            xs, ys = [], []
            for o in [ob] + list(ob.children_recursive):
                if o.type == "MESH":
                    for c in o.bound_box:
                        x, y, _ = project(sc, cam, o.matrix_world @ Vector(c), W, H)
                        xs.append(x)
                        ys.append(y)
            if xs and (min(xs) < sz["x"][0] or max(xs) > sz["x"][1] or min(ys) < sz["y"][0] or max(ys) > sz["y"][1]):
                outside.setdefault(n, (f, f"box x {round(min(xs))}–{round(max(xs))}, y {round(min(ys))}–{round(max(ys))}"))
        for m in bpy.data.materials:
            if not m.node_tree or m.users == 0:
                continue
            for node in m.node_tree.nodes:
                if node.type == "EMISSION":
                    col, s = node.inputs["Color"].default_value, node.inputs["Strength"].default_value
                elif node.type == "BSDF_PRINCIPLED":
                    col, s = node.inputs["Emission Color"].default_value, node.inputs["Emission Strength"].default_value
                else:
                    continue
                peak = max(col[0], col[1], col[2]) * s
                if peak > max_peak and peak > hot.get(m.name, (0,))[0]:
                    hot[m.name] = (peak, f, s, _hex(col, 1.0), _hex(col, s))

    for name, fs in offscreen.items():
        report.warn(f"{name} is off screen at {len(fs)} of {len(frames)} key frames "
                    f"({', '.join('f' + str(x) for x in fs[:6])}{'…' if len(fs) > 6 else ''})")
    for name, (f, where) in outside.items():
        report.warn(f"{name} leaves the safe zone at f{f} ({where}; zone x {sz['x'][0]}–{sz['x'][1]}, y {sz['y'][0]}–{sz['y'][1]})")
    for name, (peak, f, s, want, shown) in hot.items():
        report.warn(f"material {name}: emission strength {s:.2f} at f{f} clips the colour: it shows as {shown} "
                    f"instead of {want}. Keep colour x strength <= {max_peak:g} (here strength <= {s * max_peak / peak:.2f}).")
    sc.frame_set(1)
    return not missing


# ------------------------------------------------------------------------------------ images
def load_rgba(path):
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1]  # top row first


def save_rgba(arr, path):
    import numpy as np
    h, w = arr.shape[:2]
    img = bpy.data.images.new("harness_tmp", w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def contact_sheet(paths, out_path, cols=4, thumb_w=270):
    import numpy as np
    thumbs = []
    for p in paths:
        a = load_rgba(p)
        step = max(1, int(round(a.shape[1] / thumb_w)))
        thumbs.append(a[::step, ::step])
    if not thumbs:
        return None
    th = max(t.shape[0] for t in thumbs)
    tw = max(t.shape[1] for t in thumbs)
    rows = int(math.ceil(len(thumbs) / cols))
    pad = 6
    sheet = np.zeros((rows * (th + pad) + pad, cols * (tw + pad) + pad, 4), dtype=np.float32)
    sheet[..., 3] = 1.0
    sheet[..., :3] = 0.25
    for i, t in enumerate(thumbs):
        r, c = divmod(i, cols)
        y, x = pad + r * (th + pad), pad + c * (tw + pad)
        sheet[y:y + t.shape[0], x:x + t.shape[1]] = t
    save_rgba(sheet, out_path)
    return out_path


def mean_diff(a_path, b_path):
    a, b = load_rgba(a_path), load_rgba(b_path)
    if a.shape != b.shape:
        sy, sx = max(1, round(b.shape[0] / a.shape[0])), max(1, round(b.shape[1] / a.shape[1]))
        b = b[::sy, ::sx][:a.shape[0], :a.shape[1]]
        a = a[:b.shape[0], :b.shape[1]]
    return float(abs(a[..., :3] - b[..., :3]).mean() * 255.0)


def render_still(path, frame, note=None):
    sc = bpy.context.scene
    sc.frame_set(frame)
    r = sc.render
    if note is not None:
        r.use_stamp = True
        for attr in ("use_stamp_frame", "use_stamp_note"):
            setattr(r, attr, True)
        r.stamp_note_text = note
        r.stamp_font_size = 22
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    r.use_stamp = False


def ffmpeg():
    for c in (shutil.which("ffmpeg"), "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if c and os.path.exists(c):
            return c
    return None


# ------------------------------------------------------------------------------------ modes
def do_preview(cfg, ctx, report, frames, scale):
    sc = bpy.context.scene
    out = reel_path(cfg, os.path.join(cfg["out_dir"], "preview"))
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.endswith(".png"):
            os.remove(os.path.join(out, f))
    paths = []
    if cfg["role"] == "scene":
        for cam in scene_views(cfg, ctx, report):
            sc.camera = cam
            p = os.path.join(out, f"view_{cam.name}.png")
            render_still(p, 1, note=f"{cfg['shot']} view {cam.name}")
            paths.append(p)
    else:
        for f, lbl in frames:
            p = os.path.join(out, f"f{f:04d}.png")
            render_still(p, f, note=f"{cfg['shot']} f{f} {lbl}")
            paths.append(p)
    sheet = contact_sheet(paths, os.path.join(out, "contact.png"))
    report.info(f"preview frames: " + ", ".join(f"f{f} {lbl}" for f, lbl in frames) if cfg["role"] == "shot"
                else f"preview views: {len(paths)}")
    hi = ctx.handoff_in.get("still")
    if hi and cfg["role"] == "shot":
        if os.path.exists(hi) and os.path.exists(os.path.join(out, "f0001.png")):
            d = mean_diff(os.path.join(out, "f0001.png"), hi)
            (report.ok if d < 3.0 else report.warn)(f"frame 1 vs hand-off still: mean difference {d:.1f}/255 (preview size)")
        elif not os.path.exists(hi):
            report.warn(f"hand-off still {os.path.relpath(hi, cfg['reel_dir'])} does not exist yet")
    rel = os.path.relpath(sheet, cfg["reel_dir"]) if sheet else None
    if rel:
        report.outputs.append(rel)
    return rel


def scene_views(cfg, ctx, report):
    mod = ctx.store.get("_scene_module")
    cams = []
    if mod is not None and hasattr(mod, "views"):
        for c in mod.views(ctx) or []:
            ob = bpy.data.objects.get(c) if isinstance(c, str) else c
            if ob is not None and ob.type == "CAMERA":
                cams.append(ob)
    if not cams and bpy.context.scene.camera is not None:
        cams = [bpy.context.scene.camera]
    if not cams:
        report.fail("the scene script made no camera; define views(ctx) returning cameras to preview")
    return cams


def do_render(cfg, ctx, report, frange):
    sc = bpy.context.scene
    W, H = cfg["size"]
    out_dir = reel_path(cfg, cfg["out_dir"])
    os.makedirs(out_dir, exist_ok=True)
    if cfg["role"] == "scene":
        views = scene_views(cfg, ctx, report)
        vdir = os.path.join(out_dir, "views")
        os.makedirs(vdir, exist_ok=True)
        paths = []
        for cam in views:
            sc.camera = cam
            p = os.path.join(vdir, f"{cam.name}.png")
            render_still(p, 1)
            paths.append(p)
        sheet = contact_sheet(paths, os.path.join(out_dir, "contact.png"))
        report.ok(f"rendered {len(paths)} view(s) to {os.path.relpath(vdir, cfg['reel_dir'])}")
        report.outputs += [os.path.relpath(vdir, cfg["reel_dir"]), os.path.relpath(sheet, cfg["reel_dir"])]
        return
    partial = frange is not None
    f0, f1 = frange or (1, cfg["frames"])
    if not partial:
        for f in os.listdir(out_dir):
            if re.fullmatch(r"\d{4,}\.png", f):
                os.remove(os.path.join(out_dir, f))
    sc.frame_start, sc.frame_end = f0, f1
    sc.render.filepath = os.path.join(out_dir, "####")
    t = time.time()
    bpy.ops.render.render(animation=True)
    n = f1 - f0 + 1
    report.ok(f"rendered frames {f0}–{f1} ({n}) in {time.time() - t:.0f}s ({(time.time() - t) / n:.2f}s/frame)")
    sc.frame_start, sc.frame_end = 1, cfg["frames"]
    report.outputs.append(os.path.relpath(out_dir, cfg["reel_dir"]))
    if partial:
        report.warn(f"partial render ({f0}–{f1}): not a delivery; run without --frames for the final")
        return
    # anchors on every frame
    cam = sc.camera
    names = anchors(sc)
    if names or cfg.get("anchors"):
        data = {}
        for f in range(1, cfg["frames"] + 1):
            sc.frame_set(f)
            row = {}
            for ob in names:
                x, y, z = project(sc, cam, ob.matrix_world.translation, W, H)
                row[ob.name[len(ANCHOR_PREFIX):]] = [round(x, 1), round(y, 1), bool(z > 0 and 0 <= x <= W and 0 <= y <= H)]
            data[str(f)] = row
        ap = reel_path(cfg, cfg["anchors_out"])
        with open(ap, "w") as fh:
            json.dump(data, fh, indent=1)
        report.ok(f"anchors for {len(data)} frames: {', '.join(o.name[len(ANCHOR_PREFIX):] for o in names)}")
        report.outputs.append(cfg["anchors_out"])
    # hand-offs to the next shot / the AI clip
    for h in cfg.get("handoff_out") or []:
        f = resolve_frame(h.get("frame", "end"), ctx)
        sc.frame_set(f)
        if h.get("pose"):
            pp = reel_path(cfg, h["pose"])
            os.makedirs(os.path.dirname(pp), exist_ok=True)
            pose = ctx.pose(cam)
            pose["frame"] = f
            pose["shot"] = cfg["shot"]
            with open(pp, "w") as fh:
                json.dump(pose, fh, indent=2)
            report.outputs.append(h["pose"])
        if h.get("still"):
            sp = reel_path(cfg, h["still"])
            os.makedirs(os.path.dirname(sp), exist_ok=True)
            shutil.copy2(os.path.join(out_dir, f"{f:04d}.png"), sp)
            report.outputs.append(h["still"])
        report.ok(f"hand-off at f{f}: " + ", ".join(x for x in (h.get("pose"), h.get("still")) if x))
    sc.frame_set(1)
    # frame 1 against the incoming hand-off still
    hi = ctx.handoff_in.get("still")
    if hi:
        if os.path.exists(hi):
            d = mean_diff(os.path.join(out_dir, "0001.png"), hi)
            (report.ok if d < 2.0 else report.warn)(f"frame 1 vs hand-off still: mean difference {d:.2f}/255")
        else:
            report.warn("hand-off still does not exist yet; frame 1 not compared")
    # .mov
    ff = ffmpeg()
    if ff:
        mov = reel_path(cfg, cfg["mov"])
        alpha = bool(cfg["render"].get("alpha"))
        codec = (["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"] if alpha
                 else ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"])
        res = subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(cfg["fps"]), "-start_number", "1",
                              "-i", os.path.join(out_dir, "%04d.png"), *codec, mov], capture_output=True, text=True)
        if res.returncode == 0:
            report.ok(f"encoded {cfg['mov']} (ProRes {'4444' if alpha else '422 HQ'})")
            report.outputs.append(cfg["mov"])
        else:
            report.fail(f"ffmpeg failed: {res.stderr.strip()[:300]}")
    else:
        report.warn("ffmpeg not found; no .mov written (install ffmpeg, or the AI side encodes it)")
    # contact sheet of the final frames
    frames = key_frames(cfg, ctx, Report(cfg, "quiet"))
    paths = [os.path.join(out_dir, f"{f:04d}.png") for f, _ in frames]
    sheet = contact_sheet([p for p in paths if os.path.exists(p)], os.path.join(out_dir, "contact.png"))
    if sheet:
        report.outputs.append(os.path.relpath(sheet, cfg["reel_dir"]))


# ------------------------------------------------------------------------------------ main
def parse_args(argv):
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    if not args:
        raise SystemExit("usage: Blender -b -P harness.py -- blender/shots/<shot>.json [--check|--preview|--render|--open]")
    opts = {"config": args[0], "mode": "preview", "frames": None, "scale": 50, "at": []}
    i = 1
    while i < len(args):
        a = args[i]
        if a in ("--check", "--preview", "--render", "--open"):
            opts["mode"] = a[2:]
        elif a == "--frames":
            lo, hi = args[i + 1].split("-")
            opts["frames"] = (int(lo), int(hi))
            i += 1
        elif a == "--scale":
            opts["scale"] = int(args[i + 1])
            i += 1
        elif a == "--at":
            opts["at"].append(int(args[i + 1]))
            i += 1
        else:
            raise SystemExit(f"unknown option {a}")
        i += 1
    return opts


def main():
    opts = parse_args(sys.argv)
    with open(opts["config"]) as fh:
        cfg = json.load(fh)
    cfg.setdefault("role", "shot")
    if opts["at"]:
        cfg.setdefault("preview", {})
        cfg["preview"]["frames"] = list(cfg["preview"].get("frames", [])) + opts["at"]
    if cfg["role"] == "scene":
        cfg["frames"] = 1
    mode = opts["mode"]
    report = Report(cfg, mode)
    background = bpy.app.background
    ok = True
    try:
        clear_scene()
        if cfg.get("scene_blend"):
            bpy.ops.wm.open_mainfile(filepath=reel_path(cfg, cfg["scene_blend"]))
        ctx = Ctx(cfg, report)
        if cfg.get("scene_script"):
            mod, path = load_module(cfg, cfg["scene_script"], "scene")
            ctx.store["_scene_module"] = mod
            if not hasattr(mod, "build"):
                raise HarnessError(f"{cfg['scene_script']} must define build(ctx)")
            ok = run_user(report, "scene build()", mod.build, ctx, path)
        if ok:
            mod, path = load_module(cfg, cfg["script"], "shot")
            if cfg["role"] == "scene":
                ctx.store["_scene_module"] = mod
            fns = [(n, getattr(mod, n)) for n in ("build", "animate") if hasattr(mod, n)]
            if not fns:
                raise HarnessError(f"{cfg['script']} must define build(ctx) (and usually animate(ctx))")
            for name, fn in fns:
                ok = run_user(report, f"{name}()", fn, ctx, path)
                if not ok:
                    break
            if ok:
                report.ok(" and ".join(f"{n}()" for n, _ in fns) + " ran")
        if ok:
            apply_render_settings(cfg, report, mode, opts["scale"])
            frames = key_frames(cfg, ctx, report)
            if cfg["role"] == "shot":
                ok = preflight(cfg, ctx, report, frames)
            if mode == "preview":
                do_preview(cfg, ctx, report, frames, opts["scale"])
            elif mode == "render":
                if ok or opts["frames"]:
                    do_render(cfg, ctx, report, opts["frames"])
                else:
                    report.fail("not rendering: fix the FAIL lines first (preview still works)")
                if cfg.get("save_blend"):
                    bpy.ops.wm.save_as_mainfile(filepath=reel_path(cfg, cfg["save_blend"]), copy=True)
                    report.outputs.append(cfg["save_blend"])
            elif mode == "open":
                bpy.context.scene.frame_set(ctx.beat_start if cfg["role"] == "shot" else 1)
                report.info("built in this window: scrub the timeline; nothing was rendered")
    except HarnessError as e:
        report.error(str(e))
    except Exception as e:
        report.error(f"harness error {type(e).__name__}: {e}")
        for t in traceback.format_exc().strip().splitlines()[-8:]:
            report.add("TRACE", t)
    print("\n" + report.block() + "\n", flush=True)
    sub = "preview" if mode in ("preview", "check", "open") else ""
    report.save(reel_path(cfg, os.path.join(cfg["out_dir"], sub, f"harness_{mode}.json")))
    hint = os.path.join(cfg["out_dir"], "preview", "contact.png") if mode == "preview" else None
    if hint and os.path.exists(reel_path(cfg, hint)):
        print(f"Paste the block above into your chat and attach {hint}.\n", flush=True)
    if background:
        sys.stdout.flush()
        os._exit(0 if report.result == "PASS" else 1)


main()
