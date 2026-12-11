"""One world writer, executed by the native UE editor. Caller owns the level save."""
from pathlib import Path
import datetime
import json
import os
import unreal as u

here=Path(__file__).parent
def load(file):
    p=here/(file+'.py');scope={'__name__':file,'__file__':str(p)}
    exec(compile(p.read_bytes(),str(p),'exec'),scope);return scope

def ground_material():
    e=u.EditorAssetLibrary;m=u.MaterialEditingLibrary;d='/Game/RiverNative/Materials'
    name='M_IncisedRiverSediment';path=d+'/'+name
    if e.does_asset_exist(path):
        a=e.load_asset(path)
        if e.get_metadata_tag(a,'cutrevision')=='sunbank-v3':return a
        m.delete_all_material_expressions(a)
    else:a=u.AssetToolsHelpers.get_asset_tools().create_asset(name,d,u.Material,u.MaterialFactoryNew())
    def node(cls):return m.create_material_expression(a,getattr(u,'MaterialExpression'+cls))
    pos=node('WorldPosition');vc=node('VertexColor')
    def custom(code,inputs,n):
        c=node('Custom');c.set_editor_property('code',code);c.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(n)))
        pins=[]
        for k,src,out in inputs:
            pin=u.CustomInput();pin.set_editor_property('input_name',k);pins.append(pin)
        c.set_editor_property('inputs',pins)
        for k,src,out in inputs:assert m.connect_material_expressions(src,out,c,k)
        return c
    peb=load('creek_microsurface')['scans']('ganges_river_pebbles')
    sets={}
    for key,texture,scale in [('A','brown_mud_02',265),('B','rocky_gravel',124),('F','forest_ground_04',310)]:
        uv=custom('return W.xy/'+str(scale)+'.;', [('W',pos,'')],2)
        for kind in (('color','normal') if key!='F' else ('color',)):
            n=node('TextureSample');t=peb[kind=='normal'] if key=='B' else e.load_asset('/Game/RiverNative/Textures/T_'+texture+'_'+kind);assert t
            n.set_editor_property('texture',t);n.set_editor_property('sampler_type',
                u.MaterialSamplerType.SAMPLERTYPE_NORMAL if kind=='normal' else u.MaterialSamplerType.SAMPLERTYPE_COLOR)
            assert m.connect_material_expressions(uv,'',n,'UVs');sets[key+kind]=(key,n,'RGB')
    profile=[('V',vc,''),('W',pos,'')]
    noise='float2 p=W.xy; float n=sin(.043*p.x+sin(.034*p.y))*.09+sin(.018*p.y-.011*p.x)*.11; '
    outputs=[(u.MaterialProperty.MP_BASE_COLOR,noise+'''float s=smoothstep(.10,.97,V.r+n);
        float silty=saturate(.50+n+.27*sin(.008*p.x+.004*p.y+sin(.013*p.y)));
        float ag=dot(A,float3(.28,.57,.15)),bg=dot(B,float3(.28,.57,.15));
        float3 sand=float3(.51,.355,.205)*(.42+1.32*sqrt(max(ag,.001)));
        float3 gravel=float3(.31,.246,.164)*(.36+1.63*sqrt(max(bg,.001)));
        float3 dry=lerp(lerp(A*1.27,sand,.68+.27*silty),lerp(B*.89,gravel,.73),s);
        dry=lerp(dry,F*.85,V.b);
        return dry*lerp(1.,.58,smoothstep(.20,.85,V.g+n*.5));''',profile+[sets[k+'color'] for k in 'ABF'],3),
        (u.MaterialProperty.MP_NORMAL,'return normalize(lerp(A,B,V.r));',profile[:1]+[sets[k+'normal'] for k in 'AB'],3),
        (u.MaterialProperty.MP_ROUGHNESS,noise+'return lerp(.89,.42,smoothstep(.22,.97,V.g+n));',profile,1)]
    for prop,code,params,n in outputs:
        assert m.connect_material_property(custom(code,params,n),'',prop)
    m.recompile_material(a);e.set_metadata_tag(a,'cutrevision','sunbank-v3');assert e.save_loaded_asset(a,False)
    return a

def integrate():
    creek=load('meander_creek')
    terrain,water,qa=creek['run']()
    terrain.set_material(0,ground_material())
    rockmat=load('creek_microsurface')['rock_material']()
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if a.get_actor_label().startswith(('RB_FracturedOutcrops','Fieldstone_')):
            for c in a.get_components_by_class(u.StaticMeshComponent):
                if c.static_mesh:c.set_material(0,rockmat)
    bank,ground=creek['edges'],creek['height_at']
    qa['fordHitsCm']=load('creek_probes')['trace_fords']([terrain])
    qa['vegetation']=load('riparian_banks')['run'](bank,ground,water)
    qa['canopy']=load('bend_canopy')['run'](bank,ground)
    qa['ferns']=load('creek_ferns')['run'](bank,ground)
    load('upper_gallery')['run']()
    load('creek_lighting')['main']()
    qa['villageSurfaces']=load('village_surface_detail')['install']()
    ts=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
    out=Path(os.environ['NATIVE_RIVER_QA'])/('bend-installed-'+ts+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(qa,f,indent=2)
    u.log('RIVER_BEND_INSTALLED '+str(out))
    return qa

if __name__=='__main__':integrate()
