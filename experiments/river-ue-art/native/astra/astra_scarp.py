"""Nonblocking undercut ledges on outer bends. Stop before each crossing."""
import math,random,unreal as u
from meander_creek import edges,height_at,WZ,CROSS
import concept_roots as cr
V=u.Vector;U=u.Vector2D

def apply():
    rnd=random.Random(223)
    aa=u.get_editor_subsystem(u.EditorActorSubsystem)
    sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    a=aa.spawn_actor_from_class(u.StaticMeshActor,V(),u.Rotator())
    a.set_actor_label('Astra_RootMats');a.set_actor_enable_collision(False);a.set_folder_path('River Astra/Alluvium')
    sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=sub.k2_gather_subobject_data_for_instance(a)[0],
                          new_class=u.ProceduralMeshComponent,blueprint_context=None))
    pm,=a.get_components_by_class(u.ProceduralMeshComponent)
    pm.set_collision_profile_name('NoCollision')
    pm.set_editor_property('can_ever_affect_navigation',False)
    mud=u.EditorAssetLibrary.load_asset('/Game/RiverNative/Materials/M_MudWet')
    wood=u.EditorAssetLibrary.load_asset('/Game/RiverAstra/Carpentry/M_LeafSheath')
    assert mud and wood
    rv,ru,rt,num=[],[],[],[0]
    scarps=[(-1,590,1130,36),(-1,39,330,18),(1,-1200,-692,24),
            (1,1920,2300,26),(-1,2460,2820,19),(1,-3050,-2600,19)]
    total=0
    for sec,(side,y0,y1,h) in enumerate(scarps):
        v,uv,t=[],[],[]
        rows=(y1-y0)//12
        for j in range(rows+1):
            f=j/rows;y=y0+f*(y1-y0)
            assert min(abs(y-c) for c in CROSS)>185
            l=edges(y)[side>0]
            height=(math.sin(f*math.pi)**.58)*h*(.81+.18*math.sin(y*.061)+.12*math.sin(y*.15))
            shoal=.5+.27*math.sin(y*.041+1.1)+.23*math.cos(y*.126)
            front=l-side*(4+29*shoal+7*math.sin(y*.018)+rnd.uniform(-3,3))
            cap=height_at(l+side*28,y)+height
            cross=[(l+side*87,height_at(l+side*87,y)-4),(l+side*38,cap-3),(front,cap),(front+side*5,cap-8),
                   (front+side*12,WZ-2),(l-side*32,WZ-15)]
            for i,(x,z) in enumerate(cross):
                v.append(V(x+rnd.uniform(-4,4),y+rnd.uniform(-2,2),z+rnd.uniform(-2.2,2.2)))
                uv.append(U(y/118,i/9))
                if i and j:
                    q=len(v)-1;t.extend([q-7,q-6,q,q-7,q,q-1])
            if height>6 and rnd.random()<.17+.89*shoal:
                for _ in range(rnd.randrange(1,6)):
                    cr._strand(rv,ru,rt,V(front+side*3,y+rnd.uniform(-4,4),cap-1),
                               V(-side*rnd.uniform(.18,.84),rnd.uniform(-1.,1.),-rnd.uniform(.4,1.0)).normal(),
                               rnd.uniform(.36,2.2),side,0,num)
        cr._emit(pm,sec,v,uv,t,mud);total+=2*len(t)//3
    cr._emit(pm,len(scarps),rv,ru,rt,wood)
    return dict(ledges=len(scarps),strands=num[0],triangles=total+2*len(rt)//3)
