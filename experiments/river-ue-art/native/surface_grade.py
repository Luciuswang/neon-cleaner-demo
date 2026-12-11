"""Non-colliding surface overrides for the native sample: wet decomposed shale, timber, shade."""
import unreal as u
A=u.get_editor_subsystem(u.EditorActorSubsystem)
E=u.EditorAssetLibrary;M=u.MaterialEditingLibrary;P=u.MaterialProperty
assert u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_path_name().split('.')[0]=='/Game/RiverNative/L_RiverVillage'
dst='/Game/RiverNative/Materials'
noise='''struct Grain {
float h(float2 p){float3 q=frac(float3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return frac((q.x+q.y)*q.z);}
float n(float2 p){float2 i=floor(p),f=frac(p);f=f*f*(3.-2.*f);return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1.),f.x),f.y);}
} g;'''
def mat(name,body,rough):
    path=dst+'/'+name
    if E.does_asset_exist(path):return E.load_asset(path)
    m=u.AssetToolsHelpers.get_asset_tools().create_asset(name,dst,u.Material,u.MaterialFactoryNew())
    m.set_editor_property('used_with_instanced_static_meshes',True)
    p=M.create_material_expression(m,u.MaterialExpressionWorldPosition)
    for prop,src,size in ((P.MP_BASE_COLOR,body,3),(P.MP_ROUGHNESS,rough,1)):
        c=M.create_material_expression(m,u.MaterialExpressionCustom)
        c.set_editor_property('code',noise+src);c.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
        pin=u.CustomInput();pin.set_editor_property('input_name','W');c.set_editor_property('inputs',[pin])
        assert M.connect_material_expressions(p,'',c,'W') and M.connect_material_property(c,'',prop)
    M.recompile_material(m);assert E.save_loaded_asset(m,False);return m
slate=mat('M_WeatheredCreekSlate', '''
float2 q=W.xy+float2(W.z*.61,W.z*.97);
float base=.57*g.n(q*.029)+.27*g.n(q*.135)+.16*g.n(q*.64);
float vein=smoothstep(.80,.96,1-abs(2*g.n(q*float2(.024,.10)+base)-1));
float wet=1.-smoothstep(-19.,6.,W.z+8.*g.n(q*.06));
float3 stone=lerp(float3(.044,.045,.039),float3(.25,.229,.173),smoothstep(.14,.86,base));
float3 moss=float3(.083,.101,.041)*(.8+.3*base);
return lerp(lerp(stone,moss,smoothstep(.52,.73,g.n(q*.023))*.50)+vein*.018,stone*.52,wet*.84);''',
'''float2 q=W.xy+W.z*.64;return lerp(.29,.78,smoothstep(-20.,9.,W.z+7.*g.n(q*.07)))+.04*g.n(q*.36);''')
timber=mat('M_SilveredRosewood', '''
float2 p=float2(W.x+W.y*.93,W.z);float q=g.n(p*float2(.009,.073));
float f=.54*g.n(p*float2(.029,.52)+q*2.)+.26*g.n(p*float2(.014,.24))+.20*g.n(p*float2(.0017,.28));
float board=g.h(float2(floor((W.z+2.)/12.),floor((W.x+W.y)/220.)));
float3 wood=lerp(float3(.064,.040,.024),float3(.241,.163,.104),saturate(f*.85+board*.18));
float silver=smoothstep(.46,.80,g.n(p*.009)*.55+f*.45);
return lerp(wood,float3(.204,.184,.149)*(.78+.30*f),silver*.84);''',
'''return .67+.17*g.n(float2(W.x+W.y,W.z)*float2(.013,.33));''')
under=mat('M_AlluvialShallows01','''
float2 q=W.xy;float sand=.53*g.n(q*.032)+.30*g.n(q*.13)+.17*g.n(q*.71);
float2 k=q*.068;float2 d=float2(sin(k.y*.56+sin(k.x*.51)),cos(k.x*.47+k.y*.15));
float p=abs(sin(k.x*.72+d.x*.42+1.32*sin(k.y*.64+d.y)));
float t=abs(sin(k.y*.90+d.y*.82+.83*sin(k.x*.75)));
float ca=(1.-smoothstep(.015,.12,min(p,t)))*smoothstep(.12,.88,g.n(q*.022));
return lerp(float3(.050,.054,.042),float3(.225,.196,.137),sand)+float3(.054,.055,.029)*ca;
''','return .75+.1*g.n(W.xy*.22);')
foliage=mat('M_BananaWaxedOlive01','''
float2 q=W.xy+W.z*.47;float broad=g.n(q*.018);float vein=.5+.5*sin((W.x+W.y*.4+W.z*.64)*.40+g.n(q*.048)*2.);
return lerp(float3(.034,.070,.019),float3(.157,.198,.048),.60*broad+.27*vein);''','return .48+.17*g.n(W.xy*.046);')
foliage.set_editor_property('two_sided',True);M.recompile_material(foliage);E.save_loaded_asset(foliage)
woodslots=0
for a in A.get_all_level_actors():
    label=a.get_actor_label()
    if label.startswith(('RF4_BankRock','Fieldstone_','Pebble_')):a.static_mesh_component.set_material(0,slate)
    elif label.startswith(('RF5_CreekBoulders','RVDeco_SlateRocks')):
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):c.set_material(0,slate)
    elif label.startswith('RF5_PebbleBed'):
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):c.set_material(0,under)
    elif label.startswith('RF5_BananaMargins'):
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            for i,slot in enumerate(c.static_mesh.get_editor_property('static_materials')):
                n=str(slot.get_editor_property('material_slot_name')).lower()
                if any(s in n for s in ('leaf','lamina','blade','mature','sunlit','younger')):c.set_material(i,foliage)
    elif label.startswith('RF4_TimberHut'):
        c=a.static_mesh_component
        for i,slot in enumerate(c.static_mesh.get_editor_property('static_materials')):
            source=slot.get_editor_property('material_interface')
            if source and source.get_name() in ('Timber','TimberDark','TimberLight'):
                c.set_material(i,timber);woodslots+=1
    elif label=='RF_FixedExposure':
        st=a.get_editor_property('settings')
        for n,v in [('film_toe',.43),('film_slope',.85),('color_saturation',u.Vector4(.96,.96,.96,1.)),('color_gamma_shadows',u.Vector4(1.11,1.11,1.11,1.)),('auto_exposure_bias',.53)]:
            st.set_editor_property('override_'+n,True);st.set_editor_property(n,v)
        a.set_editor_property('settings',st)
u.log('RF_SURFACE_GRADE applied timber_slots=%d; creek rocks use wetline roughness'%woodslots)
