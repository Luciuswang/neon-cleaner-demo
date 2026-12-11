"""Riverfall creek geometry in UE centimetres. Original layout is never an input to mutate."""
import bisect
import functools
import math
import random

LEVEL='/Game/RiverNative/L_RiverVillage'
ROOT='/Game/RiverNative'
TAG='RF_CreekGeomorphology'
WZ=-18.
CROSS=(-2300,-400,1500)
# Hand-plotted bends: y, mid-channel, wet half-width. Straight intervals are
# the signed crossing footprints, not linearly connected rectangular shelves.
NODES=[(-14000,-680,420),(-11600,910,400),(-9150,260,550),(-7600,-1190,380),
       (-6510,-920,300),(-5250,275,375),(-4400,1240,310),(-3900,1110,290),
       (-3290,395,320),(-2830,-140,345),(-2475,0,465),(-2125,0,465),
       (-1660,-310,330),(-1320,-340,280),(-925,240,340),(-677,215,380),
       (-550,0,480),(-250,0,480),(85,-230,325),(450,-345,285),(825,245,335),
       (1110,225,325),(1325,0,470),(1675,0,470),(2140,-280,300),
       (2870,360,350),(3850,820,360),(5270,1110,355),(6800,-590,400),
       (8350,-1040,330),(10600,440,400),(14000,-780,410)]
YS=[p[0] for p in NODES]
def clamp(v,lo=0.,hi=1.): return min(hi,max(lo,v))
def smooth(v): v=clamp(v);return v*v*(3-2*v)
def mix(a,b,t): return a+(b-a)*t
def protect(y):
    return min(smooth((abs(y-c)-(150 if c==-400 else 175))/106.) for c in CROSS)
def edges(y):
    i=max(0,min(len(NODES)-2,bisect.bisect_right(YS,y)-1))
    a,b=NODES[i:i+2];t=smooth((y-a[0])/(b[0]-a[0]))
    mid=mix(a[1],b[1],t);w=mix(a[2],b[2],t);g=protect(y)
    return (mid-w+g*(21*math.sin(y*.0083)+8*math.sin(y*.023)),
            mid+w+g*(28*math.sin(.0067*y+1.6)+12*math.sin(.021*y-.2)))

def profile(y):
    """(x,z,alluvium,wetness,forest); strictly increasing x, independent bank profiles."""
    l,r=edges(y);g=protect(y);far=smooth((abs(y)-2970)/1230)
    shallow=min(1., min(smooth((abs(y-c)-175)/260.) for c in (-2300,1500)))
    depth=mix(19.,55.+12*math.sin(y*.0035),shallow)
    mid=(l+r)/2
    def rim(s,e):
        o=math.sin(y*.0027+s*2.7)*.5+.5
        bluff=clamp(s*mid/600.,-.5,1.)
        crest=g*((9+18*o+clamp(bluff)*31)*(1-far)+far*(53+154*clamp(bluff)+43*o))
        reach=clamp((840-e*s) if far==0 else mix(840-e*s,430+o*185,far),72,670)
        return [(e,WZ,.97,.97,0), (e+s*min(31+o*20,reach*.22),-9+3*o,.89,.80,0),
                (e+s*reach*.49,-1+crest*.57,.70,.37,0),
                (e+s*reach*.72,crest,.42,.13,.27*far),
                (e+s*reach,0 if not far else crest*.72,.19,.08,.39*far),
                (s*(2500-140),0.,.01,.02,.14*far),(s*2500,0.,.00,.0,0)]
    wet=[(mix(l,r,f),WZ-depth*math.sin(math.pi*f)**.81
          +g*math.sin(math.pi*f)*3*math.sin(.016*y+11*f),.98,.99,0)
         for f in (.10,.23,.39,.58,.77,.91)]
    return list(reversed(rim(-1,l)))+wet+rim(1,r)

