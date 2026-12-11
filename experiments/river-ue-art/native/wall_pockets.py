"""Sparse scanned fern colonies rooted in selected wall footings or cool joints."""
import json,math,os,random
from pathlib import Path
import unreal as u
def run():
    a=u.get_editor_subsystem(u.EditorActorSubsystem);old=list(a.get_all_level_actors())
    sources=[c for h in old if h.actor_has_tag('RF_ScannedCreekFerns') for c in h.get_components_by_class(u.InstancedStaticMeshComponent)]
    assert sources
    layout=json.loads(Path(os.environ['RIVER_LAYOUT']).read_text(encoding='utf-8-sig'))
    sub=u.get_engine_subsystem(u.SubobjectDataSubsystem);pools=[]
    for i,src in enumerate(sorted(sources,key=lambda s:s.static_mesh.get_name())):
        h=a.spawn_actor_from_class(u.StaticMeshActor,u.Vector(),u.Rotator())
        h.set_actor_label('RN_WallPocketFern_%d'%i);h.set_editor_property('tags',[u.Name('RF_WallPocketFerns')])
        h.set_folder_path('Village surfaces/Wall pockets')
        handle=sub.k2_gather_subobject_data_for_instance(h)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=handle,new_class=u.InstancedStaticMeshComponent,blueprint_context=None))
        c,=h.get_components_by_class(u.InstancedStaticMeshComponent)
        c.set_static_mesh(src.static_mesh);c.set_material(0,src.get_material(0));c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        pools.append((c,src.static_mesh.get_bounding_box()))
    rng=random.Random(7211)
    for w in [*layout['bankScreens'],*[r for r in layout['walls'] if not r.get('houseId') and not r.get('profile')]]:
        x,y=w['x']*100,w['z']*100;dy=w['d']>w['w'];length=max(w['w'],w['d'])*100;depth=min(w['w'],w['d'])*100
        for j in range(3):
            centre=length*rng.uniform(-.41,.41);side=(-1 if x>0 else 1) if j!=2 else rng.choice((-1,1))
            for k in range(rng.randint(3,6)):
                along=centre+rng.gauss(0,17);perp=side*(depth*.5+rng.uniform(-3,7))
                ox,oy=(perp,along) if dy else (along,perp)
                rootz=rng.uniform(21,59) if j==1 else rng.uniform(1,9)
                c,bb=rng.choice(pools);scale=rng.uniform(11,29)/max(1,bb.max.z-bb.min.z)
                if j==1:scale*=.76
                yaw=rng.uniform(-180,180);ang=math.radians(yaw)
                cx=(bb.min.x+bb.max.x)*scale*.5;cy=(bb.min.y+bb.max.y)*scale*.5
                p=u.Vector(x+ox-cx*math.cos(ang)+cy*math.sin(ang),y+oy-cx*math.sin(ang)-cy*math.cos(ang),rootz-bb.min.z*scale-4)
                c.add_instance(u.Transform(p,u.Rotator(yaw=yaw),u.Vector(scale,scale,scale)),True)
    for h in old:
        if h.actor_has_tag('RF_WallPocketFerns'):a.destroy_actor(h)
    return sum(c.get_instance_count() for c,bb in pools)
