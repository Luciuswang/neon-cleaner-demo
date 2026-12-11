# -*- coding: utf-8 -*-
# Riverfall after-rain ART ACCENT SLICE - Unreal Editor 5.8 Python authoring script.
#
# Status: written from documented UE Python APIs; NOT yet executed in an editor.
# Run on a NEW, disposable, public-only Blueprint project (Python Editor Script
# Plugin + glTF Exporter plugin enabled), unattended and offscreen, e.g.:
#   set RIVER_ART_GLB=<abs path>\riverfall_art_accent.glb
#   UnrealEditor-Cmd.exe <Project>.uproject -ExecutePythonScript="<this file>"
#       -RenderOffscreen -unattended -nosplash -nopause
# Do not use the "-run=pythonscript" commandlet: it has no level-editor subsystems.
#
# What it does:
#   * Refuses if /Game/RiverArt/L_BridgeBankPorch already exists.
#   * Creates that level, original constant-colour materials, and ~87 RF_ actors
#     made only of engine basic shapes (Cube, Sphere, Cylinder):
#       RF_Bridge_*  staggered dark timber outer fascia, splice plates, bolts, dowels
#       RF_Bank_*    damp gravel, flat slate, rush clumps on the west bank
#       RF_Porch_*   louvred rain-stained shutter leaf on the west cabin back wall
#   * Adds sun/sky support to the level only (never exported).
#   * Exports ONLY the RF_ actors to os.environ['RIVER_ART_GLB'], and only if that
#     file does not exist yet. Deletes nothing and writes nowhere else.
#   * Art only: every RF_ actor has collision disabled; no gameplay or collision data.
#
# Coordinates: web metres (x, y_up, z) -> UE cm (100*x, 100*z, 100*y).
# The glTF exporter maps UE (X, Y, Z) cm back to glTF (X, Z, Y) m at 0.01 scale,
# so the GLB lands in web coordinates with no extra transform in Three.js.
#
# Layout numbers come only from the supplied map-layout.js / house-logic.js and
# the brief. No private cinematic content is used. Three values are assumptions
# to re-check against the real scene source when known:
#   WATER_CLEAR_Y  - fascia kept above waterY (-0.18); deck underside is unknown.
#   CABIN_BACK_Z   - "approx z=5" from the brief (cabin z=9, HOUSE.back=-4).
#   SHUTTER_X / SHUTTER_BOTTOM_Y - back-wall window positions were not supplied;
#       slide the leaf so it sits beside the real window jamb, never across glass.

import math
import os
import random
import struct

import unreal

# ----------------------------------------------------------------------------
# Authoritative layout constants (web metres)
# ----------------------------------------------------------------------------
LEVEL_PATH = "/Game/RiverArt/L_BridgeBankPorch"
MATERIAL_DIR = "/Game/RiverArt/Materials"
GLB_ENV = "RIVER_ART_GLB"

WATER_Y = -0.18                 # MAP.waterY
BRIDGE_Z = -4.0                 # terrainHeight(): |x|<=6 && |z+4|<=1.2 -> deck y=0
BRIDGE_HALF_WIDTH = 1.2
BRIDGE_X_MIN, BRIDGE_X_MAX = -6.0, 6.0
DECK_TOP_Y = 0.0
FASCIA_TOP_Y = DECK_TOP_Y - 0.02    # below deck top, so curbs and walk surface stay untouched
WATER_CLEAR_Y = WATER_Y + 0.02      # nothing on the bridge goes below this

BANK_X_MIN, BANK_X_MAX = -5.5, -4.0
PATH_Z_MIN, PATH_Z_MAX = -5.8, -2.2  # keep-out strip (bridge approach path)

CABIN_X, CABIN_Z = -26.0, 9.0   # bufferPlacements 'west-buffer', yaw 0
CABIN_BACK_Z = 5.0              # exterior back wall plane (approx, see header)
CABIN_OUT = -1.0                # exterior direction from the back wall along web z
CABIN_HALF_WIDTH = 4.0          # HOUSE.halfWidth
CABIN_FLOOR_Y = 0.66            # HOUSE.floor
CABIN_EAVE_Y = 4.74             # HOUSE.eave
SHUTTER_X = CABIN_X - 2.4       # leaf centre along the back wall
SHUTTER_BOTTOM_Y = CABIN_FLOOR_Y + 0.92
SHUTTER_W, SHUTTER_H = 0.62, 1.25

