"""Entry point for an actual interactive editor. Never drive OS focus or close the editor."""
import os, sys, time, traceback
from pathlib import Path
import unreal as U

root = Path(U.Paths.convert_relative_path_to_full(U.Paths.project_dir())) / 'native'
qa = Path(os.environ['NATIVE_RIVER_QA'])
target = '/Game/RiverNative/L_RiverVillage'
sub = U.get_editor_subsystem(U.UnrealEditorSubsystem)
level = U.get_editor_subsystem(U.LevelEditorSubsystem)
began = time.monotonic()
def work(delta):
    global handle
    if time.monotonic()-began < 5 or not (qa/'ready.flag').exists(): return
    U.unregister_slate_post_tick_callback(handle)
    try:
        if not U.EditorAssetLibrary.does_asset_exist(target):
            p=root/'build_village.py'
            exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
        if sub.get_editor_world().get_path_name().split('.')[0] != target:
            if not level.load_level(target): raise RuntimeError('Native village not loaded')
        U.log('RIVER_NATIVE_WORLD_OPEN '+sub.get_editor_world().get_path_name())
        sys.path.insert(0,str(root))
        import native_review_queue
        native_review_queue.arm()
        if os.environ.get('RIVER_REFERENCE_PASS')=='1':
            # On a saved bend level the two outer terrain slabs have already
            # been trimmed. Don't rerun the legacy straight-bank grove sampler.
            scene=U.get_editor_subsystem(U.EditorActorSubsystem).get_all_level_actors()
            bent=any(a.actor_has_tag('RF_CreekBendIntegrated') for a in scene)
            p=root/('river_bend_pass.py' if bent else 'reference_village.py')
            exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
        p=root/'capture_village.py'
        # Keep scene capture callbacks/objects alive in a real Python module.
        import types
        mod=types.ModuleType('native_river_capture')
        sys.modules[mod.__name__]=mod
        mod.__file__=str(p)
        mod.CREEK_REVIEW=os.environ.get('RIVER_REFERENCE_PASS')=='1'
        exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),mod.__dict__)
    except Exception:
        detail=traceback.format_exc()
        U.log_error(detail)
        (qa/'build-error.txt').write_text(detail,encoding='utf-8')
handle=U.register_slate_post_tick_callback(work)
U.log('RIVER_NATIVE_EDITOR_BOOT waiting for local validated build inputs')
