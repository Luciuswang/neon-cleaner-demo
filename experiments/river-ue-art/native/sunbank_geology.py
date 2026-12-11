"""Terrain-rooted loose gravel and rock heads on the actual hill mesh surface."""
from pathlib import Path
import math,random
import unreal as u

def run():
    p=Path(__file__).with_name('meander_creek.py');d={'__name__':'geom','__file__':str(p)}
    exec(compile(p.read_bytes(),str(p),'exec'),d)
    a=u.get_editor_subsystem(u.EditorActorSubsystem);old=list(a.get_all_level_actors())
    stone=next(c.static_mesh for h in old if h.get_actor_label()=='RB_FracturedOutcrops' for c in h.get_components_by_class(u.InstancedStaticMeshComponent))
    sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    e=u.EditorAssetLibrary
    def pool(label,mat):
        h=a.spawn_actor_from_class(u.StaticMeshActor,u.Vector(),u.Rotator());h.set_actor_label(label);h.set_editor_property('tags',[u.Name('RF_SunbankStone')])
        h.set_folder_path('Village surfaces/Geology')
        handle=sub.k2_gather_subobject_data_for_instance(h)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=handle,new_class=u.InstancedStaticMeshComponent,blueprint_context=None))
        c,=h.get_components_by_class(u.InstancedStaticMeshComponent);c.set_static_mesh(stone)
        c.set_material(0,e.load_asset('/Game/RiverNative/Materials/'+mat));c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);return c
    grit=pool('RN_SandyBankGravel','M_ExposedRiverbed');rock=pool('RN_KarstShoulders','M_ExposedRiverbed')
    bb=stone.get_bounding_box();size=bb.max-bb.min;r=random.Random(2107)
    def put(c,x,y,z,w,b,h,yaw,pitch):
        c.add_instance(u.Transform(u.Vector(x,y,z),u.Rotator(yaw=yaw,pitch=pitch,roll=r.uniform(-11,11)),
            u.Vector(w/size.x,b/size.y,h/size.z)),True)
    for side in (-1,1):
        for k in range(72):
            y0=r.uniform(-3400,3000);setback=r.uniform(16,164)
            for j in range(r.randint(7,23)):
                y=y0+r.gauss(0,31);along=max(3,setback+r.gauss(0,26))
                x=d['edges'](y)[int(side>0)]+side*along
                if abs(x)>870 or min(abs(y-y1) for y1 in (-400,-2300,1500))<135:continue
                z=d['height_at'](x,y);s=r.uniform(3.5,15.5)
                put(grit,x,y,z+s*.036,s,s*r.uniform(.57,.94),s*r.uniform(.28,.45),r.uniform(-180,180),r.uniform(-9,9))
    for h in old:
        if 'Ridge' not in h.get_actor_label() or not h.get_actor_label().startswith('RVDeco_'):continue
        for c in h.get_components_by_class(u.InstancedStaticMeshComponent):
            if not c.static_mesh or c.static_mesh.get_name()!='KarstRidge':continue
            vertices,*_=u.ProceduralMeshLibrary.get_section_from_static_mesh(c.static_mesh,0,0)
            top=c.static_mesh.get_bounding_box().max.z
            surf=[v for v in vertices if v.z>top*.19]
            for i in range(c.get_instance_count()):
                tr=c.get_instance_transform(i,True)
                for k in range(7):
                    anchor=r.choice(surf);cluster=[v for v in surf if (v-anchor).length_squared()<235]
                    for j in range(r.randint(2,5)):
                        wp=tr.transform_location(r.choice(cluster));w=r.uniform(260,610)
                        put(rock,wp.x,wp.y,wp.z-57,w,w*r.uniform(.58,.93),w*r.uniform(.51,.83),r.uniform(-20,24),r.uniform(-14,18))
    for h in old:
        if h.actor_has_tag('RF_SunbankStone'):a.destroy_actor(h)
    return {'bankPebbles':grit.get_instance_count(),'hillOutcrops':rock.get_instance_count()}