ROWS=sorted(set(range(-14000,14001,50))|set(YS)|{v for c in CROSS for v in (c-175,c,c+175)})
@functools.lru_cache(maxsize=1200)
def sample_row(y):return profile(y)
def row_z(x,row):
    i=max(0,min(len(row)-2,bisect.bisect_right([j[0] for j in row],x)-1))
    a,b=row[i:i+2];return mix(a[1],b[1],clamp((x-a[0])/(b[0]-a[0])))
def height_at(x,y):
    i=max(0,min(len(ROWS)-2,bisect.bisect_right(ROWS,y)-1))
    a,b=ROWS[i:i+2]
    return mix(row_z(x,sample_row(a)),row_z(x,sample_row(b)),clamp((y-a)/(b-a)))
def verify():
    vals=[edges(y) for y in ROWS]
    assert min(r-l for l,r in vals)>470
    assert all(all(p[0]<q[0] for p,q in zip(row,row[1:])) for row in map(sample_row,ROWS))
    for y in CROSS:
        for dy in (-140,0,140):
            l,r=edges(y+dy);assert abs(l+r)<.01 and r-l>=920
    assert max(edges(-4400)[0],edges(-7600)[0])>850 and edges(-7600)[1]<-730
    return {'sectionsAlongRiver':len(ROWS),'minWetWidthCm':round(min(r-l for l,r in vals),1),
            'maxWetWidthCm':round(max(r-l for l,r in vals),1),'crossingsCm':list(CROSS)}

