import bpy
import os
import sys
import math
import random
import argparse
from array import array
from collections import defaultdict
from math import pi, sin, cos, sqrt, exp, log, atan2, hypot, radians
from mathutils import Vector, Quaternion

# HEXAGON / A six-sided window into the infinite
# Blender 4.3.2
#
# Save a full-resolution, render-ready project:
#   blender -b -t 8 -P hexagon.py
#
# Save and render selected preview frames:
#   blender -b -t 8 -P hexagon.py -- --preview --frames 1,84,192,240,312,408,480,564
#
# Render the final PNG sequence:
#   blender -b -t 8 -P hexagon.py -- --final --render
#
# CPU Cycles fallback for systems without a working EEVEE graphics context:
#   blender -b -t 8 -P hexagon.py -- --cpu --preview --frames 84,312,552
#
# Additional options:
#   --output /path/to/output
#   --blend /path/to/project.blend
#   --samples 32
#   --percent 100
#   --frames 1:576:12
#   --no-glow
#
# Environment equivalents:
#   HEX_MODE, HEX_ENGINE, HEX_RENDER, HEX_FRAMES, HEX_OUTPUT,
#   HEX_BLEND, HEX_SAMPLES, HEX_PERCENT, HEX_NO_GLOW

def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "yes", "true", "on", "y"}


def get_options():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Build the HEXAGON cinematic.")
    quality = parser.add_mutually_exclusive_group()
    quality.add_argument("--preview", action="store_true")
    quality.add_argument("--final", action="store_true")
    parser.add_argument("--render", action="store_true", default=env_bool("HEX_RENDER"))
    parser.add_argument("--frames", default=os.environ.get("HEX_FRAMES", ""))
    parser.add_argument("--frame", type=int, action="append", default=[])
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument(
        "--engine",
        choices=["eevee", "cycles"],
        default=os.environ.get("HEX_ENGINE", "eevee").lower()
    )
    parser.add_argument(
        "--output", "--out",
        default=os.environ.get("HEX_OUTPUT", os.getcwd())
    )
    parser.add_argument("--blend", default=os.environ.get("HEX_BLEND", ""))
    parser.add_argument("--samples", type=int, default=int(os.environ.get("HEX_SAMPLES", "0")))
    parser.add_argument("--percent", type=int, default=int(os.environ.get("HEX_PERCENT", "0")))
    parser.add_argument("--no-glow", action="store_true", default=env_bool("HEX_NO_GLOW"))
    opts, unknown = parser.parse_known_args(argv)
    if not opts.preview and not opts.final:
        opts.preview = (
            os.environ.get("HEX_MODE", "final").lower() == "preview"
            or env_bool("HEX_PREVIEW")
        )
    if opts.cpu:
        opts.engine = "cycles"
    return opts


OPT = get_options()
PREVIEW = OPT.preview
CYCLES = OPT.engine == "cycles"
FPS = 24
DURATION = 24
NFRAMES = FPS * DURATION
WIDTH = 1920
HEIGHT = 1080
SENSOR = 36.0
LENS = 52.0
TAU = 2.0 * pi
SQ3 = sqrt(3.0)

ROOT = os.path.abspath(os.path.expanduser(OPT.output))
BLEND_PATH = (
    os.path.abspath(os.path.expanduser(OPT.blend))
    if OPT.blend else os.path.join(ROOT, "hexagon.blend")
)
if not BLEND_PATH.lower().endswith(".blend"):
    BLEND_PATH += ".blend"
IMAGE_DIR = os.path.join(ROOT, "preview" if PREVIEW else "frames")
IMAGE_PREFIX = os.path.join(IMAGE_DIR, "hexagon_")
os.makedirs(ROOT, exist_ok=True)
os.makedirs(IMAGE_DIR, exist_ok=True)
os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "HEXAGON | The colour of distance"

try:
    bpy.context.preferences.filepaths.save_version = 0
except Exception:
    pass


def set_if(owner, name, value):
    if owner is not None and hasattr(owner, name):
        try:
            setattr(owner, name, value)
        except (TypeError, ValueError, AttributeError):
            pass


scene.frame_start = 1
scene.frame_end = NFRAMES
scene.frame_step = 1
scene.render.fps = FPS
scene.render.fps_base = 1.0
scene.render.resolution_x = WIDTH
scene.render.resolution_y = HEIGHT
scene.render.resolution_percentage = max(
    10, min(100, OPT.percent or (50 if PREVIEW else 100))
)
scene.render.pixel_aspect_x = 1.0
scene.render.pixel_aspect_y = 1.0
scene.render.engine = "CYCLES" if CYCLES else "BLENDER_EEVEE_NEXT"
scene.render.threads_mode = "FIXED"
scene.render.threads = 8
scene.render.film_transparent = False
scene.render.filepath = IMAGE_PREFIX
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.image_settings.compression = 15
scene.render.use_file_extension = True
scene.render.use_overwrite = True
scene.render.use_compositing = not OPT.no_glow
scene.render.dither_intensity = 1.0
set_if(scene.render, "use_motion_blur", False)
set_if(scene.render, "use_persistent_data", CYCLES)

eevee = getattr(scene, "eevee", None)
set_if(eevee, "taa_render_samples", max(1, OPT.samples or (8 if PREVIEW else 32)))
set_if(eevee, "taa_samples", 8)
set_if(eevee, "use_raytracing", False)
set_if(eevee, "use_ray_tracing", False)
set_if(eevee, "use_shadows", False)
set_if(eevee, "use_volumetric_shadows", False)

cycles = getattr(scene, "cycles", None)
if cycles is not None:
    set_if(cycles, "device", "CPU")
    set_if(cycles, "samples", max(1, OPT.samples or (8 if PREVIEW else 32)))
    set_if(cycles, "preview_samples", 8)
    set_if(cycles, "max_bounces", 2)
    set_if(cycles, "diffuse_bounces", 0)
    set_if(cycles, "glossy_bounces", 1)
    set_if(cycles, "transmission_bounces", 0)
    set_if(cycles, "volume_bounces", 0)
    set_if(cycles, "transparent_max_bounces", 24)
    set_if(cycles, "use_adaptive_sampling", False)
    set_if(cycles, "use_denoising", False)

scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except (TypeError, ValueError):
    pass
scene.view_settings.exposure = 0.0
scene.view_settings.gamma = 1.0

scene.unit_settings.system = "NONE"
scene["Running time"] = "24 seconds / 576 frames / 24 fps"
scene["Mathematical statement"] = "Seven colours suffice. The exact chromatic number is not asserted."
scene["Metaphor"] = "The folding and cosmic sequence is speculative, not scientific evidence."
scene["Render directory"] = IMAGE_DIR


# ---------------------------------------------------------------------------
# General animation and geometry utilities
# ---------------------------------------------------------------------------

def frame(t):
    return max(1, min(NFRAMES, int(round(t * FPS)) + 1))


def seconds(f):
    return (f - 1) / FPS


def clamp(x, low=0.0, high=1.0):
    return min(high, max(low, x))


def smooth(a, b, x):
    if b <= a:
        return float(x >= b)
    u = clamp((x - a) / (b - a))
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def lerp(a, b, u):
    return a + (b - a) * u


def mul(c, f):
    return (c[0] * f, c[1] * f, c[2] * f)


def add(*colors):
    return (
        sum(c[0] for c in colors),
        sum(c[1] for c in colors),
        sum(c[2] for c in colors)
    )


def mix(a, b, f):
    return (
        lerp(a[0], b[0], f),
        lerp(a[1], b[1], f),
        lerp(a[2], b[2], f)
    )


def linear_hex(code):
    code = code.lstrip("#")
    vals = [int(code[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        for v in vals
    )


def keys(owner, path, points):
    for t, value in points:
        setattr(owner, path, value)
        owner.keyframe_insert(data_path=path, frame=frame(t))


def linear_animation(owner, paths=None):
    anim = getattr(owner, "animation_data", None)
    if anim is None or anim.action is None:
        return
    for fc in anim.action.fcurves:
        if paths is not None and fc.data_path not in paths:
            continue
        for point in fc.keyframe_points:
            point.interpolation = "LINEAR"


def render_window(obj, start=None, end=None):
    if start is not None and start > 0.0:
        first = frame(start)
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=1)
        obj.keyframe_insert(data_path="hide_render", frame=max(1, first - 1))
        obj.hide_render = False
        obj.keyframe_insert(data_path="hide_render", frame=first)
    if end is not None and frame(end) < NFRAMES:
        last = frame(end)
        obj.hide_render = False
        obj.keyframe_insert(data_path="hide_render", frame=last)
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=last + 1)


def object_power(obj, schedule):
    for t, power in schedule:
        obj.color = (1.0, 1.0, 1.0, clamp(power / 4.0))
        obj.keyframe_insert(data_path="color", frame=frame(t))


def collection(name, parent=None):
    coll = bpy.data.collections.new(name)
    (parent.children if parent is not None else scene.collection.children).link(coll)
    return coll


def link_object(name, data, coll):
    obj = bpy.data.objects.new(name, data)
    coll.objects.link(obj)
    return obj


def empty(name, coll, parent=None):
    obj = link_object(name, None, coll)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.25
    if parent is not None:
        obj.parent = parent
    return obj


def camera_surface(obj):
    set_if(obj, "visible_shadow", False)
    set_if(obj, "visible_diffuse", False)
    set_if(obj, "visible_glossy", False)
    set_if(obj, "visible_transmission", False)
    set_if(obj, "visible_volume_scatter", False)


C_CAMERA = collection("01 | Camera and direction")
C_TILES = collection("02 | Exact axial tiling - seven folding levels")
C_MEASURE = collection("03 | Unit-distance instrument")
C_SPINE = collection("04 | Luminous spine and suspension")
C_SPACE = collection("05 | Interstellar field")
C_UNIVERSE = collection("06 | Expanding honeycomb universe")
C_LIGHTS = collection("07 | Studio and celestial lights")
C_GRAPHICS = collection("08 | Camera-space typography")
C_OPEN = collection("A | Mathematical opening", C_GRAPHICS)
C_FOLD = collection("B | Speculative visual metaphor", C_GRAPHICS)
C_END = collection("C | Closing question", C_GRAPHICS)
C_VIGNETTE = collection("D | Optical shading", C_GRAPHICS)

PALETTE = [
    linear_hex("F14D45"),
    linear_hex("FFB928"),
    linear_hex("46D275"),
    linear_hex("08C7CF"),
    linear_hex("3979F4"),
    linear_hex("8A4AE7"),
    linear_hex("F04C9A"),
]
GOLD = (1.28, 0.53, 0.105)
CYAN = (0.062, 0.68, 1.22)
PEARL = (2.04, 2.14, 2.24)
TYPE_GOLD = (2.08, 1.12, 0.32)
TYPE_SOFT = (1.06, 1.30, 1.57)
DARK = (0.0015, 0.0038, 0.0100)
VOID = (0.0010, 0.0025, 0.0070)
HEX_UNIT = tuple(
    (cos(pi / 6.0 + i * pi / 3.0), sin(pi / 6.0 + i * pi / 3.0))
    for i in range(6)
)


# ---------------------------------------------------------------------------
# Shader construction
# ---------------------------------------------------------------------------

def node(tree, kind, x=0, y=0, label=""):
    n = tree.nodes.new(kind)
    n.location = (x, y)
    if label:
        n.label = label
    return n


def wire(tree, a, out_socket, b, in_socket):
    tree.links.new(a.outputs[out_socket], b.inputs[in_socket])


