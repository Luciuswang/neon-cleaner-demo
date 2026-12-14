"""Saplings, sprawling rosids, flower heads and flood-deposited litter in world space."""
import random
import math
import unreal as u
from math import sin,cos,tau
from astra_light import create, save, fx, expression, M
from astra_forest_shape import Geometry,offset,lerp
from astra_forest import _asset
from meander_creek import edges, height_at

def shrubs(k):
    g=Geometry();r=random.Random(120+k)
    n=(9,6,15)[k]
    for i in range(n):
        a=tau*i/n+r.uniform(-.3,.3)
        root=offset((0,0,-1),a,r.uniform(1.,7.),0.)
        tip=offset(root,a,r.uniform(9.,34.),r.uniform(15.,49.)*(.51 if k==1 else 1.))
        knee=offset(lerp(root,tip,.62),a+.7,4,4)
        g.branch([root,knee,tip],[.45,.3,.12],3)
        for j in range(3 if k!=2 else 6):
            p=lerp(knee,tip,j/6.) if j%2 else lerp(root,knee,.42+.075*j)
            for side in (-1,1):
                b=a+side*r.uniform(.7,1.65)
                g.lance(p,b,r.uniform(7.,17.),r.uniform(-.34,.61),r.randint(0,4))
        if k==1:
            for j in range(6):
                g.lance(tip,j*tau/6,r.uniform(1.55,2.36),r.uniform(.02,.22),6 if i%3 else 7)
            g.lance(tip,a,1.4,.38,7)
        else:g.lance(tip,a,r.uniform(6.,16.),r.uniform(.28,.75),r.randint(1,4))
    return g.parts()

def broadleaf():
    g=Geometry();r=random.Random(531)
    trunk=[(0,0,-15),(12,16,184),(42,23,307),(21,39,519),(66,35,719),(102,43,901)]
    g.branch(trunk,(44,27,19,13,7,3),10)
    for i in range(19):
        a=i*2.39
        j=r.randrange(2,5)
        p=lerp(trunk[j],trunk[j+1],r.random())
        elbow=offset(p,a-.24,r.uniform(50,113),r.uniform(48,118))
        tip=offset(elbow,a,r.uniform(89,163),r.uniform(30,135))
        g.branch([p,elbow,tip],(7,4,1.5),6)
        for fork in range(10):
            start=lerp(elbow,tip,r.random())
            b=a+r.uniform(-1.9,1.9)
            end=offset(start,b,r.uniform(46,112),r.uniform(-45,65))
            g.branch([start,end],[1.8,.47],4)
            for j in range(7):
                root=lerp(start,end,j/6.)
                c=b+1.28*(-1)**j
                t=offset(root,c,32,r.uniform(-12,24))
                g.branch([root,t],[.57,.18],3)
                for s in range(6):
                    g.lance(lerp(root,t,s*.2),c+1.12*(-1)**s,r.uniform(15,27),r.uniform(-.53,.42),r.randint(0,4))
    return g.parts()

