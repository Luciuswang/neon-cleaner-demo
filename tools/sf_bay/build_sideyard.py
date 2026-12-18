"""Blender 5.3 -b --factory-startup --python-exit-code 1 -P tools/sf_bay/build_sideyard.py
Optional -- OUTPUT_DIRECTORY. Refuses to overwrite existing deliverables.
"""

import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix

if not bpy.app.background:
    raise RuntimeError("Run in a fresh background process")
out = (
    Path(sys.argv[sys.argv.index("--") + 1])
    if "--" in sys.argv
    else Path(__file__).resolve().parents[2] / ".local/sf-sideyard"
)
if "--" not in sys.argv and Path(__file__).with_name("layout.json").exists():
    out = Path(__file__).with_name("rebuilt")
out = out.resolve()
out.mkdir(parents=True, exist_ok=True)
blend, manifest = out / "Scout.blend", out / "layout.json"
if blend.exists() or manifest.exists() or any(out.glob("Block-*.png")):
    raise FileExistsError("Choose an empty output directory after --")
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.unit_settings.system = "METRIC"
s.unit_settings.scale_length = 1
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1920, 1080, 100
s.world = bpy.data.worlds.new("Marine haze")
s.world.color = (0.53, 0.63, 0.69)
s["scope"] = "Fictional SF scout | compressed bridge | +Y bay, Z0 tide | geometry only"
cams = dict(
    A=dict(eye=[34, -4, 19.65], target=[20, -4, 19.5], lens=24),
    B=dict(eye=[0, 6, 19.3], target=[0, 144, 6], lens=32),
    C=dict(eye=[-0.3, 138, 2.05], target=[0.3, 160, 1.6], lens=40),
)
cams["F"] = dict(eye=[-33, -26, 66], target=[11, -3, 21], lens=37)
houses = [
    dict(x=8 * d, y=y + (3 if d == 1 else 0), width=7.5, depth=10, height=[10, 13, 11, 14, 10.5][(i + d) % 5])
    for d in (-1, 1)
    for i, y in enumerate(
        [8, 15.5, 23, 38, 45.5, 53, 68, 75.5, 90.5, 98, 113, 120.5, 128, 135.5, 143, 150.5, 158, 165.5]
    )
]
for x, start, count in [(-8, 0.5, 8), (8, -16.75, 5)]:
    for i in range(count):
        houses.append(dict(x=x, y=start - i * 7.5, width=7.5, depth=10, height=8.2 + 1.1 * (i % 3)))
for h in houses:
    if h["y"] > 135:
        h["height"] = 5.7
    if h["y"] < 47:
        h["height"] = min(h["height"], 8.2)
