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
# --- REVIEW LIGHTING (in-memory only; replaces the old sun/sky block; nothing saved, no viewport/focus use) ---
actors = eas.get_all_level_actors()
MOVABLE = unreal.ComponentMobility.MOVABLE
def setp(obj, k, v):  # guarded property set: log instead of aborting if a name differs in this build
    try: obj.set_editor_property(k, v); return True
    except Exception as ex: unreal.log_warning('REVIEW_LIGHT: could not set %s=%s (%s)' % (k, v, ex)); return False
SUN_LUX = float(E.get('RIVER_SUN_LUX', '80000'))        # clear-day direct sun at ~50 deg elevation
SKY_LUX = SUN_LUX * float(E.get('RIVER_SKY_FRACTION', '0.2'))    # sky dome as a fraction of direct sun
FILL_LUX = SUN_LUX * float(E.get('RIVER_FILL_FRACTION', '0.25')) # sized to give context even with no skylight
suns = [a for a in actors if isinstance(a, unreal.DirectionalLight)]
if not suns:
    s = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 2000), unreal.Rotator(roll=0, pitch=-50, yaw=35))
    s.set_actor_label('SIMPLIFIED_CONTEXT_Sun'); s.light_component.set_intensity(5.0); suns = [s]
ref = float(suns[0].light_component.get_editor_property('intensity'))  # authored sun (5.0 in this level)
if ref <= 0: ref = 5.0
for s in suns:  # every sun: movable (static/unbuilt contributes nothing), physical lux, authored ratios kept
    lc = s.light_component; old = float(lc.get_editor_property('intensity')); rot = s.get_actor_rotation()
    lc.set_mobility(MOVABLE); lc.set_intensity(SUN_LUX * (old / ref if old > 0 else 1.0))
    if s.get_actor_forward_vector().z > -0.34:  # shallower than 20 deg below horizon: re-aim down, keep yaw
        s.set_actor_rotation(unreal.Rotator(roll=0, pitch=-50, yaw=rot.yaw), False)
    unreal.log('REVIEW_LIGHT sun=%s intensity %.2f -> %.0f lux, rot %s -> %s, movable'
               % (s.get_actor_label(), old, SUN_LUX * (old / ref if old > 0 else 1.0), rot, s.get_actor_rotation()))
skies = [a for a in actors if isinstance(a, unreal.SkyLight)]
if not skies:
    k = eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 2500)); k.set_actor_label('SIMPLIFIED_CONTEXT_Sky'); skies = [k]
cube_path = E.get('RIVER_SKY_CUBEMAP', '/Engine/MapTemplates/Sky/DaylightAmbientCubemap')
if not cube_path.startswith('/Engine/'): raise RuntimeError('RIVER_SKY_CUBEMAP must be an /Engine/ built-in: ' + cube_path)
cube = asset(cube_path, required=False)
for k in skies:
    sc = k.light_component; sc.set_mobility(MOVABLE)
    if cube:  # real-time sky capture is time-sliced over ticked frames and cannot converge in a commandlet
        setp(sc, 'real_time_capture', False)
        setp(sc, 'source_type', unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP); setp(sc, 'cubemap', cube)
        sc.set_intensity(SKY_LUX / math.pi)  # ASSUMPTION: cubemap mean luminance ~1 at intensity 1 (unverified)
        sc.recapture_sky()
        unreal.log('REVIEW_LIGHT sky=%s specified cubemap %s, ~%.0f lux' % (k.get_actor_label(), cube_path, SKY_LUX))
    else:
        unreal.log_warning('REVIEW_LIGHT: %s not found; skylight left as authored, fill light carries ambient' % cube_path)