EXPECTED_ACTOR_RANGE = (75, 105)


# ----------------------------------------------------------------------------
# Ground formula ported 1:1 from map-layout.js
# ----------------------------------------------------------------------------
def river_width(z):
    return 3.4 + 0.8 * math.cos(z * 0.17) + 0.35 * math.sin(z * 0.47)


def ground_height(x, z):
    ax = abs(x)
    width = river_width(z)
    if ax >= width + 1.8:
        return 0.0
    meander = 0.32 * math.sin(ax * 0.9) + 0.14 * math.sin(ax * 2.8)
    distance = min(abs(z + 23 - meander), abs(z - 15 - meander))
    ford = max(0.0, min(1.0, (distance - 1.2) / 1.8))
    t = max(0.0, min(1.0, (ax - width + 1.1) / 2.9))
    return -(0.58 - 0.24 * (1 - ford * ford * (3 - 2 * ford))) * (1 - t * t * (3 - 2 * t))


def ground_slope_x(x, z, e=0.03):
    return (ground_height(x + e, z) - ground_height(x - e, z)) / (2 * e)


# ----------------------------------------------------------------------------
# Small UE helpers
# ----------------------------------------------------------------------------
def log(msg):
    unreal.log("[RiverArt] " + str(msg))


def warn(msg):
    unreal.log_warning("[RiverArt] " + str(msg))


def w2u(x, y, z):
    """Web metres (x, y_up, z) -> UE centimetres."""
    return unreal.Vector(100.0 * x, 100.0 * z, 100.0 * y)


def rot(roll=0.0, pitch=0.0, yaw=0.0):
    return unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw)


def try_set(obj, prop, value):
    try:
        obj.set_editor_property(prop, value)
        return True
    except Exception as exc:  # property names can shift between engine versions
        warn("could not set %s.%s: %s" % (type(obj).__name__, prop, exc))
        return False


class Builder(object):
    def __init__(self):
        self.actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.meshes = {}
        for shape in ("Cube", "Sphere", "Cylinder"):
            mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/" + shape)
            if mesh is None:
                raise RuntimeError("missing engine basic shape: " + shape)
            self.meshes[shape] = mesh
        self.materials = {}
        self.actors = []
        self.counts = {"Bridge": 0, "Bank": 0, "Porch": 0}
        self.labels = set()

    # -- materials -----------------------------------------------------------
    def material(self, name, rgb, roughness, metallic=None):
        """Original material: Constant3Vector -> BaseColor, Constant -> Roughness.
        Constants export to glTF PBR factors with no baking. Each asset is a
        normal editable UE material: an artist can later swap the BaseColor node
        for a texture sample (basic shapes carry UVs) without touching actors."""
        path = MATERIAL_DIR + "/" + name
        if unreal.EditorAssetLibrary.does_asset_exist(path):
            mat = unreal.EditorAssetLibrary.load_asset(path)  # reuse, never overwrite
            self.materials[name] = mat
            return mat
        tools = unreal.AssetToolsHelpers.get_asset_tools()
        mat = tools.create_asset(name, MATERIAL_DIR, unreal.Material, unreal.MaterialFactoryNew())
        if mat is None:
            raise RuntimeError("could not create material " + path)
        mel = unreal.MaterialEditingLibrary
        colour = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -380, -80)
        colour.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
        rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 140)
        rough.set_editor_property("r", float(roughness))
        mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
        if metallic is not None:
            metal = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 260)
            metal.set_editor_property("r", float(metallic))
            mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        self.materials[name] = mat
        return mat

    # -- actors --------------------------------------------------------------
    def _spawn(self, group, name, shape, mat, centre, scale, rotation):
        label = "RF_%s_%s" % (group, name)
        if label in self.labels:
            raise RuntimeError("duplicate actor label " + label)
        self.labels.add(label)
        actor = self.actor_sub.spawn_actor_from_class(
            unreal.StaticMeshActor, w2u(centre[0], centre[1], centre[2]), rotation)
        if actor is None:
            raise RuntimeError("spawn failed for " + label)
        comp = actor.static_mesh_component
        comp.set_static_mesh(self.meshes[shape])
        comp.set_material(0, self.materials[mat])
        comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)  # art only
        actor.set_actor_scale3d(scale)
        actor.set_actor_label(label)
        actor.set_folder_path("RF_ArtAccent/" + group)
        try:
            actor.tags = [unreal.Name("RF_ArtAccent"), unreal.Name("RF_" + group)]
        except Exception:
            pass
        self.actors.append(actor)
        self.counts[group] += 1
        return actor

    def box(self, group, name, mat, centre, size, roll=0.0, pitch=0.0, yaw=0.0):
        """size = (along web x, along web y_up, along web z) in metres."""
        return self._spawn(group, name, "Cube", mat, centre,
                           unreal.Vector(size[0], size[2], size[1]), rot(roll, pitch, yaw))

    def cyl(self, group, name, mat, centre, diameter, length, axis="y", roll=0.0, pitch=0.0):
        """Cylinder whose long axis follows web 'y' (up), 'z' or 'x'."""
        if axis == "z":
            rotation = rot(roll=90.0)
        elif axis == "x":
            rotation = rot(pitch=90.0)
        else:
            rotation = rot(roll=roll, pitch=pitch)
        return self._spawn(group, name, "Cylinder", mat, centre,
                           unreal.Vector(diameter, diameter, length), rotation)

    def ball(self, group, name, mat, centre, size, roll=0.0, pitch=0.0, yaw=0.0):
        return self._spawn(group, name, "Sphere", mat, centre,
                           unreal.Vector(size[0], size[2], size[1]), rot(roll, pitch, yaw))