def shader_base(name, transparent=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = node(tree, "ShaderNodeOutputMaterial", 680, 0)
    mat.use_backface_culling = False
    if transparent:
        set_if(mat, "surface_render_method", "BLENDED")
        if not hasattr(mat, "surface_render_method"):
            set_if(mat, "blend_method", "BLEND")
        set_if(mat, "use_transparency_overlap", True)
    if hasattr(mat, "cycles"):
        set_if(mat.cycles, "emission_sampling", "NONE")
    return mat, tree, out


def attribute(tree, name, x, y):
    n = node(tree, "ShaderNodeAttribute", x, y)
    n.attribute_name = name
    return n


def animated_value(tree, name, schedule, x, y):
    value = node(tree, "ShaderNodeValue", x, y, name)
    value.name = name
    keys(value.outputs[0], "default_value", schedule)
    return value


def make_tile_material():
    mat, tree, out = shader_base("01 | Enamel to nocturnal alloy")
    day = attribute(tree, "Pigment", -940, 240)
    night = attribute(tree, "Nocturne", -940, -30)
    phase = animated_value(
        tree, "Euclidean plane to sculpture",
        [(0.0, 0.0), (6.15, 0.0), (7.85, 0.30), (10.55, 1.0)],
        -950, 520
    )
    cross = node(tree, "ShaderNodeMixRGB", -630, 160, "Colour transformation")
    cross.blend_type = "MIX"
    cross.use_clamp = False
    wire(tree, phase, 0, cross, 0)
    wire(tree, day, "Color", cross, 1)
    wire(tree, night, "Color", cross, 2)

    base = node(tree, "ShaderNodeMixRGB", -370, 230, "Reflective substrate")
    base.blend_type = "MULTIPLY"
    base.inputs[0].default_value = 1.0
    base.inputs[2].default_value = (0.18, 0.18, 0.18, 1.0)
    wire(tree, cross, 0, base, 1)

    bsdf = node(tree, "ShaderNodeBsdfPrincipled", 0, 180, "Bevelled luminous ceramic")
    wire(tree, base, 0, bsdf, "Base Color")
    bsdf.inputs["Metallic"].default_value = 0.46
    bsdf.inputs["Roughness"].default_value = 0.30
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.27
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.12
    wire(tree, cross, 0, bsdf, "Emission Color")
    bsdf.inputs["Emission Strength"].default_value = 1.0
    wire(tree, bsdf, 0, out, "Surface")
    return mat


def make_flux_material():
    mat, tree, out = shader_base("02 | Vertex-painted starlight")
    pigment = attribute(tree, "Pigment", -560, 120)
    info = node(tree, "ShaderNodeObjectInfo", -550, -130)
    power = node(tree, "ShaderNodeMath", -270, -110, "Batch illumination")
    power.operation = "MULTIPLY"
    power.inputs[1].default_value = 4.0
    wire(tree, info, "Alpha", power, 0)
    emission = node(tree, "ShaderNodeEmission", 10, 100)
    wire(tree, pigment, "Color", emission, "Color")
    wire(tree, power, 0, emission, "Strength")
    wire(tree, emission, 0, out, "Surface")
    return mat


def fade_material(name, color, schedule, field=False):
    mat, tree, out = shader_base(name, transparent=True)
    emission = node(tree, "ShaderNodeEmission", 30, 110)
    if color is None:
        pigment = attribute(tree, "Pigment", -540, 260)
        wire(tree, pigment, "Color", emission, "Color")
    else:
        emission.inputs["Color"].default_value = (*color, 1.0)
        mat.diffuse_color = (*tuple(min(1.0, c) for c in color), 1.0)
    emission.inputs["Strength"].default_value = 1.0
    transparent = node(tree, "ShaderNodeBsdfTransparent", 10, -105)
    transparent.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    blend = node(tree, "ShaderNodeMixShader", 360, 20)
    wire(tree, transparent, 0, blend, 1)
    wire(tree, emission, 0, blend, 2)
    opacity = animated_value(tree, "Editorial opacity", schedule, -650, -250)
    if field:
        mask = attribute(tree, "Pigment", -620, -10)
        multiply = node(tree, "ShaderNodeMath", -250, -200)
        multiply.operation = "MULTIPLY"
        wire(tree, mask, "Fac", multiply, 0)
        wire(tree, opacity, 0, multiply, 1)
        wire(tree, multiply, 0, blend, 0)
    else:
        wire(tree, opacity, 0, blend, 0)
    wire(tree, blend, 0, out, "Surface")
    return mat


def make_halo_material():
    mat, tree, out = shader_base("03 | Optically thin stellar coronas", transparent=True)
    pigment = attribute(tree, "Pigment", -690, 180)
    opacity = attribute(tree, "Nocturne", -690, -85)
    info = node(tree, "ShaderNodeObjectInfo", -690, -330)
    multiply = node(tree, "ShaderNodeMath", -360, -100)
    multiply.operation = "MULTIPLY"
    wire(tree, opacity, "Fac", multiply, 0)
    wire(tree, info, "Alpha", multiply, 1)
    transparent = node(tree, "ShaderNodeBsdfTransparent", -20, -135)
    emission = node(tree, "ShaderNodeEmission", -30, 120)
    wire(tree, pigment, "Color", emission, "Color")
    blend = node(tree, "ShaderNodeMixShader", 320, 30)
    wire(tree, multiply, 0, blend, 0)
    wire(tree, transparent, 0, blend, 1)
    wire(tree, emission, 0, blend, 2)
    wire(tree, blend, 0, out, "Surface")
    return mat


M_TILE = make_tile_material()
M_FLUX = make_flux_material()
M_HALO = make_halo_material()


# ---------------------------------------------------------------------------
# Batched geometry. HDR point colours remain editable in the mesh attributes.
# Shape-key coordinates permit an entire wave of cells to unfold together.
# ---------------------------------------------------------------------------

class Geometry:
    def __init__(self, morph=False, dual=False):
        self.p = []
        self.faces = []
        self.colors = array("f")
        self.alt = array("f") if dual else None
        self.closed = array("f") if morph else None
        self.seed = None

    def v(self, position, color, alternate=None, closed=None):
        index = len(self.p)
        p = tuple(position)
        self.p.append(p)
        self.colors.extend((color[0], color[1], color[2], 1.0))
        if self.alt is not None:
            c = alternate if alternate is not None else color
            self.alt.extend((c[0], c[1], c[2], 1.0))
        if self.closed is not None:
            q = closed if closed is not None else self.seed
            self.closed.extend(p if q is None else q)
        return index

    def face(self, *indices):
        self.faces.append(tuple(indices))

    def bridge(self, a, b, reverse=False):
        count = len(a)
        for i in range(count):
            j = (i + 1) % count
            f = (a[i], a[j], b[j], b[i])
            self.faces.append(f[::-1] if reverse else f)

    def fan(self, center, ring, reverse=False):
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            if reverse:
                self.face(center, ring[j], ring[i])
            else:
                self.face(center, ring[i], ring[j])

    def polygon(self, positions, color):
        self.faces.append(tuple(self.v(p, color) for p in positions))

    def mesh_object(self, name, coll, material, morph=None):
        mesh = bpy.data.meshes.new(name + " | Mesh")
        mesh.from_pydata(self.p, [], self.faces)
        mesh.update()
        attr = mesh.color_attributes.new(
            name="Pigment", type="FLOAT_COLOR", domain="POINT"
        )
        attr.data.foreach_set("color", self.colors)
        if self.alt is not None:
            night = mesh.color_attributes.new(
                name="Nocturne", type="FLOAT_COLOR", domain="POINT"
            )
            night.data.foreach_set("color", self.alt)
        mesh.materials.append(material)
        obj = link_object(name, mesh, coll)
        if material == M_FLUX:
            obj.color = (1.0, 1.0, 1.0, 0.25)
        if self.closed is not None and morph is not None:
            start, finish, key_name = morph
            obj.shape_key_add(name="Basis", from_mix=False)
            shape = obj.shape_key_add(name=key_name, from_mix=False)
            shape.data.foreach_set("co", self.closed)
            shape.slider_min = 0.0
            shape.slider_max = 1.0
            keys(shape, "value", [(start, 1.0), (finish, 0.0)])
            mesh.update()
        return obj


def planar_object(name, positions, faces, coll, mat, parent=None):
    mesh = bpy.data.meshes.new(name + " | Mesh")
    mesh.from_pydata(positions, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    obj = link_object(name, mesh, coll)
    if parent is not None:
        obj.parent = parent
    camera_surface(obj)
    return obj


def ring_points(x, y, z, radius, count=6, angle=pi / 6.0):
    return [
        (x + radius * cos(angle + TAU * i / count),
         y + radius * sin(angle + TAU * i / count), z)
        for i in range(count)
    ]


def disk_geometry(x, y, z, radius, count=48):
    positions = ring_points(x, y, z, radius, count, 0.0)
    return positions, [tuple(range(count))]


def add_tube(geo, a, b, radius, color, sides=6):
    a = Vector(a)
    b = Vector(b)
    direction = b - a
    if direction.length < 1.0e-7:
        return
    direction.normalize()
    ref = Vector((0.0, 0.0, 1.0))
    if abs(direction.dot(ref)) > 0.92:
        ref = Vector((1.0, 0.0, 0.0))
    u = direction.cross(ref).normalized()
    v = direction.cross(u).normalized()
    lower = []
    upper = []
    for i in range(sides):
        angle = TAU * i / sides
        offset = radius * (cos(angle) * u + sin(angle) * v)
        c = mul(color, 0.78 + 0.22 * cos(angle + 0.3))
        lower.append(geo.v(a + offset, c))
        upper.append(geo.v(b + offset, c))
    geo.bridge(lower, upper)
    geo.faces.append(tuple(reversed(lower)))
    geo.faces.append(tuple(upper))


def add_jewel(geo, position, radius, height, color):
    x, y, z = position
    lo = geo.v((x, y, z - height), mul(color, 0.38))
    hi = geo.v((x, y, z + height), mul(color, 1.45))
    ring = []
    for i, (cx, cy) in enumerate(HEX_UNIT):
        ring.append(geo.v(
            (x + radius * cx, y + radius * cy, z),
            mul(color, 0.74 + 0.25 * sin(i * 2.1))
        ))
    geo.fan(hi, ring)
    geo.fan(lo, ring, True)


def add_spark(geo, position, right, up, radius, color, flare=False):
    p = Vector(position)
    u = Vector(right) * radius
    v = Vector(up) * radius
    if not flare:
        verts = [
            geo.v(p + u, color),
            geo.v(p + v, color),
            geo.v(p - u, color),
            geo.v(p - v, color)
        ]
        geo.faces.append(tuple(verts))
        return
    center = geo.v(p, mul(color, 1.65))
    outline = []
    shape = [
        (5.8, 0.0), (0.54, 0.38), (0.0, 3.9), (-0.54, 0.38),
        (-5.8, 0.0), (-0.54, -0.38), (0.0, -3.9), (0.54, -0.38)
    ]
    for i, (a, b) in enumerate(shape):
        outline.append(geo.v(
            p + a * u + b * v,
            mul(color, 0.026 if i % 2 == 0 else 0.81)
        ))
    geo.fan(center, outline)


def add_halo(geo, position, right, up, radius, color, opacity, segments=16):
    p = Vector(position)
    u = Vector(right)
    v = Vector(up)
    center = geo.v(p, color, (opacity, opacity, opacity))
    previous = None
    for scale, weight in ((0.105, 0.66), (0.30, 0.24), (0.59, 0.052), (1.0, 0.0)):
        a = opacity * weight
        ring = []
        for i in range(segments):
            angle = TAU * i / segments
            pos = p + radius * scale * (u * cos(angle) + v * sin(angle))
            ring.append(geo.v(pos, color, (a, a, a)))
        if previous is None:
            geo.fan(center, ring)
        else:
            geo.bridge(previous, ring)
        previous = ring


# ---------------------------------------------------------------------------
# Mathematical constants and proof data
# ---------------------------------------------------------------------------

RADIUS = 0.48
STEP = SQ3 * RADIUS
PATCH_RADIUS = 4
HALF_THICKNESS = 0.082
BASE_Z = 1.55
LEVEL_GAP = 1.30
MID_Z = BASE_Z + 3.0 * LEVEL_GAP
CENTER = Vector((0.0, 0.0, MID_Z))


def axial_xy(q, r):
    return STEP * (q + 0.5 * r), 1.5 * RADIUS * r


def hex_disk(n):
    for q in range(-n, n + 1):
        for r in range(max(-n, -q - n), min(n, -q + n) + 1):
            yield q, r


def hex_rotate(q, r):
    return -r, q + r


def tile_color(q, r):
    return (q + 3 * r) % 7


def hex_norm(q, r):
    return max(abs(q), abs(r), abs(q + r))


SAME_DISTANCE = sqrt(21.0) * RADIUS
SAME_GAP_BOUND = SAME_DISTANCE - 2.0 * RADIUS

assert 2.0 * RADIUS < 1.0
assert SAME_DISTANCE > 1.0 + 2.0 * RADIUS
assert min(
    q * q + q * r + r * r
    for q, r in hex_disk(8)
    if (q or r) and tile_color(q, r) == 0
) == 7

scene["Hexagon circumradius"] = RADIUS
scene["Hexagon diameter"] = 2.0 * RADIUS
scene["Nearest equal-colour centre distance"] = SAME_DISTANCE
scene["Equal-colour separation lower bound"] = SAME_GAP_BOUND
scene["Axial colour law"] = "(q + 3*r) mod 7"

PATCH_CENTERS = [(0, 0)]
pq, pr = PATCH_RADIUS + 1, PATCH_RADIUS
for i in range(6):
    PATCH_CENTERS.append((pq, pr))
    pq, pr = hex_rotate(pq, pr)

occupied = set()
for q0, r0 in PATCH_CENTERS:
    for q, r in hex_disk(PATCH_RADIUS):
        coordinate = q + q0, r + r0
        assert coordinate not in occupied
        occupied.add(coordinate)
assert len(occupied) == 427

# Petals are ordered front-to-back so lower levels remain visually accessible.
LEVEL_BY_PATCH = [0, 4, 6, 5, 3, 1, 2]
PATCH_X0, PATCH_Y0 = axial_xy(*PATCH_CENTERS[1])
PATCH_DISTANCE = hypot(PATCH_X0, PATCH_Y0)
PATCH_ANGLE = atan2(PATCH_Y0, PATCH_X0)


# ---------------------------------------------------------------------------
# The continuous camera move
# ---------------------------------------------------------------------------

def lift_base(t):
    return lerp(-HALF_THICKNESS, BASE_Z, smooth(6.35, 8.95, t))


def camera_span(t):
    opening = 8.24 - 0.84 * smooth(0.0, 5.82, t)
    reveal = 33.20 * smooth(5.82, 8.96, t)
    approach = 19.00 * smooth(9.91, 13.56, t)
    dilation = (
        log(11.78) * smooth(13.43, 22.02, t)
        + 0.038 * smooth(17.8, 25.7, t)
    )
    return (opening + reveal - approach) * exp(dilation)


def camera_angles(t):
    pitch = radians(
        64.0 * smooth(6.03, 9.68, t)
        + 15.0 * smooth(9.51, 13.80, t)
        - 8.4 * smooth(14.28, 21.8, t)
    )
    yaw = radians(
        40.0 * smooth(6.0, 14.72, t)
        + 19.0 * smooth(12.20, 24.74, t)
    )
    return pitch, yaw


def camera_axes(t):
    pitch, yaw = camera_angles(t)
    u = Vector((cos(yaw), sin(yaw), 0.0))
    v = Vector((-sin(yaw) * cos(pitch), cos(yaw) * cos(pitch), sin(pitch)))
    back = Vector((sin(yaw) * sin(pitch), -cos(yaw) * sin(pitch), cos(pitch)))
    return u, v, back


def camera_state(t):
    pitch, yaw = camera_angles(t)
    u, v, back = camera_axes(t)
    span = camera_span(t)
    focus_z = (
        lift_base(t)
        + HALF_THICKNESS * (1.0 - smooth(6.32, 8.90, t))
        + 3.0 * LEVEL_GAP * smooth(7.58, 10.80, t)
        + 1.88 * sin(pi * smooth(7.76, 11.08, t))
    )
    offset_x = 0.151 * (1.0 - smooth(5.72, 8.68, t))
    offset_x += 0.036 * smooth(8.75, 12.90, t) * (1.0 - smooth(14.20, 18.10, t))
    offset_y = 0.012 * (1.0 - smooth(5.60, 8.15, t))
    offset_y += 0.057 * smooth(17.3, 21.35, t)
    target = Vector((0.0, 0.0, focus_z))
    target -= u * (offset_x * span)
    target += v * (offset_y * span)
    location = target + back * (span * LENS / SENSOR)
    return location, (pitch, 0.0, yaw)


cam_data = bpy.data.cameras.new("52 mm | Controlled perspective")
camera = link_object("CAMERA | From proof to possibility", cam_data, C_CAMERA)
scene.camera = camera
cam_data.type = "PERSP"
cam_data.lens = LENS
cam_data.sensor_width = SENSOR
cam_data.sensor_fit = "HORIZONTAL"
cam_data.clip_start = 0.08
cam_data.clip_end = 6000.0
cam_data.dof.use_dof = False
cam_data.passepartout_alpha = 1.0
camera.rotation_mode = "XYZ"

for f in range(1, NFRAMES + 1):
    t = seconds(f)
    loc, rot = camera_state(t)
    camera.location = loc
    camera.rotation_euler = rot
    camera.keyframe_insert(data_path="location", frame=f)
    camera.keyframe_insert(data_path="rotation_euler", frame=f)
linear_animation(camera)

for t, name in (
    (0.00, "01  |  The plane"),
    (0.82, "02  |  One unit"),
    (5.82, "03  |  Leaving the proof"),
    (6.42, "04  |  Speculative visual metaphor"),
    (8.75, "05  |  Folding petals"),
    (12.82, "06  |  Seven levels"),
    (13.57, "07  |  The outward wave"),
    (17.35, "08  |  A larger lattice"),
    (19.55, "09  |  The question"),
    (23.75, "10  |  Hold")
):
    scene.timeline_markers.new(name, frame=frame(t))


# ---------------------------------------------------------------------------
# Procedural night sky: a very dark, turbulent celestial background
# ---------------------------------------------------------------------------

world = bpy.data.worlds.new("The dark between stars")
scene.world = world
world.use_nodes = True
world.color = (0.002, 0.004, 0.012)
wt = world.node_tree
wt.nodes.clear()
wo = node(wt, "ShaderNodeOutputWorld", 720, 0)
wb = node(wt, "ShaderNodeBackground", 500, 0)
wb.inputs["Strength"].default_value = 0.82
tc = node(wt, "ShaderNodeTexCoord", -1000, 0)

large_noise = node(wt, "ShaderNodeTexNoise", -780, 180, "Nebular masses")
large_noise.inputs["Scale"].default_value = 3.7
large_noise.inputs["Detail"].default_value = 7.0
large_noise.inputs["Roughness"].default_value = 0.63
large_noise.inputs["Distortion"].default_value = 0.32

fine_noise = node(wt, "ShaderNodeTexNoise", -780, -155, "Interstellar dust")
fine_noise.inputs["Scale"].default_value = 17.0
fine_noise.inputs["Detail"].default_value = 5.0
fine_noise.inputs["Roughness"].default_value = 0.68
fine_noise.inputs["Distortion"].default_value = 0.42

wire(wt, tc, "Generated", large_noise, "Vector")
wire(wt, tc, "Generated", fine_noise, "Vector")

cloud_product = node(wt, "ShaderNodeMath", -475, 45)
cloud_product.operation = "MULTIPLY"
wire(wt, large_noise, "Fac", cloud_product, 0)
wire(wt, fine_noise, "Fac", cloud_product, 1)

sky_ramp = node(wt, "ShaderNodeValToRGB", -225, 60, "Midnight / indigo / teal")
ramp = sky_ramp.color_ramp
ramp.interpolation = "EASE"
ramp.elements[0].position = 0.085
ramp.elements[0].color = (0.0005, 0.0013, 0.0044, 1.0)
ramp.elements[1].position = 0.52
ramp.elements[1].color = (0.075, 0.155, 0.205, 1.0)
for pos, rgb in (
    (0.185, (0.0015, 0.0036, 0.013)),
    (0.255, (0.0036, 0.0093, 0.028)),
    (0.315, (0.009, 0.024, 0.061)),
    (0.385, (0.020, 0.068, 0.116)),
    (0.455, (0.046, 0.111, 0.151))
):
    e = ramp.elements.new(pos)
    e.color = (*rgb, 1.0)
wire(wt, cloud_product, 0, sky_ramp, "Fac")
wire(wt, sky_ramp, "Color", wb, "Color")
wire(wt, wb, 0, wo, "Surface")


# ---------------------------------------------------------------------------
# Camera-space graphic design. Pixel-based, resolution-independent placement.
# ---------------------------------------------------------------------------

def screen_root(name, distance, coll):
    obj = empty(name, coll, camera)
    pixel = distance * SENSOR / (LENS * WIDTH)
    obj.location = (0.0, 0.0, -distance)
    obj.scale = (pixel, pixel, pixel)
    obj.empty_display_size = 0.001
    return obj


def screen_xy(x, y):
    return x - WIDTH * 0.5, HEIGHT * 0.5 - y


def screen_rect(name, parent, coll, mat, x, y, w, h):
    cx, cy = screen_xy(x, y)
    p = [
        (cx - w * 0.5, cy - h * 0.5, 0.0),
        (cx + w * 0.5, cy - h * 0.5, 0.0),
        (cx + w * 0.5, cy + h * 0.5, 0.0),
        (cx - w * 0.5, cy + h * 0.5, 0.0)
    ]
    return planar_object(name, p, [(0, 1, 2, 3)], coll, mat, parent)


def screen_mask(name, coll, distance, mask_function, envelope, color=VOID):
    parent = screen_root(name + " | Projection", distance, coll)
    mat = fade_material(name + " | Shader", color, envelope, field=True)
    geo = Geometry()
    nx, ny = 48, 28
    grid = []
    for j in range(ny + 1):
        row = []
        y = (j / ny - 0.5) * HEIGHT * 1.006
        for i in range(nx + 1):
            x = (i / nx - 0.5) * WIDTH * 1.006
            u = x / WIDTH + 0.5
            v = 0.5 - y / HEIGHT
            a = clamp(mask_function(u, v))
            row.append(geo.v((x, y, 0.0), (a, a, a)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            geo.face(grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
    obj = geo.mesh_object(name, coll, mat)
    obj.parent = parent
    camera_surface(obj)
    return obj


def title(name, body, parent, coll, material, x, y, size, max_width,
          centered=False, tracking=1.0, rise=None):
    data = bpy.data.curves.new(name + " | Editable font", type="FONT")
    data.body = body
    data.align_x = "LEFT"
    data.align_y = "CENTER"
    data.size = 1.0
    data.space_character = tracking
    data.resolution_u = 12
    data.extrude = 0.0
    data.bevel_depth = 0.0
    data.materials.append(material)
    obj = link_object(name, data, coll)
    obj.parent = parent
    camera_surface(obj)
    bpy.context.view_layer.update()
    bounds = [Vector(v) for v in obj.bound_box]
    xmin = min(v.x for v in bounds)
    xmax = max(v.x for v in bounds)
    ymin = min(v.y for v in bounds)
    ymax = max(v.y for v in bounds)
    natural_width = max(0.001, xmax - xmin)
    scale = min(size, max_width / natural_width)
    px, py = screen_xy(x, y)
    px -= (0.5 * (xmin + xmax) if centered else xmin) * scale
    py -= 0.5 * (ymin + ymax) * scale
    obj.scale = (scale, scale, scale)
    obj.location = (px, py, 0.0)
    if rise is not None:
        start, finish, amount = rise
        keys(obj, "location", [
            (start, (px, py - amount, 0.0)),
            (finish, (px, py, 0.0))
        ])
    obj["Maximum projected width in pixels"] = max_width
    return obj


def screen_hexes(name, parent, coll, mat, centers):
    geo = Geometry()
    for x, y, radius, color in centers:
        xx, yy = screen_xy(x, y)
        geo.polygon(ring_points(xx, yy, 0.0, radius), color)
    obj = geo.mesh_object(name, coll, mat)
    obj.parent = parent
    camera_surface(obj)
    return obj


def screen_hex_outline(name, parent, coll, mat, x, y, radius, thickness):
    xx, yy = screen_xy(x, y)
    positions = ring_points(xx, yy, 0.0, radius)
    positions += ring_points(xx, yy, 0.0, radius - thickness)
    faces = [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)]
    return planar_object(name, positions, faces, coll, mat, parent)


def capsule(name, parent, coll, mat, width, height):
    radius = 0.5 * height
    half_straight = 0.5 * width - radius
    positions = []
    for i in range(17):
        a = -pi * 0.5 + pi * i / 16.0
        positions.append((half_straight + radius * cos(a), radius * sin(a), 0.0))
    for i in range(17):
        a = pi * 0.5 + pi * i / 16.0
        positions.append((-half_straight + radius * cos(a), radius * sin(a), 0.0))
    return planar_object(name, positions, [tuple(range(len(positions)))], coll, mat, parent)


screen_mask(
    "Lens | Soft edge falloff", C_VIGNETTE, 3.60,
    lambda u, v: 0.52 * smooth(
        0.32, 1.97, (2.0 * u - 1.0) ** 2 + (2.0 * v - 1.0) ** 2
    ),
    [(0.0, 1.0), (23.95, 1.0)],
    (0.0005, 0.0012, 0.0040)
)

opening_hold = [(0.0, 1.0), (5.35, 1.0), (6.14, 0.0)]
opening_detail = [(0.0, 0.0), (0.32, 0.0), (1.22, 1.0), (5.32, 1.0), (6.04, 0.0)]
opening_rule = [(0.0, 0.0), (0.73, 0.0), (1.66, 1.0), (5.35, 1.0), (6.06, 0.0)]

screen_mask(
    "Opening | Midnight gradient", C_OPEN, 2.92,
    lambda u, v: 0.965 * (1.0 - smooth(0.347, 0.610, u)),
    [(0.0, 1.0), (5.38, 1.0), (6.31, 0.0)],
    (0.0023, 0.0062, 0.0160)
)
open_type = screen_root("Opening | Type plane", 1.46, C_OPEN)
open_ornament = screen_root("Opening | Graphic plane", 1.66, C_OPEN)

m_open_white = fade_material("Type | Opening white", PEARL, opening_hold)
m_open_gold = fade_material("Type | Opening gold", TYPE_GOLD, opening_hold)
m_open_info = fade_material("Type | Upper bound", (1.49, 1.71, 1.94), opening_detail)
m_open_rule = fade_material("Type | Distance rule", TYPE_SOFT, opening_rule)
m_swatches = fade_material("Type | Seven chromatic swatches", None, opening_detail)

screen_rect("Opening | Gold rule", open_ornament, C_OPEN, m_open_gold, 158, 224, 68, 3.0)
title(
    "Opening | Subject", "HADWIGER-NELSON  /  THE PLANE",
    open_type, C_OPEN, m_open_gold, 216, 224, 25.0, 556, tracking=1.17
)
title(
    "Opening | Seven colours", "Seven colours",
    open_type, C_OPEN, m_open_white, 119, 359, 103.0, 681
)
title(
    "Opening | Sufficiency", "suffice.",
    open_type, C_OPEN, m_open_white, 119, 466, 103.0, 670
)
screen_hexes(
    "Opening | Palette key", open_ornament, C_OPEN, m_swatches,
    [(143 + 49 * i, 575, 17.5, mul(c, 1.72)) for i, c in enumerate(PALETTE)]
)
title(
    "Opening | Bound not equality", "This tiling gives an upper bound of 7.",
    open_type, C_OPEN, m_open_info, 123, 674, 34.0, 685,
    rise=(0.33, 1.24, 13.0)
)
title(
    "Opening | Unit-distance condition", "Points one unit apart differ in colour.",
    open_type, C_OPEN, m_open_rule, 123, 735, 33.0, 677,
    rise=(0.76, 1.68, 13.0)
)

fold_label = [(6.12, 0.0), (6.86, 1.0), (14.36, 1.0), (15.15, 0.0)]
fold_levels = [(9.94, 0.0), (10.88, 1.0), (14.33, 1.0), (15.11, 0.0)]
screen_mask(
    "Transition | Local contrast", C_FOLD, 2.85,
    lambda u, v: (
        0.88 * (1.0 - smooth(0.230, 0.492, u))
        * (1.0 - smooth(0.132, 0.370, v))
    ),
    fold_label
)
fold_type = screen_root("Transition | Type plane", 1.48, C_FOLD)
fold_graphics = screen_root("Transition | Graphic plane", 1.67, C_FOLD)
m_fold_gold = fade_material("Type | Metaphor gold", TYPE_GOLD, fold_label)
m_fold_white = fade_material("Type | Level count", PEARL, fold_levels)
screen_rect("Transition | Accent", fold_graphics, C_FOLD, m_fold_gold, 150, 82, 62, 2.7)
title(
    "Transition | Explicit qualification", "Speculative visual metaphor",
    fold_type, C_FOLD, m_fold_gold, 119, 126, 33.0, 600,
    tracking=1.055, rise=(6.12, 6.91, 14.0)
)
title(
    "Transition | Seven levels", "Seven levels",
    fold_type, C_FOLD, m_fold_white, 116, 202, 69.0, 630,
    rise=(9.94, 10.92, 18.0)
)

end_veil = [(18.94, 0.0), (20.22, 1.0), (23.95, 1.0)]
end_question = [(19.28, 0.0), (20.37, 1.0), (23.95, 1.0)]
end_caption = [(19.93, 0.0), (20.92, 1.0), (23.95, 1.0)]
end_symbol = [(19.02, 0.0), (19.97, 1.0), (23.95, 1.0)]

screen_mask(
    "Closing | Celestial negative space", C_END, 2.78,
    lambda u, v: (
        0.886 * (1.0 - smooth(0.259, 0.530, v))
        * (0.70 + 0.30 * (1.0 - smooth(0.28, 0.54, abs(u - 0.5))))
    ),
    end_veil,
    (0.0010, 0.0027, 0.0085)
)
end_type = screen_root("Closing | Type plane", 1.43, C_END)
end_art = screen_root("Closing | Graphic plane", 1.67, C_END)
m_end_white = fade_material("Type | Final question", PEARL, end_question)
m_end_soft = fade_material("Type | Scientific disclaimer", TYPE_SOFT, end_caption)
m_end_gold = fade_material("Type | Final gold ornament", TYPE_GOLD, end_symbol)

screen_rect("Closing | Left rule", end_art, C_END, m_end_gold, 879, 125, 93, 2.0)
screen_rect("Closing | Right rule", end_art, C_END, m_end_gold, 1041, 125, 93, 2.0)
screen_hex_outline("Closing | Hexagonal seal", end_art, C_END, m_end_gold, 960, 125, 15.7, 2.5)
title(
    "Closing | Question", "What if reality is layered?",
    end_type, C_END, m_end_white, 960, 229, 92.0, 1510,
    centered=True, tracking=1.015, rise=(19.28, 20.40, 22.0)
)
title(
    "Closing | Disclaimer", "A visual metaphor, not evidence of simulation.",
    end_type, C_END, m_end_soft, 960, 322, 36.0, 1400,
    centered=True, tracking=1.04, rise=(19.93, 20.94, 12.0)
)

for coll, beginning, ending in (
    (C_OPEN, None, 6.36),
    (C_FOLD, 6.08, 15.23),
    (C_END, 18.90, None)
):
    for obj in coll.objects:
        if obj.type in {"MESH", "FONT"}:
            render_window(obj, beginning, ending)


# ---------------------------------------------------------------------------
# Unit-length measuring arm. The two endpoints remain exactly 1 apart.
# ---------------------------------------------------------------------------

measure_env = [(0.0, 0.0), (0.56, 0.0), (1.24, 1.0), (5.24, 1.0), (5.87, 0.0)]
measure_tag_env = [(0.0, 0.0), (0.83, 0.0), (1.46, 1.0), (5.21, 1.0), (5.82, 0.0)]
m_measure_ink = fade_material("Instrument | Obsidian outline", DARK, measure_env)
m_measure_light = fade_material("Instrument | Ivory", (2.25, 2.18, 1.87), measure_env)
m_measure_dot = fade_material("Instrument | Centre light", (2.25, 1.23, 0.37), measure_env)
m_badge = fade_material("Instrument | Label backing", (0.0025, 0.0060, 0.0140), measure_tag_env)
m_badge_text = fade_material("Instrument | Unit label", PEARL, measure_tag_env)

measure = empty("MEASURE | Exact unit-vector pivot", C_MEASURE)
measure.location = (0.0, 0.0, 0.004)
measure.rotation_mode = "XYZ"
measure["Distance"] = 1.0
measure["Endpoint A"] = "(0,0)"
measure["Endpoint B"] = "(cos(theta),sin(theta))"
measure["Interpretation"] = "The endpoints must receive different colours."

endpoint_a = empty("Endpoint A | Fixed tile centre", C_MEASURE, measure)
endpoint_b = empty("Endpoint B | Unit circle", C_MEASURE, measure)
endpoint_a.location = (0.0, 0.0, 0.0)
endpoint_b.location = (1.0, 0.0, 0.0)
endpoint_a.empty_display_size = 0.025
endpoint_b.empty_display_size = 0.025

for label, width, z, mat in (
    ("Dark under-stroke", 0.052, 0.0000, m_measure_ink),
    ("One-unit stroke", 0.0215, 0.0016, m_measure_light)
):
    p = [
        (0.0, -width * 0.5, z),
        (1.0, -width * 0.5, z),
        (1.0, width * 0.5, z),
        (0.0, width * 0.5, z)
    ]
    planar_object("Instrument | " + label, p, [(0, 1, 2, 3)], C_MEASURE, mat, measure)

for i, x in enumerate((0.0, 1.0)):
    for j, (rad, z, mat) in enumerate((
        (0.096, 0.0030, m_measure_ink),
        (0.074, 0.0045, m_measure_light),
        (0.043, 0.0060, m_measure_ink),
        (0.019, 0.0075, m_measure_dot)
    )):
        p, faces = disk_geometry(x, 0.0, z, rad, 56)
        planar_object(
            "Instrument | Endpoint %s ring %d" % ("AB"[i], j + 1),
            p, faces, C_MEASURE, mat, measure
        )

badge_back = screen_root("Instrument | Floating label backing", 1.94, C_MEASURE)
badge_front = screen_root("Instrument | Floating label type", 1.62, C_MEASURE)
badge_b = empty("Instrument | Backing anchor", C_MEASURE, badge_back)
badge_f = empty("Instrument | Type anchor", C_MEASURE, badge_front)
capsule("Instrument | Capsule", badge_b, C_MEASURE, m_badge, 134.0, 57.0)
title(
    "Instrument | One unit", "1 unit",
    badge_f, C_MEASURE, m_badge_text, 960, 540, 37.0, 101.0, centered=True
)


def measure_angle(t):
    return radians(
        -12.0
        + 11.0 * smooth(0.75, 2.38, t)
        + 63.0 * smooth(2.47, 5.12, t)
    )


for f in range(1, frame(5.96) + 1):
    t = seconds(f)
    a = measure_angle(t)
    measure.rotation_euler = (0.0, 0.0, a)
    measure.keyframe_insert(data_path="rotation_euler", frame=f)
    loc, rot = camera_state(t)
    span = (loc.z - 0.008) * SENSOR / LENS
    bx = (0.5 * cos(a) - loc.x) * WIDTH / span - 84.0 * sin(a)
    by = (0.5 * sin(a) - loc.y) * WIDTH / span + 84.0 * cos(a)
    for anchor in (badge_b, badge_f):
        anchor.location = (bx, by, 0.0)
        anchor.keyframe_insert(data_path="location", frame=f)

linear_animation(measure, {"rotation_euler"})
linear_animation(badge_b, {"location"})
linear_animation(badge_f, {"location"})
for obj in C_MEASURE.objects:
    if obj.type in {"MESH", "FONT"}:
        render_window(obj, 0.48, 5.96)


# ---------------------------------------------------------------------------
# Hero sheet. The outer boundary of every cell has exactly radius 0.48.
#
# At the opening the annular inner vertices coincide at each cell centre.
# The face fans therefore fill every hexagon, edge to edge. The bevel is
# internal to the mathematical hexagon; it does not shrink the tiling.
#
# Seven disjoint, congruent axial patches form the visible sheet. Their
# original global q and r coordinates determine the opening colours.
# ---------------------------------------------------------------------------

LEVEL_COLORS = [4, 3, 2, 1, 0, 6, 5]


def add_hero_tile(geo, x, y, q, r, local_q, local_r, level):
    day = PALETTE[tile_color(q, r)]
    layer = PALETTE[LEVEL_COLORS[level]]
    accent = GOLD if level in (0, 3, 4, 6) else CYAN
    darkness = (0.0031, 0.0058, 0.0120)
    body = add((0.011, 0.022, 0.041), mul(layer, 0.235), mul(day, 0.046))
    metal = add((0.010, 0.017, 0.032), mul(layer, 0.070))
    hot = add(mul(layer, 2.42), mul(accent, 1.03))
    inner_light = add(mul(layer, 0.89), mul(accent, 0.76))
    aperture = 0.462 + 0.046 * hex_norm(local_q, local_r)
    if local_q == 0 and local_r == 0:
        aperture = 0.49

    day_bevel = add(mul(day, 1.40), (0.045, 0.059, 0.075))
    profile = [
        (1.000, 0.000, darkness, mul(hot, 1.35), False),
        (1.000, 0.010, darkness, mul(hot, 1.30), False),
        (1.000, 0.015, darkness, mul(metal, 0.60), False),
        (1.000, 0.041, darkness, metal, False),
        (0.985, 0.062, darkness, mul(metal, 1.35), False),
        (0.973, 0.073, mul(day, 0.31), mul(body, 0.88), False),
        (0.964, 0.079, day_bevel, mul(hot, 1.43), False),
        (0.944, 0.082, add(mul(day, 1.23), (0.018, 0.024, 0.030)), hot, False),
        (0.931, 0.082, mul(day, 0.92), body, False),
        (aperture + 0.059, 0.082, mul(day, 1.24), mul(body, 1.36), True),
        (aperture + 0.041, 0.081, mul(day, 1.22), mul(inner_light, 1.30), True),
        (aperture + 0.021, 0.077, day, inner_light, True),
        (aperture, 0.052, darkness, mul(metal, 1.25), True),
        (aperture, 0.000, darkness, mul(metal, 0.37), True)
    ]

    for sign in (1.0, -1.0):
        previous = None
        for radius_fraction, depth, day_color, night_color, collapses in profile:
            ring = []
            for cx, cy in HEX_UNIT:
                p = (
                    x + RADIUS * radius_fraction * cx,
                    y + RADIUS * radius_fraction * cy,
                    sign * depth
                )
                closed = (x, y, sign * depth) if collapses else p
                daylight = 1.0 if collapses else 1.0 + 0.071 * cy - 0.047 * cx
                nocturnal = 1.0 + 0.115 * cy - 0.075 * cx
                ring.append(geo.v(
                    p, mul(day_color, daylight), mul(night_color, nocturnal), closed
                ))
            if previous is not None:
                geo.bridge(previous, ring, sign < 0)
            previous = ring


def layer_spin(level):
    return radians(0.0 if level == 0 else (level - 3.0) * 2.15)


def petal_transform(t, level, phi):
    if level == 0:
        return Vector((0.0, 0.0, lift_base(t))), Quaternion((1.0, 0.0, 0.0, 0.0))
    delay = 0.104 * level
    folded = smooth(7.69 + delay, 10.58 + delay, t)
    theta = pi * folded
    spread = smooth(6.87 + 0.025 * level, 8.46 + 0.025 * level, t)
    seat = smooth(9.99 + delay, 12.35 + delay, t)
    radial = (PATCH_DISTANCE + 1.58 * spread) * (1.0 - seat)
    radial += 0.16 * sin(theta) * (1.0 - seat)
    climb = smooth(7.32 + 0.062 * level, 10.31 + 0.062 * level, t)
    height = lift_base(t) + LEVEL_GAP * level * climb + 2.04 * sin(theta)
    location = Vector((radial * cos(phi), radial * sin(phi), height))
    hinge = Vector((-sin(phi), cos(phi), 0.0))
    flip = Quaternion(hinge, -theta)
    registration = pi / 3.0 - 2.0 * PATCH_ANGLE + layer_spin(level)
    twist = Quaternion((0.0, 0.0, 1.0), registration * folded)
    return location, twist @ flip


hero_objects = []
for patch_index, (q0, r0) in enumerate(PATCH_CENTERS):
    level = LEVEL_BY_PATCH[patch_index]
    px, py = axial_xy(q0, r0)
    phi = atan2(py, px) if patch_index else 0.0
    geo = Geometry(morph=True, dual=True)
    global_q = array("i")
    global_r = array("i")
    global_color = array("i")
    for lq, lr in hex_disk(PATCH_RADIUS):
        q, r = q0 + lq, r0 + lr
        x, y = axial_xy(lq, lr)
        before = len(geo.p)
        add_hero_tile(geo, x, y, q, r, lq, lr, level)
        count = len(geo.p) - before
        global_q.extend([q] * count)
        global_r.extend([r] * count)
        global_color.extend([tile_color(q, r)] * count)

    iris_start = 7.75 if level == 0 else 8.22 + 0.076 * level
    iris_end = 9.92 if level == 0 else 10.42 + 0.083 * level
    obj = geo.mesh_object(
        "LEVEL %d | 61 precision hexagons" % (level + 1),
        C_TILES, M_TILE, (iris_start, iris_end, "Closed Euclidean faces")
    )
    for name, values in (
        ("axial_q", global_q), ("axial_r", global_r), ("colour_index", global_color)
    ):
        attr = obj.data.attributes.new(name=name, type="INT", domain="POINT")
        attr.data.foreach_set("value", values)

    obj["Level"] = level + 1
    obj["Number of tiles"] = 61
    obj["Patch axial origin"] = "%d, %d" % (q0, r0)
    obj["Radius"] = RADIUS
    obj["Spacing"] = STEP
    obj["Colouring"] = "(q + 3*r) % 7"
    obj["Opening"] = "Solid hexagonal faces with shared mathematical boundaries"
    obj.rotation_mode = "QUATERNION"
    previous_quaternion = None
    for f in range(frame(6.20), frame(13.18) + 1):
        t = seconds(f)
        loc, quat = petal_transform(t, level, phi)
        if previous_quaternion is not None and quat.dot(previous_quaternion) < 0.0:
            quat.negate()
        previous_quaternion = quat.copy()
        obj.location = loc
        obj.rotation_quaternion = quat
        obj.keyframe_insert(data_path="location", frame=f)
        obj.keyframe_insert(data_path="rotation_quaternion", frame=f)
    linear_animation(obj, {"location", "rotation_quaternion"})
    hero_objects.append(obj)

del geo, global_q, global_r, global_color


# ---------------------------------------------------------------------------
# Luminous suspension threads and crystalline heart
# ---------------------------------------------------------------------------

spine_geo = Geometry()
add_tube(
    spine_geo, (0.0, 0.0, -0.10), (0.0, 0.0, 6.0 * LEVEL_GAP + 0.10),
    0.034, (7.20, 4.65, 1.94), 8
)
for j in range(6):
    a = j * pi / 3.0
    x, y = 0.151 * cos(a), 0.151 * sin(a)
    tint = CYAN if j % 2 else GOLD
    add_tube(
        spine_geo, (x, y, 0.0), (x, y, 6.0 * LEVEL_GAP),
        0.0085, mul(tint, 2.60), 4
    )

for k in range(7):
    z = k * LEVEL_GAP
    add_jewel(spine_geo, (0.0, 0.0, z), 0.145, 0.225, (5.40, 3.50, 1.61))
    if k < 6:
        add_jewel(
            spine_geo, (0.0, 0.0, z + 0.5 * LEVEL_GAP),
            0.062, 0.126, (2.05, 4.75, 6.30)
        )
    for j in range(6):
        a = j * pi / 3.0 + layer_spin(k)
        radius = 4.0 * STEP
        x = radius * cos(a)
        y = radius * sin(a)
        tint = GOLD if (j + k) % 3 == 0 else CYAN
        add_jewel(
            spine_geo, (x, y, z + 0.01),
            0.050, 0.088, mul(tint, 3.2)
        )
        if k < 6:
            b = j * pi / 3.0 + layer_spin(k + 1)
            nx, ny = radius * cos(b), radius * sin(b)
            add_tube(
                spine_geo,
                (x, y, z + 0.085), (nx, ny, z + LEVEL_GAP - 0.085),
                0.0105, mul(tint, 0.67), 4
            )

spine = spine_geo.mesh_object("Spine | Seven suspended chambers", C_SPINE, M_FLUX)
spine.location = (0.0, 0.0, BASE_Z)
keys(spine, "scale", [
    (11.31, (0.001, 0.001, 0.001)),
    (11.91, (0.46, 0.46, 0.30)),
    (12.96, (1.0, 1.0, 1.0))
])
object_power(spine, [(11.33, 0.04), (12.96, 1.42), (13.88, 1.0), (23.95, 1.08)])
render_window(spine, 11.31)
del spine_geo

# A thin pulse ascends the central spindle once the structure has seated.
pulse_geo = Geometry()
add_jewel(pulse_geo, (0.0, 0.0, 0.0), 0.15, 0.31, (6.9, 9.5, 12.5))
pulse = pulse_geo.mesh_object("Spine | Travelling light pulse", C_SPINE, M_FLUX)
keys(pulse, "location", [
    (12.28, (0.0, 0.0, BASE_Z - 0.1)),
    (14.10, (0.0, 0.0, BASE_Z + 6.0 * LEVEL_GAP + 0.13))
])
keys(pulse, "scale", [
    (12.26, (0.01, 0.01, 0.01)),
    (12.63, (1.0, 1.0, 1.0)),
    (13.77, (1.0, 1.0, 1.0)),
    (14.16, (0.01, 0.01, 0.01))
])
render_window(pulse, 12.25, 14.17)
del pulse_geo


# ---------------------------------------------------------------------------
# Lighting: practical, shadow-free area sources for the bevelled hero geometry
# ---------------------------------------------------------------------------

def area_light(name, position, target, color, energy, size):
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "DISK"
    data.size = size
    data.color = color
    data.use_shadow = False
    obj = link_object(name, data, C_LIGHTS)
    obj.location = position
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    keys(data, "energy", [
        (0.0, energy * 0.025),
        (5.96, energy * 0.025),
        (8.40, energy * 0.89),
        (12.28, energy),
        (16.40, energy * 0.84)
    ])
    return obj


area_light(
    "Light | Warm upper key", (-5.5, -6.0, 15.2), CENTER,
    (1.0, 0.65, 0.36), 700.0, 7.5
)
area_light(
    "Light | Cyan rim", (8.0, 4.2, 10.6), CENTER,
    (0.21, 0.68, 1.0), 950.0, 6.1
)
area_light(
    "Light | Golden rear edge", (-6.4, 7.1, 5.4), CENTER,
    (1.0, 0.46, 0.20), 660.0, 5.0
)

core_light_data = bpy.data.lights.new("Light | Chamber core", "POINT")
core_light_data.color = (1.0, 0.54, 0.22)
core_light_data.shadow_soft_size = 1.15
core_light_data.use_shadow = False
core_light = link_object("Light | Chamber core", core_light_data, C_LIGHTS)
core_light.location = CENTER
keys(core_light_data, "energy", [
    (10.8, 0.0), (12.85, 115.0), (13.83, 58.0), (16.9, 35.0)
])


# ---------------------------------------------------------------------------
# Interstellar depth. The far field is batched into a single stellar mesh.
# The closer dust field moves relative to the camera rather than following it.
# ---------------------------------------------------------------------------

rng = random.Random(720143)
far_stars = Geometry()
star_halos = Geometry(dual=True)

for i in range(8400):
    sample_t = rng.uniform(6.5, 24.0)
    u, v, back = camera_axes(sample_t)
    ray = (
        -back
        + u * rng.uniform(-0.702, 0.702)
        + v * rng.uniform(-0.485, 0.485)
    ).normalized()
    radius = rng.uniform(1150.0, 2320.0)
    p = CENTER + ray * radius
    probability = rng.random()
    if probability < 0.24:
        tint = mix(GOLD, (1.35, 1.0, 0.58), rng.random())
    elif probability < 0.64:
        tint = mix(CYAN, (0.73, 0.94, 1.32), rng.random())
    else:
        tint = (0.86, 0.95, 1.19)
    strength_seed = rng.random()
    brightness = 0.44 + 2.85 * strength_seed ** 3 + 8.5 * strength_seed ** 24
    angular_size = 0.000132 + 0.000285 * rng.random() ** 1.9
    flare = strength_seed > 0.987
    if flare:
        angular_size *= 1.57
    add_spark(
        far_stars, p, u, v, radius * angular_size,
        mul(tint, brightness), flare
    )
    if strength_seed > 0.978:
        add_halo(
            star_halos, p + ray * 0.4, u, v,
            radius * rng.uniform(0.008, 0.023), tint,
            rng.uniform(0.08, 0.20), 12
        )

far_obj = far_stars.mesh_object("Sky | 8,400 distant suns", C_SPACE, M_FLUX)
object_power(far_obj, [(6.05, 0.24), (8.06, 1.0), (15.0, 1.08), (23.95, 1.18)])
render_window(far_obj, 6.00)
far_halo_obj = star_halos.mesh_object("Sky | Starlight coronas", C_SPACE, M_HALO)
camera_surface(far_halo_obj)
keys(far_halo_obj, "color", [
    (6.0, (1.0, 1.0, 1.0, 0.0)),
    (8.0, (1.0, 1.0, 1.0, 0.96)),
    (23.95, (1.0, 1.0, 1.0, 1.0))
])
render_window(far_halo_obj, 6.0)
del far_stars, star_halos

FINAL_YAW = radians(59.0)
LOCAL_U = Vector((cos(FINAL_YAW), sin(FINAL_YAW), 0.0))
LOCAL_V = Vector((-sin(FINAL_YAW), cos(FINAL_YAW), 0.0))
LOCAL_Z = Vector((0.0, 0.0, 1.0))

dust = Geometry()
rng = random.Random(84845)
for i in range(3550):
    distance = 14.0 + 535.0 * rng.random() ** 1.77
    azimuth = rng.random() * TAU
    vertical = rng.uniform(-0.78, 0.78)
    horizontal = sqrt(1.0 - vertical * vertical)
    x = horizontal * cos(azimuth)
    y = horizontal * sin(azimuth)
    z = vertical
    if y < -0.48 and abs(x) < 0.56 and -0.08 < z < 0.72:
        y = abs(y)
    p = CENTER + distance * (x * LOCAL_U + y * LOCAL_V + z * LOCAL_Z)
    tint = GOLD if rng.random() < 0.45 else CYAN
    tint = mix(tint, (0.95, 1.01, 1.15), rng.random() * 0.63)
    rad = (0.008 + distance * 0.00040) * rng.uniform(0.50, 1.57)
    sample = rng.random()
    color = mul(tint, 0.8 + 3.25 * sample ** 3 + 4.0 * sample ** 23)
    add_spark(
        dust, p, LOCAL_U,
        0.24 * LOCAL_V + 0.97 * LOCAL_Z,
        rad, color, sample > 0.987
    )

dust_obj = dust.mesh_object("Space | 3,550 parallax motes", C_SPACE, M_FLUX)
object_power(dust_obj, [
    (6.24, 0.05), (8.45, 0.82), (13.65, 0.98), (20.20, 1.22), (23.95, 1.08)
])
keys(dust_obj, "rotation_euler", [
    (6.10, (0.0, 0.0, -0.018)),
    (23.95, (0.0, 0.0, 0.044))
])
render_window(dust_obj, 6.22)
del dust

# Soft, optically thin coronas behind the assembled hero.
hero_haze = Geometry(dual=True)
hu, hv, hb = camera_axes(13.28)
add_halo(
    hero_haze, CENTER - hb * 7.0 + hu * 1.30 + hv * 0.65,
    hu, hv, 12.6, (0.045, 0.44, 0.91), 0.205, 32
)
add_halo(
    hero_haze, CENTER - hb * 6.7 - hu * 2.7 - hv * 1.87,
    hu, hv, 8.6, (0.94, 0.31, 0.062), 0.142, 32
)
add_halo(
    hero_haze, CENTER - hb * 6.9 + hv * 0.15,
    hu, hv, 4.7, (0.92, 0.67, 0.33), 0.11, 28
)
hero_haze_obj = hero_haze.mesh_object("Atmosphere | Aureole of the seven levels", C_SPACE, M_HALO)
camera_surface(hero_haze_obj)
keys(hero_haze_obj, "color", [
    (7.70, (1.0, 1.0, 1.0, 0.0)),
    (10.10, (1.0, 1.0, 1.0, 0.43)),
    (12.87, (1.0, 1.0, 1.0, 1.0)),
    (15.22, (1.0, 1.0, 1.0, 0.92)),
    (20.65, (1.0, 1.0, 1.0, 0.57))
])
render_window(hero_haze_obj, 7.62)
del hero_haze


# ---------------------------------------------------------------------------
# The expanding cosmos
#
# Thousands of cells are grouped into travelling wavefronts. Each batch
# has a single shape key: all vertices belonging to a particular macrocell
# start together at that cell's growth seed, then articulate outwards.
#
# The tessellated terrain has coherent, shared corner heights. Floating
# strata, seven-storey satellite structures and illuminated veins introduce
# larger and smaller scales without creating thousands of Blender objects.
# ---------------------------------------------------------------------------

MACRO_R = 4.66
MACRO_STEP = SQ3 * MACRO_R
WAVE_SECONDS = 0.155
GALAXY_UP = Vector((0.0, 0.283, 0.9591))
GALAXY_RIGHT = Vector((1.0, 0.0, 0.0))


def terrain(x, y):
    d = hypot(x, y)
    valley = -4.20 * (1.0 - smooth(5.0, 69.0, d))
    broad = (
        6.65 * sin(0.0317 * x + 0.0172 * y + 0.48)
        + 4.38 * cos(0.0388 * y - 0.0139 * x - 0.32)
        + 2.15 * sin(0.058 * x - 0.043 * y)
    )
    wings = 0.059 * max(0.0, abs(x) - 103.0)
    return valley + smooth(10.0, 123.0, d) * broad + wings


def growth_time(x, y, d):
    organic = (
        0.145 * sin(0.076 * x + 0.033 * y)
        + 0.105 * cos(0.049 * y - 0.021 * x)
        + 0.086 * sin(3.0 * atan2(y, x) - 0.024 * d)
    )
    return (
        13.48 + 1.485 * log(max(1.0, d / MACRO_STEP))
        + organic * smooth(7.5, 34.0, d)
    )


def flat_hex_band(geo, x, y, z, radius, width, color, slope_x=0.0,
                  slope_y=0.0, rotation=0.0):
    outer = []
    inner = []
    cr, sr = cos(rotation), sin(rotation)
    for cx, cy in HEX_UNIT:
        dx = cr * cx - sr * cy
        dy = sr * cx + cr * cy
        dz = slope_x * dx + slope_y * dy
        outer.append(geo.v(
            (x + dx * radius, y + dy * radius, z + dz * radius),
            mul(color, 0.68)
        ))
        inner.append(geo.v(
            (x + dx * (radius - width), y + dy * (radius - width),
             z + dz * (radius - width)),
            mul(color, 1.19)
        ))
    geo.bridge(outer, inner)


def light_thread(geo, x, y, bottom, top, width, color):
    if top <= bottom + 0.01:
        return
    a = geo.v((x - width, y, bottom), mul(color, 0.13))
    b = geo.v((x + width, y, bottom), mul(color, 0.13))
    c = geo.v((x + width * 0.48, y, top), color)
    d = geo.v((x - width * 0.48, y, top), color)
    geo.face(a, b, c, d)


def add_macrocell(geo, q, r, x, y, distance, random_source):
    rng = random_source
    angle = atan2(y, x)
    base_h = terrain(x, y)
    seed_radius = min(3.82, 0.478 * distance)
    seed_factor = 1.0 - seed_radius / distance
    geo.seed = (
        x * seed_factor,
        y * seed_factor,
        base_h - 0.35 - 0.30 * rng.random()
    )

    arm_phase = (
        3.0 * angle - 1.41 * log(1.0 + 0.042 * distance)
        - 0.0185 * distance + 0.56 * sin(0.033 * y)
    )
    arm = (0.5 + 0.5 * cos(arm_phase)) ** 4
    river = (
        0.5 + 0.5 * sin(
            0.046 * x + 0.034 * y + 1.05 * sin(0.042 * y - 0.015 * x)
        )
    ) ** 7

    temperature_field = (
        0.78 * sin(0.040 * x + 0.021 * y + 0.74 * cos(0.033 * y))
        + 0.57 * cos(0.040 * y - 0.014 * x)
        + 0.34 * sin(2.0 * angle - 0.031 * distance)
    )
    temperature = smooth(-0.37, 0.41, temperature_field)
    temperature = clamp(temperature + 0.13 * (rng.random() - 0.5))
    tint = mix(CYAN, GOLD, temperature)
    depth = 1.0 - 0.77 * smooth(114.0, 345.0, distance)
    edge_fade = 1.0 - 0.70 * smooth(267.0, 336.0, distance)
    attenuation = depth * edge_fade
    ordinary = 0.155 + 0.18 * rng.random()
    intensity = ordinary + 0.65 * arm + 0.55 * river
    if rng.random() < 0.046:
        intensity *= rng.uniform(1.45, 2.75)
    intensity *= attenuation
    if distance < 19.0:
        intensity *= 0.80
    rim_color = mul(tint, intensity)
    secondary = mix(tint, CYAN if temperature > 0.50 else GOLD, 0.17)

    rise = (rng.random() ** 13) * (0.32 + 1.72 * smooth(15.0, 100.0, distance))
    central_h = base_h + rise
    heights = []
    corner_light = []
    for dx, dy in HEX_UNIT:
        heights.append(terrain(x + MACRO_R * dx, y + MACRO_R * dy) + rise)
        corner_light.append(
            0.86 + 0.16 * cos(2.2 * dx + 1.6 * dy + 0.031 * x)
            + 0.09 * sin(0.037 * y + 2.8 * dx)
        )

    def surface_ring(fraction, offset, color, level=0, variation=1.0):
        ring = []
        for j, (dx, dy) in enumerate(HEX_UNIT):
            xx = x + MACRO_R * fraction * dx
            yy = y + MACRO_R * fraction * dy
            zz = central_h + (heights[j] - central_h) * fraction + offset
            if level:
                zz += level * (1.39 + 0.0455 * hypot(xx, yy))
            brightness = lerp(1.0, corner_light[j], variation)
            ring.append(geo.v((xx, yy, zz), mul(color, brightness)))
        return ring

    line_fraction = 0.015 + 0.031 * smooth(7.0, 115.0, distance)
    outer = surface_ring(0.998, 0.105, mul(rim_color, 0.71))
    inner = surface_ring(0.998 - line_fraction, 0.105, mul(rim_color, 1.43))
    bevel = surface_ring(0.984 - line_fraction, -0.145, mul(rim_color, 0.24))
    dark_base = add(
        (0.0027, 0.0060, 0.0140),
        mul(tint, attenuation * (0.006 + 0.014 * arm + 0.009 * river))
    )
    recess = surface_ring(0.971 - line_fraction, -0.50, mul(dark_base, 1.58))
    geo.bridge(outer, inner)
    geo.bridge(inner, bevel)
    geo.bridge(bevel, recess)

    if rise > 0.16:
        skirt = surface_ring(0.998, -rise - 0.41, mul(rim_color, 0.061))
        geo.bridge(skirt, outer)

    has_floor = rng.random() > (0.12 + 0.17 * smooth(38.0, 182.0, distance))
    if has_floor:
        center_index = geo.v(
            (x, y, central_h - 0.50),
            mul(dark_base, 0.67 + 0.26 * rng.random())
        )
        geo.fan(center_index, recess)
    elif rng.random() < 0.64:
        lower = surface_ring(0.929, -1.47, mul(rim_color, 0.17))
        geo.bridge(recess, lower)

    # Coherent floating terraces. The central sightline is intentionally open.
    crest = (
        sin(0.047 * x - 0.022 * y + 0.46)
        + 0.73 * cos(0.041 * y + 0.45 * sin(0.054 * x))
        + 0.30 * sin(0.071 * x + 0.035 * y)
    )
    upper_count = int(crest > 0.24) + int(crest > 0.88) + int(crest > 1.36)
    if distance < 21.0:
        upper_count = 0
    if y < 0.0 and abs(x) < 0.58 * abs(y) + 7.5:
        upper_count = 0
    if y > 0.0 and abs(x) < 0.285 * distance:
        upper_count = min(upper_count, 1)
    if distance > 266.0:
        upper_count = min(upper_count, 1)

    spacing = 1.39 + 0.0455 * distance
    for tier in range(1, upper_count + 1):
        tier_tint = mix(secondary, GOLD if tier == 3 else CYAN, 0.13 * tier)
        tier_glow = mul(
            tier_tint,
            (0.19 + 0.26 * arm + 0.16 * river) * attenuation
            * (1.10 - 0.13 * tier)
        )
        a = surface_ring(0.989, 0.09, mul(tier_glow, 0.48), tier)
        b = surface_ring(0.960 - line_fraction * 0.33, 0.09, mul(tier_glow, 1.42), tier)
        c = surface_ring(0.955 - line_fraction * 0.33, -0.24, mul(tier_glow, 0.27), tier)
        geo.bridge(a, b)
        geo.bridge(b, c)

    if upper_count and rng.random() < 0.47:
        corner = rng.randrange(6)
        dx, dy = HEX_UNIT[corner]
        xx, yy = x + MACRO_R * dx * 0.976, y + MACRO_R * dy * 0.976
        top = heights[corner] + upper_count * (1.39 + 0.0455 * hypot(xx, yy))
        light_thread(
            geo, xx, yy, heights[corner], top + 0.12,
            0.020 + 0.00036 * min(distance, 180.0),
            mul(secondary, 0.53 * attenuation)
        )

    # The small patterns are themselves pointy-top hexagonal lattices.
    slope_x = 0.5 * (terrain(x + 1.0, y) - terrain(x - 1.0, y))
    slope_y = 0.5 * (terrain(x, y + 1.0) - terrain(x, y - 1.0))
    micro = distance < 26.5 or rng.random() < 0.126
    tower = (
        (distance > 12.0 and rng.random() < 0.043 and upper_count == 0)
        or (12.0 < distance < 19.0 and y > 0.0 and abs(x) > 3.0)
    )
    if tower:
        for level in range(7):
            fraction = level / 6.0
            rad = 1.87 + 0.19 * sin(pi * fraction)
            z = central_h + 0.15 + level * (0.63 + 0.15 * rng.random())
            tower_tint = mix(tint, CYAN if level < 3 else GOLD, 0.22)
            flat_hex_band(
                geo, x, y, z, rad, 0.080 + 0.029 * fraction,
                mul(tower_tint, (0.35 + 0.30 * fraction) * attenuation),
                slope_x * 0.44, slope_y * 0.44, 0.035 * level
            )
        light_thread(
            geo, x, y, central_h - 0.16, central_h + 4.97,
            0.055, mul(tint, 1.21 * attenuation)
        )
        add_spark(
            geo, (x, y, central_h + 5.04), GALAXY_RIGHT, GALAXY_UP,
            0.118, mul(tint, 6.5 * attenuation), True
        )
    elif micro:
        micro_radius = 1.305
        for mq, mr in hex_disk(1):
            mx = SQ3 * micro_radius * (mq + 0.5 * mr)
            my = 1.5 * micro_radius * mr
            z = central_h - 0.185 + slope_x * mx + slope_y * my
            micro_brightness = 0.14 + 0.10 * rng.random() + 0.10 * arm
            flat_hex_band(
                geo, x + mx, y + my, z, micro_radius * 0.985,
                0.044 + 0.029 * smooth(18.0, 140.0, distance),
                mul(secondary, micro_brightness * attenuation),
                slope_x, slope_y
            )
    elif rng.random() < 0.095:
        flat_hex_band(
            geo, x, y, central_h - 0.105, MACRO_R * 0.67,
            0.075, mul(secondary, 0.16 * attenuation), slope_x, slope_y
        )

    # Small, bright anchor stars at lattice intersections.
    if rng.random() < 0.37 + 0.37 * arm + 0.12 * river:
        corner = rng.randrange(6)
        dx, dy = HEX_UNIT[corner]
        xx = x + MACRO_R * dx * 0.974
        yy = y + MACRO_R * dy * 0.974
        zz = heights[corner] + 0.25
        if upper_count and rng.random() < 0.62:
            zz += upper_count * (1.39 + 0.0455 * hypot(xx, yy))
        size = (0.041 + 0.00054 * min(distance, 205.0)) * rng.uniform(0.73, 1.66)
        mag = (3.40 + 9.20 * rng.random() ** 2) * (0.46 + 0.54 * attenuation)
        colour = mix(tint, (1.16, 1.01, 0.80), 0.18)
        add_spark(
            geo, (xx, yy, zz), GALAXY_RIGHT, GALAXY_UP,
            size, mul(colour, mag), rng.random() < 0.137
        )

    # A few particles hanging above the illuminated currents.
    if rng.random() < 0.24 + 0.39 * river:
        px = x + rng.uniform(-2.65, 2.65)
        py = y + rng.uniform(-2.65, 2.65)
        pz = central_h + rng.uniform(0.5, 2.2) + rng.random() ** 2 * min(11.0, 0.08 * distance)
        if upper_count:
            pz += rng.random() * upper_count * spacing
        size = 0.033 + min(0.081, distance * 0.00029)
        add_spark(
            geo, (px, py, pz), GALAXY_RIGHT, GALAXY_UP,
            size, mul(secondary, rng.uniform(1.65, 5.4) * attenuation), False
        )


waves = defaultdict(list)
galaxy_rng = random.Random(18052027)
for q, r in hex_disk(48):
    if q == 0 and r == 0:
        continue
    x = MACRO_STEP * (q + 0.5 * r)
    y = 1.5 * MACRO_R * r
    d = hypot(x, y)
    if d > 341.0 or y < -232.0 or abs(x) > 284.0:
        continue
    if d > 274.0 and galaxy_rng.random() < 0.43 * smooth(274.0, 341.0, d):
        continue
    t = growth_time(x, y, d)
    group = max(0, int(round((t - 13.48) / WAVE_SECONDS)))
    waves[group].append((q, r, x, y, d))

galaxy_cell_count = 0
galaxy_vertex_count = 0

for group in sorted(waves):
    batch = Geometry(morph=True)
    rng = random.Random(920110 + 7919 * group)
    items = waves[group]
    for q, r, x, y, d in items:
        add_macrocell(batch, q, r, x, y, d, rng)
    start_time = 13.48 + group * WAVE_SECONDS
    finish_time = start_time + 0.96 + 0.21 * smooth(0.0, 32.0, group)
    obj = batch.mesh_object(
        "Wave %02d | %d honeycomb sites" % (group + 1, len(items)),
        C_UNIVERSE, M_FLUX, (start_time, finish_time, "Unexpanded seeds")
    )
    obj.location = CENTER
    obj.rotation_euler = (0.0, 0.0, FINAL_YAW)
    obj["Growth begins at seconds"] = start_time
    obj["Number of macrocells"] = len(items)
    obj["Wave index"] = group
    power_schedule = [
        (start_time, 0.48),
        (start_time + 0.31, 2.86),
        (start_time + 0.78, 1.56),
        (finish_time + 0.36, 1.0)
    ]
    if finish_time + 0.64 < 22.1:
        power_schedule.extend([
            (22.12, 1.02 + 0.055 * sin(0.73 * group)),
            (23.95, 0.995 + 0.047 * cos(0.65 * group))
        ])
    object_power(obj, power_schedule)
    render_window(obj, start_time)
    galaxy_cell_count += len(items)
    galaxy_vertex_count += len(batch.p)
    del batch

scene["Cosmic macrocells"] = galaxy_cell_count
scene["Cosmic wavefront objects"] = len(waves)
scene["Cosmic geometry vertices"] = galaxy_vertex_count

# Additional soft illumination along the two large currents. These are
# camera-facing scattering discs, not volumetric ray marching.
nebula_geo = Geometry(dual=True)
rng = random.Random(664312)
for i in range(46):
    side = -1.0 if i % 2 else 1.0
    y = rng.uniform(-40.0, 238.0)
    x = side * rng.uniform(39.0, 172.0) + 19.0 * sin(y * 0.024)
    z = terrain(x, y) + rng.uniform(1.0, 13.0)
    tint = CYAN if (i % 5 in (0, 1, 3)) else GOLD
    tint = mix(tint, (0.11, 0.18, 0.37), 0.22)
    add_halo(
        nebula_geo, (x, y, z), GALAXY_RIGHT, GALAXY_UP,
        rng.uniform(9.5, 31.0), tint, rng.uniform(0.028, 0.082), 16
    )
nebula = nebula_geo.mesh_object("Atmosphere | Distant luminous currents", C_SPACE, M_HALO)
nebula.location = CENTER
nebula.rotation_euler = (0.0, 0.0, FINAL_YAW)
camera_surface(nebula)
keys(nebula, "color", [
    (15.67, (1.0, 1.0, 1.0, 0.0)),
    (17.85, (1.0, 1.0, 1.0, 0.56)),
    (20.43, (1.0, 1.0, 1.0, 1.0)),
    (23.95, (1.0, 1.0, 1.0, 0.91))
])
render_window(nebula, 15.60)
del nebula_geo


# ---------------------------------------------------------------------------
# Compositing. Two scales of bloom, with the white typography kept below
# the main glare threshold. No external textures or compositor add-ons.
# ---------------------------------------------------------------------------

scene.use_nodes = not OPT.no_glow
if not OPT.no_glow:
    ct = scene.node_tree
    ct.nodes.clear()
    layers = node(ct, "CompositorNodeRLayers", -620, 70, "Camera negative")
    fine = node(ct, "CompositorNodeGlare", -320, 155, "Fine luminous rims")
    fine.glare_type = "FOG_GLOW"
    fine.quality = "LOW" if PREVIEW else "MEDIUM"
    fine.threshold = 2.25
    fine.size = 6 if PREVIEW else 7
    fine.mix = 0.0
    wire(ct, layers, "Image", fine, "Image")

    broad = node(ct, "CompositorNodeGlare", -320, -115, "Atmospheric scatter")
    broad.glare_type = "FOG_GLOW"
    broad.quality = "LOW"
    broad.threshold = 1.42
    broad.size = 8 if PREVIEW else 9
    broad.mix = 1.0
    wire(ct, layers, "Image", broad, "Image")

    combine = node(ct, "CompositorNodeMixRGB", 5, 90, "Restrained halation")
    combine.blend_type = "ADD"
    combine.inputs[0].default_value = 0.205
    combine.use_clamp = False
    wire(ct, fine, "Image", combine, 1)
    wire(ct, broad, "Image", combine, 2)
    composite = node(ct, "CompositorNodeComposite", 300, 90)
    wire(ct, combine, "Image", composite, "Image")


# ---------------------------------------------------------------------------
# Editable project notes and mathematical verification
# ---------------------------------------------------------------------------

notes = bpy.data.texts.new("READ ME | Geometry, story and rendering")
notes.write(
    "HEXAGON\n"
    "A 24-second mathematical-to-speculative cinematic.\n\n"
    "TIMELINE\n"
    "Frames 1-145: exact top-down plane colouring and a rotating unit segment.\n"
    "Frames 146-311: the sheet lifts, folds, opens and seats into seven levels.\n"
    "Frames 312-464: the honeycomb grows into interstellar space.\n"
    "Frames 465-576: the question and scientific qualification.\n\n"
    "MATHEMATICAL OPENING\n"
    "Pointy-top regular hexagons have circumradius R = 0.48.\n"
    "The axial basis is a = (sqrt(3)R,0), b = (sqrt(3)R/2,3R/2).\n"
    "The colour at (q,r) is (q+3r) mod 7.\n\n"
    "For a difference vector (q,r), the squared centre distance is\n"
    "3 R^2 (q^2 + qr + r^2). Modulo seven,\n"
    "q^2 + qr + r^2 = (q+3r)(q+5r) mod 7.\n"
    "Thus a nonzero same-colour difference has positive norm at least 7.\n"
    "The vector (1,2) attains that norm. Therefore the nearest equal-colour\n"
    "centres are sqrt(21)R = %.9f apart.\n"
    "A tile diameter is 0.96 < 1. The distance between distinct same-colour\n"
    "tiles is bounded below by sqrt(21)R - 2R = %.9f > 1.\n"
    "Boundary ownership may be chosen arbitrarily. This is a seven-colour\n"
    "upper bound, not a proof that seven colours are necessary.\n\n"
    "All 427 opening tiles use their original global axial coordinates.\n"
    "The opening is a finite camera-filling window onto this infinite rule.\n"
    "Thin dark boundaries and luminous bevels are inside the exact outer\n"
    "hexagon footprint. No spacing factor has been applied to the tiling.\n"
    "Each hero mesh stores axial_q, axial_r and colour_index attributes.\n"
    "The upper and lower apertures initially collapse to solid face fans.\n"
    "Endpoint A is fixed at (0,0); B=(cos(theta),sin(theta)).\n"
    "Their planar separation is identically one.\n\n"
    "SPECULATIVE SEQUENCE\n"
    "The sculpture, seven levels and universe are a visual metaphor only.\n"
    "The geometric proof makes no claim about the physical nature of reality.\n\n"
    "EDITING\n"
    "The seven hero meshes share one enamel-to-alloy material.\n"
    "Pigment and Nocturne are linear HDR point-colour attributes.\n"
    "The motion is editable via object transforms and shape keys.\n"
    "Screen typography is editable Blender text parented to the camera.\n"
    "Cosmic geometry consists of %d sites in %d batched wavefront objects.\n"
    "Each wave has its own growth key and emission envelope.\n"
    "The camera uses a horizontal 52 mm lens on a 36 mm sensor.\n\n"
    "RENDERING\n"
    "The project is self-contained. No linked assets, downloads or audio.\n"
    "Use Render Animation for the complete sequence, or run:\n"
    "blender -b hexagon.blend -t 8 -a\n"
    "For a machine without an EEVEE graphics context, use the script's\n"
    "--cpu option to build the CPU Cycles version.\n"
    % (SAME_DISTANCE, SAME_GAP_BOUND, galaxy_cell_count, len(waves))
)

# Preserve a copy of the generator inside the editable blend when available.
try:
    source_path = os.path.abspath(__file__)
    if os.path.isfile(source_path):
        with open(source_path, "r", encoding="utf-8") as source_file:
            source_text = source_file.read()
        embedded = bpy.data.texts.new("hexagon.py | Generator source")
        embedded.write(source_text)
except (NameError, OSError, UnicodeError):
    pass

scene.frame_set(1)
bpy.context.view_layer.update()

# Validate geometry and framing assumptions before saving.
assert len(hero_objects) == 7
assert scene.render.resolution_x == 1920
assert scene.render.resolution_y == 1080
assert scene.frame_end == 576
assert abs((endpoint_b.location - endpoint_a.location).length - 1.0) < 1.0e-7

for obj in hero_objects:
    assert obj.data.shape_keys is not None
    assert len(obj.data.shape_keys.key_blocks) == 2
    assert obj.data.shape_keys.key_blocks[1].value > 0.999
    assert abs(obj.location.z + HALF_THICKNESS) < 1.0e-4

# Store a useful starting view in an interactive Blender session.
if bpy.context.screen is not None:
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            if space.region_3d is not None:
                space.region_3d.view_perspective = "CAMERA"
                space.region_3d.view_camera_zoom = 0.0
            space.clip_start = 0.05
            space.clip_end = 6000.0

for obj in list(bpy.context.selected_objects):
    obj.select_set(False)
camera.select_set(True)
bpy.context.view_layer.objects.active = camera


# ---------------------------------------------------------------------------
# Optional rendering. Save the complete project before starting any render.
# ---------------------------------------------------------------------------

def parse_frame_selection(specification):
    result = set()
    if not specification:
        return result
    for piece in specification.split(","):
        piece = piece.strip()
        if not piece:
            continue
        if ":" in piece:
            parts = piece.split(":")
            if len(parts) not in (2, 3):
                raise ValueError("Frame ranges use start:end[:step].")
            start = int(parts[0]) if parts[0] else 1
            end = int(parts[1]) if parts[1] else NFRAMES
            stride = int(parts[2]) if len(parts) == 3 and parts[2] else 1
            if stride == 0:
                raise ValueError("Frame step cannot be zero.")
            if end < start and stride > 0:
                stride = -stride
            stop = end + (1 if stride > 0 else -1)
            result.update(range(start, stop, stride))
        elif "-" in piece and not piece.startswith("-"):
            left, right = piece.split("-", 1)
            start, end = int(left), int(right)
            result.update(range(min(start, end), max(start, end) + 1))
        else:
            result.add(int(piece))
    return {f for f in result if 1 <= f <= NFRAMES}


selected_frames = parse_frame_selection(OPT.frames)
selected_frames.update(f for f in OPT.frame if 1 <= f <= NFRAMES)

print("\n" + "=" * 72)
print("HEXAGON | Scene ready")
print("Engine:", scene.render.engine)
print("Resolution:", WIDTH, "x", HEIGHT, "at", scene.render.resolution_percentage, "%")
print("Duration:", DURATION, "seconds at", FPS, "fps")
print("Exact opening hexagons:", len(occupied))
print("Same-colour centre separation:", round(SAME_DISTANCE, 9))
print("Certified distinct-tile separation:", round(SAME_GAP_BOUND, 9))
print("Cosmic sites:", galaxy_cell_count)
print("Wavefront batches:", len(waves))
print("Blend:", BLEND_PATH)
print("PNG directory:", IMAGE_DIR)
print("=" * 72 + "\n")

if OPT.render or selected_frames:
    bpy.ops.wm.save_as_mainfile(
        filepath=BLEND_PATH,
        check_existing=False,
        compress=True
    )
    if selected_frames:
        for f in sorted(selected_frames):
            print("HEXAGON | Rendering frame %04d / %04d" % (f, NFRAMES))
            scene.frame_set(f)
            scene.render.filepath = IMAGE_PREFIX + ("%04d.png" % f)
            bpy.ops.render.render(write_still=True)
    elif OPT.render:
        scene.render.filepath = IMAGE_PREFIX
        scene.frame_set(1)
        bpy.ops.render.render(animation=True)
    scene.render.filepath = IMAGE_PREFIX
    scene.frame_set(1)
    bpy.context.view_layer.update()

bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, check_existing=False, compress=True)