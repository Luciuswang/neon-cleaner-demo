"""Concept-only opaque canopy packages and ridge bindings. Gateway: concept1211-leafmass-integrate."""
import hashlib
import tempfile
from pathlib import Path
from bake_fieldstone import glb
from concept_canopy_shape import shape, CANOPY, SLOPE, SLOPE_NORMAL

ROOT='/Game/RiverConcept/Canopy'
SEEDS={'island':1221,'small':1222,'spreading':1223,'column':1224}


def _mesh(u,seed):
    e=u.EditorAssetLibrary; name='SM_LeafStand_%d'%seed
    parts=shape(seed)
    if set(parts[3])!={0,1} or not 500<len(parts[1])<3600:
        raise RuntimeError('Incomplete crown or over-budget asset: '+name)
    class Bytes:
        def write_bytes(self,v): self.data=v
    b=Bytes(); glb(b,name,parts)
    folder='%s/%s_%s'%(ROOT,name,hashlib.sha256(b.data).hexdigest()[:12])
    def found():
        return [m for p in (e.list_assets(folder,True,False) if e.does_directory_exist(folder) else [])
                if isinstance((m:=e.load_asset(p)),u.StaticMesh)]
    hits=found()
    if not hits:
        with tempfile.TemporaryDirectory(prefix='concept_leafstand_') as tmp:
            src=Path(tmp)/(name+'.glb'); src.write_bytes(b.data)
            task=u.AssetImportTask()
            for k,v in dict(filename=str(src),destination_path=folder,automated=True,
                            replace_existing=False,save=True).items():
                task.set_editor_property(k,v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]); hits=found()
    if len(hits)!=1 or not hits[0].get_path_name().startswith(folder+'/'):
        raise RuntimeError('Expected one concept tree in '+folder)
    m=hits[0]; bb=m.get_bounding_box(); h=bb.max.z-bb.min.z
    if abs(bb.min.z)>4 or not 730<h<1270 or len(m.get_editor_property('static_materials'))!=1:
        raise RuntimeError('Wrong tree units, pivot or slots: '+m.get_path_name())
    return m


def _material(u,kind,base,normal=None):
    e=u.EditorAssetLibrary; ed=u.MaterialEditingLibrary
    name='M_%s_%s'%(kind,hashlib.sha256(('leafmass-3'+base+(normal or '')).encode()).hexdigest()[:12])
    path=ROOT+'/'+name
    if e.does_asset_exist(path):
        m=e.load_asset(path)
        if not isinstance(m,u.Material) or str(e.get_metadata_tag(m,'RCForestGraph'))!=name:
            raise RuntimeError('Unexpected/incomplete forest material: '+path)
        return m
    m=u.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT,u.Material,u.MaterialFactoryNew())
    if not m: raise RuntimeError('Cannot create '+path)
    leaf=normal is None
    m.set_editor_property('two_sided',leaf)
    m.set_editor_property('tangent_space_normal',leaf)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    def expr(cls,x,y): return ed.create_material_expression(m,cls,x,y)
    w=expr(u.MaterialExpressionWorldPosition,-700,0)
    tex=expr(u.MaterialExpressionTextureCoordinate,-700,180) if leaf else None
    def custom(code,prop,y,inputs):
        c=expr(u.MaterialExpressionCustom,-300,y)
        # Keep world position as an explicit graph dependency. Read it through
        # the installed UE 5.8 typed helper rather than assuming the type the
        # Custom-node translator picks for its external position argument.
        c.set_editor_property('code','float3 W=WSDemote(GetWorldPosition(Parameters));\n'+code)
        c.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
        pins=[]
        for n,source in inputs:
            p=u.CustomInput(); p.set_editor_property('input_name',n); pins.append(p)
        c.set_editor_property('inputs',pins)
        if not all(ed.connect_material_expressions(source,'',c,n) for n,source in inputs) or not ed.connect_material_property(c,'',prop):
            raise RuntimeError('Forest shader connection failed: '+path)
    custom(base,u.MaterialProperty.MP_BASE_COLOR,0,[('P',w)]+([('T',tex)] if leaf else []))
    if normal: custom(normal,u.MaterialProperty.MP_NORMAL,200,[('P',w)])
    for j,(prop,v) in enumerate(((u.MaterialProperty.MP_ROUGHNESS,.87),(u.MaterialProperty.MP_SPECULAR,.18))):
        c=expr(u.MaterialExpressionConstant,-230,400+100*j)
        c.set_editor_property('r',v)
        if not ed.connect_material_property(c,'',prop): raise RuntimeError('Forest PBR connection: '+path)
    ed.recompile_material(m)
    e.set_metadata_tag(m,'RCForestGraph',name)
    if not e.save_loaded_asset(m,False): raise RuntimeError('Could not save '+path)
    return m


def assets(u):
    return ({k:_mesh(u,s) for k,s in SEEDS.items()},_material(u,'ForestCrown',CANOPY),
            _material(u,'ForestKarst',SLOPE,SLOPE_NORMAL))


def bind_ridges(u,actors,slope,undo):
    bound={}
    for a in actors:
        label=a.get_actor_label()
        if label not in ('RVDeco_RidgeMid','RVDeco_RidgeFar'): continue
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            if not c.static_mesh or c.static_mesh.get_name()!='KarstRidge': continue
            n=c.get_instance_count(); slots=c.get_num_materials()
            if not slots or not c.is_visible(): raise RuntimeError('Hidden or materialless hill: '+label)
            c.modify(); prev=list(c.get_editor_property('override_materials'))
            undo.append(lambda c=c,p=prev:c.set_editor_property('override_materials',p))
            for i in range(slots):
                c.set_material(i,slope)
                if c.get_material(i)!=slope: raise RuntimeError('Slope not bound: '+label)
            bound[label]=bound.get(label,0)+n
    if bound!={'RVDeco_RidgeMid':8,'RVDeco_RidgeFar':8}: raise RuntimeError('Incomplete slope bindings: '+str(bound))
    return bound