# ----------------------------------------------------------------------------
# Materials (original after-rain palette, a few variants per group)
# ----------------------------------------------------------------------------
def build_materials(b):
    b.material("M_RF_TimberDark", (0.085, 0.060, 0.042), 0.82)
    b.material("M_RF_TimberDarkWet", (0.052, 0.038, 0.029), 0.46)
    b.material("M_RF_DowelOak", (0.165, 0.118, 0.074), 0.74)
    b.material("M_RF_IronForged", (0.036, 0.034, 0.033), 0.52, metallic=0.65)
    b.material("M_RF_GravelGrey", (0.230, 0.222, 0.205), 0.42)
    b.material("M_RF_GravelOchre", (0.270, 0.208, 0.138), 0.46)
    b.material("M_RF_GravelDark", (0.118, 0.120, 0.126), 0.34)
    b.material("M_RF_SlateWet", (0.108, 0.124, 0.142), 0.28)
    b.material("M_RF_RushGreen", (0.150, 0.245, 0.090), 0.58)
    b.material("M_RF_RushDry", (0.330, 0.305, 0.140), 0.70)
    b.material("M_RF_ShutterPaint", (0.170, 0.238, 0.220), 0.72)
    b.material("M_RF_ShutterRainStain", (0.098, 0.138, 0.130), 0.50)


