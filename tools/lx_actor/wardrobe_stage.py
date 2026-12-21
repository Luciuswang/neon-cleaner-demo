"""UE 5.8 editor module. Load via stage.runpart('wardrobe_stage'), then
wardrobe() or wardrobe('jacket', reimport=True). Static A-pose, no skinning.
Only assets below /Game/LinXia/Costume are created or updated.
"""
from pathlib import Path
import json
import re
import unreal as u

_LX_ROOT = '/Game/LinXia/Costume'
_lx_tools = u.AssetToolsHelpers.get_asset_tools()
_lx_mat = u.MaterialEditingLibrary
_lx_lib = u.EditorAssetLibrary
lx_worn = globals().get('lx_worn', {})


def _lx_get(path):
    return u.load_asset(path) if _lx_lib.does_asset_exist(path) else None


def _lx_save(obj):
    if not _lx_lib.save_loaded_asset(obj, only_if_is_dirty=False):
        raise RuntimeError('Save failed: '+obj.get_path_name())


def _lx_new(folder, name, cls, factory):
    obj = _lx_tools.create_asset(name, folder, cls, factory)
    if not obj:
        raise RuntimeError('Create failed: '+folder+'/'+name)
    return obj


def _lx_master(rebuild=False):
    folder = _LX_ROOT+'/Materials'
    name = 'M_LX_Riding'
    m = _lx_get(folder+'/'+name)
    if m and not rebuild and _lx_lib.get_metadata_tag(m,'LXMaster')=='1':
        return m
    if m:
        _lx_mat.delete_all_material_expressions(m)
    else:
        m = _lx_new(folder,name,u.Material,u.MaterialFactoryNew())
    m.set_editor_property('two_sided',True)

    def node(cls,x,y,**settings):
        expr = _lx_mat.create_material_expression(m,cls,x,y)
        if not expr:
            raise RuntimeError('Material node creation failed '+str(cls))
        for key,value in settings.items():
            expr.set_editor_property(key,value)
        return expr

    def scalar(label,value,x,y):
        return node(u.MaterialExpressionScalarParameter,x,y,parameter_name=label,default_value=value)

    def binary(cls,first,second,x,y):
        expr = node(cls,x,y)
        for pin,source in [('A',first),('B',second)]:
            if not _lx_mat.connect_material_expressions(source,'',expr,pin):
                raise RuntimeError('Cannot connect '+pin+' on '+str(cls))
        return expr

    def output(expr,prop):
        if not _lx_mat.connect_material_property(expr,'',prop):
            raise RuntimeError('Cannot set '+str(prop))

    color = node(u.MaterialExpressionVectorParameter,-820,-500,
                 parameter_name='Tint',default_value=u.LinearColor(.1,.1,.1,1))
    output(color,u.MaterialProperty.MP_BASE_COLOR)
    output(scalar('Metal',.0,-410,-275),u.MaterialProperty.MP_METALLIC)
    # Fine isotropic surface variation, in scene cm. The body is fixed on
    # this portrait stage. No UV dependency and no change to linear albedo.
    grain = node(u.MaterialExpressionNoise,-1220,35,scale=3.75,levels=2,
                 turbulence=False,output_min=-1.,output_max=1.)
    detail = binary(u.MaterialExpressionMultiply,grain,scalar('Grain',.08,-1190,380),-900,45)
    rough = binary(u.MaterialExpressionAdd,scalar('Rough',.4,-870,-140),detail,-460,-20)
    output(rough,u.MaterialProperty.MP_ROUGHNESS)
    lit = binary(u.MaterialExpressionMultiply,color,scalar('Glow',0.,-820,460),-395,370)
    output(lit,u.MaterialProperty.MP_EMISSIVE_COLOR)
    _lx_mat.recompile_material(m)
    _lx_lib.set_metadata_tag(m,'LXMaster','1')
    _lx_save(m)
    return m


