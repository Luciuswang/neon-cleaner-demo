"""Astra-only stone pass. The caller owns the level, save and capture."""
import hashlib
import json
import struct
import tempfile
from pathlib import Path

from astra_stone_shape import wall, outcrop
from bake_fieldstone import glb
from concept_walls import TARGETS as CONCEPT_WALLS

# Include the four short returns visible from the bridge and the reverse approach.
# These inherited facades use a different asset family than the six long runs.
TARGETS = {**CONCEPT_WALLS,
           'RN_Fitted_cover--1--13': (1217,(360,65,130)),
           'RN_Fitted_cover-1--13': (1218,(360,65,130)),
           'RN_Fitted_outer-cover--1--13': (1219,(260,110,140)),
           'RN_Fitted_outer-cover-1-8': (1220,(260,110,140))}


WORLD = '/Game/RiverAstra/L_RiverVillage_Astra'
ROOT = '/Game/RiverAstra/AS_Stone'
TAG = 'AS_Schist'
SOURCE = 'RB_FracturedOutcrops'
SCAN = '/Game/RiverNative/BendScans/T_dry_riverbed_rock_'


def _bytes(name, q):
    """Reuse the native GLB writer and pack all three independent colour channels."""
    class Buffer:
        def write_bytes(self, data):
            self.data = bytearray(data)
    buf = Buffer()
    glb(buf,name,(q.p,q.f,q.uv,[],[0.]*len(q.p)))
    data = buf.data
    size, = struct.unpack_from('<I',data,12)
    doc = json.loads(data[20:20+size])
    attr = doc['meshes'][0]['primitives'][0]['attributes']['COLOR_0']
    acc = doc['accessors'][attr]
    view = doc['bufferViews'][acc['bufferView']]
    if (acc['type'],acc['componentType'],acc['count'],view['byteLength']) != (
            'VEC4',5126,len(q.color),16*len(q.p)):
        raise ValueError('Unexpected GLB vertex colour layout')
    offset = 28+size+view['byteOffset']
    for i,rgb in enumerate(q.color):
        struct.pack_into('<3f',data,offset+16*i,*rgb)
    return data


