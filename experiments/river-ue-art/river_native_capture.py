# river_native_capture.py -- UE 5.8 Editor Python. ILLUSTRATIVE NATIVE SAME-VIEW SLICE: 87 accent actors +
# reference bridge baseline + SIMPLIFIED CONTEXT (flat banks/bed/water). No original dense environment claimed.
# Run: UnrealEditor-Cmd.exe <River.uproject> -run=pythonscript -script="<this file>" -AllowCommandletRendering
#      -RenderOffscreen -unattended -nosplash   (env RIVER_CAPTURE_DIR must already exist)
# All additions are in-memory only: nothing is saved, the level and the Web export are untouched.
# ASSUMPTIONS TO CONFIRM (not verified against the project): gravel/slate/water asset names (env-overridable),
# water surface y=-.18 with bank top/bed depth chosen here, vertical FOV 72 from the supplied THREE camera line
# (the request text said 74; set RIVER_WEB_VFOV to change), manual exposure value (RIVER_EXPOSURE_BIAS).
import os, math, struct, unreal
V, E = unreal.Vector, os.environ
LEVEL, MATS, W, H = '/Game/RiverArt/L_BridgeBankPorch', '/Game/RiverArt/Materials/', 1280, 720
LABEL = 'illustrative native same-view slice; simplified context; no original dense environment claimed'
out_dir = E.get('RIVER_CAPTURE_DIR', '')
name = E.get('RIVER_CAPTURE_NAME', 'river_native_sameview_illustrative.png')
target = os.path.join(out_dir, name)
if not out_dir or not os.path.isdir(out_dir): raise RuntimeError('RIVER_CAPTURE_DIR missing or not a directory')
if os.path.exists(target): raise RuntimeError('refusing to overwrite existing ' + target)
def asset(path, required=True):
    a = unreal.EditorAssetLibrary.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if a is None and required:
        raise RuntimeError('missing %s; available: %s' % (path, list(unreal.EditorAssetLibrary.list_assets(MATS))))
    return a
CUBE = asset('/Engine/BasicShapes/Cube')  # 100 cm cube, so scale == web metres
DARK, WET = asset(MATS + 'M_RF_TimberDark'), asset(MATS + 'M_RF_TimberDarkWet')
GRAVEL = asset(E.get('RIVER_MAT_GRAVEL', MATS + 'M_RF_GravelGrey'))
SLATE = asset(E.get('RIVER_MAT_SLATE', MATS + 'M_RF_SlateWet'))
WATER = asset(E.get('RIVER_MAT_WATER', MATS + 'M_RF_Water'), required=False)
world = unreal.EditorLoadingAndSavingUtils.load_map(LEVEL)
if world is None: raise RuntimeError('could not load ' + LEVEL)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
def ue(x, y, z): return V(100.0 * x, 100.0 * z, 100.0 * y)  # web [x,y,z] m -> UE [100x,100z,100y] cm
def box(label, c, d, mat):  # c = web centre, d = web dims [x,y,z]
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, ue(*c))
    a.set_actor_label(label); a.set_actor_scale3d(V(d[0], d[2], d[1]))
    a.static_mesh_component.set_static_mesh(CUBE); a.static_mesh_component.set_material(0, mat)
for i in range(40): box('REF_BRIDGE_Plank_%02d' % i, (-5.85 + i * .3, -.06, -4), (.27, .12, 2.4), WET)
for z in (-5, -4, -3): box('REF_BRIDGE_Joist_z%d' % z, (0, -.21, z), (12, .18, .14), DARK)
for z in (-5.14, -2.86): box('REF_BRIDGE_Curb_z%.2f' % z, (0, .04, z), (12, .08, .1), DARK)
WATER_Y, BANK_TOP, BED_Y = -.18, -.12, -.60  # water surface from brief; bank top / bed depth are assumptions
for s in (-1, 1): box('SIMPLIFIED_CONTEXT_Bank_%s' % ('W' if s < 0 else 'E'), (s * 15.4, BANK_TOP - .5, -4), (20, 1, 40), GRAVEL)
box('SIMPLIFIED_CONTEXT_Bed', (0, BED_Y - .25, -4), (10.8, .5, 40), SLATE)
if WATER: box('SIMPLIFIED_CONTEXT_Water', (0, WATER_Y - .01, -4), (10.8, .02, 40), WATER)
else: unreal.log_warning('SIMPLIFIED_CONTEXT: no water material found, water plane omitted (bed only)')
actors = eas.get_all_level_actors()
if not any(isinstance(a, unreal.DirectionalLight) for a in actors):  # daylight only if the level has no sun
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 2000), unreal.Rotator(roll=0, pitch=-50, yaw=35))
    sun.set_actor_label('SIMPLIFIED_CONTEXT_Sun'); sun.light_component.set_intensity(float(E.get('RIVER_SUN', '6')))