# ----------------------------------------------------------------------------
# Group 1: central bridge outer fascia (art only, outside and below the deck)
# ----------------------------------------------------------------------------
def build_bridge(b):
    g = "Bridge"
    board_t = 0.05
    heights = (0.130, 0.122, 0.128)
    # Butt joints differ per side so the two fascias read as hand-built, staggered runs.
    for s, tag, joints in ((-1.0, "ZNeg", (-1.7, 2.3)), (1.0, "ZPos", (-2.4, 1.6))):
        z_edge = BRIDGE_Z + s * BRIDGE_HALF_WIDTH
        edges = (BRIDGE_X_MIN, joints[0], joints[1], BRIDGE_X_MAX)
        board_z = z_edge + s * (board_t / 2 - 0.002)       # 2 mm into the deck side: no gap
        outer = board_t - 0.002                             # fascia outer face offset from deck edge
        for k in range(3):
            x0 = edges[k] + (0.004 if k > 0 else 0.0)
            x1 = edges[k + 1] - (0.004 if k < 2 else 0.0)
            h = heights[k]
            if FASCIA_TOP_Y - h < WATER_CLEAR_Y - 1e-6:
                raise RuntimeError("fascia would reach the water line")
            b.box(g, "Fascia_%s_Board%d" % (tag, k + 1),
                  "M_RF_TimberDarkWet" if k == 1 else "M_RF_TimberDark",
                  ((x0 + x1) / 2, FASCIA_TOP_Y - h / 2, board_z), (x1 - x0, h, board_t))
        # Reinforcing splice plate over each butt joint, with two staggered iron bolt heads.
        for j, jx in enumerate(joints):
            b.box(g, "Fascia_%s_SplicePlate%d" % (tag, j + 1), "M_RF_TimberDarkWet",
                  (jx, -0.085, z_edge + s * (outer + 0.015)), (0.90, 0.095, 0.030))
            for n, (dx, by) in enumerate(((-0.30, -0.066), (0.30, -0.104))):
                b.cyl(g, "Fascia_%s_Splice%d_BoltHead%d" % (tag, j + 1, n + 1), "M_RF_IronForged",
                      (jx + dx, by, z_edge + s * (outer + 0.030 + 0.004)), 0.034, 0.020, axis="z")
        # Oak dowel ends pinning the fascia to the deck framing.
        mid = (joints[0] + joints[1]) / 2
        for n, (dx, dy) in enumerate(((BRIDGE_X_MIN + 0.45, -0.062), (mid - 0.35, -0.100),
                                      (mid + 0.40, -0.060), (BRIDGE_X_MAX - 0.45, -0.098))):
            b.cyl(g, "Fascia_%s_DowelEnd%d" % (tag, n + 1), "M_RF_DowelOak",
                  (dx, dy, z_edge + s * (outer + 0.004)), 0.028, 0.020, axis="z")


# ----------------------------------------------------------------------------
# Group 2: west bank transition (gravel, slate, rushes) on groundHeight()
# ----------------------------------------------------------------------------
def _bank_ok(x, z, radius):
    if x - radius < BANK_X_MIN or x + radius > BANK_X_MAX:
        return False
    if z + radius > PATH_Z_MIN and z - radius < PATH_Z_MAX:
        return False
    return True


def build_bank(b):
    g = "Bank"
    rng = random.Random(20261211)   # fixed seed: identical layout on every run
    gravel_mats = ("M_RF_GravelGrey", "M_RF_GravelGrey", "M_RF_GravelOchre", "M_RF_GravelDark")

    # Damp rounded gravel, densest near the waterline (around x = -4.7), two drifts
    # either side of the bridge approach, never inside the path strip.
    drifts = (("North", 13, -1.95, -0.75), ("South", 7, -7.00, -6.05))
    for tag, count, z0, z1 in drifts:
        placed = 0
        attempts = 0
        while placed < count and attempts < 400:
            attempts += 1
            x = rng.triangular(-5.38, -4.16, -4.72)
            z = rng.uniform(z0, z1)
            d = rng.uniform(0.06, 0.15)
            if not _bank_ok(x, z, d * 0.5):
                continue
            hgt = d * rng.uniform(0.48, 0.62)
            depth = d * rng.uniform(0.72, 0.95)
            y = ground_height(x, z) + 0.12 * hgt       # ~38 % of each stone is bedded
            placed += 1
            b.ball(g, "Gravel_%s_Pebble%02d" % (tag, placed), rng.choice(gravel_mats),
                   (x, y, z), (d, hgt, depth), yaw=rng.uniform(0.0, 180.0))
        if placed != count:
            raise RuntimeError("gravel placement failed for " + tag)

    # Occasional flat slate, pitched to the local bank slope and half bedded.
    slates = (("North1", -5.20, -1.36, 0.34, 0.24, 8.0),
              ("North2", -5.02, -1.76, 0.26, 0.20, -12.0),
              ("North3", -5.12, -0.96, 0.30, 0.19, 15.0),
              ("South1", -5.16, -6.44, 0.32, 0.22, -6.0))
    for tag, x, z, sx, sz, yaw in slates:
        if not _bank_ok(x, z, 0.5 * math.hypot(sx, sz)):
            raise RuntimeError("slate outside the bank zone: " + tag)
        pitch = math.degrees(math.atan(ground_slope_x(x, z)))   # +pitch lifts the +x end
        b.box(g, "Slate_Flat_%s" % tag, "M_RF_SlateWet",
              (x, ground_height(x, z) + 0.004, z), (sx, 0.040, sz), pitch=pitch, yaw=yaw)

    # Grouped slender rush blades: tapered ellipsoids rooted below grade at the
    # water's edge, leaning a few degrees outward from each clump centre.
    clumps = (("North1", -4.72, -1.14), ("North2", -4.60, -1.68), ("South1", -4.80, -6.42))
    for tag, cx, cz in clumps:
        for i in range(5):
            ang = (i / 5.0) * math.tau + rng.uniform(-0.4, 0.4)
            rad = rng.uniform(0.015, 0.065)
            x = cx + rad * math.cos(ang)
            z = cz + rad * math.sin(ang)
            h = rng.uniform(0.46, 0.84)
            d = rng.uniform(0.018, 0.028)
            if not _bank_ok(x, z, 0.09):
                raise RuntimeError("rush blade outside the bank zone: " + tag)
            roll = rng.uniform(-8.0, 8.0)
            pitch = rng.uniform(-8.0, 8.0)
            up = math.cos(math.radians(roll)) * math.cos(math.radians(pitch))
            y = ground_height(x, z) + (0.5 - 0.17) * h * up - 0.02   # lowest 17 % + 2 cm in the ground
            b.ball(g, "Rush_%s_Blade%d" % (tag, i + 1),
                   "M_RF_RushDry" if i == 4 else "M_RF_RushGreen",
                   (x, y, z), (d, h, d * 0.7), roll=roll, pitch=pitch, yaw=rng.uniform(0.0, 180.0))