def _mesh(u,name,q):
    e = u.EditorAssetLibrary
    data = _bytes(name,q)
    folder = ROOT+'/'+name+'_'+hashlib.sha256(data).hexdigest()[:12]
    def find():
        paths = e.list_assets(folder,True,False) if e.does_directory_exist(folder) else []
        return [m for p in paths if isinstance((m:=e.load_asset(p)),u.StaticMesh)]
    hits = find()
    if not hits:
        with tempfile.TemporaryDirectory(prefix='AS_stone_') as temp:
            file = Path(temp)/(name+'.glb')
            file.write_bytes(data)
            task = u.AssetImportTask()
            for k,v in dict(filename=str(file),destination_path=folder,
                            automated=True,replace_existing=False,save=True).items():
                task.set_editor_property(k,v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            hits = find()
    if len(hits)!=1 or not hits[0].get_path_name().startswith(folder+'/'):
        raise RuntimeError('Expected one AS_ static mesh in '+folder)
    mesh = hits[0]
    bb = mesh.get_bounding_box()
    for k,axis in zip('xyz',zip(*q.p)):
        # Interchange converts glTF's handedness. With bake_fieldstone's
        # (x,z,-y) basis the local Y extrema exchange signs on import.
        lo,hi = (-max(axis),-min(axis)) if k=='y' else (min(axis),max(axis))
        if max(abs(getattr(bb.min,k)-lo),abs(getattr(bb.max,k)-hi))>.8:
            raise RuntimeError('Imported pivot or units differ on '+name+' '+k)
    if len(mesh.get_editor_property('static_materials'))!=1:
        raise RuntimeError('Unexpected stone material slots: '+name)
    return mesh,dict(mesh=mesh.get_path_name(),triangles=len(q.f),pieces=dict(q.count))


# One physically lit, opaque stone surface. The local bedding direction follows
# the cut stone, including the tilted toe blocks. Ground stain and saturation
# instead follow elevation, using the original stream datum of -18 cm.
WORLD_POS = 'float3 W=WSDemote(GetWorldPosition(Parameters));\n'
PIGMENT = WORLD_POS+"""
float lum = dot(Albedo,float3(.25,.62,.13));
float grain = dot(Fines,float3(.25,.62,.13));
float tone = saturate(VC.r*.96+.055);
float cleft = saturate(VC.g);
float stain = .45+.23*sin(dot(W,float3(.037,.052,.061)))+.21*sin(W.y*.11-W.x*.041+lum*7.)+.46*grain;
float iron = smoothstep(.34,.73,stain*.56+.64*tone);
float3 mineral = lerp(float3(.70,.79,.89),float3(1.14,.94,.72),iron);
float3 base = (lerp(Albedo,lum.xxx,.78)*.94+.026)*mineral*lerp(.65,1.23,tone);
base *= clamp(.81+grain*1.65,.78,1.39);
float bed = VC.b*8.4+lum*.35+grain*.26+.043*sin(W.x*.29+W.y*.072);
float width = clamp(fwidth(bed),.002,.5);
float bandMask = 1.-smoothstep(.012,.052+width,abs(frac(bed)-.5));
float seam = bandMask*saturate(1.-width*3.)*smoothstep(.28,.79,stain);
base *= 1.-.41*seam;
float quartz = smoothstep(.235,.37,grain+.40*lum+.035*stain)*smoothstep(.50,.87,cleft);
base = lerp(base,float3(.42,.398,.353),quartz*.56);
float crust = smoothstep(.78,.92,stain+.37*lum)*smoothstep(.22,.56,tone);
base = lerp(base,float3(.217,.197,.101)*(.62+grain*3.),crust*.56);
float mottling=sin(W.x*.19+W.z*.22+grain*13.)+cos(W.y*.24-W.z*.16+lum*19.);
float lichens=smoothstep(.69,1.01,stain+.085*mottling+grain*.52);
base=lerp(base,float3(.163,.172,.059)*(.46+4.*grain),lichens*.61);
base=lerp(base,float3(.375,.369,.287),smoothstep(.84,1.03,crust+grain*.7)*smoothstep(.21,.37,lum+grain)*.55);
float foot = 1.-smoothstep(0.,47.,W.z+stain*20.-lum*25.);
float wet = 1.-smoothstep(-19.,-5.,W.z+stain*6.);
base = lerp(base,base*float3(.72,.61,.47),foot*.73);
return saturate(base*lerp(.62,1.,cleft)*lerp(1.,.52,wet));
"""
ROUGH = WORLD_POS+"""
float wet = 1.-smoothstep(-19.,-6.,W.z+R*5.);
return lerp(.49+.40*R,.21+.19*R,wet);
"""
NORMAL = 'return normalize(float3(N.xy*1.05+FineNormal.xy*.68,max(.18,N.z)));'


def _material(u):
    e,ed = u.EditorAssetLibrary,u.MaterialEditingLibrary
    name = 'AS_M_Schist_'+hashlib.sha256((PIGMENT+ROUGH+NORMAL+SCAN).encode()).hexdigest()[:12]
    path = ROOT+'/'+name
    if e.does_asset_exist(path):
        mat = e.load_asset(path)
        if not isinstance(mat,u.Material) or str(e.get_metadata_tag(mat,'AS_PBR'))!=name:
            raise RuntimeError('Unexpected or incomplete AS_ material: '+path)
        return mat
    scans = [e.load_asset(SCAN+suffix) for suffix in ('Color','Normal','ARM')]
    if not all(scans):
        raise RuntimeError('Missing native creek stone scans')
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT,u.Material,u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError('Could not create '+path)
    mat.set_editor_property('used_with_instanced_static_meshes',True)
    mat.set_editor_property('used_with_nanite',True)
    def node(kind,x,y):
        return ed.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),x,y)
    w = node('WorldPosition',-900,-260)
    v = node('VertexColor',-900,-80)
    uv = node('TextureCoordinate',-1150,320)
    fine = node('TextureCoordinate',-1150,1130)
    fine.set_editor_property('u_tiling',3.71)
    fine.set_editor_property('v_tiling',3.71)
    def sample(i,st,detail=False):
        s = node('TextureSample',-850,160+i*310+(930 if detail else 0))
        s.set_editor_property('texture',scans[i])
        s.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+st))
        if not ed.connect_material_expressions(fine if detail else uv,'',s,'UVs'):
            raise RuntimeError('Failed AS_ UV connection')
        return s
    def output(code,pins,prop,y):
        c = node('Custom',-400,y)
        c.set_editor_property('code',code)
        typ = u.CustomMaterialOutputType
        c.set_editor_property('output_type',typ.CMOT_FLOAT1 if prop=='ROUGHNESS' else typ.CMOT_FLOAT3)
        inputs = []
        for label,_,_ in pins:
            p = u.CustomInput()
            p.set_editor_property('input_name',label)
            inputs.append(p)
        c.set_editor_property('inputs',inputs)
        for label,src,pin in pins:
            if not ed.connect_material_expressions(src,pin,c,label):
                raise RuntimeError('Failed AS_ shader input '+label)
        if not ed.connect_material_property(c,'',getattr(u.MaterialProperty,'MP_'+prop)):
            raise RuntimeError('Failed AS_ shader output '+prop)
    output(PIGMENT,[('P',w,''),('VC',v,''),('Albedo',sample(0,'COLOR'),'RGB'),
                    ('Fines',sample(0,'COLOR',True),'RGB')],'BASE_COLOR',-50)
    output(NORMAL,[('N',sample(1,'NORMAL'),'RGB'),
                   ('FineNormal',sample(1,'NORMAL',True),'RGB')],'NORMAL',320)
    output(ROUGH,[('P',w,''),('R',sample(2,'MASKS'),'G')],'ROUGHNESS',630)
    ed.recompile_material(mat)
    e.set_metadata_tag(mat,'AS_PBR',name)
    if not e.save_loaded_asset(mat,False):
        raise RuntimeError('Could not save '+path)
    return mat


