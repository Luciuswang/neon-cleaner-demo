# river_native_capture.py - native editor offscreen capture of L_RiverVillage (no desktop screenshots/input).
# Wrapper launch sequence (interactive editor, NOT -run=pythonscript; no -unattended; wrapper never kills it):
#   1. $env:NATIVE_RIVER_QA = "<new or empty evidence dir>"   (optional NATIVE_RIVER_CAM2="x,y,z,pitch,yaw,roll")
#   2. Start-Process UnrealEditor.exe '"<proj>.uproject" /Game/RiverNative/L_RiverVillage
#        -ExecCmds="py <abs path>/river_native_capture.py" -log -nosplash'   (do not -Wait, do not focus/click)
#   3. Poll Saved/Logs/*.log for RIVER_NATIVE_FRAMES_READY or RIVER_NATIVE_ABORT; editor stays open for the owner.
# ExecCmds may run before the map is ready, so all work happens in a slate post-tick state machine.
import os, time, datetime, unreal

MAP, HERO = "/Game/RiverNative/L_RiverVillage", "RF_HeroCamera"
W, H, WARM_TICKS, WARM_SEC, FRAMES, WORLD_TIMEOUT = 1600, 900, 120, 8.0, 40, 180.0
OUT = globals().get("EVIDENCE_DIR") or os.environ.get("NATIVE_RIVER_QA", "")
NAMES = {"hero": "river_native_hero.png", "oblique": "river_native_oblique.png"}
if globals().get('CREEK_REVIEW'):
    NAMES['bridge'] = 'river_native_bridge_eye.png'
    NAMES['oblique'] = 'river_native_gallery_bank.png'
if globals().get('DETAIL_VIEWS'):
    NAMES={k:'detail_'+k+'.png' for k in DETAIL_VIEWS}
S = {"phase": "wait", "ticks": 0, "t0": time.time(), "ready_t": None, "frames": 0, "caps": {}, "handle": None}
unreal._river_native_qa = S  # keep Python/UObject refs alive beyond this script's scope

def log(m): unreal.log("[RIVER_NATIVE] " + m)
def utc(): return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def sub(c): return unreal.get_editor_subsystem(c)
def attempt(label, fn):
    try: return fn()
    except Exception as e: unreal.log_warning("[RIVER_NATIVE] optional step '%s' unavailable: %s" % (label, e))
def finish(msg, warn=False):
    (unreal.log_warning if warn else unreal.log)("[RIVER_NATIVE] " + msg)
    if S["handle"] is not None: unreal.unregister_slate_post_tick_callback(S["handle"]); S["handle"] = None
    S["phase"] = "done"
def set_view(loc, rot):
    for c in (unreal.LevelEditorSubsystem, unreal.UnrealEditorSubsystem):
        try: sub(c).set_level_viewport_camera_info(loc, rot); return log("viewport camera set via " + c.__name__)
        except Exception: pass
    unreal.log_warning("[RIVER_NATIVE] set_level_viewport_camera_info unavailable")
def world_ok():
    w = sub(unreal.UnrealEditorSubsystem).get_editor_world()
    return w if (w and w.get_path_name().split(".")[0] == MAP) else None
def cam2(loc, rot):  # oblique: downstream + far bank + raised, looking back at the left-bank village roofs
    env = os.environ.get("NATIVE_RIVER_CAM2")
    if env:
        v = [float(x) for x in env.split(",")]
        return unreal.Vector(v[0], v[1], v[2]), unreal.Rotator(pitch=v[3], yaw=v[4], roll=v[5])
    f, r = unreal.MathLibrary.get_forward_vector(rot), unreal.MathLibrary.get_right_vector(rot)
    pos = unreal.Vector(-1190,1830,183)
    return pos, unreal.MathLibrary.find_look_at_rotation(pos, unreal.Vector(-2470,890,204))