# ----------------------------------------------------------------------------
# Group 3: louvred shutter leaf on the west cabin back wall (exterior dressing)
# ----------------------------------------------------------------------------
def build_porch(b):
    g = "Porch"
    cx = SHUTTER_X
    bottom = SHUTTER_BOTTOM_Y
    top = bottom + SHUTTER_H
    if abs(cx - CABIN_X) + SHUTTER_W / 2 > CABIN_HALF_WIDTH - 0.3 or top > CABIN_EAVE_Y - 0.3:
        raise RuntimeError("shutter does not fit on the cabin back wall")

    def wz(offset):                      # distance out from the wall plane -> web z
        return CABIN_BACK_Z + CABIN_OUT * offset

    frame_d = 0.06                       # frame spans -0.005 .. 0.055 from the wall (seated)
    frame_z = wz(frame_d / 2 - 0.005)
    face = frame_d - 0.005               # frame outer face offset
    stile_w, rail_h = 0.055, 0.07
    left_x = cx - SHUTTER_W / 2 + stile_w / 2
    right_x = cx + SHUTTER_W / 2 - stile_w / 2
    clear_w = SHUTTER_W - 2 * stile_w
    mid_y = (bottom + top) / 2
    top_rail_y = top - rail_h / 2
    bot_rail_y = bottom + rail_h / 2

    b.box(g, "Shutter_Stile_HingeSide", "M_RF_ShutterPaint", (left_x, mid_y, frame_z), (stile_w, SHUTTER_H, frame_d))
    b.box(g, "Shutter_Stile_FreeSide", "M_RF_ShutterPaint", (right_x, mid_y, frame_z), (stile_w, SHUTTER_H, frame_d))
    b.box(g, "Shutter_Rail_Top", "M_RF_ShutterPaint", (cx, top_rail_y, frame_z), (clear_w + 0.01, rail_h, frame_d - 0.006))
    b.box(g, "Shutter_Rail_BottomStained", "M_RF_ShutterRainStain", (cx, bot_rail_y, frame_z), (clear_w + 0.01, rail_h, frame_d - 0.006))

    # Individual louvres, housed 1 cm into each stile, outer edge tipped down to shed
    # rain. Open gaps remain between slats: this is never an opaque panel.
    n_slats = 9
    step = (SHUTTER_H - 2 * rail_h) / n_slats
    for i in range(n_slats):
        y = bottom + rail_h + step * (i + 0.5)
        b.box(g, "Shutter_Louvre%02d" % (i + 1),
              "M_RF_ShutterRainStain" if i < 3 else "M_RF_ShutterPaint",   # run-off darkens the low slats
              (cx, y, frame_z), (clear_w + 0.02, 0.012, 0.060),
              roll=(-28.0 if CABIN_OUT < 0 else 28.0) + (0.0, 1.5, -1.0)[i % 3])

    # Tilt rod touching the outer louvre edges.
    b.cyl(g, "Shutter_TiltRod", "M_RF_DowelOak",
          (cx + 0.04, mid_y - 0.012, wz(frame_d / 2 - 0.005 + 0.030)), 0.014, step * (n_slats - 1) + 0.06)

    # End pegs at the four stile/rail joints: oak on the free side, iron clench
    # nails through the straps on the hinge side.
    for tag, px, mat in (("HingeSide", left_x, "M_RF_IronForged"), ("FreeSide", right_x, "M_RF_DowelOak")):
        for vtag, py in (("Top", top_rail_y), ("Bottom", bot_rail_y)):
            b.cyl(g, "Shutter_EndPeg_%s_%s" % (tag, vtag), mat, (px, py, wz(face + 0.004)), 0.016, 0.020, axis="z")

    # Iron strap hinges across the face, and pintles seated between wall and stile edge.
    strap_len = 0.36
    edge_x = cx - SHUTTER_W / 2
    for vtag, sy in (("Top", top_rail_y), ("Bottom", bot_rail_y)):
        b.box(g, "Shutter_IronStrap_%s" % vtag, "M_RF_IronForged",
              (edge_x - 0.015 + strap_len / 2, sy, wz(face + 0.002)), (strap_len, 0.032, 0.006))
        b.cyl(g, "Shutter_HingePintle_%s" % vtag, "M_RF_IronForged",
              (edge_x - 0.011, sy, wz(0.012)), 0.026, 0.080)