bridge = dict(towers=[[-170, 940, 0], [220, 940, 0]], height=145, deck=40, gap=[-40, 57], geographic=False)
marks = dict(bike=[24, -1, 18], person=[27, -5.6, 18], tram=[-4, 154, -1.25], beacon=[6.15, 157.5, -1.5475])
data = dict(
    units="m",
    cameras=cams,
    houses=houses,
    bridge=bridge,
    landmarks=marks,
    sensor_mm=36,
    aspect=[16, 9],
    garage=dict(
        x=[20, 36],
        y=[-13, 5],
        center_door=[20, -4, 18],
        facing=[-1, 0, 0],
        floor=18,
        clear=6.4,
        door=[12, 5.5],
    ),
    yard=dict(
        x=[8, 20],
        y=[-13, 5],
        gate_y=[-3, 3],
        ramp_x=[8, 14],
        floor=18,
        ramp_z="18-(14-x)*y/48",
        parking=[[17, -8.19, 18], [17, -5.21, 18]],
    ),
    street=dict(start_y=-48, width=16, lane_total=11, sidewalk=2.5, grade=-0.125, waterline_y=144, end_y=210),
)
palette = dict(
    chalk="e1dccb",
    steel="455965",
    dark="263340",
    glass="537381",
    road="68747a",
    sand="b3aa98",
    fog="a1b4b6",
    sage="879d93",
    ochre="c4a477",
    sea="448594",
    red="ae4737",
    lamp="ffad31",
    carbon="121620",
    guide="ec8037",
    pink="ff127f",
    neon="66ffff",
    glow="ffcf65",
    slate="38404b",
)
mats = {}
for name, h in palette.items():
    m = bpy.data.materials.new(name)
    m.diffuse_color = tuple((int(h[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,)
    mats[name] = m


def group(name):
    global col
    col = bpy.data.collections.new(name)
    s.collection.children.link(col)


def obj(name, mesh):
    o = bpy.data.objects.new(name, mesh)
    col.objects.link(o)
    return o


# Batch primitives by zone and finish to keep the outliner compact.
batches = {}


def poly(vertices, faces, mat):
    v, f = batches.setdefault((col, mat), ([], []))
    n = len(v)
    v.extend(vertices)
    f.extend([n + j for j in face] for face in faces)


def box(p, size, mat, rot=None):
    verts = [
        Vector((a * size[0] / 2, b * size[1] / 2, c * size[2] / 2))
        for c in (-1, 1)
        for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]
    poly(
        [Vector(p) + (rot @ v if rot else v) for v in verts],
        [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        mat,
    )


def bar(a, b, w, mat):
    a, b = Vector(a), Vector(b)
    box((a + b) / 2, (w, w, (a - b).length), mat, (b - a).to_track_quat("Z", "Y").to_matrix())


def z(y):
    return 18 - y / 8


group("01 | Garage shell")
box((0, -8, 17.82), (18, 16, 0.36), "road")
box((0, -8, 24.55), (18, 16, 0.3), "sand")
box((0, -16.15, 21.2), (18, 0.3, 6.4), "steel")
for d in (-1, 1):
    box((9.15 * d, -8, 21.2), (0.3, 16, 6.4), "fog")
    box((7.5 * d, -0.15, 21.2), (3, 0.3, 6.4), "sand")
    box((6.09 * d, -0.34, 20.75), (0.18, 0.16, 5.5), "steel")
    for y in (-3, -8, -13):
        box((8.87 * d, y, 21.2), (0.26, 0.26, 6.4), "steel")
        box((d * 4, y, 24.36), (3, 0.18, 0.08), "chalk")
box((0, -0.15, 23.95), (12, 0.3, 0.9), "steel")
group("02 | Steel stair and workbench")
for i in range(20):
    box((-7.35, -0.75 - i * 0.3, 18.14 + i * 0.18), (1.4, 0.3, 0.08), "steel")
for x in (-7.99, -6.71):
    for dz in (-0.08, 1):
        bar((x, -0.6, 18 + dz), (x, -6.6, 21.6 + dz), 0.08, "dark")
    for i in range(6):
        bar((x, -0.6 - 1.2 * i, 18 + 0.72 * i), (x, -0.6 - 1.2 * i, 19 + 0.72 * i), 0.05, "dark")
box((-7.5, -9.6, 21.5), (3, 6, 0.2), "steel")
for i in range(20):
    box((-7.35, -0.61 - i * 0.3, 18.179 + i * 0.18), (1.42, 0.04, 0.035), "glow")
for y in (-3, -6, -9):
    box((8, y, 18.45), (1.5, 2.8, 0.9), "sage")
    box((8, y, 18.94), (1.6, 2.9, 0.08), "chalk")
    box((8.7, y, 20.2), (0.6, 2.8, 0.8), "steel")
group("02b | Ribbed arches and upper gallery")
for y in (-6, -3, -0.55):
    for side in (-1, 1):
        for rise in (0, 0.3):
            for j in range(8):

                def arch(k):
                    return (side * (8.8 - k * 1.1), y, 21.4 + rise + 2.48 * math.sin(math.pi * k / 16))

                bar(arch(j), arch(j + 1), 0.16, "dark")
                bar(arch(j), Vector(arch(j + 1)) + Vector((0, 0, 0.30)), 0.055, "steel")
        box((side * 5.5, y, 23.52), (1.7, 0.14, 0.065), "neon")
for side in (-1, 1):
    for y in (-8, -5, -2):
        box((side * 8.92, y, 21.52), (0.08, 2.68, 2.52), "glass")
        for n in range(-2, 3):
            box((side * 8.85, y + n * 0.55, 21.52), (0.08, 0.05, 2.52), "dark")
        for n in (-1, 0, 1):
            box((side * 8.84, y, 21.52 + n * 1.24), (0.08, 2.68, 0.055), "dark")
    box((side * 7.94, -4, 22.58), (0.15, 6, 0.09), "neon")
    box((side * 6.35, -0.48, 20.1), (0.08, 0.09, 3.9), "glow")
for n in range(11):
    box((-6.12, -6.9 - n * 0.55, 22.08), (0.065, 0.065, 0.96), "dark")
box((-6.12, -9.6, 22.58), (0.08, 5.65, 0.08), "dark")
box((7.7, -2, 20.6), (0.08, 0.1, 1.6), "pink")
group("03 | 1.70 m figure")
figure = col
figure.hide_render = True
for d in (-1, 1):
    box((-1.6 + d * 0.11, -7, 18.41), (0.15, 0.22, 0.82), "ochre")
    box((-1.6 + d * 0.25, -7, 19.08), (0.1, 0.17, 0.62), "ochre")
box((-1.6, -7, 19.13), (0.39, 0.25, 0.64), "ochre")
box((-1.6, -7, 19.575), (0.2, 0.21, 0.25), "ochre")
group("04 | Motorcycle")
for y in (-4.72, -3.28):
    for i in range(24):

        def rim(k):
            t = k * math.pi / 12
            return (3, y + 0.27 * math.cos(t), 18.34 + 0.27 * math.sin(t))

        bar(rim(i), rim(i + 1), 0.14, "dark")
    bar((3, y, 18.34), (3, -4, 18.72), 0.13, "steel")
box((3, -4, 18.74), (0.42, 1.14, 0.32), "red")
bar((3, -4.68, 18.7), (3, -4.48, 19.14), 0.1, "steel")
bar((2.62, -4.48, 19.14), (3.38, -4.48, 19.14), 0.07, "dark")
for side in (-1, 1):
    bar((3 + side * 0.135, -4.72, 18.34), (3 + side * 0.135, -4.48, 19.12), 0.065, "steel")
    box((3 + side * 0.19, -3.52, 18.58), (0.14, 0.58, 0.37), "dark")
    for y in (-4.72, -3.28):
        for k in range(6):
            t = k * math.pi / 6
            r = 0.23 * math.cos(t)
            h = 0.23 * math.sin(t)
            bar((3, y + r, 18.34 + h), (3, y - r, 18.34 - h), 0.016, "steel")
box((3, -3.72, 18.94), (0.39, 0.65, 0.13), "dark")
box((3, -4.59, 18.99), (0.29, 0.22, 0.29), "dark")
for i in range(24):

    def light(k):
        return (3 + 0.149 * math.cos(k * math.pi / 12), -4.72, 18.99 + 0.149 * math.sin(k * math.pi / 12))

    bar(light(i), light(i + 1), 0.044, "pink")
# Turn the fork and body together toward camera left.
for (g, m), (v, f) in batches.items():
    if g == col:
        origin = Vector((3, -4, 18))
        v[:] = [origin + Matrix.Rotation(-0.49, 3, "Z") @ (point - origin) for point in v]
group("01b | Workshop roof and fascia")
for x in (-8.84, 8.84):
    box((x, -8, 24.92), (0.26, 16, 0.55), "steel")
for y in (-0.16, -15.84):
    box((0, y, 24.92), (18, 0.3, 0.55), "steel")
for x in range(-8, 9):
    box((x, -8, 24.73), (0.055, 15.5, 0.08), "steel")
for x in (-5, 0, 5):
    box((x, -8, 24.93), (3, 11, 0.39), "dark")
    for k in range(7):
        box((x, -3.5 - k * 1.5, 25.17), (2.72, 1.36, 0.12), "glass")
box((0, 0.14, 23.98), (12.36, 0.38, 0.72), "dark")
box((0, 0.36, 24.04), (11.9, 0.12, 0.18), "pink")
for d in (-1, 1):
    box((6.19 * d, 0.13, 20.75), (0.16, 0.19, 5.5), "pink")
# Apply local garage coordinates to the complete set before adding world geometry.
for v, f in batches.values():
    v[:] = [(20 - y, x - 4, h) for x, y, h in v]
group("05 | Street 1 in 8")


def slope(x, a, b, width, t, top, mat):
    box(
        (x, (a + b) / 2 - t / (2 * math.sqrt(65)), z((a + b) / 2) + top - 4 * t / math.sqrt(65)),
        (width, (b - a) * math.sqrt(65) / 8, t),
        mat,
        Matrix.Rotation(-math.atan(0.125), 3, "X"),
    )


def patch(x0, x1, y0, y1, fn, mat, bottom=-10):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    poly(
        [(x, y, bottom) for x, y in pts] + [(x, y, fn(x, y)) for x, y in pts],
        [(3, 2, 1, 0), (4, 5, 6), (4, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        mat,
    )


def street(x, y):
    return z(y)


def curb(x, y):
    return z(y) + 0.14 * min(max(abs(y) - 3, 0), 1)


def yard(x, y):
    return 18 - (14 - x) * y / 48


patch(-5.5, 5.5, -48, 210, street, "road")
patch(-8, -5.5, -48, 210, lambda x, y: z(y) + 0.14, "sand")
for a, b in [(-48, -4), (-4, -3), (-3, 3), (3, 4), (4, 210)]:
    patch(5.5, 8, a, b, curb, "sand" if abs(a + b) > 6 else "road")
for d in (-1, 1):
    for a, b in ([(-48, 210)] if d < 0 else [(-48, -3), (3, 210)]):
        slope(5.25 * d, a, b, 0.09, 0.012, 0.012, "chalk")
    slope(d * 0.7575, -48, 210, 0.08, 0.033, 0.033, "dark")
    slope(d * 0.7575, -48, 210, 0.046, 0.01, 0.043, "chalk")
    slope(d * 0.86, -48, 210, 0.09, 0.01, 0.012, "steel")
group("15 | Terrain and retaining walls")
for a, b, lo, hi in [
    (-70, -8, -66, 144),
    (8, 70, -66, -13),
    (8, 70, 5, 144),
    (36, 70, -13, 5),
    (-8, 8, -66, -48),
]:
    patch(a, b, lo, hi, lambda x, y: z(y) - 0.04, "sage")
patch(20, 36, -13, 5, lambda x, y: 17.64, "steel")
group("16 | Apron and level crossing")
for a, b, c, d in [(8, 14, -13, -3), (8, 14, 3, 5), (14, 20, -13, 5)]:
    patch(a, b, c, d, lambda x, y: 18, "sand")
for i in range(12):
    for j in range(12):
        patch(8 + i / 2, 8.5 + i / 2, -3 + j / 2, -2.5 + j / 2, yard, "road")
for a, b in [(-13, -3), (3, 5)]:

    def foot(y):
        return max(18, curb(8, y))

    for i in range(a, b):
        patch(8, 8.25, i, i + 1, lambda x, y: foot(y) + 0.23, "steel")
        for h in (0.56, 1.13):
            bar((8.13, i, foot(i) + h), (8.13, i + 1, foot(i + 1) + h), 0.064, "dark")
    for i in range(a, b + 1):
        bar((8.13, i, foot(i)), (8.13, i, foot(i) + 1.16), 0.075, "steel")
for y in (-3.16, 3.16):
    box((8.22, y, 18.72), (0.29, 0.29, 1.55), "dark")
    box((8.22, y, 19.5), (0.31, 0.31, 0.23), "glow")
for side in (-1, 1):
    for k in range(6):
        y = side * 2.76
        x = 5.73 + k * 0.39
        box((x, y, z(y) + 0.026), (0.23, 0.11, 0.022), "chalk")
for y in (-2.8, 2.8):
    bar((8, y, street(8, y) + 0.02), (14, y, 18.02), 0.1, "lamp")
for y in (-13, 5):
    wall = max(18, z(y))
    box((14, y, (wall + 17) / 2), (12, 0.22, wall - 17 + 0.38), "steel")
    for i in range(13):
        box((8 + i, y, wall + 0.63), (0.08, 0.08, 1.26), "dark")
    box((14, y, wall + 1.23), (12, 0.075, 0.075), "dark")
for y in (-9.68, -6.7, -3.72):
    box((17, y, 18.01), (4.8, 0.10, 0.018), "chalk")
for y in (-8.19, -5.21):
    box((19.05, y, 18.10), (0.2, 1.86, 0.2), "dark")
    for d in (-1, 1):
        box((19.05, y + 0.52 * d, 18.205), (0.21, 0.32, 0.02), "lamp")
box((19.4, -6.7, 18.01), (0.1, 6, 0.018), "chalk")
data["street"]["gauge"] = 1.435
for i, h in enumerate(houses):
    x, y, H = h["x"], h["y"], h["height"]
    d = x / 8
    base = z(y) - 0.5
    group(f"06 | {'West' if d<0 else 'East'} frontage {y:g}")
    wall = ["sage", "fog", "ochre", "sand"][i % 4]
    box((x + d * 5.55, y, base + H / 2), (8.9, 7.5, H), wall)
    box((x + d * 5.55, y, base + H), (9.2, 7.5, 0.32), "chalk")
    box((x + d * 5.55, y, base - 0.29), (8.9, 7.5, 0.58), "steel")
    for sign in (-1, 1):
        box((x + d * 5.55, y + 3.66 * sign, base + H + 0.23), (9.1, 0.16, 0.36), "sand")
    box((x + d * 6.2, y, base + H + 0.22), (5.9, 6.9, 0.16), "road")
    box((x + d * 7.8, y + 1.8, base + H + 0.55), (1.3, 1.4, 0.89), "steel")
    box((x + d * 7.8, y + 1.8, base + H + 1.03), (1.4, 1.5, 0.09), "sand")
    for offset in (-1.86, 1.86):
        Y = y + offset
        box((x + d * 0.6, Y, base + H / 2 + 1.4), (1.2, 2.1, H - 2.8), wall)
        for sign in (-1, 1):
            box(
                (x + d * 0.59, Y + sign * 1.35, base + H / 2 + 1.4),
                (1.2, 0.98, H - 2.8),
                wall,
                Matrix.Rotation(sign * d * 0.77, 3, "Z"),
            )
        for level in range(int((H - 2.8) / 3)):
            Z = base + H - level * 3
            box((x + d * 0.52, Y, Z), (1.2, 2.35, 0.17), "chalk")
            box((x + d * 0.51, Y, Z - 2.48), (1.1, 2.23, 0.12), "chalk")
            for j in (-1, 0, 1):
                box((x, Y + j * 0.61, Z - 1.36), (0.07, 0.52, 1.96), "glass")
        box((x + d * 1.1, Y, base + 1.55), (0.08, 1.4, 2.6), "steel")
group("06b | Encroaching crystal")


def shard(start, end, r):
    a, b = Vector(start), Vector(end)
    q = (b - a).to_track_quat("Z", "Y").to_matrix()
    mid = a.lerp(b, 0.34)
    ring = [mid + q @ Vector((r * math.cos(t), r * 0.54 * math.sin(t), 0)) for t in (0, 1.7, 3, 4.8)]
    for j in range(4):
        poly([a, ring[(j + 1) % 4], ring[j], b], [(0, 1, 2), (3, 2, 1)], "slate" if j == 1 else "carbon")


for d, y in [(1, 24), (-1, 44), (1, 75), (-1, 97), (1, 128)]:
    for i in range(4):
        shard(
            (d * (6.35 + i * 0.31), y + i * 0.6, z(y)),
            (d * (9.9 - i * 0.85), y + 3 + i * 0.3, z(y) + 11 - i * 1.75),
            0.62 - i * 0.07,
        )
for d in (-1, 1):
    for y in range(28, 144, 23):
        h = z(y)
        bar((d * 5.9, y, h), (d * 5.9, y, h + 5), 0.15, "steel")
        bar((d * 5.9, y, h + 5), (d * 4.8, y, h + 5.42), 0.105, "steel")
        box((d * 4.8, y, h + 5.35), (0.54, 0.3, 0.13), "glow")
group("07 | Bay and tide")
box((0, 1000, -0.125), (4000, 1712, 0.25), "sea")
group("14 | Surface streaks")
import random

rng = random.Random(43)
for i in range(1150):
    y = 145 + 720 * rng.random() ** 3
    span = (y - 130) * 0.5
    x = rng.uniform(-span, span)
    box(
        (x, y, 0.007),
        (rng.uniform(0.02, 0.16) * span, 0.08 + 0.002 * span, 0.015),
        rng.choice(["glass", "glass", "steel", "fog"]),
    )
for x, Y, length in [(6.15, 157.5, 13), (-4, 150, 5), (52, 1400, 1180)]:
    for i in range(55):
        y = Y - rng.random() * length
        span = (y - 125) * 0.018
        box(
            (x * y / Y + rng.uniform(-span, span), y, 0.023),
            (rng.uniform(0.1, 0.85) * span, 0.08 + span * 0.08, 0.013),
            "lamp",
        )
group("08 | Flooded cable car")
R = Matrix.Rotation(-math.atan(0.125), 3, "X") @ Matrix.Rotation(0.10, 3, "Y")


def tram(x, y, h, a, b, c, m):
    box(Vector(marks["tram"]) + R @ Vector((x, y, h)), (a, b, c), m, R)


tram(0, 0, 1, 2.45, 8, 1.35, "red")
tram(0, 0, 3.12, 2.7, 8.4, 0.25, "dark")
tram(0, 0, 2.86, 2.5, 8, 0.25, "red")
for d in (-1, 1):
    for i in range(9):
        tram(d * 1.16, i - 4, 2.19, 0.12, 0.13, 1.3, "red")
    tram(0, d * 3.95, 1.46, 2.46, 0.15, 0.12, "chalk")
for i in (-1, 0, 1):
    tram(0.72 * i, -4, 2.16, 0.09, 0.15, 1.33, "dark")
tram(0, -4, 2.14, 2.28, 0.06, 1.14, "glass")
tram(0, -4.12, 1.55, 0.38, 0.18, 0.38, "glow")
for d in (-1, 1):
    tram(d * 1.05, -4.09, 2.15, 0.14, 0.15, 1.4, "red")
    tram(0, -4.12, 2.15 + d * 0.63, 2.36, 0.15, 0.07, "ochre")
    tram(d * 0.88, 0, 3.46, 0.075, 7, 0.12, "dark")
tram(0, 0, 3.36, 1.4, 6, 0.23, "red")
group("09 | Amber marker")
# Detachable 1.60 m superstructure above the existing street foundation.
bx, by, bz = marks["beacon"]
deck = 1.02
data["beacon"] = dict(mount_z=deck, head_height=1.60, light_z=round(deck + 1.34, 2))
box((bx, by, (bz + deck) / 2), (0.32, 0.32, deck - bz), "steel")


def part(x, y, z, w, d, h, m):
    box((bx + x, by + y, deck + z), (w, d, h), m)


part(0, 0, 0.035, 0.48, 0.48, 0.07, "dark")
part(0, 0, 0.57, 0.19, 0.19, 1.04, "steel")
part(0, 0, 1.34, 0.305, 0.305, 0.44, "lamp")
for h in (1.1, 1.56):
    part(0, 0, h, 0.39, 0.39, 0.08, "dark")
part(0.25, 0, 0.57, 0.31, 0.29, 0.36, "ochre")
for d in (-1, 1):
    part(d * 0.158, -0.16, 1.34, 0.019, 0.019, 0.44, "steel")
    bar((bx, by - 0.12, deck + 0.97), (bx + d * 0.16, by - 0.16, deck + 1.04), 0.076, "red")
    bar((bx, by - 0.12, deck + 0.97), (bx + d * 0.155, by - 0.23, deck + 0.63 + d * 0.055), 0.055, "red")
    part(0, 0, 0.56 + d * 0.12, 0.28, 0.28, 0.035, "dark")
part(0, -0.13, 0.97, 0.14, 0.1, 0.13, "red")
for i in range(20):

    def ring_point(k):
        return (
            bx - 0.16 + 0.18 * math.cos(k * math.pi / 10),
            by - 0.16,
            deck + 0.37 + 0.18 * math.sin(k * math.pi / 10),
        )

    bar(ring_point(i), ring_point(i + 1), 0.062, "ochre" if i % 5 else "chalk")
group("10 | Compressed Golden Gate 390 m span")
for x in (-170, 220):
    for y in (930, 950):
        box((x, y, 72.5), (8, 6, 145), "red")
    for h in (12, 38, 72, 101, 126, 141):
        box((x, 940, h), (8, 22, 4), "red")
for a, b in [(-630, -40), (57, 620)]:
    box(((a + b) / 2, 940, 38), (b - a, 26, 4), "red")
    for y in (930, 950):

        def cable(u):
            return (
                u,
                y,
                (
                    56 + 87 * ((u - 25) / 195) ** 2
                    if -170 <= u <= 220
                    else 143 - 0.22 * min(abs(u + 170), abs(u - 220))
                ),
            )

        for u in range(a, b, 10):
            bar(cable(u), cable(min(u + 10, b)), 1.6, "red")
            bar(cable(u), (u, y, 40), 0.52, "steel")
group("11 | Suspended fragments")
data["structure"] = dict(beam=[52, 1400, 0], peak=[-109, 1450, 269])
shard((263, 1450, 162), (-109, 1450, 269), 40)
shard((173, 1448, 154), (-239, 1450, 178), 28)
shard((12, 1450, 118), (92, 1450, 205), 68)
for j in range(23):
    shard((164 - j * 5, 1446, 176 - j * 0.4), (-100 + j * 10, 1442, 254 - j * 4.2 + 7 * math.sin(j)), 9)
for i in range(17):
    x = 10 * i - 27
    shard((x, 1425, 172), (x - 3, 1420, 86 + abs(i - 8) * 8 + 13 * math.sin(i)), 6)
for x, y, h, r in [
    (-200, 1410, 216, 9),
    (266, 1430, 224, 12),
    (-155, 1410, 196, 6),
    (164, 1490, 254, 10),
    (-96, 1520, 118, 5),
    (222, 1410, 138, 5),
]:
    shard((x, y, h - 2 * r), (x + r, y, h + 2 * r), r)
bar((52, 1400, 0), (52, 1400, 180), 4, "lamp")
box((52, 1400, 4), (30, 13, 8), "glow")
bar((108, 1415, 188), (223, 1415, 173), 2.7, "glow")
group("12 | Metric guides (toggle)")
guides = col
col.hide_render = True


def ruler(a, b, label):
    bar(a, b, 0.045, "guide")
    for p in (a, b):
        bar(Vector(p) - Vector((0, 0.28, 0)), Vector(p) + Vector((0, 0.28, 0)), 0.06, "guide")
    font = bpy.data.curves.new(label, "FONT")
    font.body = label
    font.align_x = "CENTER"
    font.size = 0.58
    font.materials.append(mats["guide"])
    obj(label, font).location = (Vector(a) + Vector(b)) / 2 + Vector((0, 0.45, 0.05))


ruler((8, -3, 18.65), (8, 3, 18.65), "6 m")
ruler((37, -13, 18), (37, 5, 18), "18 m")
ruler((-8, 2, 18.05), (8, 2, 18.05), "16 m")
ruler((19.75, -10, 18.17), (19.75, 2, 18.17), "12 m")
for (col, m), (v, f) in batches.items():
    mesh = bpy.data.meshes.new(m)
    mesh.from_pydata(v, [], f)
    mesh.update()
    mesh.materials.append(mats[m])
    obj(m, mesh)
group("13 | Cameras")
camera_group = col
for key, c in cams.items():
    cam = bpy.data.cameras.new(key)
    cam.sensor_fit = "HORIZONTAL"
    cam.sensor_width, cam.lens, cam.clip_end, cam.clip_start = 36, c["lens"], 4000, 0.05
    o = obj(key, cam)
    o.location = c["eye"]
    o.rotation_euler = (Vector(c["target"]) - o.location).to_track_quat("-Z", "Y").to_euler()
    o["target"] = c["target"]
    s.timeline_markers.new(key, frame="ABCF".index(key) + 1).camera = o
    if key == "A":
        s.camera = o
    col = guides
    curve = bpy.data.curves.new(key, "CURVE")
    curve.dimensions = "3D"
    line = curve.splines.new("POLY")
    line.points.add(1)
    for p, v in zip(line.points, [c["eye"], c["target"]]):
        p.co = (*v, 1)
    obj("Sight " + key, curve)
    col = camera_group
# A low-speed departure centreline. The parked prop is a staging marker.
col = guides
path = []
for i in range(41):
    t = i / 40
    path.append((24 - 10 * t, -1 + 3 * t * t - 2 * t**3, 18))
for i in range(1, 27):
    path.append((14 - 0.25 * i, 0, 18))
for i in range(1, 41):
    angle = i * math.pi / 80
    y = 4.5 - 4.5 * math.cos(angle)
    path.append((7.5 - 4.5 * math.sin(angle), y, z(y)))
for i in range(1, 63):
    y = 4.5 + i * 0.25
    path.append((3, y, z(y)))
data["departure"] = dict(radius=4.5, lane_x=3, centerline=[[round(c, 5) for c in pt] for pt in path])
route = bpy.data.curves.new("Yard exit centreline", "CURVE")
route.dimensions = "3D"
route.bevel_depth = 0.06
route.materials.append(mats["pink"])
spline = route.splines.new("POLY")
spline.points.add(len(path) - 1)
for point, (x, y, h) in zip(spline.points, path):
    point.co = (x, y, h + 0.095, 1)
obj("Exit | low speed | R 4.5 m", route)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            sp = area.spaces.active
            sp.clip_end = 4500
            sp.region_3d.view_perspective = "CAMERA"
            sp.overlay.show_overlays = False
            sp.shading.type = "SOLID"
            sp.shading.color_type = "MATERIAL"
            sp.shading.show_cavity = True
            sp.shading.background_type = "WORLD"
bpy.context.view_layer.layer_collection.children[guides.name].hide_viewport = True
bpy.context.view_layer.layer_collection.children[figure.name].hide_viewport = True
s.render.engine = "BLENDER_WORKBENCH"
sh = s.display.shading
sh.color_type = "MATERIAL"
sh.light = "STUDIO"
sh.show_cavity = True
sh.cavity_type = "BOTH"
sh.show_specular_highlight = False
sh.background_type = "WORLD"
s.view_settings.view_transform = "Standard"
s.frame_start, s.frame_end = 1, 4
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend))
s = bpy.context.scene
assert s.camera.name == "A" and s.unit_settings.system == "METRIC"
for k, c in cams.items():
    o = s.objects[k]
    assert (o.location - Vector(c["eye"])).length < 0.0001
    assert o.data.lens == c["lens"] and o.data.sensor_width == 36
    assert (o.matrix_world.to_quaternion() @ Vector((0, 0, -1))).dot(
        (Vector(c["target"]) - o.location).normalized()
    ) > 0.999999


def verts(prefix):
    return [
        v.co
        for g in s.collection.children
        if g.name.startswith(prefix)
        for o in g.objects
        for v in o.data.vertices
    ]


assert abs(max(v.z for v in verts("03")) - 19.7) < 0.0001
assert abs(min(v.z for v in verts("01") if v.z > 23.4) - 23.5) < 0.0001
for y in (-48, 210):
    assert any(
        abs(v.y - y) < 0.001 and abs(v.z - z(y)) < 0.001 and abs(abs(v.x) - 5.5) < 0.001 for v in verts("05")
    )
assert abs(max(v.z for v in verts("07"))) < 0.001
# Validate the actual reopened roadway and driveway against the contact profile.
deps = bpy.context.evaluated_depsgraph_get()


def level(x, y, expected):
    hit, p, *_ = s.ray_cast(deps, (x, y, 26), (0, 0, -1))
    assert hit and abs(p.z - expected) < 0.002, (x, y, p, expected)


for y in (-2.5, -1.5, 0, 1.5, 2.5):
    for x in (5.49, 5.51, 7.99, 8.01, 9.5, 11, 13.99, 14.01, 16):
        level(x, y, z(y) if x <= 8 else yard(x, y) if x < 14 else 18)
for y in (-47, -10, 0, 8, 77, 129):
    level(0.7575, y, z(y) + 0.043)
    level(-0.7575, y, z(y) + 0.043)
print("PASS driveway continuity and both rails")
for x, y, h in path:
    if x < 19.9:
        hit, pt, *_ = s.ray_cast(deps, (x, y, h + 1), (0, 0, -1))
        assert hit and abs(pt.z - h) < 0.012, (x, y, h, pt)
print("PASS ground check outside door", sum(x < 19.9 for x, y, h in path))
manifest.write_text(json.dumps(data, indent=2), encoding="utf8")
print("SCOUT REOPEN PASS", len(s.objects), "objects", len(houses), "houses", blend)


s.render.resolution_percentage = 50
s.render.image_settings.file_format = "PNG"
for key in cams:
    s.frame_set("ABCF".index(key) + 1)
    assert s.camera.name == key
    s.render.filepath = str(out / f"Block-{key}.png")
    bpy.ops.render.render(write_still=True)
