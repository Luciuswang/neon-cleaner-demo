"""River village reference pass; editor-only. The live web layout is not a write target."""
import os, math, random
from pathlib import Path
import unreal as u

base='/Game/RiverNative'
q=Path(os.environ['NATIVE_RIVER_QA'])
here=Path(__file__).parent
A=u.get_editor_subsystem(u.EditorActorSubsystem)
L=u.get_editor_subsystem(u.LevelEditorSubsystem)
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().split('.')[0]==base+'/L_RiverVillage'
E=u.EditorAssetLibrary; M=u.MaterialEditingLibrary; P=u.MaterialProperty; V=u.Vector
r=random.Random(4129)
def rot(yaw=0,pitch=0,roll=0):return u.Rotator(yaw=yaw,pitch=pitch,roll=roll)
def child(name):
    f=here/name
    exec(compile(f.read_text(encoding='utf-8-sig'),str(f),'exec'),{'__file__':str(f),'__name__':'__main__'})
def material(name):
    d=base+'/Materials/'+name
    if E.does_asset_exist(d):
        m=E.load_asset(d);M.delete_all_material_expressions(m);return m
    return u.AssetToolsHelpers.get_asset_tools().create_asset(name,base+'/Materials',u.Material,u.MaterialFactoryNew())
def const(m,prop,value):
    node=M.create_material_expression(m,u.MaterialExpressionConstant)
    node.set_editor_property('r',value);assert M.connect_material_property(node,'',prop)
def inp(m,cls):return M.create_material_expression(m,cls)
def function(m,prop,code,inputs,size=3):
    c=inp(m,u.MaterialExpressionCustom);c.set_editor_property('code',code)
    c.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
    pins=[]
    for name,_,_ in inputs:
        pin=u.CustomInput();pin.set_editor_property('input_name',name);pins.append(pin)
    c.set_editor_property('inputs',pins)
    for name,node,out in inputs:assert M.connect_material_expressions(node,out,c,name),name
    assert M.connect_material_property(c,'',prop)
def save(m):M.recompile_material(m);assert E.save_loaded_asset(m,False)
def grass_mat():
    m=material('M_MonsoonLeaf');m.set_editor_property('two_sided',True)
    pos=inp(m,u.MaterialExpressionWorldPosition); vc=inp(m,u.MaterialExpressionVertexColor)
    function(m,P.MP_BASE_COLOR,'''float v=saturate(dot(C,float3(.2,.7,.1))*3.);
float patch=.5+.5*sin(W.x*.005+sin(W.y*.012)*1.8)*cos(W.y*.008);
float tip=saturate(.13+v*.52+.32*patch); return lerp(float3(.014,.027,.009),float3(.12,.155,.036),tip);''',[('C',vc,''),('W',pos,'')])
    const(m,P.MP_ROUGHNESS,.72);const(m,P.MP_SPECULAR,.26);save(m);return m
def water_mat():
    m=material('M_RiverShallows');m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    pos=inp(m,u.MaterialExpressionWorldPosition);tm=inp(m,u.MaterialExpressionTime)
    function(m,P.MP_BASE_COLOR,'float depth=1-smoothstep(140,500,abs(W.x)); return lerp(float3(.092,.106,.052),float3(.024,.047,.038),depth);',[('W',pos,'')])
    function(m,P.MP_NORMAL,'''float2 p=W.xy;float f=sin(p.y*.064+p.x*.019+sin(p.x*.038)-T*2.1);
float k=sin(p.x*.106-p.y*.072+T*2.8);float s=sin(p.y*.024+sin(p.x*.013)-T*.8);
return normalize(float3(.048*k+.025*f,.079*f+.044*s,1));''',[('W',pos,''),('T',tm,'')])
    function(m,P.MP_OPACITY,'return lerp(.33,.71,1-smoothstep(165,530,abs(W.x)));',[('W',pos,'')],1)
    const(m,P.MP_ROUGHNESS,.185);const(m,P.MP_SPECULAR,.50);save(m);return m
def static(name):
    folder=base+'/Hero/'+name
    def candidates():
        if not E.does_directory_exist(folder):return []
        return [m for p in E.list_assets(folder,True,False) if isinstance((m:=E.load_asset(p)),u.StaticMesh)]
    items=candidates()
    if not items:
        f=q/'tropical'/(name+'.glb');assert f.exists(),str(f)
        t=u.AssetImportTask()
        for k,v in dict(filename=str(f),destination_path=folder,automated=True,replace_existing=False,save=True).items():t.set_editor_property(k,v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);items=candidates()
    assert len(items)==1,(name,len(items))
    return items[0]
def pool(name,mesh,mat=None):
    a=A.spawn_actor_from_class(u.StaticMeshActor,V(0,0,0),rot())
    a.set_actor_label('RF5_'+name);a.set_folder_path('Reference village/'+name)
    s=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handle=s.k2_gather_subobject_data_for_instance(a)[0]
    s.add_new_subobject(u.AddNewSubobjectParams(parent_handle=handle,new_class=u.InstancedStaticMeshComponent,blueprint_context=None))
    c=a.get_components_by_class(u.InstancedStaticMeshComponent)[0];c.set_static_mesh(mesh)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    if mat:c.set_material(0,mat)
    return c