def foliage():
    m=create('M_WildEdge','/Game/RiverAstra/Verge')
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('used_with_nanite',True)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    uv=expression(m,'TextureCoordinate')
    w=expression(m,'WorldPosition');p=[('Q',uv,''),('W',w,'')]
    color=fx(m,"""
    float stain=.5+.5*sin(dot(W,float3(.033,.047,.026))+sin(dot(W,float3(.14,.073,.017))));
    if(Q.x<0.)return lerp(float3(.047,.031,.018),float3(.104,.081,.055),stain);
    float f=floor(Q.x);
    if(f>5.)return f>6.?float3(.83,.449,.037):float3(.785,.759,.62);
    float vein=1.-smoothstep(.018,.074,abs(frac(Q.x)-.5));
    float3 leaf=lerp(float3(.023,.054,.011),float3(.136,.187,.036),saturate(.095*f+.29*stain+.17*(Q.y-2.)));
    leaf*=.81+.17*sin(Q.y*37.-21.*abs(frac(Q.x)-.5))+.25*vein;
    return leaf*lerp(.73,1.24,saturate(W.z/98.));""",p,3,u.MaterialProperty.MP_BASE_COLOR)
    fx(m,'return (Q.x<0.?0.:.67)*C;', [('Q',uv,''),('C',color,'')],3,u.MaterialProperty.MP_SUBSURFACE_COLOR)
    time=expression(m,'Time',ignore_pause=True)
    fx(m,"""float leaf=Q.x<0.?0.:saturate(Q.y-2.);
    float wave=.65*sin(.014*W.x+.026*W.y+T*2.07)+.35*sin(.041*W.y+W.z*.056-T*2.92);
    return float3(1.35,.71,.21)*wave*(leaf*.86+saturate((W.z-180.)/450.)*2.2);""",p+[('T',time,'')],3,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    for prop,v in [(u.MaterialProperty.MP_ROUGHNESS,.65),(u.MaterialProperty.MP_SPECULAR,.26)]:
        assert M.connect_material_property(expression(m,'Constant',r=v),'',prop)
    return save(m)

def apply():
    r=random.Random(4168);batches=[[] for _ in range(4)]
    def put(k,x,y,z,s):
        batches[k].append(u.Transform(u.Vector(x,y,z),u.Rotator(yaw=r.random()*360),
             u.Vector(s,s*r.uniform(.85,1.22),s*r.uniform(.65,1.08))))
    for side in (-1,1):
        for i in range(715):
            y=r.uniform(-6500,6500)
            x=side*r.uniform(645,3300)
            if abs(y)<3300:
                if abs(y+400)<174:continue
                if any(abs(abs(x)-1700)<340 and abs(y-c)<340 for c in (-2300,-300,1700)):continue
                if abs(x)>2060 and abs(y+side*1340)<800:continue
            s=r.uniform(.5,1.63) if abs(y)>3550 or abs(x)>2700 else r.uniform(.32,.87)
            k=r.choices([0,1,2],[48,37,15])[0]
            for j in range(r.randint(2,7)):
                px=x+r.gauss(0,52);py=y+r.gauss(0,52)
                if abs(abs(px)-1080-side*57*sin(py*.0031))<114:continue
                z=height_at(px,py) if abs(px)<2500 else 0.
                if z<-4 or (edges(py)[0]<px<edges(py)[1]):continue
                put(k,px,py,z-1,s*r.uniform(.55,1.38))
        for j in range(490):
            y=r.uniform(-5100,5070)
            x=edges(y)[side>0]+side*r.uniform(46,169)
            if abs(y+400)<185 or abs(abs(y+400)-1900)<131:continue
            put(r.randrange(2),x,y,height_at(x,y)-.5,r.uniform(.35,.92))
        for j in range(1900):
            y=r.uniform(-7700,7300);x=side*r.uniform(2980,7010)
            put(2,x,y,-2.,r.uniform(1.2,3.5))
    for x,y,s in [(-1240,3125,1.13),(-3020,1950,.94),(2520,1920,1.16),(-3740,-864,1.04),
                  (2975,-2735,.86),(1870,-3620,.93),(-1730,-3770,.88),(3300,730,.81)]:
        put(3,x,y,-2,s)
    for x,y,s in [(-780,-3920,.78),(405,-3730,.71),(1910,-4150,.88),(-1170,-5810,1.04),
                  (-362,4250,.73),(-1530,4810,.84),(-1330,-3690,.56),(2060,4310,.81)]:
        put(3,x,y,height_at(x,y)-3,s)
    for _ in range(120):
        x=r.choice((-1,1))*r.uniform(3300,5160)
        put(3,x,r.uniform(-5770,5270),-2.,r.uniform(.51,1.16))
    A=u.get_editor_subsystem(u.EditorActorSubsystem);sd=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    m=foliage();stats={}
    for k,rows in enumerate(batches):
        parts=broadleaf() if k==3 else shrubs(k)
        name='AF_Understory_%d'%k
        mesh=_asset(u,name,parts)
        a=A.spawn_actor_from_class(u.StaticMeshActor,u.Vector(),u.Rotator())
        a.set_actor_label(name);a.set_folder_path('River Astra/Verge');a.set_actor_enable_collision(False)
        cls=u.HierarchicalInstancedStaticMeshComponent
        sd.add_new_subobject(u.AddNewSubobjectParams(parent_handle=sd.k2_gather_subobject_data_for_instance(a)[0],
                            new_class=cls,blueprint_context=None))
        c,=a.get_components_by_class(cls)
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_collision_profile_name('NoCollision');c.set_editor_property('can_ever_affect_navigation',False)
        c.set_static_mesh(mesh);c.set_material(0,m)
        c.add_instances(rows,False,True,False)
        assert c.get_instance_count()==len(rows)
        stats[name]=dict(instances=len(rows),triangles=len(parts[1]))
    return stats
