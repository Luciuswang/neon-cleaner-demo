"""Open pass-through deck with old mooring rope and small shore-side storage piles."""
import unreal as u, math, random
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().split('.')[0]=='/Game/RiverNative/L_RiverVillage'
A=u.get_editor_subsystem(u.EditorActorSubsystem);D=u.get_engine_subsystem(u.SubobjectDataSubsystem)
E=u.EditorAssetLibrary;V=u.Vector;r=random.Random(1909);root='/Game/RiverNative/Materials/'
mat=E.load_asset(root+'M_SilveredRosewood');rope=E.load_asset(root+'M_WeatheredCreekSlate');assert mat and rope
for a in A.get_all_level_actors():
    if a.get_actor_label().startswith('RV_LandingProps_'):A.destroy_actor(a)
    if a.get_actor_label().startswith('Puddle_'):a.static_mesh_component.set_visibility(False)
def pool(name,shape,material):
    host=A.spawn_actor_from_class(u.StaticMeshActor,V(0,0,0),u.Rotator());host.set_actor_label('RV_LandingProps_'+name);host.set_folder_path('Reference village/Landing')
    h=D.k2_gather_subobject_data_for_instance(host)[0]
    D.add_new_subobject(u.AddNewSubobjectParams(parent_handle=h,new_class=u.InstancedStaticMeshComponent,blueprint_context=None))
    c=host.get_components_by_class(u.InstancedStaticMeshComponent)[0]
    c.set_static_mesh(E.load_asset('/Engine/BasicShapes/'+shape));c.set_material(0,material)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);c.set_editor_property('can_ever_affect_navigation',False)
    return c
plank=pool('Planks','Cube',mat);post=pool('Poles','Cylinder',mat);cord=pool('Line','Cylinder',rope)
def place(c,x,y,z,dx,dy,dz,turn=0):
    c.add_instance(u.Transform(V(x,y,z),u.Rotator(yaw=turn),V(dx/100,dy/100,dz/100)),True)
def rod(c,a,b,diam):
    va,vb=V(*a),V(*b);axis=vb-va;angle=u.MathLibrary.make_rot_from_z(axis)
    c.add_instance(u.Transform((va+vb)*.5,angle,V(diam/100,diam/100,axis.length()/100)),True)
# Moorings and sagging rail run OUTSIDE the signed 2.4 m crossing.
xs=[-570,-280,18,315,570]; zs=[79,73,86,78,81]
for i,x in enumerate(xs):
    y=-526+r.uniform(-3,3)
    rod(post,(x+4,y,-78),(x,y,zs[i]+8),11)
    for k in range(3):place(cord,x,y,zs[i]-3.5*k,13.2,13.2,2.5)
    if i+1<len(xs):
        def sag(t):return (x+(xs[i+1]-x)*t,-526+2*math.sin(math.pi*t),zs[i]*(1-t)+zs[i+1]*t-17*4*t*(1-t))
        for j in range(7):rod(cord,sag(j/7),sag((j+1)/7),2.6)
for x in (-468,-120,220,476):
    rod(post,(x+3,-279,-80),(x,-279,12),12)
# Modular slatted tea crates grouped against existing house sides, not the approaches.
def crate(x,y,z,size,turn):
    a=math.radians(turn);co,si=math.cos(a),math.sin(a)
    def local(px,py,pz):return x+co*px-si*py,y+si*px+co*py,z+pz
    def box(px,py,pz,sx,sy,sz):place(plank,*local(px,py,pz),sx,sy,sz,turn)
    w,d,h=size,size*.81,size*.79
    for s in (-1,1):
        for j in range(5):
            box(0,s*d/2,(j+.5)*h/5,w,4,h/5-.8)
            box(s*w/2,0,(j+.5)*h/5,4,d,h/5-.8)
        for k in (-1,1):box(s*(w/2-3),k*(d/2+2),h/2,6,5,h+1)
        rod(post,local(-w*.45,s*(d/2+3),h*.08),local(w*.45,s*(d/2+3),h*.92),3.6)
    for j in range(5):box((j-2)*w/5,0,h,w/5-1,d,3)
for x,y,s in [(-1180,-1890,1),(1250,-1820,-1),(-1290,960,1),(2050,-1280,-1)]:
    crate(x,y,1,78,8*s);crate(x+s*87,y+8,1,68,-7*s);crate(x,y,65,60,-9*s)
u.log('RIVER_LANDING_READY original_bridge_clear decorative_instances=%d'%sum(c.get_instance_count() for c in [plank,post,cord]))