if not any(isinstance(a, unreal.SkyLight) for a in actors):
    cube = asset('/Engine/MapTemplates/Sky/DaylightAmbientCubemap', required=False)
    if cube:
        sky = eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 2500)); sky.set_actor_label('SIMPLIFIED_CONTEXT_Sky')
        sc = sky.light_component; sc.set_editor_property('source_type', unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property('cubemap', cube); sc.set_intensity(1.0); sc.recapture_sky()
fmt = getattr(unreal.TextureRenderTargetFormat, 'RTF_RGBA8_SRGB', None)
src = getattr(unreal.SceneCaptureSource, 'SCS_FINAL_COLOR_LDR', None)
if fmt is None or src is None: raise RuntimeError('RTF_RGBA8_SRGB / SCS_FINAL_COLOR_LDR enum not present in this build')
rt = unreal.RenderingLibrary.create_render_target2d(world, W, H, fmt)
if rt is None: raise RuntimeError('render target creation failed (null RHI? need -AllowCommandletRendering)')
vfov = float(E.get('RIVER_WEB_VFOV', '72'))  # three.js fov is vertical; UE FOVAngle is horizontal
hfov = float(E.get('RIVER_UE_HFOV', '0')) or math.degrees(2 * math.atan(math.tan(math.radians(vfov) / 2) * W / H))
eye, look = ue(-4.5, 1.5, -7), ue(0, 0, -4)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, eye, unreal.MathLibrary.find_look_at_rotation(eye, look))
cap.set_actor_label('RIVER_QA_SameViewCapture'); cc = cap.capture_component2d
for k, v in (('texture_target', rt), ('capture_source', src), ('fov_angle', hfov), ('capture_every_frame', False),
             ('capture_on_movement', False), ('always_persist_rendering_state', True), ('post_process_blend_weight', 1.0)):
    cc.set_editor_property(k, v)
pp = cc.get_editor_property('post_process_settings')  # fixed exposure: a single capture cannot adapt
for k, v in (('override_auto_exposure_method', True), ('auto_exposure_method', unreal.AutoExposureMethod.AEM_MANUAL),
             ('override_auto_exposure_apply_physical_camera_exposure', True), ('auto_exposure_apply_physical_camera_exposure', False),
             ('override_auto_exposure_bias', True), ('auto_exposure_bias', float(E.get('RIVER_EXPOSURE_BIAS', '0')))):
    pp.set_editor_property(k, v)
cc.set_editor_property('post_process_settings', pp)
for _ in range(int(E.get('RIVER_WARMUP', '8'))):  # warm-up: pixel readback flushes the render thread each pass
    cc.capture_scene(); unreal.RenderingLibrary.read_render_target_pixel(world, rt, 0, 0)
cc.capture_scene()
px = {(c.r, c.g, c.b) for c in (unreal.RenderingLibrary.read_render_target_pixel(world, rt, x, y)
                                for x in range(40, W, 150) for y in range(40, H, 150))}
if len(px) < 6: raise RuntimeError('capture is flat/blank (%d distinct samples); not exporting' % len(px))
if os.path.exists(target): raise RuntimeError('target appeared during run; refusing to overwrite ' + target)
unreal.RenderingLibrary.export_render_target(world, rt, out_dir, name)
with open(target, 'rb') as f: head = f.read(24)
if head[:8] != b'\x89PNG\r\n\x1a\n' or struct.unpack('>II', head[16:24]) != (W, H) or os.path.getsize(target) < 4096:
    raise RuntimeError('exported file is not a valid %dx%d PNG: %s' % (W, H, target))
unreal.log('RIVER_NATIVE_CAPTURE label="%s" vfov=%.2f hfov=%.2f eye=%s look=%s water_plane=%s file=%s'
           % (LABEL, vfov, hfov, eye, look, bool(WATER), target))
print('RIVER_NATIVE_CAPTURE_OK')  # level intentionally left unsaved; do not save on exit
