"""Cold author/read a sibling level from its disk baseline. Never save the source level."""
import json,os
from pathlib import Path
import unreal as u
src='/Game/RiverNative/L_RiverVillage';dst=src+'_Fieldstone'
report=Path(os.environ['RIVER_STONE_REPORT'])
r=json.loads(report.read_text());assert r['success'] and r['before']==r['after']
b,a=r['beforeAssets'],r['afterAssets']
labels=sorted(k for k in a if a[k]!=b[k]);assert len(labels)==4 and 'RB_FracturedOutcrops' in labels
verify=os.environ.get('RIVER_STONE_VERIFY')=='1'
repair=os.environ.get('RIVER_STONE_VERIFY')=='shell-profiles'
if os.environ.get('RIVER_STONE_VERIFY')=='anchors':
    world=u.EditorLoadingAndSavingUtils.load_map(dst);assert world
    probe=Path(__file__).with_name('creek_probes.py');scope={'__file__':str(probe)}
    exec(compile(probe.read_bytes(),str(probe),'exec'),scope)
    snap=scope['snapshot'](dst)
    evidence={key:snap[key] for key in r['before']}
    evidence['matchesBaseline']=all(snap[k]==v for k,v in r['before'].items())
    (report.parent/'sibling-anchors.json').write_text(json.dumps(evidence,indent=2))
    assert evidence['matchesBaseline'],evidence
    u.log('STONE_SIBLING_OK cold anchors')
    # Do not create or save anything in this independent read-only test.
    verify=True
if not verify and not repair:assert not u.EditorAssetLibrary.does_asset_exist(dst),'Refusing overwrite'
w=u.EditorLoadingAndSavingUtils.load_map(dst if verify or repair else src);assert w
actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
def check(ref):
    seen={}
    for h in actors:
        lab=h.get_actor_label()
        if lab not in ref:continue
        c,=[c for c in h.get_components_by_class(u.StaticMeshComponent) if c.static_mesh]
        record=dict(mesh=c.static_mesh.get_path_name(),material=c.get_material(0).get_name(),collision=str(c.get_collision_enabled()))
        assert record==ref[lab][0],(lab,record,ref[lab])
        assert lab not in seen
        seen[lab]=c
    assert set(seen)==set(ref)
    return seen
if repair:
    # Save As may reapply static-mesh default profiles. Pin the collision profile
    # of decorative stone skins in the new map, never the gameplay colliders.
    assert (report.parent/'sibling-save.json').is_file()
    for actor in actors:
        label=actor.get_actor_label()
        if label not in a:continue
        comp,=[c for c in actor.get_components_by_class(u.StaticMeshComponent) if c.static_mesh]
        expected=a[label][0]
        assert expected['collision']==str(u.CollisionEnabled.NO_COLLISION)
        assert comp.static_mesh.get_path_name()==expected['mesh'] and comp.get_material(0).get_name()==expected['material']
        comp.modify();comp.set_collision_profile_name('NoCollision');comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    check(a)
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
elif not verify:
    seen=check(b)
    for lab in labels:
        c=seen[lab];change=a[lab][0]
        mesh=u.load_asset(change['mesh']);mat=u.load_asset('/Game/RiverNative/Materials/'+change['material']);assert mesh and mat
        c.modify();c.set_static_mesh(mesh);c.set_material(0,mat)
    check(a)
    assert u.EditorLoadingAndSavingUtils.save_map(w,dst)
else:
    seen=check(a)
    assert isinstance(seen['RB_FracturedOutcrops'],u.InstancedStaticMeshComponent)
    assert seen['RB_FracturedOutcrops'].get_instance_count()==r['outcrops']['instances']
receipt=dict(sibling=dst,matchedBindings=len(a),changedLabels=labels,mode='cold verify' if verify else 'save sibling',sourceNotSaved=True)
if os.environ.get('RIVER_STONE_VERIFY')!='anchors':
    with (report.parent/('sibling-cold.json' if verify else 'sibling-shells.json' if repair else 'sibling-save.json')).open('x') as f:json.dump(receipt,f,indent=2)
u.log('STONE_SIBLING_OK '+json.dumps(receipt))