def _lx_instance(parent,part,row):
    folder = _LX_ROOT+'/Instances'
    name = 'MI_LX_'+part+'_'+row['name']
    mi = _lx_get(folder+'/'+name)
    if not mi:
        mi = _lx_new(folder,name,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    _lx_mat.set_material_instance_parent(mi,parent)
    color = u.LinearColor(*map(float,row['color'][:3]),1.)
    source = row.get('source','')
    glow = float(row.get('glow',0))
    metal = float(row.get('metal',0))
    grain = 0. if glow or metal>.6 else .037
    if not glow and re.search('hide|nappa|ribbed|suede|leather|cloth|satin|fabric|pants|rubber|lining',source,re.I):
        grain = .115
    _lx_mat.set_material_instance_vector_parameter_value(mi,'Tint',color)
    for param,value in [('Rough',float(row.get('rough',.4))),('Metal',metal),
                        ('Glow',glow),('Grain',grain)]:
        _lx_mat.set_material_instance_scalar_parameter_value(mi,param,value)
    _lx_mat.update_material_instance(mi)
    _lx_lib.set_metadata_tag(mi,'LXSource',source)
    _lx_save(mi)
    return mi


def _lx_mesh(file,part,reimport):
    # Separate directories prevent a name chosen by Interchange from colliding
    # with another FBX. Accept one StaticMesh only, regardless of importer.
    folder = _LX_ROOT+'/Meshes/'+part
    name = 'SM_LX_'+part
    mesh = _lx_get(folder+'/'+name)
    if mesh is None and _lx_lib.does_directory_exist(folder):
        candidates = [x for x in (_lx_get(p) for p in _lx_lib.list_assets(folder,recursive=False))
                      if isinstance(x,u.StaticMesh)]
        if len(candidates)>1:
            raise RuntimeError('Ambiguous static meshes in '+folder)
        if candidates:
            mesh = candidates[0]
            name = mesh.get_name()
    if mesh and not reimport:
        return mesh
    if not file.is_file():
        raise FileNotFoundError(file)
    ui = u.FbxImportUI()
    for key,val in dict(import_mesh=True,import_as_skeletal=False,
                        import_materials=False,import_textures=False,import_animations=False,
                        automated_import_should_detect_type=False,
                        mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH).items():
        ui.set_editor_property(key,val)
    imp = ui.get_editor_property('static_mesh_import_data')
    for key,val in dict(combine_meshes=True,auto_generate_collision=False,
                        generate_lightmap_u_vs=False,convert_scene=True,convert_scene_unit=True,
                        force_front_x_axis=False,import_uniform_scale=1.,
                        normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
        try:
            imp.set_editor_property(key,val)
        except Exception:
            if key!='generate_lightmap_u_vs':
                raise
            imp.set_editor_property('generate_lightmap_uvs',val)
    task = u.AssetImportTask()
    task.filename = str(file.resolve())
    task.destination_path = folder
    task.destination_name = name
    task.replace_existing = bool(mesh)
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    task.options = ui
    _lx_tools.import_asset_tasks([task])
    meshes = [x for x in task.get_objects() if isinstance(x,u.StaticMesh)]
    if len(meshes)!=1:
        raise RuntimeError('FBX expected one StaticMesh for '+part+': '+str(task.imported_object_paths))
    return meshes[0]


def _lx_slots(mesh,rows):
    slots = mesh.get_editor_property('static_materials')
    indexed = {r['name'].casefold():r for r in rows}
    if not slots or len(slots)!=len(rows) or len(indexed)!=len(rows):
        raise RuntimeError(f'{mesh.get_name()}: {len(slots)} slots, {len(rows)} rows, {len(indexed)} names')
    matches = []
    for slot in slots:
        names = []
        for prop in ('imported_material_slot_name','material_slot_name'):
            try:
                names.append(str(slot.get_editor_property(prop)))
            except Exception:
                pass
        found = next((indexed.pop(s.casefold()) for s in names if s.casefold() in indexed),None)
        if found is None:
            raise RuntimeError(f'{mesh.get_name()}: unknown slot {names}; remaining {list(indexed)}')
        matches.append(found)
    return matches


def _lx_mount(owner,prepared,yaw,hide_default):
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    target = next(c for c in owner.get_components_by_class(u.SkeletalMeshComponent) if c.get_name()=='Body')
    rule = u.AttachmentRule.SNAP_TO_TARGET
    for part,mesh in prepared.items():
        item = lx_worn.get(part)
        if item is None or not u.SystemLibrary.is_valid(item):
            item = actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(),u.Rotator(),transient=True)
            item.set_actor_label('LX Costume | '+part)
            lx_worn[part] = item
        comp = item.get_component_by_class(u.StaticMeshComponent)
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.set_static_mesh(mesh)
        if not item.attach_to_component(target,'None',rule,rule,rule,False):
            raise RuntimeError('Attach failed: '+part)
        # Snap handles translation/scale, but imported apparel faces -Y
        # and the underlying native body faces +Y.
        item.set_actor_relative_rotation(u.Rotator(yaw=float(yaw)),False,True)
        item.set_actor_hidden_in_game(False)
        u.log('[LX] mounted '+part+' '+str(item.get_actor_transform()))
    if hide_default:
        for c in owner.get_components_by_class(u.SceneComponent):
            if c.get_class().get_name()=='ChaosClothComponent':
                c.set_visibility(False,True)
                c.set_hidden_in_game(True,True)


def wardrobe(parts=None,reimport=False,mount=True,owner=None,hide_default=True,
             yaw=180.,rebuild_master=False):
    """Use all manifest parts, a single string or a list. Returns part -> mesh."""
    project = Path(u.Paths.project_dir()).resolve()
    if project.name!='Studio' or not (project/'LinXia.uproject').is_file():
        raise RuntimeError('Only the LinXia Studio project may import private costumes')
    pack = project.parent/'pack'
    manifest = json.loads((pack/'materials.json').read_text(encoding='utf-8-sig'))
    names = list(manifest) if parts is None else [parts] if isinstance(parts,str) else list(parts)
    if not names:
        raise ValueError('Empty wardrobe selection')
    for key in names:
        if not re.fullmatch('[A-Za-z0-9_]+',key) or not manifest[key]:
            raise ValueError(key)
        for row in manifest[key]:
            if not re.fullmatch('[A-Za-z0-9_]+',row['name']):
                raise ValueError(row['name'])
    master = _lx_master(rebuild_master)
    prepared = {}
    for part in names:
        mesh = _lx_mesh(pack/(part+'.fbx'),part,reimport)
        rows = _lx_slots(mesh,manifest[part])
        for index,row in enumerate(rows):
            mesh.set_material(index,_lx_instance(master,part,row))
        _lx_save(mesh)
        prepared[part] = mesh
        u.log('[LX] '+mesh.get_path_name()+' slots='+str(len(rows))+' bounds='+str(mesh.get_bounds()))
    if mount:
        _lx_mount(owner if owner is not None else globals()['actor'],prepared,yaw,hide_default)
    return prepared

def portrait_stance(prepared,owner,import_files=False,reimport=False):
    """Use baked relaxed shoulders while retaining MetaHuman face and body material."""
    project=Path(u.Paths.project_dir()).resolve()
    assert project.name=='Studio' and (project/'LinXia.uproject').is_file()
    root=project.parent
    extras={}
    for part,src in [('rest_suit','rider'),('rest_ink','tattoo')]:
        if import_files:
            mesh=_lx_mesh(root/'pack'/(part+'.fbx'),part,reimport)
            ref=prepared[src]
            slots=list(ref.get_editor_property('static_materials'))
            for index,item in enumerate(mesh.get_editor_property('static_materials')):
                name=item.get_editor_property('material_slot_name')
                match=next(i for i,s in enumerate(slots) if s.get_editor_property('material_slot_name')==name)
                mesh.set_material(index,ref.get_material(match))
            _lx_save(mesh)
        else:
            mesh=load(_LX_ROOT+'/Meshes/'+part+'/SM_LX_'+part)
        extras[part]=mesh
    if import_files:
        posed=_lx_mesh(root/'stance'/'posed.fbx','posed',reimport)
        _lx_save(posed)
    else:
        posed=load(_LX_ROOT+'/Meshes/posed/SM_LX_posed')
    extras['posed']=posed
    _lx_mount(owner,extras,180.,True)
    body=next(c for c in owner.get_components_by_class(u.SkeletalMeshComponent) if c.get_name()=='Body')
    lx_worn['posed'].get_component_by_class(u.StaticMeshComponent).set_material(0,body.get_material(0))
    for part in ('tattoo','rider'):lx_worn[part].set_actor_hidden_in_game(True)
    body.set_visibility(False,False)
    return extras
