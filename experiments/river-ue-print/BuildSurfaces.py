"""UE5 editor only. Generate non-destructive print masters and a material study level."""
import collections
import hashlib
import json
import re
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
BASE = '/Game/RiverAstra/L_RiverVillage_Astra'
STUDY = '/Game/RiverStudies/L_RiverVillage_Print'
TARGET = '/Game/RiverPrint/Surfaces'
MARK = 'RiverPrintSurface'
E, G = u.EditorAssetLibrary, u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
scene = u.get_editor_subsystem(u.EditorActorSubsystem)
sections = re.split(r'// @(\w+)\s*', (ROOT/'SurfacePrint.ush').read_text(encoding='utf-8-sig'))
blocks = dict(zip(sections[1::2], sections[2::2]))
# Steps, chroma, cut density, rim / glint, roughness target, tint.
profiles = {
    'Character': (6,1.20,.24,.78,.65,(1.04,1.,1.06)),
    'Hardware':  (6,.86,.35,.78,.42,(.89,.94,1.04)),
    'Stone':     (6,.86,.26,0.,.81,(1.04,.99,.97)),
    'Timber':    (7,.88,.27,0.,.76,(1.04,.98,.95)),
    'Masonry':   (6,.9,.28,0.,.86,(1.06,.995,.99)),
    'Canopy':    (6,.76,.23,.77,.77,(.94,.993,.95)),
    'Ground':    (7,.76,.23,0.,.75,(1.02,.985,.97)),
    'Water':     (6,.94,.21,.88,.21,(.88,1.,1.03)),
    'Foam':      (5,.69,.0,0.,.43,(1.,1.,.98)),
    'Sky':       (6,1.04,0.,0.,0.,(.96,1.,1.04))
}

def family(path):
    name=path.split('.')[-1].lower()
    if '/LocalRoster/' in path: return 'Character'
    if '/Weapons/' in path: return 'Hardware'
    if 'sky' in name: return 'Sky'
    if 'foam' in name: return 'Foam'
    if any(s in name for s in ('rivercurrent','rivershallows','shoalwater','olivecurrent')): return 'Water'
    if any(s in name for s in ('timber','trunk','sheath','bark','branch','rosewood','deck','watermark','pseudostem','island_tree_01','material_9','veranda')) and not name.endswith('leaves'): return 'Timber'
    if any(s in name for s in ('stone','slate','schist','riverbed','alluvial')): return 'Stone'
    if any(s in name for s in ('iron','brass','glass','lamp')): return 'Hardware'
    if any(s in name for s in ('mud','floodplain')) or name=='m_forest': return 'Ground'
    if any(s in name for s in ('heritage','plaster','roof','masonry','trim','finishes','mattress')): return 'Masonry'
    if any(s in name for s in ('forest','palm','banana','rachis','breeze','wild','canopy','leaves','understory','range')): return 'Canopy'
    raise RuntimeError('Classify this new surface explicitly: '+path)

def keep(obj, mark):
    E.set_metadata_tag(obj,MARK,mark)
    if not E.save_loaded_asset(obj,False): raise RuntimeError('Save failed '+obj.get_path_name())

def existing(dest, mark):
    if not E.does_asset_exist(dest): return None
    obj = E.load_asset(dest)
    if not obj or E.get_metadata_tag(obj,MARK)!=mark:
        raise RuntimeError('Preserving unknown or hand-authored asset '+dest)
    return obj

def prop(name):
    return getattr(u.MaterialProperty,'MP_'+name)

def source(m, name):
    p = prop(name)
    n = G.get_material_property_input_node(m,p)
    if not n: return None
    out = G.get_material_property_input_node_output_name(m,p)
    return (n,out)

def node(m, cls, x, y):
    return G.create_material_expression(m,getattr(u,'MaterialExpression'+cls),x,y)

def param(m, name, value, x, y):
    vector = isinstance(value,tuple)
    n = node(m,'VectorParameter' if vector else 'ScalarParameter',x,y)
    n.set_editor_property('parameter_name','Print_'+name)
    n.set_editor_property('group','01 Print Studio')
    n.set_editor_property('default_value',u.LinearColor(*value,1.) if vector else float(value))
    return n,''