# ----------------------------------------------------------------------------
# Level-only inspection support (never exported: labels do not start with RF_)
# ----------------------------------------------------------------------------
def build_level_support(actor_sub):
    try:
        sun = actor_sub.spawn_actor_from_class(unreal.DirectionalLight, w2u(-4, 30, -4), rot(pitch=-38.0, yaw=40.0))
        sun.set_actor_label("LevelOnly_SoftAfterRainSun")
        sun.set_folder_path("LevelOnly_Support")
        sun.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        try_set(sun.root_component, "intensity", 5.0)
        sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, w2u(-4, 20, -4), rot())
        sky.set_actor_label("LevelOnly_SkyLight")
        sky.set_folder_path("LevelOnly_Support")
        sky.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        try_set(sky.root_component, "real_time_capture", True)
        atmo = actor_sub.spawn_actor_from_class(unreal.SkyAtmosphere, w2u(0, 0, 0), rot())
        atmo.set_actor_label("LevelOnly_SkyAtmosphere")
        atmo.set_folder_path("LevelOnly_Support")
        cam = actor_sub.spawn_actor_from_class(unreal.CameraActor, w2u(-7.5, 1.6, -1.2), rot(pitch=-12.0, yaw=-25.0))
        cam.set_actor_label("LevelOnly_NearEyeInspectCamera")
        cam.set_folder_path("LevelOnly_Support")
    except Exception as exc:
        warn("level-only light/camera support incomplete: %s" % exc)


# ----------------------------------------------------------------------------
# GLB export (selected RF_ actors only, constants only, no baking)
# ----------------------------------------------------------------------------
def resolve_glb_path():
    raw = os.environ.get(GLB_ENV, "").strip().strip('"')
    if not raw:
        raise RuntimeError("environment variable %s is not set" % GLB_ENV)
    path = os.path.abspath(raw)
    if not path.lower().endswith(".glb"):
        raise RuntimeError("%s must end with .glb: %s" % (GLB_ENV, path))
    if not os.path.isdir(os.path.dirname(path)):
        raise RuntimeError("output folder does not exist (not creating it): " + os.path.dirname(path))
    return path


