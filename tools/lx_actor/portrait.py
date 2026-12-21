"""Offscreen UE portrait, using linear lighting and cameras aimed at the actual face."""
R=u.Rotator
def spawn(cls,at,target=None):
    r=u.MathLibrary.find_look_at_rotation(V(*at),V(*target)) if target is not None else R()
    ob=E.spawn_actor_from_class(cls,V(*at),r,transient=True)
    ob.set_actor_location_and_rotation(V(*at),r,False,True)
    return ob
def wait(n):
    for _ in range(n):yield
def stage_lights():
    global rig
    for o in globals().get('rig',[]):
        if u.SystemLibrary.is_valid(o):E.destroy_actor(o)
    rig=[]
    for key,p,t,energy,rgb,sz in [
        ('key',(135,188,242),(0,0,135),2270,(255,244,239),122),
        ('fill',(-155,194,162),(0,0,130),1950,(218,231,255),175),
        ('edge',(-92,-135,258),(0,0,145),2250,(248,232,223),126),
        ('rim',(160,-140,160),(0,0,104),2150,(228,236,255),105),
        ('foot',(-106,85,35),(0,0,48),880,(244,235,233),134),
        ('bottom',(120,157,36),(0,0,65),1320,(210,224,255),146),
        ('backfill',(-42,-192,88),(0,0,94),0,(245,237,232),214),
        ('booklight',(58,151,168),(0,0,151),210,(238,243,255),112)]:
        lamp=spawn(u.RectLight,p,t)
        rig.append(lamp)
        l=lamp.get_component_by_class(u.RectLightComponent)
        l.set_intensity(energy*.008)
        l.set_light_color(u.LinearColor(*(pow(i/255,2.2) for i in rgb),1.0))
        l.set_source_width(sz)
        l.set_source_height(sz*1.25)
        l.set_cast_shadows(key in ['key','edge'])
    return rig
def capture(label,at,target,w,h,fov,frames=22,bias=0):
    global capture_actor,rt
    if (O/(label+'.png')).exists():raise FileExistsError(label)
    capture_actor=spawn(u.SceneCapture2D,at,target)
    cam=capture_actor.get_component_by_class(u.SceneCaptureComponent2D)
    rt=u.RenderingLibrary.create_render_target2d(W,w,h,u.TextureRenderTargetFormat.RTF_RGBA8)
    cam.set_editor_property('texture_target',rt)
    cam.set_editor_property('capture_source',u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cam.set_editor_property('fov_angle',fov)
    cam.set_editor_property('capture_every_frame',False)
    cam.set_editor_property('always_persist_rendering_state',True)
    cam.set_editor_property('show_flag_settings',[u.EngineShowFlagsSetting(show_flag_name=f,enabled=True) for f in ('AntiAliasing','TemporalAA','PostProcessing','Tonemapper')])
    pp=cam.get_editor_property('post_process_settings')
    for name,val in [('auto_exposure_method',u.AutoExposureMethod.AEM_MANUAL),('auto_exposure_bias',float(bias)),('auto_exposure_apply_physical_camera_exposure',False),('motion_blur_amount',0.),('bloom_intensity',.23),('color_saturation',u.Vector4(.90,.90,.90,1)),('color_contrast',u.Vector4(.94,.94,.94,1)),('color_offset',u.Vector4(.007,.007,.009,0)),('film_toe',.39),('vignette_intensity',.09)]:
        try:
            pp.set_editor_property('override_'+name,True);pp.set_editor_property(name,val)
        except Exception as ex:log(str(ex))
    cam.set_editor_property('post_process_settings',pp)
    for j in range(frames):
        cam.capture_scene()
        yield
    yield
    u.RenderingLibrary.export_render_target(W,rt,str(O),label+'.png')
    cam.set_editor_property('texture_target',None)
    E.destroy_actor(capture_actor)
    log('Shot '+label)
def actor_info(actor):
    log('Actor '+str(actor)+' '+str(actor.get_actor_transform()))
    for m in actor.get_components_by_class(u.SkeletalMeshComponent):
        sm=m.get_editor_property('skeletal_mesh_asset')
        if not sm:continue
        log(str((m.get_name(),sm.get_name(),m.get_world_location(),m.get_world_rotation(),m.get_material_slot_names())))
        if m.does_socket_exist('head'):log('Head '+str(m.get_socket_location('head')))
    for m in actor.get_components_by_class(u.GroomComponent):log(str((m.get_name(),m.get_editor_property('groom_asset'))))
def show(ch):
    global actor
    C.assemble_for_preview(character=ch)
    actor=C.spawn_meta_human_actor(character=ch)
    actor.set_actor_location_and_rotation(V(),R(yaw=0),False,True)
    actor_info(actor)
    return actor
def cyclorama():
    global stage_set
    for obj in globals().get('stage_set',[]):
        if u.SystemLibrary.is_valid(obj):E.destroy_actor(obj)
    stage_set=[]
    master=_lx_master()
    for name,where,scl,tone,emission in [
          ('Slate',(0,0,85),(14,14,14),(.28,.266,.29),2.1),
          ('Ground',(0,0,-6.855),(14,14,.1),(.10,.096,.105),3.6)]:
        obj=spawn(u.StaticMeshActor,where)
        stage_set.append(obj)
        c=obj.get_component_by_class(u.StaticMeshComponent)
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(load('/Engine/BasicShapes/Sphere' if name=='Slate' else '/Engine/BasicShapes/Cube'))
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_cast_shadow(False)
        obj.set_actor_scale3d(V(*scl))
        inst=c.create_dynamic_material_instance(0,master)
        inst.set_vector_parameter_value('Tint',u.LinearColor(*tone,1.))
        inst.set_scalar_parameter_value('Glow',emission)
        inst.set_scalar_parameter_value('Rough',.94)
        inst.set_scalar_parameter_value('Grain',.0)
        c.set_material(0,inst)
    return stage_set
