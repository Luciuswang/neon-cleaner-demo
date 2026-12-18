"""One Second Early. Run with Python 3.10+ on Windows, see --help."""

from pathlib import Path
import sys, random, math, os, subprocess
from math import pi, sin, cos

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.getenv("LX_OUT", ROOT / ".local/one-second"))
OUT.mkdir(exist_ok=True, parents=True)
CUTS = [0, 4, 7, 10, 14, 17, 20, 23, 25, 30]


def scene(mode):
    import bpy as b
    from mathutils import Vector as V

    random.seed(78)
    r = random.uniform
    b.ops.wm.read_factory_settings(use_empty=True)
    s = b.context.scene
    s.render.engine = "CYCLES"
    pref = b.context.preferences.addons["cycles"].preferences
    pref.compute_device_type = "OPTIX"
    pref.refresh_devices()
    for d in pref.devices:
        d.use = d.type == "OPTIX"
    s.cycles.device = "GPU" if any(d.use for d in pref.devices) else "CPU"
    final = mode == "final"
    s.cycles.samples = 16 if final else 1
    s.cycles.use_denoising = final
    if final:
        s.cycles.denoiser = "OPTIX"
        s.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    s.cycles.max_bounces = 3 if final else 1
    s.cycles.sample_clamp_indirect = 3
    s.cycles.use_adaptive_sampling = False
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y = (1920, 1080) if final else (480, 270)
    s.render.resolution_percentage = 100
    s.render.fps = 30
    s.render.image_settings.file_format = "JPEG"
    s.render.image_settings.quality = 100 if final else 92
    s.view_settings.look = "AgX - Medium High Contrast"
    s.frame_end = 900
    dest = OUT / mode
    dest.mkdir(exist_ok=True)
    s.render.filepath = str(dest / "f####")

    def mat(name, c, metal=0, rough=0.36, glow=0):
        m = b.data.materials.new(name)
        m.use_nodes = True
        sh = m.node_tree.nodes.get("Principled BSDF")
        for k, v in [
            ("Base Color", (*c, 1)),
            ("Metallic", metal),
            ("Roughness", rough),
            ("Emission Color", (*c, 1)),
            ("Emission Strength", glow),
        ]:
            sh.inputs[k].default_value = v
        if glow:
            m.cycles.emission_sampling = "NONE"
        return m

    steel = mat("Titanium", (0.15, 0.19, 0.23), 0.8)
    coal = mat("Basalt", (0.014, 0.023, 0.035), 0.58)
    white = mat("Porcelain", (0.8, 0.72, 0.56), 0.43, 0.24)
    orange = mat("Rescue", (0.92, 0.134, 0.016), 0.38)
    glass = mat("Visor", (0.006, 0.037, 0.063), 0.75, 0.11)
    pink = mat("LX", (1, 0.012, 0.19), glow=7)
    blue = mat("Ice", (0.02, 0.72, 1), glow=5)
    hot = mat("Silicon", (1, 0.035, 0.003), glow=9)
    amber = mat("Filament", (1, 0.39, 0.06), glow=5)
    status = mat("Oxygen", (1, 0.045, 0.002), glow=6)
    sea = mat("Bay", (0.009, 0.045, 0.066), 0.58, 0.21)
    nt = sea.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.5
    noise.inputs["Detail"].default_value = 4
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.38
    bump.inputs["Distance"].default_value = 0.08
    nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], noise.inputs[0])
    nt.links.new(noise.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], nt.nodes["Principled BSDF"].inputs["Normal"])

    def obj(name, data, p, parent=None):
        o = b.data.objects.new(name, data)
        s.collection.objects.link(o)
        o.parent = parent
        o.location = p
        return o

    meshes = {}

    def solid(kind, p, dim, m, parent=None, rot=(0, 0, 0), bev=0):
        key = kind, m
        if key not in meshes:
            if kind == "box":
                b.ops.mesh.primitive_cube_add(size=1)
            elif kind == "tube":
                b.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.5, depth=1)
            elif kind == "orb":
                b.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.5)
            else:
                b.ops.mesh.primitive_torus_add(
                    major_radius=0.5, minor_radius=0.035, major_segments=96, minor_segments=12
                )
            o = b.context.object
            mesh = o.data
            mesh.materials.append(m)
            if kind in ("orb", "ring"):
                for f in mesh.polygons:
                    f.use_smooth = True
            meshes[key] = mesh
            b.data.objects.remove(o, do_unlink=True)
        o = obj(kind, meshes[key], p, parent)
        o.rotation_euler = rot
        o.scale = dim
        if bev:
            mod = o.modifiers.new("Machined edge", "BEVEL")
            mod.width = bev
            mod.segments = 3
        return o

    def box(*a, **kw):
        return solid("box", *a, **kw)

    def orb(*a, **kw):
        return solid("orb", *a, **kw)

    X = (0, pi / 2, 0)
    Y = (pi / 2, 0, 0)

    def disk(p, d, w, m, parent=None, axis=X):
        return solid("tube", p, (d, d, w), m, parent, axis)

    def ring(p, d, m, parent=None, axis=X):
        return solid("ring", p, (d, d, d), m, parent, axis)

    def light(p, c, w, size, parent=None, target=None):
        l = b.data.lights.new("Rim", "AREA" if target else "POINT")
        l.energy = w
        l.color = c
        o = obj("Key", l, p, parent)
        if target:
            l.size = size
            o.rotation_euler = (V(target) - V(p)).to_track_quat("-Z", "Y").to_euler()
        else:
            l.shadow_soft_size = size
        return l

    world = s.world = b.data.worlds.new("First light")
    world.use_nodes = True
    n = world.node_tree
    grad = n.nodes.new("ShaderNodeValToRGB")
    cr = grad.color_ramp
    cr.elements[0].color = (1, 0.26, 0.12, 1)
    cr.elements[1].color = (0.013, 0.03, 0.09, 1)
    for v, c in [(0.048, (1, 0.55, 0.29)), (0.15, (0.26, 0.31, 0.4)), (0.34, (0.035, 0.094, 0.19))]:
        cr.elements.new(v).color = (*c, 1)
    sep = n.nodes.new("ShaderNodeSeparateXYZ")
    n.links.new(n.nodes.new("ShaderNodeTexCoord").outputs["Generated"], sep.inputs[0])
    absolute = n.nodes.new("ShaderNodeMath")
    absolute.operation = "ABSOLUTE"
    n.links.new(sep.outputs[2], absolute.inputs[0])
    n.links.new(absolute.outputs[0], grad.inputs[0])
    n.links.new(grad.outputs[0], n.nodes["Background"].inputs["Color"])
    n.nodes["Background"].inputs[1].default_value = 0.77
    sun = b.data.lights.new("Dawn", "SUN")
    sun.energy = 5
    sun.angle = 0.14
    sun.color = (1, 0.46, 0.23)
    obj("Dawn", sun, (0, 0, 100)).rotation_euler = (
        V((-0.46, -1, -0.27)).to_track_quat("-Z", "Y").to_euler()
    )
    orb((11, 300, 57), (43, 43, 43), mat("Sun", (1, 0.61, 0.28), glow=9))
    box((-40, 0, -0.14), (1100, 1100, 0.28), sea)
    # Skyline in receding banks of mist
    for j in range(3):
        haze = mat(
            "Ash", (0.029 + 0.06 * j, 0.05 + 0.056 * j, 0.08 + 0.05 * j), 0.25, 0.6, 0.18 + 0.44 * j
        )
        for i in range(48):
            x = i * 6 - 188 + r(-2, 2)
            y = 32 + j * 49 + r(-6, 12)
            h = r(6, 31) * (1 + j * 0.36)
            if -75 < x < 14 and j == 0:
                h *= 0.38
            if -19 < x < 26:
                h *= 0.22
            w = r(2, 7)
            box((x, y, h / 2), (w, 5, h), haze)
            for k in range(4):
                box((x + r(-0.35, 0.35) * w, y, h), (w * 0.19, 4, r(0.5, 6)), haze)
            for k in range(7):
                box(
                    (x + r(-0.4, 0.4) * w, y - 2.55, r(1, h)),
                    (0.16, 0.05, r(0.2, 1.6)),
                    random.choice([amber, haze, haze, coal]),
                )
            if i % 4 == 0:
                box((x, y, h + 3), (0.1, 0.1, 6), steel)
                orb((x, y, h + 6), (0.28,) * 3, hot)
    # Broken transit pylons along the rescue corridor
    for i in range(19):
        x = -167 + i * 10
        for y in [9]:
            h = r(3, 10)
            box((x, y, h / 2), (1.35, 2, h), steel, bev=0.08)
            box((x, y, h), (2.4, 3, 0.65), coal, bev=0.07)
            for z in [1, 1.22, h - 0.8]:
                box((x, y, z), (1.41, 2.05, 0.095), amber if y > 0 else orange)
            for u in [-0.4, 0.4]:
                box((x + u, y, h + 0.7), (0.08, 0.1, r(1, 3)), coal)
    for i in range(230):
        box(
            (r(-170, 50), r(4, 26), 0.04),
            (r(0.2, 2), r(0.2, 0.85), r(0.1, 0.5)),
            coal,
            rot=(0.2, 0.1, r(-3, 3)),
        )
    # Machine occupying the bay
    eye = obj("Warden", None, (-42, 48, 33))
    for d, m in [(37, coal), (33, steel), (31, hot), (20, coal), (13, steel), (10, hot)]:
        ring((0, 0, 0), d, m, eye, Y)
    orb((0, 0, 0), (12, 10, 12), glass, eye)
    disk((0, -5, 0), 3.2, 0.3, hot, eye, Y)
    box((0, -5.2, 0), (10, 0.15, 0.28), amber, eye)
    for i in range(48):
        a = i * pi / 24
        box((sin(a) * 17, -1, cos(a) * 17), (1.7, 3.5, 4 if i % 4 else 8), coal, eye, (0, a, 0), 0.08)
        box(
            (sin(a) * 17, -2.8, cos(a) * 17),
            (0.14, 0.1, 1.8),
            hot if i % 4 == 0 else steel,
            eye,
            (0, a, 0),
        )
    for i in range(7):
        x = -80 + 13 * i
        box((x, 26, 12), (0.075, 0.075, 24), hot)
        orb((x, 26, 24), (4, 2, 1.4), coal)
        orb((x, 25, 24), (1.2, 0.25, 0.26), hot)
    # LX interceptor, +X forward
    ship = obj("Lin Xia", None, (0, 0, 0))
    orb((0, 0, 0), (3.96, 1.42, 1.12), coal, ship)
    orb((-0.89, 0, 0.37), (1.5, 1.24, 0.93), white, ship)
    orb((0.91, 0, 0.32), (1.35, 1.1, 0.84), glass, ship)
    # Helmet, radio and riding posture
    rider = obj("LX helmet", None, (-0.09, 0, 1.04), ship)
    orb((0, 0, 0), (0.61, 0.55, 0.61), white, rider)
    orb((0.1, 0, 0.018), (0.55, 0.57, 0.38), glass, rider)
    orb((0.116, 0, 0.022), (0.552, 0.574, 0.069), pink, rider)
    orb((0.15, 0, -0.175), (0.34, 0.46, 0.21), coal, rider)
    orb((-0.29, 0, 0.59), (0.67, 0.69, 0.93), coal, ship, (0, 0.4, 0))
    for h in [-1, 1]:
        disk((-0.102, 0.28 * h, 0), 0.255, 0.07, steel, rider, Y)
        ring((-0.102, 0.321 * h, 0), 0.206, pink, rider, Y)
        orb((-0.09, h * 0.306, 0.644), (0.69, 0.255, 0.25), orange, ship, (0, 0.72, 0))
        orb((0.26, h * 0.328, 0.527), (0.54, 0.18, 0.185), coal, ship, (0, -0.46, 0))
        orb((0.47, h * 0.33, 0.647), (0.2, 0.17, 0.17), steel, ship)
        box((0.47, h * 0.33, 0.52), (0.082, 0.07, 0.35), steel, ship, (0, -0.25, 0))
    for k in range(9):
        box(
            (-1.53 + 0.082 * k, 0, 0.71 + 0.08 * sin(k * 0.36)),
            (0.04, 0.77, 0.1),
            steel,
            ship,
            (0, 0.34, 0),
        )
    for side in [-1, 1]:
        y = side * 0.62
        box((-0.22, y, 0.05), (2.96, 0.24, 0.44), white, ship, (0, 0.05, 0), 0.21)
        box((-0.22, y * 1.2, 0.09), (2.45, 0.04, 0.04), pink, ship)
        box((-0.68, y * 1.75, -0.12), (1.2, 1.47, 0.21), steel, ship, (0, 0, side * 0.42), 0.15)
        y = side * 1.35
        disk((-0.99, y, 0), 0.75, 2, coal, ship)
        disk((-0.71, y, 0), 0.8, 1.08, white, ship)
        disk((-0.2, y, 0), 0.82, 0.2, orange, ship)
        for x in [-2, -1.78, -1.49, -0.035]:
            ring((x, y, 0), 0.73, pink if x in (-2, -0.035) else steel, ship)
        disk((-2.02, y, 0), 0.53, 0.05, pink, ship)
        disk((0.02, y, 0), 0.42, 0.06, blue, ship)
        box((-1.56, y, 0.46), (0.58, 0.085, 1.18), orange, ship, (side * -0.29, -0.48, 0), 0.09)
        for k in range(8):
            box((-1.22 + k * 0.1, y, 0.402), (0.05, 0.42, 0.056), steel, ship)
        orb((-2.47, y, 0), (1.1, 0.32, 0.32), pink, ship)
        light((-2.16, y, -0.38), (1, 0.015, 0.12), 95, 0.48, ship)
    for x, d, w, m in [(1.61, 0.84, 0.54, orange), (1.98, 0.5, 0.42, steel), (2.16, 0.47, 0.08, blue)]:
        disk((x, 0, 0), d, w, m, ship)
    light((1, -3, 4), (0.38, 0.68, 1), 470, 4, ship, (0, 0, 0))
    # Floating neonatal shelter 07
    pod = obj("07", None, (0, 0, 0))
    for z, d, h, m in [
        (0.33, 2.34, 0.52, coal),
        (0.59, 2.19, 0.22, orange),
        (1.54, 1.76, 1.82, white),
        (2.52, 2, 0.27, orange),
        (2.74, 1.72, 0.21, steel),
    ]:
        disk((0, 0, z), d, h, m, pod, (0, 0, 0))
    for z in [0.68, 2.34, 2.87]:
        ring((0, 0, z), 1.78 if z < 2.8 else 1.35, status, pod, (0, 0, 0))
    disk((0, -0.78, 1.55), 1.34, 0.35, steel, pod, Y)
    disk((0, -0.97, 1.55), 1.13, 0.06, glass, pod, Y)
    ring((0, -1, 1.55), 1.12, status, pod, Y)
    for i in range(12):
        a = i * pi / 6
        disk((0.62 * cos(a), -0.97, 1.55 + 0.62 * sin(a)), 0.062, 0.06, coal, pod, Y)
    for x, d, m in [(-0.86, 0.86, steel), (-1.04, 0.72, coal), (-1.13, 0.58, status)]:
        disk((x, 0, 1.55), d, 0.18 if x > -1.1 else 0.04, m, pod)
    for k in range(2):
        data = b.data.curves.new("ID", "FONT")
        data.body = ["07", "H U M A N"][k]
        data.align_x = data.align_y = "CENTER"
        data.size = [0.57, 0.089][k]
        data.materials.append(white)
        obj("ID", data, (0, -1.01, 1.62 - k * 0.33), pod).rotation_euler = Y
    beacon = light((0, -1.21, 1.6), (1, 0.025, 0.003), 38, 0.65, pod)
    light((-2, -3, 5), (0.45, 0.72, 1), 430, 5, pod, (0, 0, 1))
    cam = s.camera = obj("Camera", b.data.cameras.new("Scope"), (0, 0, 0))
    cam.data.clip_end = 750
    jets = [o for o in ship.children if o.location.x < -2.4]

    def update(sc, *args):
        t = (sc.frame_current - 1) / 30
        j = next(i for i, e in enumerate(CUTS[1:]) if t < e)
        u = (t - CUTS[j]) / (CUTS[j + 1] - CUTS[j])
        travel = max(0, 23 - t)
        x = -3.35 - (travel * travel * 1.5 if travel < 3 else 9 * travel - 13.5)
        z = 1.55 + min(1, travel / 4) * (0.79 + 0.29 * sin(t * 2))
        ship.location = (x, 0, z)
        ship.rotation_euler.x = 0.19 * sin(t * 1.75) * min(1, travel / 4)
        eye.rotation_euler.y = t * 0.13
        rider.rotation_euler.y = 0.15 + 0.06 * sin(4 * t) + 0.24 * math.exp(-(((t - 8.54) / 0.31) ** 2))
        rider.rotation_euler.z = -0.42 * math.exp(-(((t - 8.29) / 0.56) ** 2))
        for o in jets:
            o.scale.x = 1.1 * min(1, 0.045 + travel / 3) * (0.98 + 0.055 * sin(t * 22))
            o.location.x = -2.035 - o.scale.x * 0.42

        ok = t >= 23
        color = (0.025, 1, 0.56) if ok else (1, 0.026, 0.003)
        sh = status.node_tree.nodes["Principled BSDF"]
        sh.inputs["Emission Color"].default_value = (*color, 1)
        sh.inputs["Emission Strength"].default_value = 5 if ok else 3 + 2 * sin(t * 6.28)
        beacon.color = color

        def shot(a, bp, lens, follow=False):
            off = V(ship.location) if follow else V((0, 0, 0))
            cam.location = V(a) + off
            cam.rotation_euler = (V(bp) + off - cam.location).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens

        if j == 0:
            shot((-69 + 13 * u, -19, 8 - 6 * u), (-43, 48, 27 - 2 * u), 24 + 2 * u)
        elif j == 1:
            shot((-4 + 2 * u, -8 + 2 * u, 2.5), (0, 0, 1.53), 42)
        elif j == 2:
            shot((2 - 2 * u, -3.6, 1.23 - 0.38 * u), (0, 0, 0.79), 51, True)
        elif j == 3:
            shot((-8.7, -3.5 + 2 * u, 1.45 + 0.6 * u), (0.7, 0, 0.18), 33, True)
        elif j == 4:
            shot((2.5 - 4 * u, -9, 1.3 - 2.2 * u), (0.5, 0, 0), 41, True)
        elif j == 5:
            shot((3.8 - 2 * u, -6, 1.2), (0.1, 0, 1.55), 52 + 10 * u)
        elif j == 6:
            shot((-9 + 7 * u, -16 + 11 * u, 5 - 3 * u), (-7 + 5.8 * u, 0, 1.55), 37)
        elif j == 7:
            shot((-2.42 + 2.24 * u, -3.85, 1.72), (-1.14 + 1.07 * u, -0.5, 1.55), 42)
        else:
            shot((-1.9 - 3 * u, -8 - 13 * u, 1.42 + 0.2 * u), (-1.87, 0, 1.6 + 2.3 * u), 43 - 7 * u)

    b.app.handlers.frame_change_pre.append(update)
    if mode == "test":
        for f in [55, 151, 245, 372, 466, 555, 630, 682, 712, 835]:
            s.frame_set(f)
            s.render.filepath = str(dest / f"f{f:04d}.jpg")
            b.ops.render.render(write_still=True)
    else:
        b.ops.render.render(animation=True)


