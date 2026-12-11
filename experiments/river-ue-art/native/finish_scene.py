"""Native terrain, material and hero-asset pass. Called inside the isolated village only."""
import os,math,random,unreal as u
from pathlib import Path
q=Path(os.environ['NATIVE_RIVER_QA']); assets='/Game/RiverNative'; src=assets+'/Hero'
A=u.get_editor_subsystem(u.EditorActorSubsystem); E=u.EditorAssetLibrary; ML=u.MaterialEditingLibrary
assert u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_path_name().split('.')[0]==assets+'/L_RiverVillage'
V=u.Vector; rng=random.Random(107)
def mesh(folder,name):
    d=src+'/'+name; existing=[E.load_asset(p) for p in E.list_assets(d,True,False)] if E.does_directory_exist(d) else []
    group=[m for m in existing if isinstance(m,u.StaticMesh)]
    if not group:
        f=q/folder/(name+'.glb'); assert f.exists(),f
        t=u.AssetImportTask()
        for k,v in dict(filename=str(f),destination_path=d,automated=True,replace_existing=False,save=True).items():t.set_editor_property(k,v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        group=[m for p in E.list_assets(d,True,False) if isinstance((m:=E.load_asset(p)),u.StaticMesh)]
    assert len(group)==1,(name,len(group))
    return group[0]
def at(m,pos,scale=(1,1,1),yaw=0,mat=None,name='Set'):
    a=A.spawn_actor_from_class(u.StaticMeshActor,V(*pos),u.Rotator(pitch=0,yaw=yaw,roll=0))
    a.set_actor_label('RF4_'+name);a.set_folder_path('Native finishing/'+name.split('_')[0])
    a.static_mesh_component.set_static_mesh(m);a.set_actor_scale3d(V(*scale))
    a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    if mat:a.static_mesh_component.set_material(0,mat)
    return a
hut=mesh('house','TimberHut');rock=mesh('landforms','WeatheredStone');ridge=mesh('landforms','KarstRidge')
blade=mesh('meadow','MeadowBlades');reed=mesh('meadow','RiverReeds');shores=[mesh('meadow','ShoreWest'),mesh('meadow','ShoreEast')]
def mat(n):return E.load_asset(assets+'/Materials/'+n)
def colored(n,base,tint,rough=.76):
    dest=assets+'/Materials/'+n
    if E.does_asset_exist(dest):return E.load_asset(dest)
    m=u.AssetToolsHelpers.get_asset_tools().create_asset(n,assets+'/Materials',u.Material,u.MaterialFactoryNew())
    tex=ML.create_material_expression(m,u.MaterialExpressionTextureSample);tex.set_editor_property('texture',E.load_asset(assets+'/Textures/T_'+base+'_color'))
    mul=ML.create_material_expression(m,u.MaterialExpressionMultiply); v=ML.create_material_expression(m,u.MaterialExpressionConstant3Vector);v.set_editor_property('constant',u.LinearColor(*tint,1))
    ML.connect_material_expressions(tex,'RGB',mul,'A');ML.connect_material_expressions(v,'',mul,'B');ML.connect_material_property(mul,'',u.MaterialProperty.MP_BASE_COLOR)
    # Mesh UVs for stones and ridges (no projection stretching on vertical faces).
    uv=ML.create_material_expression(m,u.MaterialExpressionTextureCoordinate);uv.set_editor_property('u_tiling',2.0);uv.set_editor_property('v_tiling',2.0)
    ML.connect_material_expressions(uv,'',tex,'UVs')
    nt=ML.create_material_expression(m,u.MaterialExpressionTextureSample);nt.set_editor_property('texture',E.load_asset(assets+'/Textures/T_'+base+'_normal'));nt.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ML.connect_material_expressions(uv,'',nt,'UVs');ML.connect_material_property(nt,'RGB',u.MaterialProperty.MP_NORMAL)
    rr=ML.create_material_expression(m,u.MaterialExpressionConstant);rr.set_editor_property('r',rough);ML.connect_material_property(rr,'',u.MaterialProperty.MP_ROUGHNESS)
    ML.recompile_material(m);E.save_loaded_asset(m);return m
slate=colored('M_QuarrySlate','rocky_gravel',(.28,.33,.31),.54)
hill=colored('M_ForestedRidge','forest_ground_04',(.13,.32,.20),.89)
actors=A.get_all_level_actors()
for a in actors:
    n=a.get_actor_label()
    if n.startswith('RF4_'):A.destroy_actor(a);continue
    if n.startswith('Cabin_'):a.static_mesh_component.set_visibility(False);a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    if n.startswith(('Fieldstone_','Pebble_')):
        a.static_mesh_component.set_static_mesh(rock);a.static_mesh_component.set_material(0,slate)
    if n.startswith(('RVDeco_SlateRocks','RVDeco_Ridge')):
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            c.set_static_mesh(ridge if 'Ridge' in n else rock);c.set_material(0,hill if 'Ridge' in n else slate)
    if n.startswith('Road_'):a.static_mesh_component.set_material(0,mat('M_Mud'))
    if n.startswith('Ground_Bank'):a.static_mesh_component.set_material(0,mat('M_MudWet'))
for x,y,angle in [(-2600,900,0),(2600,-1700,180)]:at(hut,(x,y,5),yaw=angle,name='TimberHut')
for s in shores:at(s,(0,0,2),mat=mat('M_MudWet'),name='WetShore')
def pool(name,m):
    a=at(m,(0,0,0),name=name);a.static_mesh_component.set_static_mesh(None)
    sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handle=sub.k2_gather_subobject_data_for_instance(a)[0]
    sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=handle,new_class=u.InstancedStaticMeshComponent,blueprint_context=None))
    c=a.get_components_by_class(u.InstancedStaticMeshComponent)[0];c.set_static_mesh(m);c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);return c
pools=[pool('Sward',blade),pool('Sedges',reed)]
def grass(x,y,z,s,index):
    pools[index].add_instance(u.Transform(V(x,y,z),u.Rotator(yaw=rng.uniform(0,360),pitch=0,roll=0),V(s,s,s*rng.uniform(.8,1.1))),True)
for side in (-1,1):
    for _ in range(160):
        cx=side*rng.uniform(475,2200);cy=rng.uniform(-3800,3200)
        if abs(cy+400)<220 or any(abs(cx-side*1700)<430 and abs(cy-j)<430 for j in (-2300,-300,1700)):continue
        for j in range(rng.randrange(6,20)):
            x=cx+rng.gauss(0,65);y=cy+rng.gauss(0,95)
            if abs(y+400)<155 or abs(x)<455:continue
            grass(x,y,max(-25,min(7,(abs(x)-510)*.16)),rng.uniform(.62,1.45),int(abs(x)<650 and rng.random()<.65))
for side in (-1,1):
    for i in range(105):
        y=rng.uniform(-3400,3000);x=side*(rng.uniform(405,595)+38*math.sin(y*.008))
        if abs(y+400)<135:continue
        r=rng.uniform(.12,.89); at(rock,(x,y,max(-35,min(8,(abs(x)-540)*.20))),(r*1.3,r*.92,r*.7),rng.uniform(0,360),slate,'BankRock')
u.log('RIVER_NATIVE_FINISH hut_slots=%d new_grass_instances=%d'%(len(hut.get_editor_property('static_materials')),sum(c.get_instance_count() for c in pools)))
