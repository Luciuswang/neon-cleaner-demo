"""Replace the visible shells of the signed stone covers, retaining their collision."""
import json,math,os
from pathlib import Path
import unreal as u
HERE=Path(__file__).parent
SAMPLE={'cover--1-8':'fitted','bank-screen-east-mid':'rubble','cover-1--13':'rubble'}
BASE_MAT='M_FittedBankLimestone'
SPLIT_MAT='M_SplitFieldstoneDamp'
# Fable source: stone-split-damp-mat-1211. Vertex red carries one tone per stone.
SPLIT_COLOR='''float3 p = W * 0.004;
float n = sin(p.x * 1.7 + sin(p.z * 2.3 + p.y) * 2.0) * sin(p.y * 1.3 + sin(p.x * 1.9) * 2.0) * 0.5 + 0.5;
float s = frac(V.r * 7.31);
float3 tint = lerp(float3(0.50, 0.42, 0.34), float3(0.68, 0.61, 0.52), V.r);
tint *= lerp(0.80, 1.05, s);
float3 col = C * tint * 1.25;
float grey = dot(col,float3(.299,.587,.114));
col = lerp(grey.xxx,col,.36)*float3(1.025,1.,.97);
col += float3(.041,.039,.035)*(1.-smoothstep(0.,.18,grey));
float damp = saturate(1.0 - (W.z + (n - 0.5) * 60.0 + (s - 0.5) * 40.0) / 110.0);
col *= lerp(1.0, 0.55, damp * damp);
float lum = dot(C, float3(0.3, 0.59, 0.11));
float lichen = smoothstep(0.72, 0.9, n * (0.6 + 0.4 * s)) * (1.0 - smoothstep(0.1, 0.35, lum)) * (1.0 - damp);
col = lerp(col, lum * float3(0.62, 0.66, 0.30), lichen * 0.45);
return col;'''

def _records():
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0]!='/Game/RiverNative/L_RiverVillage':
        raise RuntimeError('Bank masonry requires the saved L_RiverVillage map')
    f=os.environ.get('RIVER_LAYOUT') or HERE.resolve().parents[2]/'.local/river-native-village-1211/view01/layout.json'
    layout=json.loads(Path(f).read_text(encoding='utf-8-sig'))
    return [w for w in layout['walls'] if not w.get('houseId') and not w.get('profile')]+layout['bankScreens']

def _mesh(wi,w,build,bake):
    length,depth=100*max(w['w'],w['d']),100*min(w['w'],w['d'])
    style=SAMPLE.get(w['id'],'baseline')
    shape=build(length,depth,100*w['h'],4728+wi,style)
    mesh,rotation=bake(wi,shape,length,'C' if style=='baseline' else 'Split01')
    return mesh,rotation,len(shape[1]),style

def load(name):
    p=HERE/(name+'.py');d={'__name__':name,'__file__':str(p)}
    exec(compile(p.read_bytes(),str(p),'exec'),d);return d

