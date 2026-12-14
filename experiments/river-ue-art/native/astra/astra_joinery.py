"""Weathering and grain on the existing timber shells. Keep custom artist slots intact."""
from pathlib import Path
import hashlib,unreal as u
from astra_light import expression,fx,create,save,E,M

ROOT='/Game/RiverAstra/Carpentry'
def apply():
    src=Path(__file__).resolve().parents[3]/'sunbreak-storm-v3/assets/weathered_brown_planks'
    hashes={};tx={}
    for suffix,role in [('diff_1k.jpg','Albedo'),('nor_gl_1k.png','Normal'),('rough_1k.jpg','Rough')]:
        path=src/('weathered_brown_planks_'+suffix)
        hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        name='T_Cedar_'+role
        t=u.AssetImportTask()
        for k,v in dict(filename=str(path),destination_path=ROOT,destination_name=name,automated=True,save=True).items():
            t.set_editor_property(k,v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        texture=E.load_asset(ROOT+'/'+name)
        assert isinstance(texture,u.Texture2D)
        texture.set_editor_property('srgb',role=='Albedo')
        if role=='Normal':
            texture.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
            texture.set_editor_property('flip_green_channel',True)
        assert E.save_loaded_asset(texture,False)
        tx[role]=texture
    m=create('M_HighWaterMark',ROOT)
    w=expression(m,'WorldPosition')
    uv=fx(m,'''float p=W.x+W.y;
        return float2(p/278.+.015*sin(W.z*.052),-W.z/187.+.042);''',[('W',w,'')],2)
    P=u.MaterialProperty;S=u.MaterialSamplerType
    nodes={}
    for k,s in [('Albedo',S.SAMPLERTYPE_COLOR),('Normal',S.SAMPLERTYPE_NORMAL),('Rough',S.SAMPLERTYPE_LINEAR_COLOR)]:
        tex=expression(m,'TextureSample',texture=tx[k],sampler_type=s)
        assert M.connect_material_expressions(uv,'',tex,'UVs')
        nodes[k]=tex
    fx(m,'''float x=W.x+W.y;
        float l=dot(C,float3(.25,.61,.14));
        float damp=1.-smoothstep(37.,148.,W.z+sin(x*.097)*5.+sin(x*.017)*14.+l*56.);
        float streak=.5+.26*sin(x*.037-W.z*.002)+.17*sin(x*.115)+.07*cos(W.z*.32);
        float3 ash=lerp(C*float3(.88,.89,.91),l*float3(1.09,1.,.95),.37+.34*streak);
        return ash*lerp(1.27,.72,damp)*(.82+.29*streak);''',[('C',nodes['Albedo'],'RGB'),('W',w,'')],3,P.MP_BASE_COLOR)
    fx(m,'return normalize(float3(N.xy*1.23,N.z));',[('N',nodes['Normal'],'RGB')],3,P.MP_NORMAL)
    fx(m,'return clamp(.31+R*.6,.44,.91);',[('R',nodes['Rough'],'R')],1,P.MP_ROUGHNESS)
    save(m)
    trim=create('M_AgedLimeTrim',ROOT)
    v=expression(trim,'WorldPosition')
    fx(trim,'''float3 q=W*.07;float grain=.5+.3*sin(q.x+q.y+sin(q.z))+.2*cos(q.z*1.9+sin(q.y));
       return lerp(float3(.124,.101,.075),float3(.58,.55,.49),smoothstep(.07,.69,grain));''',
       [('W',v,'')],3,P.MP_BASE_COLOR)
    M.connect_material_property(expression(trim,'Constant',r=.76),'',P.MP_ROUGHNESS)
    save(trim)
    slots=0
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if not a.get_actor_label().startswith('RF4_TimberHut'):continue
        c=a.static_mesh_component;c.modify()
        # This shell has real translucent glass. The Nanite path drops the slot.
        c.set_editor_property('disallow_nanite',True)
        for i,mat in enumerate(c.get_materials()):
            if mat and mat.get_name()=='WindowTrim':c.set_material(i,trim)
            if mat and mat.get_name()=='M_SilveredRosewood':
                c.set_material(i,m);slots+=1
    assert slots==6,slots
    return dict(plankSlots=slots,source=hashes,renderedWalls=plaster(),sheaths=sheaths())

def plaster():
    import ruin_masonry as r, json, os
    layout=json.loads((Path(os.environ['NATIVE_RIVER_QA'])/'layout.json').read_text(encoding='utf8'))
    r.ROOT=ROOT
    # Integrate aggregate over the pixel footprint, with crumbling edges at
    # several scales. Filter height separately to avoid 2x2 derivative blocks.
    r.BUMP=r.BUMP.replace('1.7*ad','.72*ad').replace('ad*N-gr','ad*N-gr*.47')
    r.COLOR=r.COLOR.replace('float pw=.004+.012*fw;', 'float pw=.031+.031*min(fw,3.);')
    r.COLOR=r.COLOR.replace('float th=.60;', 'float th=.542+.032*(R.n(q0*.062)-.5);')
    r.COLOR=r.COLOR.replace('float g=R.n(q*2.3);','float g=lerp(R.n(q*1.74),.5,smoothstep(.17,.72,fw));')
    r.COLOR=r.COLOR.replace('float ls=R.f(qs*.007)+(R.n(q0*.9)-.5)*.03;',
        'float ls=.72*R.f(qs*.007)+.28*R.f(qs*.047+2.)+(R.n(q0*.32)-.5)*.036;')
    r.COLOR=r.COLOR.replace('return float4(o,H);','''float streak=R.f(q0*float2(.118,.0071)+8.);
        float bloom=R.n(q0*.046+streak*3.);
        o*=.79+.26*streak+.13*bloom;
        o=lerp(o,float3(.063,.078,.029),smoothstep(.49,.78,bloom)*damp*.5);
        return float4(o,H);''')
    plan=r.plan(layout)
    mat=r.material(u,plan['name'],plan['color'])
    count=0
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        for c in a.get_components_by_class(u.StaticMeshComponent):
            for i,old in enumerate(c.get_materials()):
                if old and old.get_name().startswith('M_RuinMasonry_'):
                    c.modify();c.set_material(i,mat);count+=1
    assert count>=178,count
    return count

def sheaths():
    m=create('M_LeafSheath',ROOT)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('used_with_nanite',True)
    v=expression(m,'WorldPosition')
    fx(m,'''float x=W.x+.73*W.y+.052*W.z+1.25*sin(W.z*.028);
      float veins=.5+.18*cos(x*4.)+.16*sin(.87*x+.038*W.z)+.16*sin(.44*x+.004*W.z);
      float3 color=lerp(float3(.053,.029,.012),float3(.247,.144,.057),veins);
      float maturity=saturate(.33+.22*cos(.57*x)+W.z*.0019);
      return lerp(color,float3(.042,.071,.014),smoothstep(.37,.89,maturity))*
        lerp(.38,1.,smoothstep(0.,66.,W.z));''',[('W',v,'')],3,u.MaterialProperty.MP_BASE_COLOR)
    fx(m,'return normalize(float3(.14*sin((W.x+.73*W.y+.052*W.z)*2.5),.025*cos(W.z*.06),1.));',
       [('W',v,'')],3,u.MaterialProperty.MP_NORMAL)
    M.connect_material_property(expression(m,'Constant',r=.79),'',u.MaterialProperty.MP_ROUGHNESS)
    save(m);total=0
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if a.get_actor_label() not in ('AF_Valley','AF_Highlands'):continue
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            if c.static_mesh and c.static_mesh.get_name()=='VillageBanana':
                c.modify();c.set_material(0,m);c.set_material(4,m);total+=c.get_instance_count()
    return total