def mix():
    import wave
    import numpy as np
    from scipy.signal import butter, sosfilt

    sr = 48000
    rng = np.random.default_rng(13)
    bus = np.zeros((30 * sr, 2))

    def play(at, duration, freq, amp, end=None, attack=0.015, tail=0.2, pan=0, noise=False):
        a = int(at * sr)
        t = np.arange(min(int(duration * sr), len(bus) - a)) / sr
        if noise:
            x = sosfilt(butter(3, freq, fs=sr, output="sos"), rng.standard_normal(len(t)))
            x /= x.std()
        else:
            x = np.sin(2 * pi * (freq * t + ((end or freq) - freq) * t * t / (2 * duration)))
        x *= amp * np.minimum(1, t / attack) * np.clip((duration - t) / tail, 0, 1)
        bus[a : a + len(x)] += x[:, None] * np.array([1 - pan, 1 + pan])

    for p in [-0.65, 0.65]:
        play(0, 30, 380, 0.036, attack=1, tail=2, pan=p, noise=True)
        play(0, 23, 55 + p * 0.39, 0.052, attack=2, tail=1.5, pan=p)
    for t in [0, 4, 7, 10, 14, 17, 20, 23]:
        play(t, 0.95, 107, 0.24, 34, tail=0.92)
        play(t, 0.67, 660, 0.07, noise=True, tail=0.64)
    for t in [0, 1.4, 2.8]:
        play(t, 3.7, 81, 0.1, 58, attack=0.65, tail=2.8)
    for t in range(4, 23):
        play(t, 0.135, 988 if t < 20 else 1318, 0.073, tail=0.115)
        play(t + 0.16, 0.22, 988, 0.017, tail=0.2, pan=0.5)
    for t in np.arange(7, 22.8, 0.5):
        play(t, 0.28, 76, 0.13, 41, tail=0.25)
        play(t + 0.13, 0.16, 100, 0.076, 57, tail=0.15)
    for t, d in [(6.65, 3.6), (9.7, 4.45), (13.63, 3.76), (19.7, 3.24)]:
        play(t, d, 90, 0.085, 230, attack=0.38, tail=1)
        play(t, d, 560, 0.04, 230, attack=0.6, tail=1)
        play(t, d, 2200, 0.04, attack=0.5, tail=1.45, noise=True)
    for t in [22.96, 23.09]:
        play(t, 0.18, 3400, 0.14, tail=0.17, noise=True)
    for i, f in enumerate([293.66, 440, 587.33, 739.99, 880, 1174.66]):
        play(23.25 + i * 0.27, 5.8 - i * 0.27, f, 0.066, attack=0.1, tail=4, pan=(-1) ** i * 0.31)
        play(23.55 + i * 0.27, 6.4 - i * 0.27, f / 4, 0.067, attack=0.6, tail=3)
    for pan in [-0.33, 0.33]:
        play(24.0, 1.75, 1690, 0.024, attack=0.75, tail=0.92, noise=True, pan=pan)
        play(26.0, 2.5, 1140, 0.021, attack=0.36, tail=2.1, noise=True, pan=pan)
    for t in [24.5, 25.35, 26.2, 27.05, 27.9]:
        play(t, 0.24, 86, 0.11, 52, tail=0.23)
        play(t + 0.15, 0.15, 73, 0.068, 40, tail=0.14)
    with wave.open(str(OUT / "mix.wav"), "wb") as w:
        w.setparams((2, 2, sr, 0, "NONE", ""))
        w.writeframes((np.tanh(bus * 1.36) * 30200).astype("<i2").tobytes())