def put(c,x,y,z,sx,sy,sz,yaw=0,pitch=0,roll=0):
    c.add_instance(u.Transform(V(x,y,z),rot(yaw,pitch,roll),V(sx,sy,sz)),True)
actors=A.get_all_level_actors()
# A clean checkout normally includes the saved level and hero packages via LFS.
# For a source-only rebuild, finish the base pass before binding its materials.
if not any(a.get_actor_label().startswith('RF4_Sward') for a in actors):
    p=here/'polish_village.py'
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__file__':str(p),'__name__':'__main__','PASS_INDEX':4})
    actors=A.get_all_level_actors()
for a in actors:
    if a.get_actor_label().startswith('RF5_'):A.destroy_actor(a)
actors=A.get_all_level_actors()
canopy=grass_mat();water=water_mat()
bound=0;rock=None
for a in actors:
    n=a.get_actor_label()
    if n.startswith(('RF4_Sward','RF4_Sedges')):
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            c.set_material(0,canopy);c.static_mesh.set_material(0,canopy);E.save_loaded_asset(c.static_mesh,False);bound+=c.get_instance_count()
    if n.startswith('Water_River'):a.static_mesh_component.set_material(0,water)
    if n.startswith('RF4_BankRock') and not rock:rock=a.static_mesh_component.static_mesh
    if n=='RF_Sun':
        a.set_actor_rotation(rot(135,-43),False);a.light_component.set_intensity(59000.)
        a.light_component.set_light_color(u.LinearColor(1,.947,.83,1))
        a.light_component.set_editor_property('light_source_angle',1.85)
    if n=='RF_SkyBounce':
        a.set_actor_rotation(rot(-38,-58),False);a.light_component.set_intensity(14500.)
        a.light_component.set_light_color(u.LinearColor(.78,.86,1.,1))
    if n=='RF_Fog':
        f=a.get_component_by_class(u.ExponentialHeightFogComponent)
        for k,v in dict(fog_density=.025,fog_height_falloff=.17,start_distance=350.,fog_max_opacity=.62,volumetric_fog=True,volumetric_fog_distance=19000.).items():f.set_editor_property(k,v)
assert bound and rock,(bound,rock)
bed=pool('PebbleBed',E.load_asset('/Engine/BasicShapes/Cube'),E.load_asset(base+'/Materials/M_Gravel'))
put(bed,0,0,-63,11,278,.18)
# Submerged shelves read as a ford, not a second or third bridge.
for y in (-2300,1500):
    put(bed,0,y,-40,10.6,3.4,.12)
stone=pool('CreekBoulders',rock,E.load_asset(base+'/Materials/M_QuarrySlate'))
for side in (-1,1):
    for _ in range(64):
        x=side*r.uniform(220,481);y=r.uniform(-3400,2800)
        if min(abs(y-n) for n in [-2300,-400,1500])<140:continue
        s=r.uniform(.24,1.18);put(stone,x,y,-48+r.uniform(-9,15),s*1.5,s,s*r.uniform(.48,.9),r.uniform(-180,180),r.uniform(-16,16))
    for _ in range(275):
        x=side*r.uniform(5,500);y=r.uniform(-4200,3600);s=r.uniform(.11,.47)
        put(stone,x,y,-53+r.uniform(-2,6),s*1.3,s,s*.72,r.uniform(-180,180))
palms=pool('CoconutGroves',static('VillagePalm'));bananas=pool('BananaMargins',static('VillageBanana'))
for x,y,sc in [(-1350,-1320,.94),(1120,-1180,1.09),(1330,700,1.22),(-2100,200,1.12),(-2480,1810,.9),(2300,-2450,1.),(-2700,-1640,1.22),(2250,1910,1.25)]:
    put(palms,x,y,-1,sc,sc,sc,r.randrange(360))
for side in (-1,1):
    for j in range(32):
        x=side*r.uniform(3350,6500);y=r.uniform(-5100,4900);sc=r.uniform(.85,1.65)
        put(palms,x,y,-5,sc,sc,sc,r.randrange(360))
    for y in [-3010,-1700,-1000,280,1030,2200]:
        x=side*r.uniform(670,1160)
        for _ in range(r.randint(2,5)):
            sc=r.uniform(.5,1.13);put(bananas,x+r.uniform(-72,72),y+r.uniform(-90,90),-3,sc,sc,sc,r.randrange(360))
child('heritage_facades.py')
# Stable player-scale camera and overview. Game routes are independent of the camera marks.
cam=next(a for a in actors if a.get_actor_label()=='RF_HeroCamera')
loc=V(-870,-1870,425);look=u.MathLibrary.find_look_at_rotation(loc,V(640,420,134))
cam.set_actor_location_and_rotation(loc,look,False,False);cam.camera_component.set_field_of_view(72.)
u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(loc,look)
E.save_directory(base,only_if_is_dirty=True,recursive=True);assert L.save_current_level()
u.log('RIVER_REFERENCE_SAVED leaf_instances=%d stones=%d palms=%d bananas=%d'%(bound,stone.get_instance_count(),palms.get_instance_count(),bananas.get_instance_count()))