def wire(m, name, desc, code, inputs, x, y, scalar=False, replace=False):
    n = source(m,name)[0] if replace else node(m,'Custom',x,y)
    if replace:
        if not isinstance(n,u.MaterialExpressionCustom) or n.get_editor_property('description')!=desc:
            raise RuntimeError('Preserving hand-edited '+m.get_path_name())
    else:
        n.set_editor_property('description',desc)
        n.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1 if scalar else u.CustomMaterialOutputType.CMOT_FLOAT3)
        pins=[]
        for key in inputs:
            slot=u.CustomInput()
            slot.set_editor_property('input_name',key)
            pins.append(slot)
        n.set_editor_property('inputs',pins)
        for key,(old,output) in inputs.items():
            if not G.connect_material_expressions(old,output,n,key):
                if output!='RGB' or not G.connect_material_expressions(old,'',n,key):
                    raise RuntimeError('Input '+key+' '+old.get_name()+':'+output)
    n.set_editor_property('code',code)
    if not G.connect_material_property(n,'',prop(name)): raise RuntimeError('Wire '+desc)

def bake(m,kind,refresh):
    steps,chroma,cut,rim,matte,tint = profiles[kind]
    is_sky = kind=='Sky'
    code = blocks['Sky'] if is_sky else blocks['Common']+blocks[kind]+blocks['Finish']
    main = 'EMISSIVE_COLOR' if is_sky else 'BASE_COLOR'
    args={}
    if not refresh:
        args['InkSource']=source(m,main)
        params=[('Mix',1.),('Steps',steps),('Chroma',chroma),('Tint',tint)]
        if not is_sky:
            params.extend([('Key',(-.72235,.114409,.681998)),('Cut',cut)])
            if kind in ('Character','Hardware','Canopy','Water'): params.append(('Rim',rim))
            args['InkNormal']=node(m,'PixelNormalWS',-1080,1010),''
            args['InkView']=node(m,'CameraVectorWS',-1080,1120),''
            if kind=='Character':args['InkUV']=node(m,'TextureCoordinate',-1090,1240),''
            if kind in ('Stone','Masonry','Ground','Timber'):args['InkPos']=node(m,'WorldPosition',-1090,1260),''
        for i,(key,v) in enumerate(params):
            args['Ink'+key]=param(m,key,v,-790,910+i*190)
    wire(m,main,'Print | '+kind,code,args,-355,1040,replace=refresh)
    # One bounce colour per surface, below the direct light. Keep the existing
    # emitted colour and skip transparent, water and unlit materials.
    fill={'Character':1550.,'Timber':850.,'Stone':940.,'Masonry':910.,'Canopy':650.,'Ground':740.}
    if kind in fill:
        old=source(m,'EMISSIVE_COLOR')
        wired=bool(old and isinstance(old[0],u.MaterialExpressionCustom) and old[0].get_editor_property('description')=='Print | sky ink')
        pins={}
        if not wired:
            ink=source(m,main)[0]
            def pin(key):
                return G.get_inputs_for_material_expression(m,ink)[next(i for i,v in enumerate(ink.get_editor_property('inputs')) if str(v.get_editor_property('input_name'))==key)],''
            pins['OriginalGlow']=old or (node(m,'Constant3Vector',-1030,2980),'')
            pins['InkAlbedo']=ink,''
            pins['InkNormal']=pin('InkNormal')
            pins['InkKey']=pin('InkKey')
            pins['InkView']=pin('InkView')
            pins['MixAmt']=pin('InkMix')
            pins['InkFill']=param(m,'Fill',fill[kind],-720,2760)
            pins['InkEdge']=pin('InkRim') if kind=='Character' else (node(m,'Constant',-760,3000),'')
        wire(m,'EMISSIVE_COLOR','Print | sky ink',blocks['Bounce'],pins,-275,2670,replace=wired)
    if not is_sky and not refresh:
        rough=source(m,'ROUGHNESS')
        if rough:
            target=param(m,'Matte',matte,-830,2270)
            wire(m,'ROUGHNESS','Print | finish','return lerp(RawR, saturate(Matte), saturate(MixAmt)*0.48);',
                 dict(RawR=rough,Matte=target,MixAmt=args['InkMix']),-350,2080,scalar=True)
    G.recompile_material(m)

def asset_id(path):
    return hashlib.sha256(path.encode()).hexdigest()[:8]

