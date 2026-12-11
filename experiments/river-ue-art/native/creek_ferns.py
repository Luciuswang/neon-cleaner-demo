"""Ground the four existing scanned fern variants against the re-cut waterline."""
from pathlib import Path
import random,math
import unreal as u

def run(edges,height):
    e=u.EditorAssetLibrary;m=u.MaterialEditingLibrary;a=u.get_editor_subsystem(u.EditorActorSubsystem)
    repo=Path(__file__).resolve().parents[2]
    src=repo/'sunbreak-river-v4/assets/fern_02';folder='/Game/RiverNative/BendFerns'
    def imp(file,dest,name=None):
        t=u.AssetImportTask()
        for k,v in dict(filename=str(file),destination_path=dest,automated=True,replace_existing=False,save=True).items():t.set_editor_property(k,v)
        if name:t.set_editor_property('destination_name',name)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    def variants():
        if not e.does_directory_exist(folder+'/Scans'):return []
        return sorted([mesh for p in e.list_assets(folder+'/Scans',True,False) if isinstance((mesh:=e.load_asset(p)),u.StaticMesh)],key=lambda k:k.get_path_name())
    meshes=variants()
    if not meshes:
        imp(src/'fern_02.gltf',folder+'/Scans');meshes=variants()
    assert meshes
    matname='M_ScanUnderstory';path=folder+'/'+matname
    mat=e.load_asset(path) if e.does_asset_exist(path) else None
    if not mat or e.get_metadata_tag(mat,'RiverTint')!='forest-v2':
        if mat:m.delete_all_material_expressions(mat)
        else:mat=u.AssetToolsHelpers.get_asset_tools().create_asset(matname,folder,u.Material,u.MaterialFactoryNew())
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED);mat.set_editor_property('two_sided',True)
        mat.set_editor_property('used_with_instanced_static_meshes',True)
        P=u.MaterialProperty
        def tex(filename,name,prop,out):
            if not e.does_asset_exist(folder+'/'+name):imp(src/filename,folder,name)
            t=e.load_asset(folder+'/'+name);assert t
            n=m.create_material_expression(mat,u.MaterialExpressionTextureSample);n.set_editor_property('texture',t)
            if prop==P.MP_BASE_COLOR:
                mul=m.create_material_expression(mat,u.MaterialExpressionMultiply)
                tint=m.create_material_expression(mat,u.MaterialExpressionConstant3Vector)
                tint.set_editor_property('constant',u.LinearColor(.58,.64,.49,1))
                assert m.connect_material_expressions(n,out,mul,'A') and m.connect_material_expressions(tint,'',mul,'B')
                n,out=mul,''
            assert m.connect_material_property(n,out,prop)
        tex('textures/fern_02_diff_1k.jpg','T_FernPigment',P.MP_BASE_COLOR,'RGB')
        tex('alpha.png','T_FernCutout',P.MP_OPACITY_MASK,'R')
        n=m.create_material_expression(mat,u.MaterialExpressionConstant);n.set_editor_property('r',.72);assert m.connect_material_property(n,'',P.MP_ROUGHNESS)
        m.recompile_material(mat);e.set_metadata_tag(mat,'RiverTint','forest-v2');assert e.save_loaded_asset(mat,False)
    tag='RF_ScannedCreekFerns';old=[x for x in a.get_all_level_actors() if x.actor_has_tag(tag)]
    rng=random.Random(619);pools=[];sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    for mesh in meshes:
        h=a.spawn_actor_from_class(u.StaticMeshActor,u.Vector(0,0,0),u.Rotator())
        h.set_actor_label('RB_RiparianFern_'+mesh.get_name());h.set_folder_path('River bend/Understory');h.set_editor_property('tags',[u.Name(tag)])
        root=sub.k2_gather_subobject_data_for_instance(h)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,new_class=u.InstancedStaticMeshComponent,blueprint_context=None))
        c,=h.get_components_by_class(u.InstancedStaticMeshComponent);c.set_static_mesh(mesh);c.set_material(0,mat)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);pools.append((c,mesh.get_bounding_box()))
    for y0,s,mul in [(420,-1,1.),(340,1,.9),(64,1,1.02),(-105,-1,.8),(-735,1,1.06),
            (-925,-1,1.12),(-1420,-1,1.),(-1680,1,1.1),(-1900,-1,.9),(-2700,1,1.15),
            (-3230,-1,1.4),(-3540,1,1.1),(-4100,-1,1.2),(850,1,1.2),(2080,-1,1.12)]:
        for _ in range(rng.randint(9,18)):
            y=y0+rng.gauss(0,61);x=edges(y)[int(s>0)]+s*rng.uniform(42,132)
            c,bb=rng.choice(pools);sz=rng.uniform(20,48)*mul/max(1,bb.max.z-bb.min.z)
            radius=.5*math.hypot(bb.max.x-bb.min.x,bb.max.y-bb.min.y)*sz
            if abs(x)>792 and abs(y)<3200 or min(abs(y-v) for v in (-2300,-400,1500))<200+radius:continue
            if min(s*(x-edges(y+dy)[int(s>0)]) for dy in [-radius,0,radius])<radius*.48:continue
            zz=height(x,y)
            if zz<-14:continue
            yaw=rng.uniform(-180,180);ang=math.radians(yaw)
            cx=.5*(bb.min.x+bb.max.x)*sz;cy=.5*(bb.min.y+bb.max.y)*sz
            c.add_instance(u.Transform(u.Vector(x-cx*math.cos(ang)+cy*math.sin(ang),y-cx*math.sin(ang)-cy*math.cos(ang),zz-bb.min.z*sz-3),u.Rotator(yaw=yaw),u.Vector(sz,sz,sz)),True)
    for h in old:a.destroy_actor(h)
    return sum(c.get_instance_count() for c,_ in pools)