QA_EYE, QA_LOOK = ue(-4.5, 1.5, -7), ue(0, 0, -4)  # must match eye/look in the capture section below
view = unreal.MathLibrary.find_look_at_rotation(QA_EYE, QA_LOOK)
fill = eas.spawn_actor_from_class(unreal.DirectionalLight, QA_EYE, unreal.Rotator(roll=0, pitch=-45, yaw=view.yaw))
fill.set_actor_label('RIVER_QA_CameraSideFill'); fc = fill.light_component  # camera yaw, 45 deg down, shadowless
fc.set_mobility(MOVABLE); fc.set_intensity(FILL_LUX); fc.set_cast_shadows(False)
setp(fc, 'atmosphere_sun_light', False)  # must not compete with the real sun for the sky atmosphere
# Exposure: the capture section uses manual exposure with scale 2^bias. Keep the sun-to-exposure ratio that
# native-01 had (authored sun at bias 0), so the sky keeps its look and only the ground lighting changes.
bias = math.log2(ref / SUN_LUX)
if 'RIVER_EXPOSURE_BIAS' in E:
    unreal.log_warning('REVIEW_LIGHT: RIVER_EXPOSURE_BIAS=%s set by caller; matched value for %.0f lux would be %.2f'
                       % (E['RIVER_EXPOSURE_BIAS'], SUN_LUX, bias))
else:
    E['RIVER_EXPOSURE_BIAS'] = '%.3f' % bias; unreal.log('REVIEW_LIGHT exposure bias set to %.2f' % bias)
# Async compilation: prime the same view with a throwaway capture so on-demand shader jobs get queued, then block.
# Waiting on texture streaming in a tickless commandlet may hang indefinitely.
finish = None
prt = unreal.RenderingLibrary.create_render_target2d(world, 64, 36, unreal.TextureRenderTargetFormat.RTF_RGBA8)
if prt is None: raise RuntimeError('priming render target creation failed (null RHI? need -AllowCommandletRendering)')
prime = eas.spawn_actor_from_class(unreal.SceneCapture2D, QA_EYE, view); pc = prime.capture_component2d
for k, v in (('texture_target', prt), ('capture_every_frame', False), ('capture_on_movement', False)): pc.set_editor_property(k, v)
for _ in range(3):
    pc.capture_scene(); unreal.RenderingLibrary.read_render_target_pixel(world, prt, 0, 0)  # readback flushes rendering
    if finish: finish()  # finishes shader compiles, flushes async loading, forces texture streaming
if not finish:
    E.setdefault('RIVER_WARMUP', '32')
    unreal.log_warning('REVIEW_LIGHT: AutomationLibrary.finish_loading_before_screenshot unavailable; warm-up raised to 32')
eas.destroy_actor(prime); unreal.RenderingLibrary.release_render_target2d(prt)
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
# The sky/horizon alone can pass a distinct-colour check. At bridge height the
# right-hand timber and left-hand bank must also be distinguishable horizontally.
foreground = []
for y in range(H // 2, H - 40, 48):
    row = [unreal.RenderingLibrary.read_render_target_pixel(world, rt, x, y) for x in range(100, W - 100, 90)]
    lum = sorted((.2126*c.r + .7152*c.g + .0722*c.b) for c in row)
    foreground.append(lum[-2] - lum[1])
if sum(v > 10 for v in foreground) < 2:
    raise RuntimeError('native capture rejected: no readable bridge/bank foreground; row contrasts %r' % foreground)
if os.path.exists(target): raise RuntimeError('target appeared during run; refusing to overwrite ' + target)
unreal.RenderingLibrary.export_render_target(world, rt, out_dir, name)
with open(target, 'rb') as f: head = f.read(24)
if head[:8] != b'\x89PNG\r\n\x1a\n' or struct.unpack('>II', head[16:24]) != (W, H) or os.path.getsize(target) < 4096:
    raise RuntimeError('exported file is not a valid %dx%d PNG: %s' % (W, H, target))
unreal.log('RIVER_NATIVE_CAPTURE label="%s" vfov=%.2f hfov=%.2f eye=%s look=%s water_plane=%s file=%s'
           % (LABEL, vfov, hfov, eye, look, bool(WATER), target))
print('RIVER_NATIVE_CAPTURE_OK')  # level intentionally left unsaved; do not save on exit
