"""Engine render targets only. Indoor neutral fitting plus a separate dramatic key."""
def warm_hair(pass_id):
    lv=u.get_editor_subsystem(u.LevelEditorSubsystem)
    groom=next(m for m in actor.get_components_by_class(u.GroomComponent) if m.get_name()=='Hair')
    if not groom.get_editor_property('binding_asset'):
        raise RuntimeError('Missing hair binding')
    for step in range(9):
        if step==2:
            yield from wait(1200)
        lv.editor_set_viewport_realtime(False)
        yield from wait(4)
        lv.editor_set_viewport_realtime(True)
        lv.set_level_viewport_camera_info(V(16+(step+pass_id)*4,122+(step+pass_id)*7,162),R(yaw=-90),lv.get_active_viewport_config_key())
        lv.editor_invalidate_viewports()
        u.SystemLibrary.collect_garbage()
        yield from wait(220)
        yield from capture('HairCheck'+str(pass_id)+'_'+str(step),(0,196,170),(0,0,154),512,512,10,32,-.29)
        reds=[int(u.RenderingLibrary.read_render_target_pixel(W,rt,x,y).r) for x in (203,224,255,280,305) for y in (114,127)]
        log('Groom check '+str(reds))
        if sorted(reds)[5]<91:return
    raise RuntimeError('Crown samples failed. Review the hair binding before publishing.')
def deliver():
    yield from warm_hair(0)
    groom=next(m for m in actor.get_components_by_class(u.GroomComponent) if m.get_name()=='Hair')
    # Test the native ponytail independently. The new braided nape occupies
    # two of the existing background probe pixels in the fully dressed view.
    lx_worn['braid'].set_actor_hidden_in_game(True)
    for i in range(3):
        if i:groom.set_hair_length_scale_enable(False)
        trim_hair(actor)
        yield from wait(30)
        yield from warm_hair(i+1)
        yield from capture('HairCheckTail'+str(i),(585,0,121),(0,0,82),600,1000,11.35,42,-.25)
        sample=[int(u.RenderingLibrary.read_render_target_pixel(W,rt,x,y).r) for x in (348,352,356) for y in (141,148,155)]
        log('Tail check '+str(sample))
        if min(sample)>86:break
    else:raise RuntimeError('Loose ponytail still visible behind the plait')
    lx_worn['braid'].set_actor_hidden_in_game(False)
    yield from wait(12)

    # The rear softbox points straight through the hair in a frontal portrait.
    # Use it only to show the back of the jacket and the trouser seams.
    softbox=rig[6].get_component_by_class(u.RectLightComponent)
    for name,where in [('Full',(0,585,121)),('Side',(585,0,121)),('Rear',(0,-585,121))]:
        softbox.set_intensity(1790*.008 if name=='Rear' else 0.)
        yield from capture(name,where,(0,0,82),1440,2400,11.35,54,-.25)
    softbox.set_intensity(0.)
    stage_set[1].set_actor_hidden_in_game(True)
    yield from capture('LeftEar',(120,18,154),(7,0,153),1400,1400,5.5,54,-.18)
    yield from capture('Front',(0,202,175),(0,0,154),1800,1800,10,54,-.31)
    yield from capture('Portrait',(103,173,180),(0,0,152),1620,1800,10.2,54,-.30)
    lx_worn['braid'].set_actor_hidden_in_game(True)
    yield from capture('Profile',(193,0,157),(0,0,153),1500,1500,10.5,54,-.25)
    lx_worn['braid'].set_actor_hidden_in_game(False)
    for item,power,tint in zip(rig,(2470,1320,4150,2970,640,740,0,235),
            ((255,237,217),(181,213,255),(235,151,175),(169,233,255),
             (157,189,227),(218,195,202),(225,228,252),(246,248,255))):
        light=item.get_component_by_class(u.RectLightComponent)
        light.set_intensity(power*.008)
        light.set_light_color(u.LinearColor(*((v/255.)**2.2 for v in tint),1.))
    back=stage_set[0].get_component_by_class(u.StaticMeshComponent).get_material(0)
    back.set_vector_parameter_value('Tint',u.LinearColor(.092,.125,.18,1.))
    back.set_scalar_parameter_value('Glow',1.24)
    yield from wait(25)
    yield from capture('Key',(91,198,182),(0,0,149),1920,1920,12.55,64,-.20)
    report={'profile':'offscreen-cinematic-v1','mode':'static','asset':ch.get_path_name(),
        'can_build':C.can_build_meta_human(ch),'body':'rest pose fitting duplicate',
        'parts':{name:ob.get_component_by_class(u.StaticMeshComponent).get_editor_property('static_mesh').get_path_name() for name,ob in lx_worn.items()},
        'visual_review':'manual','motion':'untested'}
    write('assembly.json',report)
    log('Render sequence finished')
