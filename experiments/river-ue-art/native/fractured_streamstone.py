"""Replace only the visible creek ISM; gravel and hills retain the original shared asset."""
import hashlib,os
from pathlib import Path
import unreal as u
def module(name):
    p=Path(__file__).with_name(name+'.py');d={'__file__':str(p),'__name__':name}
    exec(compile(p.read_bytes(),str(p),'exec'),d);return d
def mesh_for(original):
    name='StreamFractureA';dest='/Game/RiverNative/StreamGeology/'+name;e=u.EditorAssetLibrary
    def meshes():
        return [m for p in e.list_assets(dest,True,False) if isinstance((m:=e.load_asset(p)),u.StaticMesh)] if e.does_directory_exist(dest) else []
    items=meshes()
    if not items:
        qa=Path(os.environ.get('NATIVE_RIVER_QA') or u.Paths.project_saved_dir())
        source=qa/(name+'.glb')
        data=module('fractured_streamstone_shape')
        shape=data['refine'](data['shape']())
        module('bake_fieldstone')['glb'](source,name,shape)
        t=u.AssetImportTask()
        for k,v in dict(filename=str(source),destination_path=dest,automated=True,save=True).items():t.set_editor_property(k,v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);items=meshes()
    assert len(items)==1,dest
    return items[0]
def apply():
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    actor,=[a for a in actors.get_all_level_actors() if a.get_actor_label()=='RB_FracturedOutcrops']
    c,=actor.get_components_by_class(u.InstancedStaticMeshComponent)
    assert c.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION
    def digest():
        h=hashlib.sha256();n=c.get_instance_count();assert n
        for i in range(n):
            t=c.get_instance_transform(i,world_space=False);l,r,s=t.translation,t.rotation,t.scale3d
            h.update(repr([round(v,4) for v in (l.x,l.y,l.z,r.x,r.y,r.z,r.w,s.x,s.y,s.z)]).encode())
        return n,h.hexdigest()
    before=digest();old=c.static_mesh;assert old
    new=mesh_for(old)
    bo,bn=old.get_bounding_box(),new.get_bounding_box()
    for a,b in ((bo.min,bn.min),(bo.max,bn.max)):
        assert (a-b).length()<1.,(a,b)
    mat=module('creek_microsurface')['rock_material'](True)
    assert mat and c.get_num_materials()==1
    prev=c.get_material(0);c.modify()
    try:
        c.set_static_mesh(new);c.set_material(0,mat)
        assert digest()==before and c.static_mesh==new and c.get_material(0)==mat
    except Exception:
        c.set_static_mesh(old);c.set_material(0,prev);raise
    return dict(instances=before[0],transformDigest=before[1],mesh=new.get_path_name(),material=mat.get_name())
