"""Cold-read the saved surface art, grass, independent collisions and protected-layout digest."""
import json,os
from pathlib import Path
import unreal as u
root=Path(__file__).parent
level='/Game/RiverNative/L_RiverVillage'
live=bool(globals().get('LIVE_OUTPUT'))
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world() if live else u.EditorLoadingAndSavingUtils.load_map(level)
assert world and world.get_path_name().split('.')[0]==level
def module(n):
    p=root/(n+'.py');s={'__name__':n,'__file__':str(p)};exec(compile(p.read_bytes(),str(p),'exec'),s);return s
actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
probe=module('creek_probes')
layout=json.loads(Path(os.environ['RIVER_LAYOUT']).read_text(encoding='utf-8-sig'))
snap=probe['snapshot']()
assert snap['transformCollisionDigest']=='6b0b1e0ae23ac9ac8cd9f9df8f07ac1727edc687417aaf61bc3784bd25b6ee21'
old=[a for a in actors if a.get_actor_label().startswith('Fieldstone_')]
skins=[a for a in actors if a.actor_has_tag('RF_FittedBankWalls')]
assert len(skins)==10 and len(old)>100
for a in old:
    c=a.static_mesh_component
    assert not c.is_visible() and c.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION
for a in skins:
    c=a.static_mesh_component
    assert c.static_mesh and c.is_visible() and c.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION
    split=c.static_mesh.get_name().startswith('FittedStoneSplit')
    assert c.get_material(0).get_name()==('M_SplitFieldstoneDamp' if split else 'M_FittedBankLimestone')
hits={};centreHits={}
for w in layout['bankScreens']:
    px,py=w['x']*100,w['z']*100
    count=0
    for off in [-90,0,90]:
        near=[a.static_mesh_component for a in old if abs(a.get_actor_location().x-px)<50 and abs(a.get_actor_location().y-py-off)<110]
        if any(c.line_trace_component(u.Vector(px-135,py+off,96),u.Vector(px+135,py+off,96),complex_query,False,False) for c in near for complex_query in (False,True)):count+=1
    hits[w['id']]=count
    pieces=[a for a in old if abs(a.get_actor_location().x-px)<55 and abs(a.get_actor_location().y-py)<w['d']*50]
    centreHits[w['id']]=sum(bool(any(a.static_mesh_component.line_trace_component(c-u.Vector(145,0,0),c+u.Vector(145,0,0),complex_query,False,False)
        for complex_query in (False,True))) for a in pieces for c in [a.get_actor_bounds(False)[0]])
terrain=next(a for a in actors if a.get_actor_label()=='RB_IncisedValley').get_components_by_class(u.ProceduralMeshComponent)
ruin=module('ruin_masonry')
core=ruin['plan'](layout)['core']
bylabel={a.get_actor_label():a for a in actors}
sun=bylabel['RF_Sun'].light_component
skymat=bylabel['RF_DaylightCloudBackdrop'].static_mesh_component.get_material(0).get_name()
assert skymat=='M_RiverScatteredClouds'
def geology(prefix):
    return sum(c.get_instance_count() for a in actors if a.get_actor_label().startswith(prefix) for c in a.get_components_by_class(u.InstancedStaticMeshComponent))
grit,crags=geology('RN_SandyBankGravel'),geology('RN_KarstShoulders')
assert grit>0 and crags>0
mats={}
for label,*rest in core:
    name=bylabel[label].static_mesh_component.get_material(0).get_name();assert 'Ruin' in name,name
    mats[name]=1+mats.get(name,0)
stems={};pockets=0
for a in actors:
    for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
        if a.actor_has_tag('RF_WallPocketFerns'):pockets+=c.get_instance_count()
        if not c.static_mesh or c.static_mesh.get_name()!='VillagePalm':continue
        idx=next(i for i,x in enumerate(c.get_material_slot_names()) if 'bark' in str(x).lower())
        n=c.get_material(idx).get_name();assert 'Bark' in n and 'Palm' in n
        assert all(c.get_material(j)==c.static_mesh.get_material(j) for j in range(c.get_num_materials()) if j!=idx)
        stems[n]=stems.get(n,0)+c.get_instance_count()
assert sum(stems.values())>=72 and pockets>0
ford_error=None
try:ford_hits=probe['trace_fords'](terrain)
except RuntimeError as exc:ford_hits=[];ford_error=str(exc)
report={'level':level,'mode':'live editor' if live else 'independent engine reload, no save, not gameplay/performance sign-off',
        'protected':snap['protectedActorCount'],'protectedDigest':snap['transformCollisionDigest'],'newStaticWalls':len(skins),
        'hiddenOriginalColliders':len(old),'collisionHitsAt3OffsetsPerBankScreen':hits,
        'pieceCentresHit':centreHits,'actualFordTraces':ford_hits,'fordError':ford_error,'ruinUnderlyingFaces':mats,'palmStemBindings':stems,'wallPocketFerns':pockets}
report['collisionProbesPassed']=all(v==3 for v in hits.values()) and len(ford_hits)==14
report.update(sunLux=sun.get_editor_property('intensity'),skyMaterial=skymat,gravelInstances=grit,rockyHillsideInstances=crags)
target=globals().get('LIVE_OUTPUT') or os.environ['RIVER_SURFACE_READBACK']
with Path(target).open('x',encoding='utf8') as f:json.dump(report,f,indent=2)
u.log('RIVER_SURFACE_READBACK_WRITTEN '+str(report['collisionProbesPassed']))
