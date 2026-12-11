"""Use the project's already licensed photographed stream surfaces on close-range geometry."""
from pathlib import Path
import unreal as u

ROOT='/Game/RiverNative'
D=ROOT+'/Materials'
T=ROOT+'/BendScans'
source=Path(__file__).resolve().parents[2]/'sunbreak-river-v4'/'assets'/'afterrain-detail'/'source'
e=u.EditorAssetLibrary;m=u.MaterialEditingLibrary
def scans(kit):
    out=[]
    for channel,src in [('Color','color-2k.jpg'),('Normal','normal-2k.jpg'),('ARM','arm-1k.jpg')]:
        name='T_'+kit+'_'+channel;path=T+'/'+name
        if not e.does_asset_exist(path):
            task=u.AssetImportTask()
            for k,v in dict(filename=str(source/kit/src),destination_path=T,destination_name=name,automated=True,save=True).items():task.set_editor_property(k,v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        tex=e.load_asset(path);assert tex, path
        desired={'Normal':u.TextureCompressionSettings.TC_NORMALMAP,'ARM':u.TextureCompressionSettings.TC_MASKS,'Color':u.TextureCompressionSettings.TC_DEFAULT}[channel]
        if tex.get_editor_property('srgb')!=(channel=='Color') or tex.get_editor_property('compression_settings')!=desired:
            tex.set_editor_property('compression_settings',desired);tex.set_editor_property('srgb',channel=='Color');e.save_loaded_asset(tex,False)
        out.append(tex)
    return out

def rock_material(fractured=False):
    name='M_FracturedStreamstone' if fractured else 'M_ExposedRiverbed';path=D+'/'+name
    prior=e.load_asset(path) if e.does_asset_exist(path) else None
    if prior and (not fractured or e.get_metadata_tag(prior,'StreamRevision')=='2'):return prior
    tex=scans('dry_riverbed_rock')
    a=prior or u.AssetToolsHelpers.get_asset_tools().create_asset(name,D,u.Material,u.MaterialFactoryNew())
    if prior:m.delete_all_material_expressions(a)
    a.set_editor_property('used_with_instanced_static_meshes',True)
    def node(cls):return m.create_material_expression(a,getattr(u,'MaterialExpression'+cls))
    def custom(code,pins,n):
        c=node('Custom');c.set_editor_property('code',code);c.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(n)))
        ins=[]
        for k,_,_ in pins:
            p=u.CustomInput();p.set_editor_property('input_name',k);ins.append(p)
        c.set_editor_property('inputs',ins)
        for k,src,out in pins: assert m.connect_material_expressions(src,out,c,k)
        return c
    p=node('WorldPosition')
    # Three planar projections, blended by geometric surface normal in world space.
    # Normal detail uses the imported object's UV/tangent frame to avoid seams.
    samples=[]
    for i,axes in enumerate(('xy','yz','xz')):
        coord=('float2 q=W.'+axes+'*.007; return float2(q.x*.91+q.y*.41,-q.x*.41+q.y*.91)+float2('+str(i*1.37)+',.63);') if fractured else 'return W.'+axes+'*.0049;'
        uv=custom(coord, [('W',p,'')],2)
        s=node('TextureSample');s.set_editor_property('texture',tex[0]);assert m.connect_material_expressions(uv,'',s,'UVs');samples.append(s)
    code='''float3 N=normalize(cross(ddy(W),ddx(W)));float3 g=pow(abs(N),4);g/=max(dot(g,float3(1,1,1)),.0001);
float3 stone=A*g.z+B*g.x+C*g.y;float noise=.5+.5*sin(W.x*.021+sin(W.y*.031))*cos(W.y*.015+W.z*.025);
float wet=1.-smoothstep(-19.,11.,W.z+noise*8.);float moss=smoothstep(.46,.79,noise)*smoothstep(.28,.85,N.z);
float3 d=lerp(stone*.70,stone*float3(.45,.58,.29),moss*.80);return lerp(d,d*.47,wet);'''
    if fractured:
        code=code[:code.index('float3 d=')]+'''float l=dot(stone,float3(.30,.58,.12));
        float3 dry=lerp(stone,l.xxx,.57)*float3(.80,.71,.63);
        float local=smoothstep(.45,.78,noise); float bed=abs(frac(W.z*.083+W.y*.011+W.x*.006+noise*.26)-.5);
        dry*=1.-.14*local*(1.-smoothstep(.025,.09,bed))*(1.-abs(N.z));
        return dry*lerp(1.,.38,wet);'''
    cs=custom(code,
        [('A',samples[0],'RGB'),('B',samples[1],'RGB'),('C',samples[2],'RGB'),('W',p,'')],3)
    uv=node('TextureCoordinate');uv.set_editor_property('u_tiling',1.7);uv.set_editor_property('v_tiling',1.7)
    norm=node('TextureSample');norm.set_editor_property('texture',tex[1]);norm.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    assert m.connect_material_expressions(uv,'',norm,'UVs')
    rough=custom('return lerp(.36,.81,smoothstep(-20.,10.,W.z));',[('W',p,'')],1)
    nn=custom('return normalize(float3(N.xy*1.32,N.z));',[('N',norm,'RGB')],3) if fractured else norm
    for n,o,prop in [(cs,'',u.MaterialProperty.MP_BASE_COLOR),(nn,'' if fractured else 'RGB',u.MaterialProperty.MP_NORMAL),(rough,'',u.MaterialProperty.MP_ROUGHNESS)]:
        assert m.connect_material_property(n,o,prop)
    m.recompile_material(a)
    if fractured:e.set_metadata_tag(a,'StreamRevision','2')
    assert e.save_loaded_asset(a,False);return a