def finish(mode):
    import cv2
    import numpy as np
    import imageio_ffmpeg
    from functools import lru_cache
    from PIL import Image, ImageDraw, ImageFont

    cv2.setNumThreads(4)
    mix()
    w, h = (1920, 1080) if mode == "final" else (480, 270)
    k = w / 1920

    @lru_cache(None)
    def font(name, size):
        return ImageFont.truetype(
            str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name), round(size * k)
        )

    def grade(a):
        # Soft halation from practical lights, no added external imagery.
        tiny = cv2.resize(a, (320, 180), interpolation=cv2.INTER_AREA)
        src = cv2.subtract(tiny, (152, 152, 152, 0))
        halo = cv2.GaussianBlur(src, (0, 0), 2.7)
        streak = cv2.GaussianBlur(src, (0, 0), 13, sigmaY=0.7)
        bloom = cv2.addWeighted(halo, 1.28, streak, 0.57, 0)
        return cv2.addWeighted(
            cv2.multiply(a, vignette, dtype=cv2.CV_8U), 1, cv2.resize(bloom, (w, h)), 1, 0
        )

    yy, xx = np.mgrid[-1 : 1 : h * 1j, -1 : 1 : w * 1j]
    shade = 1.075 - 0.165 * xx**2 - 0.12 * yy**2 - 0.29 * np.maximum(0, (yy - 0.55) / 0.45)
    vignette = np.repeat(shade[:, :, None], 3, axis=2).astype("float32")

    def graphics(frame, i):
        t = i / 30
        im = Image.fromarray(cv2.cvtColor(grade(frame), cv2.COLOR_BGR2RGB))
        d = ImageDraw.Draw(im, "RGBA")

        def line(x, y, text, size=51, c="#FFF4E5", anchor="mm", face="msyhbd.ttc"):
            d.text(
                (round(x * k), round(y * k)),
                text,
                font=font(face, size),
                fill=c,
                anchor=anchor,
                stroke_width=max(1, round(k * 2)),
                stroke_fill=(4, 11, 16, 210),
            )

        def rect(x, y, b, e, c):
            d.rectangle((round(x * k), round(y * k), round(b * k), round(e * k)), fill=c)

        coral = "#FF906D"
        mint = "#76FFE4"
        if t < 4:
            rect(99, 91, 106, 166, coral)
            line(130, 105, "旧金山湾    /    战争第 11 年", 36, anchor="lm")
            line(130, 155, "SAN FRANCISCO   05:41", 29, coral, "lm", "consolab.ttf")
        if 4 <= t < 25.7:
            saved = t >= 23
            color = mint if saved else coral
            rect(93, 70, 507, 204, (3, 12, 21, 190))
            rect(93, 70, 100, 204, color)
            line(127, 107, "07   /   供氧恢复" if saved else "07   /   剩余供氧", 33, color, "lm")
            remain = max(30, 720 - i)
            line(
                127,
                164,
                f"00:{remain//30:02d}.{(remain%30)*100//30:02d}",
                54,
                "white",
                "lm",
                "consolab.ttf",
            )
            for u in range(12):
                if saved or u < remain / 50:
                    rect(389 + u * 8, 146, 393 + u * 8, 177, color)
        if 7 <= t < 10:
            line(1814, 108, "清道夫   /   林夏", 35, anchor="rm")
        cues = [
            (0.44, 3.87, "硅基军团正在清除地球上最后的人类。"),
            (4.16, 6.9, "七号逃生舱里，还有个六岁的孩子。"),
            (7.23, 9.87, "妹妹走的那年，也是六岁。"),
            (10.24, 13.79, "我拧好她的氧气管时，晚了一秒。"),
            (14.13, 16.94, "后来，我把供氧口装在了机头。"),
            (17.12, 18.96, "「姐姐，你还在吗？」"),
            (19, 20.29, "「在。跟我数。」"),
            (20.32, 21.21, "「一。」"),
            (21.32, 22.21, "「二。」"),
            (22.32, 23.31, "「三。」"),
            (23.6, 25.87, "「跟着我，吸气。」"),
        ]
        for a, z, words in cues:
            if a <= t < z:
                line(960, 956, words, 53)
        if t >= 26.42:
            line(960, 885, "霓 虹 清 道 夫    /    早 一 秒", 58)
            line(
                960, 963, "N E O N   C L E A N E R      +      0 1 . 0 0", 29, mint, face="consolab.ttf"
            )
        fade = min(1, t / 0.32, (30 - t) / 0.52)
        if fade < 1:
            rect(0, 0, 1920, 1080, (0, 0, 0, round((1 - fade) * 255)))
        return im.tobytes()

    name = "One-Second-Early" if mode == "final" else "preview"
    target = OUT / (name + ".mp4")
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-r",
        "30",
        "-i",
        "-",
        "-i",
        str(OUT / "mix.wav"),
        "-vf",
        "scale=out_color_matrix=bt709,format=yuv420p",
        "-c:v",
        "libx264",
        "-threads",
        "6",
        "-preset",
        "fast",
        "-crf",
        "15",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-movflags",
        "+faststart",
        str(target),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as enc:

        def fetch(i):
            return cv2.imread(str(OUT / mode / f"f{i+1:04d}.jpg"))

        previous = None
        current = fetch(0)
        boundaries = {30 * t for t in CUTS}
        for i in range(900):
            following = fetch(i + 1) if i < 899 else None
            frame = current
            # Temporal cleanup confined to similar pixels inside a single shot.
            if mode == "final" and i not in boundaries and i + 1 not in boundaries:
                delta = cv2.max(cv2.absdiff(previous, current), cv2.absdiff(following, current))
                keep = cv2.inRange(delta, (0, 0, 0), (17, 17, 17))
                frame = cv2.addWeighted(
                    current, 0.44, cv2.addWeighted(previous, 0.5, following, 0.5, 0), 0.56, 0
                )
                cv2.copyTo(current, cv2.bitwise_not(keep), frame)
            previous, current = current, following
            if frame is None or frame.shape != (h, w, 3):
                raise ValueError(i + 1)
            enc.stdin.write(graphics(frame, i))
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("Encoding failed")
    cap = cv2.VideoCapture(str(target))
    assert cap.get(cv2.CAP_PROP_FPS) == 30
    for i in range(900):
        ok, frame = cap.read()
        assert ok and frame.shape == (h, w, 3), i
    assert not cap.read()[0]
    cap.release()
    print(target, w, h, 900, "30 fps")


if __name__ == "__main__" and "bpy" in sys.modules:
    scene(sys.argv[-1])
elif __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(
        description="Render preview, inspect it, then run final. Dependencies: numpy scipy pillow imageio-ffmpeg opencv-python"
    )
    cli.add_argument("mode", choices=["test", "preview", "final"])
    cli.add_argument("--encode-only", action="store_true")
    cli.add_argument("--blender", default=r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
    opts = cli.parse_args()
    if not opts.encode_only:
        subprocess.check_call(
            [
                opts.blender,
                "-b",
                "-t",
                "8",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "-P",
                str(Path(__file__).resolve()),
                "--",
                opts.mode,
            ]
        )
    if opts.mode != "test":
        finish(opts.mode)