def material(split=False):
    e=u.EditorAssetLibrary;m=u.MaterialEditingLibrary
    name=SPLIT_MAT if split else BASE_MAT;folder='/Game/RiverNative/Materials'
    revision='split-damp-2' if split else '6'
    obj=e.load_asset(folder+'/'+name) if e.does_asset_exist(folder+'/'+name) else None
    # An existing shared limestone graph is read-only, including during a rebuild.
    if obj and (not split or e.get_metadata_tag(obj,'SurfaceRevision')==revision):return obj
    if split:
        maps=[e.load_asset('/Game/RiverNative/BendScans/T_dry_riverbed_rock_'+ch) for ch in ('Color','Normal','ARM')]
        if not all(maps):raise RuntimeError('Missing existing dry riverbed rock scans for '+name)
    else:maps=load('creek_microsurface')['scans']('dry_riverbed_rock')
    if obj:m.delete_all_material_expressions(obj)
    else:obj=u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    def node(s):return m.create_material_expression(obj,getattr(u,'MaterialExpression'+s))
    def fx(code,ins,n):
        c=node('Custom');c.set_editor_property('code',code);c.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(n)))
        pins=[]
        for key,src,out in ins:
            pin=u.CustomInput();pin.set_editor_property('input_name',key);pins.append(pin)
        c.set_editor_property('inputs',pins)
        for key,src,out in ins:assert m.connect_material_expressions(src,out,c,key)
        return c
    color,normal,arm=maps
    uv=node('TextureCoordinate');w=node('WorldPosition');v=node('VertexColor')
    def sample(texture,st):
        s=node('TextureSample');s.set_editor_property('texture',texture);s.set_editor_property('sampler_type',st)
        assert m.connect_material_expressions(uv,'',s,'UVs');return s
    c=sample(color,u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    n=sample(normal,u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    r=sample(arm,u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    cs=fx(SPLIT_COLOR if split else '''float lum=dot(C,float3(.26,.56,.18));float t=V.r;
        float patch=sin(W.y*.016+sin(W.x*.031))+cos(W.z*.071+W.x*.018)+lum*4.;
        float moss=saturate((patch-.65)*.8)*(.72-.47*smoothstep(12.,140.,W.z));
        float3 rock=(float3(.042,.042,.034)+lerp(C,lum.xxx,.54)*float3(.82,.78,.68))*lerp(.75,1.29,t);
        rock*=lerp(float3(.91,.95,1.01),float3(1.08,1.,.86),t);
        float crust=smoothstep(1.72,2.19,patch+1.05*lum)*smoothstep(.28,.67,t);
        rock=lerp(rock,float3(.16,.152,.113)*(1.+.8*lum),crust*.47);
        return lerp(rock,rock*float3(.47,.64,.31),moss);''',
        [('C',c,'RGB'),('V',v,''),('W',w,'')],3)
    nr=fx('return normalize(float3(N.xy*.62,N.z));',[('N',n,'RGB')],3)
    rough=fx('return .61+.27*R;',[('R',r,'G')],1)
    for prop,src in [('BASE_COLOR',cs),('NORMAL',nr),('ROUGHNESS',rough)]:
        assert m.connect_material_property(src,'',getattr(u.MaterialProperty,'MP_'+prop))
    m.recompile_material(obj);e.set_metadata_tag(obj,'SurfaceRevision',revision);assert e.save_loaded_asset(obj,False)
    return obj

def apply_sample():
    """Persisted map: update mesh and slot 0 on only the three sample shells. Caller saves."""
    records=_records()
    actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    build,bake=load('fitted_fieldstone')['build_wall'],load('bake_fieldstone')['get']
    pending=[];qa=[]
    for wi,w in enumerate(records):
        if w['id'] not in SAMPLE:continue
        label='RN_Fitted_'+w['id']
        selected=[a for a in actors if a.actor_has_tag('RF_FittedBankWalls') and a.get_actor_label()==label]
        if len(selected)!=1:raise RuntimeError('Expected one tagged shell: '+label)
        a=selected[0];c=a.static_mesh_component;prior=c.static_mesh;mat=c.get_material(0)
        if not prior or c.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION or not mat or mat.get_name() not in (BASE_MAT,SPLIT_MAT):
            raise RuntimeError('Unexpected mesh/collision/material on '+label)
        sm,rotation,tris,style=_mesh(wi,w,build,bake)
        pb=prior.get_bounding_box()
        if (pb.max.x-pb.min.x>pb.max.y-pb.min.y)!=(rotation==0):raise RuntimeError('Imported axis changed: '+label)
        pending.append((c,prior,sm,mat))
        qa.append(dict(id=w['id'],style=style,triangles=tris,mesh=sm.get_path_name(),material=SPLIT_MAT))
    if len(pending)!=len(SAMPLE):raise RuntimeError('Sample records missing')
    damp_mat=material(split=True)
    applied=[]
    try:
        for row,(c,prior,sm,old_mat) in zip(qa,pending):
            row['changed']=sm!=prior or old_mat!=damp_mat
            if not row['changed']:continue
            c.modify();applied.append((c,prior,list(c.get_editor_property('override_materials'))))
            if sm!=prior:c.set_static_mesh(sm)
            if c.get_material(0)!=damp_mat:c.set_material(0,damp_mat)
            if c.static_mesh!=sm or c.get_material(0)!=damp_mat:raise RuntimeError('Sample mesh/material swap failed')
    except Exception:
        for c,prior,overrides in reversed(applied):
            if c.static_mesh!=prior:c.set_static_mesh(prior)
            c.set_editor_property('override_materials',overrides)
        raise
    u.log('RF_FIELDSTONE_SAMPLE_READY shells=3 changed=%d collisions=untouched material=%s'%(len(applied),SPLIT_MAT))
    return qa

def run():
    records=_records()
    base_mat=material();damp_mat=material(split=True);build=load('fitted_fieldstone')['build_wall']
    actors=u.get_editor_subsystem(u.EditorActorSubsystem);old=list(actors.get_all_level_actors())
    bake=load('bake_fieldstone')['get'];staged=[];matched={};qa=[]
    try:
        for wi,w in enumerate(records):
            x,y,z=[w[k]*100 for k in ('x','z','y')]
            dx,dy,h=[w[k]*100 for k in ('w','d','h')]
            members=[]
            for a in old:
                if not a.get_actor_label().startswith('Fieldstone_'):continue
                p=a.get_actor_location()
                if abs(p.x-x)<=dx/2+1 and abs(p.y-y)<=dy/2+1:members.append(a)
            assert members, w['id']
            for a in members:
                assert a.get_name() not in matched
                matched[a.get_name()]=a
            sm,rotation,tris,style=_mesh(wi,w,build,bake)
            a=actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(x,y,z-h/2),u.Rotator(yaw=(90 if dy>dx else 0)+rotation))
            staged.append(a);a.set_actor_label('RN_Fitted_'+w['id']);a.set_folder_path('Village surfaces/Bank masonry')
            a.set_editor_property('tags',[u.Name('RF_FittedBankWalls')])
            c=a.static_mesh_component;c.set_static_mesh(sm)
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            mat=damp_mat if w['id'] in SAMPLE else base_mat
            c.set_material(0,mat)
            if c.get_material(0)!=mat:raise RuntimeError('Bank material assignment failed: '+w['id'])
            qa.append({'id':w['id'],'style':style,'triangles':tris,'protectedPieces':len(members),'mesh':sm.get_path_name(),'material':mat.get_name()})
        assert len(matched)==sum(a.get_actor_label().startswith('Fieldstone_') for a in old)
    except Exception:
        for a in staged:actors.destroy_actor(a)
        raise
    for a in old:
        if a.actor_has_tag('RF_FittedBankWalls'):actors.destroy_actor(a)
    for a in matched.values():
        c=a.static_mesh_component;c.modify();c.set_visibility(False,True)
        assert c.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION
    return qa