def verify_glb(path):
    if not os.path.isfile(path):
        raise RuntimeError("GLB was not written: " + path)
    size = os.path.getsize(path)
    with open(path, "rb") as fh:
        head = fh.read(12)
    if len(head) < 12:
        raise RuntimeError("GLB is truncated")
    magic, version, length = struct.unpack("<4sII", head)
    if magic != b"glTF":
        raise RuntimeError("bad GLB magic: %r" % (magic,))
    if version != 2:
        raise RuntimeError("unexpected GLB version %d" % version)
    if length != size:
        raise RuntimeError("GLB header length %d != file size %d" % (length, size))
    return size


def export_glb(world, actors, path):
    opts = unreal.GLTFExportOptions()
    try_set(opts, "export_uniform_scale", 0.01)                     # UE cm -> glTF metres
    try_set(opts, "bake_material_inputs", unreal.GLTFMaterialBakeMode.DISABLED)
    for prop in ("export_preview_mesh", "export_proxy_materials", "export_lights", "export_cameras",
                 "export_level_sequences", "export_animation_sequences", "export_vertex_colors",
                 "export_unlit_materials", "export_hidden_in_game"):
        try_set(opts, prop, False)

    result = unreal.GLTFExporter.export_to_gltf(world, path, opts, set(actors))

    # Python may hand back (bool, GLTFExportMessages), only one of the two, or None.
    ok = None
    messages = None
    for item in (result if isinstance(result, tuple) else (result,)):
        if isinstance(item, bool):
            ok = item
        elif item is not None:
            messages = item
    errors = []
    if messages is not None:
        for kind in ("suggestions", "warnings"):
            try:
                for text in messages.get_editor_property(kind):
                    warn("exporter %s: %s" % (kind, text))
            except Exception:
                pass
        try:
            errors = [str(t) for t in messages.get_editor_property("errors")]
        except Exception:
            errors = []
    if ok is False or errors:
        raise RuntimeError("glTF export failed: ok=%s errors=%s" % (ok, errors))
    return verify_glb(path)   # the file on disk is the real proof, whatever was returned


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def main():
    if unreal.EditorAssetLibrary.does_asset_exist(LEVEL_PATH):
        raise RuntimeError("REFUSED: %s already exists; run only on a new disposable project" % LEVEL_PATH)

    glb_path = resolve_glb_path()       # fail before authoring anything if the target is unusable
    glb_exists = os.path.exists(glb_path)

    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if level_sub is None:
        raise RuntimeError("LevelEditorSubsystem unavailable; run in the editor, not a commandlet")
    if not level_sub.new_level(LEVEL_PATH):
        raise RuntimeError("could not create level " + LEVEL_PATH)

    b = Builder()
    build_materials(b)
    build_bridge(b)
    build_bank(b)
    build_porch(b)
    build_level_support(b.actor_sub)

    total = len(b.actors)
    if not (EXPECTED_ACTOR_RANGE[0] <= total <= EXPECTED_ACTOR_RANGE[1]):
        raise RuntimeError("unexpected RF actor count %d" % total)
    for actor in b.actors:
        label = actor.get_actor_label()
        if not label.startswith(("RF_Bridge_", "RF_Bank_", "RF_Porch_")):
            raise RuntimeError("actor without an RF_ group label: " + label)

    if not level_sub.save_current_level():
        raise RuntimeError("could not save level " + LEVEL_PATH)

    summary = "actors=%d bridge=%d bank=%d porch=%d materials=%d" % (
        total, b.counts["Bridge"], b.counts["Bank"], b.counts["Porch"], len(b.materials))

    if glb_exists:
        line = "RIVER_ART_EXPORT_SKIPPED existing file kept untouched: %s %s" % (glb_path, summary)
        warn(line)
        print(line)
        return

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world is None:
        raise RuntimeError("no editor world available for export")
    size = export_glb(world, b.actors, glb_path)

    line = "RIVER_ART_EXPORTED %s bytes=%d glb=%s" % (summary, size, glb_path)
    log(line)
    print(line)


if __name__ == "__main__":
    main()