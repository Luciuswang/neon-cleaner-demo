"""Floodplain soils. The traffic mask, microrelief and standing water share world coordinates."""
import math, random
import unreal as u
from astra_light import create,save,fx,expression,M,E
from meander_creek import edges, height_at
P=u.MaterialProperty
A=u.get_editor_subsystem(u.EditorActorSubsystem)
ROOT='/Game/RiverAstra/Verge'

SOIL="""
struct Field {
  float h(float2 p) {float3 q=frac(p.xyx*float3(.1031,.103,.0973));q+=dot(q,q.yzx+33.33);return frac((q.x+q.y)*q.z);}
  float n(float2 p) {float2 a=floor(p),b=frac(p); b=b*b*(3.-2.*b);
    return lerp(lerp(h(a),h(a+float2(1,0)),b.x),lerp(h(a+float2(0,1)),h(a+1.),b.x),b.y);}
  float f(float2 p) {return .58*n(p)+.27*n(p*2.13+16.)+.15*n(p*5.811-7.);}
};
Field fd;
float2 p=W.xy;
float a=fd.f(p*.0063), b=fd.f(p*.041),c=fd.n(p*.26);
float soil=smoothstep(.13,.84,V.r+.51*(a-.5)+.24*(b-.5));
float dx=abs(p.x)-1080.-sign(p.x)*57.*sin(p.y*.0031)-52.*(a-.5);
float d=min(abs(dx),abs(p.y+400.)+max(0.,abs(p.x)-1630.)+max(0.,660.-abs(p.x)));
float track=1.-smoothstep(74.,165.,d+52.*(b-.5));
float gutter=abs(abs(dx+11.*sin(p.y*.0067))-52.);
float rut=(1.-smoothstep(9.,34.,gutter+20.*(b-.5)))*(.65+.35*a);
float hollows=fd.f(p*float2(.012,.0097)+15.8)+.18*rut+.082*(c-.5);
float pool=track*smoothstep(.538,.562,hollows)*(1.-smoothstep(.12,.43,V.r));
float wet=saturate(.96*V.g+.34*track+.32*rut+.5*smoothstep(.48,.72,hollows)+.19*(b-.4));
float terrace=smoothstep(740.,930.,abs(p.x))*(1.-track);
float herbs=saturate(terrace*smoothstep(.29,.7,a+.4*(b-.5))+.46*V.b+.19*(1.-soil));
"""
def terrain():
    m=create('M_TroddenFloodplain',ROOT)
    pos=expression(m,'WorldPosition')
    vc=expression(m,'VertexColor')
    common=[('W',pos,''),('V',vc,'')]
    pins={}
    for k,src,scale in [('Mud','Textures/T_brown_mud_02_',238),('Rock','BendScans/T_ganges_river_pebbles_',158),
                        ('Grass','Textures/T_forest_ground_04_',310),('Chip','Textures/T_rocky_gravel_',102)]:
        uv=fx(m,'return float2(.943*W.x+.332*W.y,.943*W.y-.332*W.x)/'+str(scale)+'.;',[('W',pos,'')],2)
        for s in ['color','normal']:
            path='/Game/RiverNative/'+src+(s.title() if k=='Rock' else s)
            t=E.load_asset(path);assert t,path
            mat_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL if s=='normal' else u.MaterialSamplerType.SAMPLERTYPE_COLOR
            tex=expression(m,'TextureSample',texture=t,sampler_type=mat_type)
            assert M.connect_material_expressions(uv,'',tex,'UVs')
            pins[k+s]=(k,tex,'RGB')
    def inputs(s):return common+[pins[k+s] for k in ('Mud','Grass','Rock','Chip')]
    fx(m,SOIL+"""
    float3 dust=lerp(Mud*float3(.90,.84,.74),Chip*float3(.92,.77,.6),smoothstep(.4,.73,b+.14*track)*.65);
    dust=lerp(dust,dust*.39+float3(.123,.085,.056),track*(.73-.34*b));
    float3 grass=Grass*float3(.42,.67,.32);
    float3 bank=lerp(dust,grass,herbs*.92);
    float3 sediment=lerp(Rock*float3(.86,.74,.56),Chip*float3(1.1,.87,.68),.54*smoothstep(.36,.69,a));
    float3 base=lerp(bank,sediment,soil)*(.8+.42*a);
    float3 dry=base*lerp(1.,.46,wet)*lerp(1.,.69,rut);
    float silica=smoothstep(.64,.86,c)*smoothstep(.34,.62,b);
    dry+=silica*float3(.082,.072,.064)*(1.-wet*.71);
    return lerp(dry,float3(.029,.022,.014)+.13*dry,pool);
    """,inputs('color'),3,P.MP_BASE_COLOR)
    fx(m,SOIL+"""
    float3 N=lerp(lerp(lerp(Mud,Chip,.27*track),Grass,herbs),Rock,soil);
    N.xy=float2(.943*N.x-.332*N.y,.943*N.y+.332*N.x);
    float2 r=lerp(N.xy*(1.34-.41*wet),.004*N.xy,pool);
    return normalize(float3(r,max(.43,N.z)));
    """,inputs('normal'),3,P.MP_NORMAL)
    fx(m,SOIL+'return lerp(.925-.46*wet-.067*b,.032,pool);',common,1,P.MP_ROUGHNESS)
    fx(m,SOIL+'return lerp(.28,.66,saturate(wet*.61+pool));',common,1,P.MP_SPECULAR)
    fx(m,SOIL+'return saturate(.91+.21*(b-.5)-.13*herbs-.07*rut);',common,1,P.MP_AMBIENT_OCCLUSION)
    return save(m)

