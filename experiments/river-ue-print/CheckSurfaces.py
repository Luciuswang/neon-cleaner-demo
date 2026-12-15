"""Non-rendering UE editor audit, run separately from the GPU and gameplay checks."""
from pathlib import Path
from collections import Counter
import json
import re
import unreal as u

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
E,G=u.EditorAssetLibrary,u.MaterialEditingLibrary
pairs=dict(re.findall(r'TEXT\("([^"]+)"\),TEXT\("([^"]+)"\)',(root/'Source/RiverCombat/RiverSurfacePairs.inl').read_text()))
assert len(pairs)==101 and len(set(pairs.values()))==101
def master(obj):
    while isinstance(obj,u.MaterialInstance):
        obj=obj.get_editor_property('parent')
    return obj

def node(m,p):
    return G.get_material_property_input_node(m,getattr(u.MaterialProperty,'MP_'+p))

kinds=Counter()
controls=Counter()
for original,dest in pairs.items():
    old=E.load_asset(original)
    instance=E.load_asset(dest)
    src=master(old)
    m=master(instance)
    assert isinstance(instance,u.MaterialInstanceConstant)
    assert src!=m and m.get_editor_property('material_domain')==u.MaterialDomain.MD_SURFACE
    assert m.get_editor_property('shading_model')==src.get_editor_property('shading_model')
    assert instance.get_blend_mode()==old.get_blend_mode()
    for port in ('NORMAL','WORLD_POSITION_OFFSET','OPACITY','OPACITY_MASK'):
        a,b=node(src,port),node(m,port)
        assert (a.get_name() if a else '')==(b.get_name() if b else ''),(port,dest)
    family=dest.split('/')[4]
    ink=node(m,'EMISSIVE_COLOR' if family=='Sky' else 'BASE_COLOR')
    assert isinstance(ink,u.MaterialExpressionCustom) and ink.get_editor_property('description')=='Print | '+family
    keys={str(k) for k in G.get_scalar_parameter_names(m)}
    assert {'Print_Steps','Print_Chroma','Print_Mix'}<=keys
    assert 'Print_Tint' in map(str,G.get_vector_parameter_names(m))
    for k in keys:
        if k.startswith('Print_'): controls[k]+=1
    kinds[family]+=1

assert u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/RiverStudies/L_RiverVillage_Print')
actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
used=Counter()
for a in actors:
    for c in a.get_components_by_class(u.MeshComponent):
        for m in c.get_materials():
            if m:used[m.get_path_name()]+=1
assert set(used)=={v for k,v in pairs.items() if not k.startswith(('/Game/LocalRoster/','/Game/Weapons/'))}
assert len(actors)==1208 and sum(used.values())==1403
assert not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
summary=dict(materials=len(pairs),families=kinds,controls=controls,scene_slots=sum(used.values()),actors=len(actors))
(root/'Saved/PrintAudit.json').write_text(json.dumps(summary,indent=2))
u.log("SURFACE AUDIT OK "+str(summary))