def run():
    import unreal as u
    A=u.get_editor_subsystem(u.EditorActorSubsystem);E=u.EditorAssetLibrary
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    assert world.get_path_name().split('.')[0]==LEVEL
    qa=verify();actors=A.get_all_level_actors()
    slabs={s:next(a for a in actors if a.get_actor_label()=='Ground_Terrain'+n) for s,n in [(-1,'W'),(1,'E')]}
    stone=next(a.static_mesh_component.static_mesh for a in actors if a.get_actor_label().startswith('RF4_BankRock'))
    mats={n:E.load_asset(ROOT+'/Materials/'+n) for n in ['M_Mud','M_RiverShallows','M_WeatheredCreekSlate']}
    assert stone and all(mats.values())
    sub=u.get_engine_subsystem(u.SubobjectDataSubsystem);staged=[]
    def component(label,cls):
        a=A.spawn_actor_from_class(u.StaticMeshActor,u.Vector(0,0,0),u.Rotator())
        staged.append(a);a.set_actor_label(label);a.set_folder_path('River bend/Geomorphology')
        a.set_editor_property('tags',[u.Name(TAG)])
        h=sub.k2_gather_subobject_data_for_instance(a)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=h,new_class=cls,blueprint_context=None))
        c,=a.get_components_by_class(cls);return a,c
    def patch(c,sections,collision,mat):
        vs=[];ids=[];norm=[];uv=[];color=[];cols=len(sections[0])
        for j,row in enumerate(sections):
            for i,(x,y,z,g,w,f) in enumerate(row):
                vs.append(u.Vector(x,y,z));uv.append(u.Vector2D(x*.009,y*.009))
                color.append(u.LinearColor(g,w,f,1))
                if collision:
                    dx=(height_at(x+8,y)-height_at(x-8,y))/16
                    dy=(height_at(x,y+8)-height_at(x,y-8))/16
                    mag=math.sqrt(dx*dx+dy*dy+1)
                    norm.append(u.Vector(-dx/mag,-dy/mag,1/mag))
                else:norm.append(u.Vector(0,0,1))
                if j and i:
                    a=j*cols+i-cols-1;ids.extend([a,a+cols,a+1,a+1,a+cols,a+cols+1])
        c.set_editor_property('use_complex_as_simple_collision',collision)
        c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS if collision else u.CollisionEnabled.NO_COLLISION)
        if collision:c.set_collision_profile_name('BlockAll')
        c.create_mesh_section_linear_color(0,vs,ids,norm,uv,[],[],[],color,[],collision,False)
        c.set_material(0,mat);assert c.get_num_sections()==1
        return len(ids)//3
    try:
        host,terrain=component('RB_IncisedValley',u.ProceduralMeshComponent)
        waterhost,water=component('RB_ContinuousCurrent',u.ProceduralMeshComponent)
        ground=[[(x,y,z,g,w,f) for x,z,g,w,f in sample_row(y)] for y in ROWS]
        water_rows=[[(x,y,WZ+.45,0,0,0) for x in edges(y)] for y in ROWS]
        qa['terrainTriangles']=patch(terrain,ground,True,mats['M_Mud'])
        qa['waterTriangles']=patch(water,water_rows,False,mats['M_RiverShallows'])
        _,rocks=component('RB_FracturedOutcrops',u.InstancedStaticMeshComponent)
        rocks.set_static_mesh(stone);rocks.set_material(0,mats['M_WeatheredCreekSlate'])
        rocks.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        bb=stone.get_bounding_box();lengths=[bb.max.x-bb.min.x,bb.max.y-bb.min.y,bb.max.z-bb.min.z]
        rand=random.Random(14437)
        counts=[0,0,0]
        for cy,side,size in [(560,1,1.3),(335,-1,1.05),(-88,-1,.90),(-740,1,1.25),
            (-1190,-1,1.39),(-1450,1,.85),(-1900,-1,1.03),(-2710,1,1.40),
            (-3150,-1,.94),(-3600,1,1.6),(-4200,-1,2.3),(-4750,1,1.7),
            (-5510,-1,1.45),(-6300,1,1.4),(-7290,1,1.65),(-8450,-1,1.55),
            (960,1,1.04),(1950,1,1.2),(2540,-1,1.13),(3100,1,1.27),(4720,-1,1.53)]:
            for k in range(39):
                kind=0 if k<3 else 1 if k<14 else 2
                y=cy+rand.gauss(0,(54,110,137)[kind])*size
                if min(abs(y-c) for c in CROSS)<190:continue
                e=edges(y)[int(side>0)]
                x=e+side*(rand.gauss((13,-28,-66)[kind],(37,65,77)[kind])*size)
                if abs(y)<3150 and abs(x)>790:continue
                z=height_at(x,y)
                long=rand.uniform(*[(116,222),(40,118),(9,40)][kind])*size
                wide=long*rand.uniform(.47,.90);high=long*rand.uniform(.31,.64)
                scale=u.Vector(long/lengths[0],wide/lengths[1],high/lengths[2])
                tr=u.Transform(u.Vector(x,y,z-bb.min.z*scale.z-high*rand.uniform(.28,.57)),
                    u.Rotator(yaw=side*29+rand.uniform(-35,35),pitch=rand.uniform(-17,19),roll=rand.uniform(-20,22)),scale)
                rocks.add_instance(tr,True);counts[kind]+=1
        qa['outcropsBySize']=counts
    except Exception:
        for a in staged:A.destroy_actor(a)
        raise
    # Precisely trim the two baseline cubes. Keep their outer edges and flat pad heights.
    for side,a in slabs.items():
        a.modify();a.set_actor_scale3d(u.Vector(70,280,.5))
        a.set_actor_location(u.Vector(side*6000,0,-25),False,False)
    for a in actors:
        if a.actor_has_tag(TAG):A.destroy_actor(a);continue
        if a.get_actor_label().startswith(('Ground_Bank','Ground_WetMud','Water_River','RF4_WetShore','RF4_BankRock',
                 'RF5_PebbleBed','RF5_CreekBoulders','Pebble_','RVDeco_SlateRocks')):
            a.modify();a.set_actor_hidden_in_game(True);a.set_actor_enable_collision(False)
            for c in a.get_components_by_class(u.PrimitiveComponent):
                c.modify();c.set_visibility(False,True);c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    host.set_editor_property('tags',[u.Name(TAG),u.Name('RF_CreekBendIntegrated')])
    return terrain,water,qa
