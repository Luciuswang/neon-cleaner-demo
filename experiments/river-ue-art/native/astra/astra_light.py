"""Sky radiance, persistent light rig and aerial perspective in the isolated map."""
from pathlib import Path
import hashlib
import unreal as u

ROOT='/Game/RiverAstra/Atmosphere'
SHA='30ff6bb1eec58c11b52254e89b5dc39aaf756dd332c9a14a4976d68f23feaa71'
HDR='kloofendal_48d_partly_cloudy_puresky_8k.hdr'
E=u.EditorAssetLibrary
M=u.MaterialEditingLibrary

def sky_texture():
    src=Path(__file__).resolve().parents[4]/'.local/concept-input'/HDR
    assert hashlib.sha256(src.read_bytes()).hexdigest()==SHA
    if E.does_asset_exist(ROOT+'/T_ValleyClouds'):
        return E.load_asset(ROOT+'/T_ValleyClouds')
    task=u.AssetImportTask()
    for k,v in dict(filename=str(src),destination_path=ROOT,destination_name='T_ValleyClouds',automated=True,save=True).items():
        task.set_editor_property(k,v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    t=E.load_asset(ROOT+'/T_ValleyClouds')
    assert isinstance(t,u.TextureCube)
    t.set_editor_property('max_texture_size',4096)
    t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_HDR)
    t.set_editor_property('filter',u.TextureFilter.TF_TRILINEAR)
    assert E.save_loaded_asset(t,False)
    return t

def expression(mat,cls,**props):
    n=M.create_material_expression(mat,getattr(u,'MaterialExpression'+cls))
    assert n
    for k,v in props.items():n.set_editor_property(k,v)
    return n

def fx(mat,src,pins,count=3,prop=None):
    c=expression(mat,'Custom',code=src,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(count)))
    args=[]
    for name,node,out in pins:
        a=u.CustomInput();a.set_editor_property('input_name',name);args.append(a)
    c.set_editor_property('inputs',args)
    for name,node,out in pins:assert M.connect_material_expressions(node,out,c,name)
    if prop:assert M.connect_material_property(c,'',prop)
    return c

def create(name,root=ROOT):
    m=u.AssetToolsHelpers.get_asset_tools().create_asset(name,root,u.Material,u.MaterialFactoryNew())
    assert m,name
    return m
def save(m):
    M.layout_material_expressions(m);M.recompile_material(m)
    assert E.save_loaded_asset(m,False)
    return m

def sky(t):
    m=create('M_ValleySky')
    m.set_editor_property('two_sided',True)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('is_sky',True)
    v=expression(m,'CameraVectorWS')
    time=expression(m,'Time')
    direction=fx(m,'''float3 d=-normalize(V);float a=.4363323+T*.00048;
        return normalize(float3(-d.y*cos(a)-d.x*sin(a),d.x*cos(a)-d.y*sin(a),max(.003,d.z)));''',
        [('V',v,''),('T',time,'')])
    cube=expression(m,'TextureSample',texture=t,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    assert M.connect_material_expressions(direction,'',cube,'UVs')
    fx(m,'''float l=dot(S,float3(.2126,.7152,.0722));
        float3 c=max(lerp(float3(l,l,l),S,1.55),0.);
        c=lerp(c,c*float3(1.11,1.055,1.02),smoothstep(.75,1.82,l));
        return c*float3(.92,1.,1.15)/(1.+l/12.)*lerp(14800.,21000.,smoothstep(.8,2.5,l));''',[('S',cube,'RGB')],3,u.MaterialProperty.MP_EMISSIVE_COLOR)
    return save(m)

def apply():
    aa={a.get_actor_label():a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()}
    t=sky_texture()
    a=aa['RF_DaylightCloudBackdrop'];a.modify()
    a.static_mesh_component.modify();a.static_mesh_component.set_material(0,sky(t))
    sun=aa['RF_Sun'];sun.modify();c=sun.light_component;c.modify()
    sun.set_actor_rotation(u.Rotator(pitch=-43,yaw=-9),False)
    c.set_intensity(78400.);c.set_light_color(u.LinearColor(1.,.945,.826,1))
    c.set_editor_property('light_source_angle',1.12)
    c.set_editor_property('contact_shadow_length',.025)
    fill=aa['RF_SkyBounce'].light_component;fill.modify()
    aa['RF_SkyBounce'].set_actor_rotation(u.Rotator(pitch=-31,yaw=-152),False)
    fill.set_intensity(13200.);fill.set_light_color(u.LinearColor(.75,.86,1,1))
    dome=aa['RF_SkyLight'].light_component;dome.modify()
    dome.set_light_color(u.LinearColor(.84,.924,1.,1.));dome.set_intensity(9950.)
    dome.set_editor_property('cubemap',t);dome.set_editor_property('source_cubemap_angle',25.)
    dome.recapture_sky()
    fog=aa['RF_Fog'];fog.modify();f=fog.get_component_by_class(u.ExponentialHeightFogComponent);f.modify()
    f.set_volumetric_fog(True)
    for k,v in dict(fog_density=.026,fog_height_falloff=.136,start_distance=1630.,
                    fog_max_opacity=.69,volumetric_fog_distance=43000.,
                    volumetric_fog_scattering_distribution=.45,volumetric_fog_extinction_scale=.69,
                    volumetric_fog_albedo=u.Color(r=199,g=220,b=255,a=255)).items():
        f.set_editor_property(k,v)
    # Small groups of cool, thin banks of mist in the saddles.
    import random
    rng=random.Random(156)
    bank_count=0
    for x,y,z in [(-5400,-21000,3270),(9300,-22600,3900),(13700,-24200,4450),(-19100,24800,2980),(23700,14830,2670)]:
        for j in range(12):
            center=u.Vector(x+(j-5.5)*540,y+rng.uniform(-370,370),z+rng.uniform(-148,148))
            actor=u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.LocalFogVolume,center)
            actor.set_actor_label('SaddleMist_%02d'%bank_count)
            actor.set_folder_path('River Astra/Atmosphere')
            scale=rng.uniform(1.4,2.5)
            actor.set_actor_scale3d(u.Vector(scale,scale,scale))
            volume=actor.get_component_by_class(u.LocalFogVolumeComponent)
            volume.set_radial_fog_extinction(rng.uniform(.54,.93))
            volume.set_height_fog_extinction(0.)
            volume.set_fog_albedo(u.LinearColor(.79,.885,1.,1.))
            volume.set_fog_phase_g(.19)
            bank_count+=1
    pp=aa['RF_FixedExposure'];pp.modify();st=pp.get_editor_property('settings')
    for k,v in dict(bloom_intensity=.121,vignette_intensity=.115,auto_exposure_bias=.45,
                    film_slope=.845,film_toe=.39,color_gamma_shadows=u.Vector4(1.13,1.155,1.18,1.),
                    color_saturation=u.Vector4(1.,.965,.97,1.),motion_blur_amount=.12).items():
        st.set_editor_property('override_'+k,True);st.set_editor_property(k,v)
    pp.set_editor_property('settings',st)
    return dict(skySource=HDR,sha256=SHA,sky=t.get_path_name(),sunLux=c.get_editor_property('intensity'),
                skyIntensity=dome.get_editor_property('intensity'),fog=f.get_editor_property('fog_density'),mistVolumes=bank_count)
