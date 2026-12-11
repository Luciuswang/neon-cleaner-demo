"""Visual-only finishing pass on dedicated RF actors. Safe to repeat on this level."""
import unreal as u, os, math, random
from pathlib import Path
A=u.get_editor_subsystem(u.EditorActorSubsystem)
E=u.EditorAssetLibrary; ML=u.MaterialEditingLibrary; path='/Game/RiverNative/Materials'
actors={a.get_actor_label():a for a in A.get_all_level_actors()}; assert 'RF_HeroCamera' in actors
V=u.Vector
def R(p,y,r=0):return u.Rotator(pitch=p,yaw=y,roll=r)
def setopt(a,k,v):
    try:a.set_editor_property(k,v)
    except Exception as e:u.log_warning('River setting '+k+': '+str(e))
def place(a,x,y,z):
    a.set_actor_location(V(x,y,z),False,False)
sun=actors['RF_Sun'];sun.set_actor_rotation(R(-49,29),False); sun.light_component.set_intensity(65000.)
sun.light_component.set_light_color(u.LinearColor(1,.94,.84,1))
setopt(sun.light_component,'light_source_angle',1.5)
sky=actors['RF_SkyLight'].light_component
sky.set_light_color(u.LinearColor(.87,.93,1.,1.))
sky.set_editor_property('real_time_capture',False)
sky.set_editor_property('source_type',u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
sky.set_editor_property('cubemap',E.load_asset('/Engine/MapTemplates/Sky/DaylightAmbientCubemap'))
sky.set_intensity(4500.);sky.recapture_sky()
fill=actors.get('RF_SkyBounce')
if not fill:fill=A.spawn_actor_from_class(u.DirectionalLight,V(0,0,4500),R(-64,-100));fill.set_actor_label('RF_SkyBounce')
fc=fill.light_component;fc.set_mobility(u.ComponentMobility.MOVABLE);fc.set_intensity(10000.)
fc.set_light_color(u.LinearColor(.68,.80,1.,1.));setopt(fc,'cast_shadows',False);setopt(fc,'atmosphere_sun_light',False)
pp=actors['RF_FixedExposure'];st=pp.get_editor_property('settings')
for k,v in {'auto_exposure_min_brightness':13.25,'auto_exposure_max_brightness':13.25,'auto_exposure_bias':.35,
            'bloom_intensity':.16,'vignette_intensity':.15}.items():
    setopt(st,'override_'+k,True);setopt(st,k,v)
pp.set_editor_property('settings',st)
hero=actors['RF_HeroCamera'];loc=V(-929,-556,174); rot=u.MathLibrary.find_look_at_rotation(loc,V(1260,-200,138))
hero.set_actor_location_and_rotation(loc,rot,False,False);hero.camera_component.set_field_of_view(74.)
u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(loc,rot)
def matbase(name):
    existing=E.load_asset(path+'/'+name) if E.does_asset_exist(path+'/'+name) else None
    if existing:return existing,False
    return u.AssetToolsHelpers.get_asset_tools().create_asset(name,path,u.Material,u.MaterialFactoryNew()),True
def const(m,prop,value):
    if isinstance(value,tuple):e=ML.create_material_expression(m,u.MaterialExpressionConstant3Vector);e.set_editor_property('constant',u.LinearColor(*value,1))
    else:e=ML.create_material_expression(m,u.MaterialExpressionConstant);e.set_editor_property('r',value)
    ML.connect_material_property(e,'',prop)
def custom(m,code,out,inputs,prop):
    e=ML.create_material_expression(m,u.MaterialExpressionCustom);e.set_editor_property('code',code);e.set_editor_property('output_type',out)
    pins=[]
    for name,node in inputs:
        pin=u.CustomInput();pin.set_editor_property('input_name',name);pins.append(pin)
    e.set_editor_property('inputs',pins)
    for name,node in inputs:ML.connect_material_expressions(node,'',e,name)
    ML.connect_material_property(e,'',prop)
MP=u.MaterialProperty
water,new=matbase('M_RiverCurrent')
if new:
    pos=ML.create_material_expression(water,u.MaterialExpressionWorldPosition); tm=ML.create_material_expression(water,u.MaterialExpressionTime)
    custom(water,'float2 p=P.xy*.018; float c=cos(p.y*2.7+p.x*.85+sin(p.x*1.6)-T*1.9); float f=cos(p.x*4.7-p.y*1.6+T*2.3); return normalize(float3(.07*c+.035*f,.155*c-.065*f,1));',u.CustomMaterialOutputType.CMOT_FLOAT3,[('P',pos),('T',tm)],MP.MP_NORMAL)
    custom(water,'float shore=smoothstep(300,500,abs(P.x)+18*sin(P.y*.011)); return lerp(float3(.019,.077,.073),float3(.071,.104,.064),shore);',u.CustomMaterialOutputType.CMOT_FLOAT3,[('P',pos)],MP.MP_BASE_COLOR)
    const(water,MP.MP_ROUGHNESS,.175);const(water,MP.MP_SPECULAR,.61);ML.recompile_material(water);E.save_loaded_asset(water)
for n,a in actors.items():
    if n.startswith(('Water_River','Puddle_')):
        a.static_mesh_component.set_material(0,water)
    if n.startswith('RVDeco_Ridge'):
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            c.set_material(0,E.load_asset(path+'/M_Forest')); c.set_cast_shadow(False)
    if n.startswith('RVDeco_SlateRocks'):
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):c.set_material(0,E.load_asset(path+'/M_Gravel'))
u.log('RF_NATIVE_LIGHT_AND_CURRENT completed')
if globals().get('PASS_INDEX',0)>=4:
    p=Path(__file__).parent/'finish_scene.py'
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
