"""Same-editor correction; only runs in the separate native world."""
from pathlib import Path
import sys, os, types, unreal as U
here=Path(__file__).parent; qa=Path(os.environ['NATIVE_RIVER_QA'])
world=U.get_editor_subsystem(U.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().split('.')[0]=='/Game/RiverNative/L_RiverVillage'
def module(name):
    p=here/(name+'.py'); scope={'__name__':name,'__file__':str(p)}
    exec(compile(p.read_bytes(),str(p),'exec'),scope);return scope
ticket=(qa/f'review-pass-{PASS_INDEX}.flag').read_text(encoding='utf-8-sig').strip()
stone_review=ticket in ('stone:preflight','stone:apply','stone:preview','stone:capture','stone:probe')
if stone_review:
    # A wrapper-launched editor may still have the old 1..24 callback attached.
    # Only arm the extension when explicitly bootstrapping that existing session.
    active_queue=sys.modules.get('native_review_queue')
    if (PASS_INDEX<25 and ticket=='stone:preflight' and active_queue and
            not getattr(active_queue,'STONE_TICKETS',False) and not getattr(active_queue,'_extended',False)):
        module('native_review_queue')['arm'](25)
        active_queue._extended=True
    module('stone_revision')['run'](qa,PASS_INDEX,ticket.split(':')[1])
elif PASS_INDEX==15:
    module('detail_views')['inventory'](qa)
elif PASS_INDEX in (21,23):
    p=here/'verify_saved_surfaces.py'
    exec(compile(p.read_bytes(),str(p),'exec'),{'__name__':'live_surface_probes','__file__':str(p),'LIVE_OUTPUT':str(qa/f'surface-live-{PASS_INDEX}.json')})
elif PASS_INDEX==24:
    assert module('detail_views')['bookmark'](True)=='RF_SunnyBankReference'
    assert U.get_editor_subsystem(U.LevelEditorSubsystem).save_current_level()
elif PASS_INDEX>=16:
    if PASS_INDEX>=17:
        module('village_surface_detail')['install'](qa,PASS_INDEX)
        module('creek_probes')['record'](qa,PASS_INDEX)
elif PASS_INDEX==10:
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
if not stone_review and PASS_INDEX not in (10,11,15,21,23,24):
    if PASS_INDEX!=16:
        U.EditorAssetLibrary.save_directory('/Game/RiverNative',only_if_is_dirty=True,recursive=True)
        assert U.get_editor_subsystem(U.LevelEditorSubsystem).save_current_level()
    mod=types.ModuleType('native_village_evidence_'+str(PASS_INDEX))
    p=here/'capture_village.py';mod.__file__=str(p);mod.EVIDENCE_DIR=str(qa/f'pass{PASS_INDEX}')
    mod.REFERENCE_REVIEW=PASS_INDEX>=5
    mod.CREEK_REVIEW=PASS_INDEX>=11
    if PASS_INDEX>=16:
        mod.DETAIL_VIEWS=module('detail_views')['views'](qa)
        if PASS_INDEX>=19:mod.DETAIL_VIEWS['breach']=((1120,470,366),(1658,-96,191),65)
        if PASS_INDEX>=19:mod.DETAIL_VIEWS['reference']=((-742,1250,232),(26,-1820,120),83)
        if PASS_INDEX>=20:mod.DETAIL_VIEWS['reference']=module('detail_views')['REFERENCE']
    sys.modules[mod.__name__]=mod
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),mod.__dict__)