def spawn(world, key, loc, rot, fov):
    rt = unreal.RenderingLibrary.create_render_target2d(world, W, H, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    a = sub(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.SceneCapture2D, loc, rot, True)  # transient
    attempt("label", lambda: a.set_actor_label("QA_TransientCapture_" + key))
    c = a.capture_component2d
    c.set_editor_property("texture_target", rt)
    c.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    c.set_editor_property("fov_angle", fov)
    for x in sub(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(x,unreal.CameraActor):attempt('exclude camera proxy',lambda x=x:c.hide_actor_components(x))
    pp=c.get_editor_property('post_process_settings')
    attempt('native GI',lambda:pp.set_editor_property('dynamic_global_illumination_method',unreal.DynamicGlobalIlluminationMethod.LUMEN))
    attempt('native GI override',lambda:pp.set_editor_property('override_dynamic_global_illumination_method',True))
    attempt('native reflection',lambda:pp.set_editor_property('reflection_method',unreal.ReflectionMethod.LUMEN))
    attempt('native reflection override',lambda:pp.set_editor_property('override_reflection_method',True))
    c.set_editor_property('post_process_settings',pp);c.set_editor_property('post_process_blend_weight',1.)
    c.set_editor_property("capture_every_frame", False)  # driven by explicit capture_scene(): works unfocused/non-realtime
    c.set_editor_property("capture_on_movement", False)
    attempt("persist state", lambda: c.set_editor_property("always_persist_rendering_state", True))
    attempt("TAA show flag", lambda: c.set_editor_property("show_flag_settings",
            [unreal.EngineShowFlagsSetting(show_flag_name="TemporalAA", enabled=True)]))
    S["caps"][key] = (a, c, rt)
    log("capture %s loc=%s rot=%s fov=%.2f" % (key, loc, rot, fov))
def tick(dt):
    try:
        S["ticks"] += 1
        if S["phase"] == "wait":
            w = world_ok()
            loading = attempt("asset registry", lambda: unreal.AssetRegistryHelpers.get_asset_registry().is_loading_assets())
            if not w or loading:
                if time.time() - S["t0"] > WORLD_TIMEOUT:
                    cur = sub(unreal.UnrealEditorSubsystem).get_editor_world()
                    finish("RIVER_NATIVE_ABORT wrong/unready world '%s' (expected %s); nothing spawned or modified"
                           % (cur.get_path_name() if cur else None, MAP), True)
                return
            S.update(phase="warm", ticks=0, ready_t=time.time()); log("world ready %s utc=%s" % (MAP, utc()))
        elif S["phase"] == "warm":
            if S["ticks"] < WARM_TICKS or time.time() - S["ready_t"] < WARM_SEC: return
            w = world_ok()
            hero = next((a for a in sub(unreal.EditorActorSubsystem).get_all_level_actors()
                         if a.get_actor_label() == HERO), None)
            if not w or not hero: return finish("RIVER_NATIVE_ABORT world changed or %s not found" % HERO, True)
            if globals().get('DETAIL_VIEWS'):
                for key,(xyz,aim,fov) in DETAIL_VIEWS.items():
                    loc=unreal.Vector(*xyz)
                    spawn(w,key,loc,unreal.MathLibrary.find_look_at_rotation(loc,unreal.Vector(*aim)),fov)
                S["phase"]="capture";return
            loc, rot = hero.get_actor_location(), hero.get_actor_rotation()
            if os.environ.get('RIVER_REFERENCE_PASS')=='1' or globals().get('REFERENCE_REVIEW'):
                loc=unreal.Vector(-780,850,750)
                rot=unreal.MathLibrary.find_look_at_rotation(loc,unreal.Vector(130,-1780,145))
            elif globals().get('EVIDENCE_DIR'):
                loc=unreal.Vector(-960,-520,177)
                rot=unreal.MathLibrary.find_look_at_rotation(loc,unreal.Vector(1440,-95,152))
            cc = getattr(hero, "camera_component", None)
            fov = float(cc.get_editor_property("field_of_view")) if cc else 90.0
            if not cc: unreal.log_warning("[RIVER_NATIVE] %s is not a camera actor; using FOV 90" % HERO)
            S["hero"] = (loc, rot); set_view(loc, rot)
            spawn(w, "hero", loc, rot, fov)
            l2, r2 = cam2(loc, rot)
            if 'bridge' in NAMES:
                l2=unreal.Vector(535,310,350)
                r2=unreal.MathLibrary.find_look_at_rotation(l2,unreal.Vector(-670,-2110,240))
                eye=unreal.Vector(-230,-400,169)
                forward=unreal.MathLibrary.find_look_at_rotation(eye,unreal.Vector(-85,-2020,82))
                spawn(w,'bridge',eye,forward,78.)
            spawn(w, "oblique", l2, r2, fov)
            S["phase"] = "capture"
        elif S["phase"] == "capture":
            w = world_ok()
            if not w: return cleanup("RIVER_NATIVE_ABORT world changed during capture")
            for a, c, rt in S["caps"].values(): c.capture_scene()  # real rendered frames, TAA history accumulates
            S["frames"] += 1
            if S["frames"] < FRAMES: return
            saved = []
            for key, (a, c, rt) in S["caps"].items():
                p = os.path.join(OUT, NAMES[key])
                if os.path.exists(p): return cleanup("RIVER_NATIVE_ABORT refuse overwrite " + p)
                unreal.RenderingLibrary.export_render_target(w, rt, OUT, NAMES[key])
                if not os.path.isfile(p): return cleanup("RIVER_NATIVE_ABORT export produced no file " + p)
                saved.append("%s(%d bytes)" % (NAMES[key], os.path.getsize(p)))
            cleanup(None)
            finish("RIVER_NATIVE_FRAMES_READY dir=%s files=%s size=%dx%d frames=%d utc=%s map=%s (editor left open)"
                   % (OUT, ", ".join(saved), W, H, S["frames"], utc(), MAP))
    except Exception as e:
        cleanup("RIVER_NATIVE_ABORT exception: %r" % (e,))
def cleanup(abort_msg):
    for a, c, rt in S["caps"].values(): attempt("destroy capture", lambda a=a: sub(unreal.EditorActorSubsystem).destroy_actor(a))
    S["caps"] = {}
    if "hero" in S: set_view(*S["hero"])
    log("capture actors removed; map NOT saved (transient spawn may still flag it dirty - do not save on prompt)")
    if abort_msg: finish(abort_msg, True)

# Preflight: refuse a missing output dir or any existing output before touching the editor.
if not OUT: unreal.log_error("[RIVER_NATIVE] RIVER_NATIVE_ABORT env NATIVE_RIVER_QA not set")
elif any(os.path.exists(os.path.join(OUT, n)) for n in NAMES.values()):
    unreal.log_error("[RIVER_NATIVE] RIVER_NATIVE_ABORT refuse overwrite in " + OUT)
else:
    os.makedirs(OUT, exist_ok=True)
    S["handle"] = unreal.register_slate_post_tick_callback(tick)
    log("registered post-tick capture utc=%s out=%s" % (utc(), OUT))
