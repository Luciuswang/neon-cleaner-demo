"""Single writer for the riverbank surface-art pass; never rebuild the creek here."""
import os,json
from pathlib import Path
from datetime import datetime,timezone
import unreal as u
def load(n):
    p=Path(__file__).parent/(n+'.py');scope={'__file__':str(p),'__name__':n}
    exec(compile(p.read_bytes(),str(p),'exec'),scope);return scope
def install(qa=None,stage='rebuild'):
    w=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    assert w.get_path_name().split('.')[0]=='/Game/RiverNative/L_RiverVillage'
    data={'stage':stage}
    for key in (('bank_masonry',) if stage==17 else ('bank_masonry','ruin_masonry','palm_bark','wall_pockets')):
        data[key]=load(key)['run']()
    if stage=='rebuild' or stage>=19:
        data['sky']=load('rf_cumulus_sky')['run']()
        assert data['sky']['ok'],data['sky']
        data['backdrop']=load('daylight_backdrop')['run']()
        data['bananaLeafSlots']=load('banana_lamina')['run']()
        data['sunbankGeology']=load('sunbank_geology')['run']()
        if stage=='rebuild':
            # Gravel/hills must bind the original rock before stream-only replacement.
            data['streamstone']=load('fractured_streamstone')['apply']()
        data['referenceCamera']=load('detail_views')['bookmark']()
        scene={a.get_actor_label():a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()}
        for label,mat in [('RB_IncisedValley',load('river_bend_pass')['ground_material']()),
                          ('RB_ContinuousCurrent',load('riparian_banks')['_material']())]:
            c,=scene[label].get_components_by_class(u.ProceduralMeshComponent)
            c.modify();c.set_material(0,mat)
    if qa:
        name=datetime.now(timezone.utc).strftime('surface-install-%Y%m%d-%H%M%S-%f.json')
        (Path(qa)/name).write_text(json.dumps(data,indent=2,default=str),encoding='utf-8')
    return data
