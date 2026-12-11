"""Native HDR sky: the project's existing licensed 48-degree partly-cloudy sky scan."""
from pathlib import Path
import unreal as u
def run():
    e=u.EditorAssetLibrary;m=u.MaterialEditingLibrary;assets=u.AssetToolsHelpers.get_asset_tools()
    d='/Game/RiverNative/Daylight';name='T_RiverPartlyCloudy';p=d+'/'+name
    if not e.does_asset_exist(p):
        src=Path(__file__).resolve().parents[2]/'sunbreak-storm-v3/assets/kloofendal_48d_partly_cloudy_puresky/kloofendal_48d_partly_cloudy_puresky_1k.hdr'
        assert src.stat().st_size>1000000
        t=u.AssetImportTask()
        for k,v in dict(filename=str(src),destination_path=d,destination_name=name,automated=True,save=True).items():t.set_editor_property(k,v)
        assets.import_asset_tasks([t])
    cube=e.load_asset(p);assert isinstance(cube,u.TextureCube),cube
    n='M_RiverScatteredClouds';mat=e.load_asset(d+'/'+n) if e.does_asset_exist(d+'/'+n) else None
    if not mat:
        mat=assets.create_asset(n,d,u.Material,u.MaterialFactoryNew());mat.set_editor_property('two_sided',True)
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT);mat.set_editor_property('is_sky',True)
        def node(key):return m.create_material_expression(mat,getattr(u,'MaterialExpression'+key))
        def fx(src,out,key,body):
            c=node('Custom');c.set_editor_property('code',body);c.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
            i=u.CustomInput();i.set_editor_property('input_name',key);c.set_editor_property('inputs',[i])
            assert m.connect_material_expressions(src,out,c,key);return c
        direction=fx(node('CameraVectorWS'),'','V','float3 d=normalize(-V);return normalize(float3(-d.y,d.x,max(.09,d.z*.96+.07)));')
        sky=node('TextureSample');sky.set_editor_property('texture',cube);sky.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        assert m.connect_material_expressions(direction,'',sky,'UVs')
        light=fx(sky,'RGB','S','return min(S,float3(3.6,3.6,3.6))*float3(8300.,9400.,11000.);')
        assert m.connect_material_property(light,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
        m.recompile_material(mat);assert e.save_loaded_asset(mat,False)
    aa=u.get_editor_subsystem(u.EditorActorSubsystem)
    actor=next((a for a in aa.get_all_level_actors() if a.get_actor_label()=='RF_DaylightCloudBackdrop'),None)
    if actor is None:
        actor=aa.spawn_actor_from_class(u.StaticMeshActor,u.Vector(),u.Rotator());actor.set_actor_label('RF_DaylightCloudBackdrop')
        actor.set_folder_path('RF_Sky')
    c=actor.static_mesh_component;c.set_static_mesh(e.load_asset('/Engine/BasicShapes/Sphere'));c.set_material(0,mat)
    actor.set_actor_enable_collision(False);c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_editor_property('cast_shadow',False);c.set_editor_property('affect_distance_field_lighting',False)
    c.set_editor_property('visible_in_ray_tracing',False)
    actor.set_actor_scale3d(u.Vector(3300,3300,3300))
    return {'cubemap':cube.get_path_name(),'skyMaterial':mat.get_name(),'shadows':False}