def meadow():
    m=create('M_Breeze',ROOT)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('used_with_nanite',True)
    b=expression(m,'VertexColor')
    p=expression(m,'WorldPosition')
    t=expression(m,'Time',ignore_pause=True)
    pins=[('C',b,''),('W',p,'')]
    fx(m,"""float patch=.5+.31*sin(W.y*.022+sin(W.x*.024))+.19*sin(W.x*.039+W.y*.008);
       float tip=saturate(C.g*5.4-.19);
       float3 blade=lerp(float3(.017,.023,.008),float3(.148,.177,.043),tip);
       float seed=smoothstep(.74,.91,C.r/max(.001,C.g));
       blade=lerp(blade,float3(.214,.146,.056)*(.24+.76*tip),seed);
       return blade*lerp(float3(.85,1.05,.69),float3(1.59,1.40,1.24),patch);
       """,pins,3,P.MP_BASE_COLOR)
    fx(m,"""float k=saturate(C.g*6.1-.38);
        float g=sin(.019*W.x+.028*W.y-2.2*T)+.42*sin(.036*W.y-3.1*T);
        return float3(1.75,.67,-.21)*g*k*k;""",pins+[('T',t,'')],3,P.MP_WORLD_POSITION_OFFSET)
    for k,v in [(P.MP_ROUGHNESS,.77),(P.MP_SPECULAR,.19)]:
        assert M.connect_material_property(expression(m,'Constant',r=v),'',k)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    fx(m,'return float3(.097,.123,.035)*saturate(C.g*6.);',pins,3,P.MP_SUBSURFACE_COLOR)
    return save(m)

