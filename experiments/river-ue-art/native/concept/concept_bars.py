import math,random
import unreal as u
from meander_creek import edges,height_at,WZ,CROSS
LEVEL='/Game/RiverConcept/L_RiverVillage_Concept'
NAME='RB_DryPointBars'
SIDE=1   # RIGHT (+x) bank carries the main bar
UP=-1    # assumed: upstream is toward -y; flip if flow runs the other way
def apply():
    A=u.get_editor_subsystem(u.EditorActorSubsystem)
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    assert world.get_path_name().split('.')[0]==LEVEL
    acts=A.get_all_level_actors()
    assert not any(a.get_actor_label()==NAME for a in acts)
    src=next(a for a in acts if a.get_actor_label()=='RB_FracturedOutcrops')
    sc=src.get_components_by_class(u.InstancedStaticMeshComponent)[0]
    mesh=sc.static_mesh;mat=sc.get_material(0);assert mesh and mat
    bb=mesh.get_bounding_box();L=[bb.max.x-bb.min.x,bb.max.y-bb.min.y,bb.max.z-bb.min.z]
    R=random.Random(1211);G=([],[],[])  # gravel, rounded chips, leaning boulders
    def put(k,x,y,s=1.):
        if min(abs(y-c) for c in CROSS)<190 or abs(x)>790:return
        long=R.uniform(*((7,20),(18,44),(75,135))[k])*s
        wide=long*R.uniform(.55,.9);high=long*R.uniform(*((.2,.4),(.45,.7),(.5,.8))[k])
        v=u.Vector(long/L[0],wide/L[1],high/L[2]);t=27 if k==2 else 9
        z=max(height_at(x,y),WZ-30)-bb.min.z*v.z-high*R.uniform(.22,.45)
        G[k].append(u.Transform(u.Vector(x,y,z),u.Rotator(yaw=90+R.gauss(0,35),
            pitch=R.uniform(-t,t),roll=R.uniform(-t,t)),v))
    def bar(y0,y1,side,width,n):
        for _ in range(n):
            t=R.betavariate(1.6,1.6);lens=math.sin(math.pi*t)**.7*width
            d=R.uniform(-.3,1)*lens;q=d/max(lens,1.);cy=y0+(y1-y0)*t
            coarse=1.25-.5*(t if UP<0 else 1-t)  # coarse head, fining downstream
            k=2 if R.random()<.07 and q>.1 else 1 if R.random()<.5-.35*q else 0
            for _ in range(1 if k==2 else R.randint(5,13)):
                y=cy+R.gauss(0,38 if k<2 else 0);dd=max(d+R.gauss(0,11),-45)
                put(k,edges(y)[side>0]+side*dd,y,coarse*(.75 if dd<0 else 1))
    bar(700,1170,SIDE,150,46)
    for p in ((180,470,1,70,8),(-1010,-850,-1,75,8),(-1420,-1230,1,85,9)):bar(*p)
    for _ in range(26):  # opposite cut bank: sparse slumped gravel
        y=R.uniform(700,1170);put(0,edges(y)[SIDE<0]-SIDE*R.gauss(12,16),y,.8)
    a=A.spawn_actor_from_class(u.StaticMeshActor,u.Vector(0,0,0),u.Rotator())
    try:
        a.set_actor_label(NAME);a.set_folder_path('River bend/Geomorphology')
        sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
        h=sub.k2_gather_subobject_data_for_instance(a)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=h,
            new_class=u.InstancedStaticMeshComponent,blueprint_context=None))
        c,=a.get_components_by_class(u.InstancedStaticMeshComponent)
        c.set_static_mesh(mesh);c.set_material(0,mat)
        c.set_collision_profile_name('NoCollision')
        for g in G:
            if g:c.add_instances(g,False,True)
        n=c.get_instance_count();assert n==sum(map(len,G))
    except Exception:
        A.destroy_actor(a);raise
    return n