memo={}
def variant(src,kind,leaf=False):
    path=src.get_path_name()
    key=(path,kind,leaf)
    if key in memo:return memo[key]
    label=re.sub('[^A-Za-z0-9_]','_',src.get_name())+'_'+asset_id(path)
    kindroot=TARGET+'/'+kind
    if isinstance(src,u.MaterialInstance):
        parent=variant(src.get_editor_property('parent'),kind)
        dest=kindroot+('/MI_' if leaf else '/Parents/MI_')+label
        obj=existing(dest,path)
        if not obj:
            obj=E.duplicate_loaded_asset(src,dest)
            if not obj:raise RuntimeError('Copy instance '+path)
            G.set_material_instance_parent(obj,parent)
            G.update_material_instance(obj)
            keep(obj,path)
        if obj.get_editor_property('parent')!=parent:raise RuntimeError('Changed parent '+dest)
    elif leaf:
        parent=variant(src,kind)
        dest=kindroot+'/MI_'+label
        obj=existing(dest,path)
        if not obj:
            obj=AT.create_asset(dest.split('/')[-1],kindroot,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
            G.set_material_instance_parent(obj,parent)
            G.update_material_instance(obj)
            keep(obj,path)
        if obj.get_editor_property('parent')!=parent:raise RuntimeError('Changed parent '+dest)
    else:
        dest=kindroot+'/Parents/M_'+label
        obj=existing(dest,path)
        refresh=bool(obj)
        if not obj:
            obj=E.duplicate_loaded_asset(src,dest)
            if not obj:raise RuntimeError('Copy master '+path)
        bake(obj,kind,refresh)
        keep(obj,path)
    memo[key]=obj
    return obj

def slots(actors):
    for a in actors:
        for comp in a.get_components_by_class(u.MeshComponent):
            for i,m in enumerate(comp.get_materials()):
                if m:yield comp,i,m

def gather(actors):
    materials={m.get_path_name():m for comp,i,m in slots(actors)}
    for sk in ['/Game/LocalRoster/SK_'+part+'0'+str(i) for part in 'RV' for i in (1,2,3)]+['/Game/Weapons/Rifle/Meshes/SKM_Rifle']:
        for slot in E.load_asset(sk).get_editor_property('materials'):
            m=slot.material_interface
            materials[m.get_path_name()]=m
    return materials

def layout(actors):
    # Names, transforms, meshes, instancing and collision. Material overrides are deliberately excluded.
    out=[]
    for actor in actors:
        t=actor.get_actor_transform()
        row=[actor.get_actor_label(),actor.get_class().get_name(),list(t.translation.to_tuple()),list(t.rotation.to_tuple()),list(t.scale3d.to_tuple())]
        for comp in actor.get_components_by_class(u.StaticMeshComponent):
            mesh=comp.get_editor_property('static_mesh')
            row.append([mesh.get_path_name() if mesh else '',comp.get_instance_count() if isinstance(comp,u.InstancedStaticMeshComponent) else 1,str(comp.get_collision_enabled())])
        out.append(json.dumps(row,sort_keys=True))
    return hashlib.sha256('\n'.join(sorted(out)).encode()).hexdigest()

def build():
    if not levels.load_level(BASE):raise RuntimeError('Source level not loaded')
    actors=scene.get_all_level_actors()
    before=layout(actors)
    materials=gather(actors)
    pairs={}
    for path in sorted(materials):
        kind=family(path)
        u.log('Print surface '+kind+' '+path)
        pairs[path]=variant(materials[path],kind,True)
    if len(set(pairs.values()))!=len(pairs):raise RuntimeError('Material pairs must be reversible')
    records=['// Generated by BuildSurfaces.py. Source surface, print instance.']
    for path,obj in pairs.items():
        records.append('{TEXT("'+path+'"),TEXT("'+obj.get_path_name()+'")},')
    header=ROOT/'Source/RiverCombat/RiverSurfacePairs.inl'
    data='\n'.join(records)+'\n'
    if not header.exists() or header.read_text()!=data:header.write_text(data,encoding='utf8')
    first = not (ROOT/'Content/RiverStudies/L_RiverVillage_Print.umap').exists()
    if first:
        # Save As first. No source packages or mesh defaults are ever written.
        if not u.EditorLoadingAndSavingUtils.save_map(editor.get_editor_world(),STUDY): raise RuntimeError('Save As failed')
    if not levels.load_level(STUDY): raise RuntimeError('Cannot open the study')
    if editor.get_editor_world().get_path_name().split('.')[0]!=STUDY:raise RuntimeError('Wrong world')
    if first:
        for comp,i,orig in list(slots(scene.get_all_level_actors())):
            comp.modify()
            comp.set_material(i,pairs[orig.get_path_name()])
        if not levels.save_current_level():raise RuntimeError('Saving study failed')
    if not levels.load_level(STUDY):raise RuntimeError('Study did not load')
    actors=scene.get_all_level_actors()
    after=layout(actors)
    counts=collections.Counter()
    lookup={v.get_path_name():family(k) for k,v in pairs.items()}
    for comp,i,m in slots(actors):
        counts[lookup[m.get_path_name()]]+=1
    if before!=after: raise RuntimeError('Study layout differs. Preserve artist edits and review before proceeding.')
    report=dict(actors=len(actors),layout=before,classes=counts,bindings=len(pairs),masters=sum(isinstance(o,u.Material) for o in memo.values()),slots=sum(counts.values()))
    (ROOT/'Saved'/'PrintSurfaces.json').write_text(json.dumps(report,indent=2))
    u.log('SURFACES BUILT '+json.dumps(report))

build()