def apply():
    actors=A.get_all_level_actors()
    by={a.get_actor_label():a for a in actors}
    soil=terrain();grass=meadow()
    terrain_comp,=by['RB_IncisedValley'].get_components_by_class(u.ProceduralMeshComponent)
    terrain_comp.modify();terrain_comp.set_material(0,soil)
    seed=random.Random(1314)
    for label,a in by.items():
        if label.startswith('Road_Bank') or label.startswith('Road_Cross'):
            a.static_mesh_component.modify()
            a.static_mesh_component.set_visibility(False)
        if label.startswith(('RF4_Sward','RF4_Sedges','RB_Host_RF4_Sward','RB_Host_RF4_Sedges')):
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
                c.modify();c.set_material(0,grass)
                for i in range(c.get_instance_count()):
                    tr=c.get_instance_transform(i,True)
                    x,y=tr.translation.x,tr.translation.y
                    sc=tr.scale3d
                    factor=seed.uniform(.39,.92)
                    if abs(abs(x)-1080.-math.copysign(1,x)*57*math.sin(y*.0031))<117:factor*=.24
                    tr.scale3d=u.Vector(sc.x*factor,sc.y*factor,sc.z*factor*seed.uniform(.59,1.14))
                    c.update_instance_transform(i,tr,True,False,True)
                c.set_visibility(False);c.set_visibility(True)
    # An open pair of paths with low basal sedges and clumped, stepped verges.
    sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    def scatter(label,source,mat,rows):
        a=A.spawn_actor_from_class(u.StaticMeshActor,u.Vector(),u.Rotator())
        a.set_actor_label('AT_'+label);a.set_actor_enable_collision(False);a.set_folder_path('River Astra/Alluvium')
        h=sub.k2_gather_subobject_data_for_instance(a)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=h,new_class=u.HierarchicalInstancedStaticMeshComponent,blueprint_context=None))
        c,=a.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent)
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(source.static_mesh);c.set_material(0,mat)
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('can_ever_affect_navigation',False)
        c.add_instances(rows,False,True,False)
        assert c.get_instance_count()==len(rows)
    sample=lambda name:by[name].get_components_by_class(u.InstancedStaticMeshComponent)[0]
    chips=sample('RB_DryPointBars')
    mesh=chips.static_mesh;bb=mesh.get_bounding_box()
    span=bb.max-bb.min
    blades=[[],[]];pebbles=[]
    for s in (-1,1):
        for _ in range(1420):
            y0=seed.uniform(-5100,4600)
            x0=edges(y0)[s>0]+s*seed.uniform(18,445)
            if seed.random()<.56:x0=s*seed.uniform(650,2670)
            if abs(x0)>2300 and abs(y0-s*-1450)<730:continue
            kind=int(seed.random()<.245)
            hscale=seed.uniform(.32,.97)
            for j in range(seed.randint(2,6)):
                x=x0+seed.gauss(0,41);y=y0+seed.gauss(0,48)
                if abs(x)>2450 or height_at(x,y)<-12:continue
                if abs(y+400)<155 and abs(x)<1620:continue
                if any(abs(abs(x)-1700)<335 and abs(y-cy)<325 for cy in (-2300,-300,1700)):continue
                d=abs(abs(x)-1080.-s*57.*math.sin(y*.0031))
                if d<99:continue
                z=height_at(x,y)
                scale=hscale*seed.uniform(.31,1.12)*min(1,(d-58)/105.)
                if kind and scale>.8:scale=.8
                blades[kind].append(u.Transform(u.Vector(x,y,z-1.3),u.Rotator(yaw=seed.uniform(0,360)),
                                     u.Vector(scale,scale,scale*seed.uniform(.59,1.25))))
        for _ in range(760):
            y0=seed.uniform(-3540,3680)
            coast=seed.random()<.48
            x0=edges(y0)[s>0]+s*seed.uniform(-94,152) if coast else s*seed.uniform(760,1360)
            for j in range(seed.randint(2,8)):
                x=x0+seed.gauss(0,29);y=y0+seed.gauss(0,24)
                length=seed.uniform(1.8,6.2)*(seed.uniform(1.1,2.7) if coast else 1.)
                scale=u.Vector(length/span.x,length*seed.uniform(.47,.95)/span.y,length*seed.uniform(.22,.53)/span.z)
                z=height_at(x,y)-bb.min.z*scale.z-span.z*scale.z*.46
                pebbles.append(u.Transform(u.Vector(x,y,z),u.Rotator(yaw=seed.uniform(0,360),roll=seed.uniform(-19,19)),scale))
    for i,kind in enumerate(['Sward','Sedges']):scatter(kind,sample('RF4_'+kind),grass,blades[i])
    scatter('CreekShingle',chips,chips.get_material(0),pebbles)
    return dict(sward=len(blades[0]),sedge=len(blades[1]),chips=len(pebbles),bed=soil.get_path_name())
