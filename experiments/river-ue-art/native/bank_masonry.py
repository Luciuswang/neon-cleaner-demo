"""Replace the visible shells of the signed stone covers, retaining their collision."""
import json,math,os
from pathlib import Path
import unreal as u
HERE=Path(__file__).parent
def load(name):
    p=HERE/(name+'.py');d={'__name__':name,'__file__':str(p)}
    exec(compile(p.read_bytes(),str(p),'exec'),d);return d

def material():
    e=u.EditorAssetLibrary;m=u.MaterialEditingLibrary
    name='M_FittedBankLimestone';folder='/Game/RiverNative/Materials'
    obj=e.load_asset(folder+'/'+name) if e.does_asset_exist(folder+'/'+name) else None
    if obj and e.get_metadata_tag(obj,'SurfaceRevision')=='6':return obj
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
    color,normal,arm=load('creek_microsurface')['scans']('dry_riverbed_rock')
    uv=node('TextureCoordinate');w=node('WorldPosition');v=node('VertexColor')
    def sample(texture,st):
        s=node('TextureSample');s.set_editor_property('texture',texture);s.set_editor_property('sampler_type',st)
        assert m.connect_material_expressions(uv,'',s,'UVs');return s
    c=sample(color,u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    n=sample(normal,u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    r=sample(arm,u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    cs=fx('''float lum=dot(C,float3(.26,.56,.18));float t=V.r;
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
    m.recompile_material(obj);e.set_metadata_tag(obj,'SurfaceRevision','6');assert e.save_loaded_asset(obj,False)
    return obj

def run():
    layout=json.loads(Path(os.environ['RIVER_LAYOUT']).read_text(encoding='utf-8-sig'))
    records=[w for w in layout['walls'] if not w.get('houseId') and not w.get('profile')]+layout['bankScreens']
    mat=material();build=load('fitted_fieldstone')['build_wall']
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
            length,depth=max(dx,dy),min(dx,dy)
            shape=build(length,depth,h,4728+wi);sm,rotation=bake(wi,shape,length)
            a=actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(x,y,z-h/2),u.Rotator(yaw=(90 if dy>dx else 0)+rotation))
            staged.append(a);a.set_actor_label('RN_Fitted_'+w['id']);a.set_folder_path('Village surfaces/Bank masonry')
            a.set_editor_property('tags',[u.Name('RF_FittedBankWalls')])
            c=a.static_mesh_component;c.set_static_mesh(sm)
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.set_material(0,mat)
            qa.append({'id':w['id'],'triangles':len(shape[1]),'protectedPieces':len(members),'mesh':sm.get_path_name()})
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
