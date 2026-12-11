"""Same-editor correction; only runs in the separate native world."""
from pathlib import Path
import sys, os, types, unreal as U
here=Path(__file__).parent; qa=Path(os.environ['NATIVE_RIVER_QA'])
world=U.get_editor_subsystem(U.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().split('.')[0]=='/Game/RiverNative/L_RiverVillage'
if PASS_INDEX>=5:
    p=here/'reference_village.py'
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
elif PASS_INDEX==1:
    p=here/'dress_village.py'
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
else:
    p=here/'polish_village.py'
    if p.is_file():
        exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p),'PASS_INDEX':PASS_INDEX})
U.EditorAssetLibrary.save_directory('/Game/RiverNative',only_if_is_dirty=True,recursive=True)
assert U.get_editor_subsystem(U.LevelEditorSubsystem).save_current_level()
mod=types.ModuleType('native_village_evidence_'+str(PASS_INDEX))
p=here/'capture_village.py';mod.__file__=str(p);mod.EVIDENCE_DIR=str(qa/f'pass{PASS_INDEX}')
mod.REFERENCE_REVIEW=PASS_INDEX>=5
sys.modules[mod.__name__]=mod
exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),mod.__dict__)
