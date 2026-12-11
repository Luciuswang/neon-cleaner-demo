"""Same-editor correction; only runs in the separate native world."""
from pathlib import Path
import sys, os, types, unreal as U
here=Path(__file__).parent; qa=Path(os.environ['NATIVE_RIVER_QA'])
world=U.get_editor_subsystem(U.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().split('.')[0]=='/Game/RiverNative/L_RiverVillage'
if PASS_INDEX==10:
    scope={'__name__':'creek_probes'}
    p=here/'creek_probes.py'
    exec(compile(p.read_bytes(),str(p),'exec'),scope)
    scope['record'](qa,'before')
    # Read-only preflight; avoid touching the live world or its current viewport.
elif PASS_INDEX==11:
    # Stage the two independent static pieces before re-cutting the terrain.
    # The following integration saves these plus the complete creek, together.
    for filename in ('creek_lighting.py','upper_gallery.py'):
        p=here/filename
        exec(compile(p.read_bytes(),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
elif PASS_INDEX>=12:
    p=here/'river_bend_pass.py'
    exec(compile(p.read_bytes(),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
    p=here/'creek_probes.py'; scope={'__name__':'creek_probes'}
    exec(compile(p.read_bytes(),str(p),'exec'),scope)
    scope['record'](qa,PASS_INDEX)
elif PASS_INDEX>=5:
    p=here/'reference_village.py'
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
elif PASS_INDEX==1:
    p=here/'dress_village.py'
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
else:
    p=here/'polish_village.py'
    if p.is_file():
        exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p),'PASS_INDEX':PASS_INDEX})
if PASS_INDEX not in (10,11):
    U.EditorAssetLibrary.save_directory('/Game/RiverNative',only_if_is_dirty=True,recursive=True)
    assert U.get_editor_subsystem(U.LevelEditorSubsystem).save_current_level()
    mod=types.ModuleType('native_village_evidence_'+str(PASS_INDEX))
    p=here/'capture_village.py';mod.__file__=str(p);mod.EVIDENCE_DIR=str(qa/f'pass{PASS_INDEX}')
    mod.REFERENCE_REVIEW=PASS_INDEX>=5
    mod.CREEK_REVIEW=PASS_INDEX>=11
    sys.modules[mod.__name__]=mod
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),mod.__dict__)