def apply():
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0]!=WORLD:
        raise RuntimeError('Astra stone requires the saved sibling copy '+WORLD)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    prefix = world.get_path_name()+':PersistentLevel.'
    all_actors = [a for a in actors.get_all_level_actors() if a.get_path_name().startswith(prefix)]
    prev = [a for a in all_actors if a.actor_has_tag(TAG)]
    sources = {}
    for a in all_actors:
        label = a.get_actor_label()
        if label not in TARGETS and label!=SOURCE:
            continue
        if label in sources or not isinstance(a,u.StaticMeshActor):
            raise RuntimeError('Ambiguous source '+label)
        if label==SOURCE:
            c, = a.get_components_by_class(u.InstancedStaticMeshComponent)
        else:
            if not a.actor_has_tag('RF_FittedBankWalls'):
                raise RuntimeError('Wrong wall tag '+label)
            c = a.static_mesh_component
        if (not c.static_mesh or not c.get_material(0) or
                c.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION or
                (not prev and not c.is_visible())):
            raise RuntimeError('Expected visible non-colliding source '+label)
        sources[label] = (a,c)
    if set(sources)!=set(TARGETS)|{SOURCE}:
        raise RuntimeError('Missing stone sources: '+str((set(TARGETS)|{SOURCE})-sources.keys()))

    plans,stats = [],{}
    for label,(seed,dims) in TARGETS.items():
        a,c = sources[label]
        pos,rot,scale = a.get_actor_location(),a.get_actor_rotation(),a.get_actor_scale3d()
        if max(abs(rot.pitch),abs(rot.roll),abs(scale.x-1),abs(scale.y-1),abs(scale.z-1))>.01:
            raise RuntimeError('Unexpected inherited wall scale or inclination '+label)
        q = wall(seed,dims,(pos.x,pos.y,pos.z),rot.yaw)
        mesh,stats[label] = _mesh(u,'AS_Wall_%s'%seed,q)
        plans.append(('AS_Wall_%s'%seed,pos,rot,mesh))

    # Keep every stream transform, including small stones. Only the large
    # fraction switches mesh. No dry point bars, bed, water or hill actors.
    src = sources[SOURCE][1]
    bb = src.static_mesh.get_bounding_box()
    if any(abs(getattr(pt,k)-value)>.9 for pt,value in ((bb.min,-50),(bb.max,50)) for k in 'xyz'):
        raise RuntimeError('Unexpected inherited outcrop pivot')
    buckets = [[] for _ in range(5)]
    for i in range(src.get_instance_count()):
        tr = src.get_instance_transform(i,world_space=True)
        size = max(abs(tr.scale3d.x),abs(tr.scale3d.y))*100.
        idx = 1+(i*13+i//7)%4 if size>=68. else 0
        buckets[idx].append(tr)
    if not any(buckets[1:]):
        raise RuntimeError('No large outcrop transforms')
    mat = _material(u)
    batches = []
    for i,transforms in enumerate(buckets):
        if not transforms:
            continue
        name = 'AS_Outcrop_%d'%i
        if i:
            mesh,stats[name] = _mesh(u,name,outcrop(i-1))
        else:
            mesh = src.static_mesh
            stats[name] = dict(mesh=mesh.get_path_name(),retained_small_stone=True)
        stats[name]['instances'] = len(transforms)
        batches.append((name,mesh,mat if i else src.get_material(0),transforms))

    new,muted = [],[]
    def spawn(label,pos,rot):
        a = actors.spawn_actor_from_class(u.StaticMeshActor,pos,rot)
        if not a:
            raise RuntimeError('Could not stage '+label)
        new.append(a)
        a.set_actor_label(label)
        a.set_folder_path('Astra/Stone')
        a.set_editor_property('tags',[u.Name(TAG)])
        a.set_actor_enable_collision(False)
        a.static_mesh_component.set_collision_profile_name('NoCollision')
        return a
    def bind(c,mesh,material):
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(mesh)
        c.set_material(0,material)
        c.set_collision_profile_name('NoCollision')
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_editor_property('can_ever_affect_navigation',False)
        if (c.static_mesh!=mesh or c.get_material(0)!=material or
                c.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION or
                c.get_editor_property('can_ever_affect_navigation') or not c.is_visible()):
            raise RuntimeError('AS_ stone binding failed '+c.get_path_name())
    try:
        for name,pos,rot,mesh in plans:
            bind(spawn(name,pos,rot).static_mesh_component,mesh,mat)
        host = spawn('AS_JointedStream',u.Vector(),u.Rotator())
        sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
        cls = u.InstancedStaticMeshComponent
        for name,mesh,material,transforms in batches:
            before = {c.get_name() for c in host.get_components_by_class(cls)}
            h = sub.k2_gather_subobject_data_for_instance(host)[0]
            sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=h,new_class=cls,blueprint_context=None))
            c, = [c for c in host.get_components_by_class(cls) if c.get_name() not in before]
            bind(c,mesh,material)
            c.add_instances(transforms,False,True,False)
            if c.get_instance_count()!=len(transforms):
                raise RuntimeError('AS_ instance count mismatch '+name)
        # Visibility is the sole write to the inherited display components.
        for _,c in sources.values():
            if c.is_visible():
                c.modify()
                muted.append(c)
                c.set_visibility(False,False)
                if c.is_visible():
                    raise RuntimeError('Source did not hide '+c.get_path_name())
    except Exception:
        for c in muted:
            c.set_visibility(True,False)
        for a in new:
            actors.destroy_actor(a)
        raise
    for a in prev:
        if not actors.destroy_actor(a):
            raise RuntimeError('Could not retire previous AS_ host')
    return dict(ok=True,world=WORLD,map_saved=False,material=mat.get_path_name(),
                walls=len(plans),actors=len(new),mesh_batches=len(plans)+len(batches),
                large_outcrops=sum(map(len,buckets[1:])),retained_small=len(buckets[0]),
                muted_sources=list(sources),assets=stats)
