"""Face sculpt, skin and strand grooming. Run inside the isolated UE session."""
def skin_eyes(person):
    C.commit_makeup_settings(person,u.MetaHumanCharacterMakeupSettings())
    skin=person.skin_settings
    skin.skin.u=.26
    skin.skin.v=.20
    skin.skin.roughness=1.04
    skin.freckles.density=.26
    skin.freckles.strength=.43
    skin.freckles.saturation=.51
    skin.freckles.tone_shift=.48
    skin.accents.nose.redness=.56
    skin.accents.cheeks.redness=.55
    skin.accents.lips.saturation=.45
    skin.accents.lips.lightness=.43
    C.commit_skin_settings(person,skin)
    eyes=person.eyes_settings
    for eye in (eyes.eye_left,eyes.eye_right):
        eye.iris.primary_color_u=.56
        eye.iris.primary_color_v=.36
        eye.iris.secondary_color_u=.62
        eye.iris.secondary_color_v=.28
        eye.iris.global_saturation=.72
        eye.iris.global_tint=u.LinearColor(1.,.65,.38,1.)
        eye.iris.limbal_ring_size=.48
        eye.pupil.dilation=.97
    C.commit_eyes_settings(person,eyes)
def reshape(person,pairs,odd):
    deltas={}
    for (l,r),(dx,dy,dz) in pairs.items():
        deltas[l]=V(-dx,dy,dz)
        deltas[r]=V(dx,dy,dz)
    for k,v in odd.items():deltas[k]=V(*v)
    C.translate_face_landmarks(person,list(deltas),list(deltas.values()))
    C.commit_face_state(person)
def facial(person):
    reshape(person,{
        (77,24):(-.07,.025,-.47),(10,26):(-.05,.00,-.25),(78,25):(-.06,-.01,.09),
        (33,19):(.07,.055,-.045),(44,20):(-.015,0,-.105),(51,35):(.005,0,-.09),
        (52,36):(.02,0,-.12),(53,37):(.02,0,.045),(22,18):(.07,.06,.04),
        (66,23):(-.07,.095,.03),(70,74):(-.07,0,.01),(67,45):(.085,.035,-.15),
        (47,31):(-.07,-.09,.025),(48,32):(-.16,.06,.09),(49,34):(-.085,.025,.055),
        (9,16):(-.08,-.055,.24),(2,29):(-.18,.04,-.01),(1,28):(-.08,-.02,0),
        (3,30):(-.08,.03,.07),(63,43):(-.16,.075,.09),
        (54,38):(-.34,0,0),(56,39):(-.29,0,0)
    },{59:(0,.06,-.19),6:(0,.13,0),64:(0,.34,-.23),65:(0,.065,-.095),
        5:(0,-.055,-.065),50:(0,.04,.125),4:(0,-.06,.28),62:(0,.14,.12)})
def restyle(person,style=None,brow=None):
    global pc
    pc=C.get_preview_collection(person)
    pc.default_instance.set_single_slot_selection("Outfits",u.MetaHumanPaletteItemKey())
    for slot,st in [('Hair',style),('Eyebrows',brow)]:
        if st:
            key=pc.try_add_item_from_wardrobe_item(slot,load('/MetaHumanCharacter/Optional/Grooms/Bindings/'+slot+'/WI_'+slot+'_'+st))
            pc.default_instance.set_single_slot_selection(slot,key)
    C.on_edit_preview_collection(person)
    C.assemble_for_preview(person)
    for data in pc.default_instance.get_slot_selection_data():
        sel=data.selection
        slot=str(sel.slot_name)
        if slot not in ('Hair','Eyebrows','Eyelashes'):continue
        item=u.MetaHumanPaletteItemPath(item_key=sel.selected_item)
        params=pc.default_instance.get_instance_parameters(item_path=item)
        for par in params:
            if str(par.name)=='Melanin':par.set_float(value=.84 if slot=='Hair' else .87)
            if str(par.name)=='Roughness':par.set_float(value=.56)
    C.on_edit_preview_collection(person)
def finish_skin(person,index=0):
    skin=person.skin_settings
    skin.skin.face_texture_index=index
    skin.freckles.density=.20
    skin.freckles.strength=.34
    skin.skin.roughness=.94
    skin.accents.under_eye.lightness=.43
    skin.accents.cheeks.redness=.555
    skin.accents.lips.lightness=.462
    C.commit_skin_settings(person,skin)
    cosmetics=u.MetaHumanCharacterMakeupSettings()
    cosmetics.lips.type=u.MetaHumanCharacterLipsMakeupType.NATURAL
    cosmetics.lips.color=u.LinearColor(.21,.049,.047,1.)
    cosmetics.lips.roughness=.54
    cosmetics.lips.opacity=.115
    cosmetics.eyes.type=u.MetaHumanCharacterEyeMakeupType.SOFT_SMOKEY
    cosmetics.eyes.primary_color=u.LinearColor(.049,.022,.013,1.)
    cosmetics.eyes.secondary_color=u.LinearColor(.095,.046,.033,1.)
    cosmetics.eyes.opacity=.08
    C.commit_makeup_settings(person,cosmetics)
def refine(person):
    reshape(person,{(77,24):(-.13,.03,-.19),(10,26):(-.03,.015,-.12),(78,25):(.06,.01,.11),
        (33,19):(.025,0,0),(51,35):(.03,.03,-.04),(22,18):(-.06,.04,.04),(53,37):(-.03,.04,-.02),
        (2,29):(-.19,.09,.05),(1,28):(-.14,0,0),(63,43):(-.28,.14,.11),(3,30):(-.26,.13,0),
        (67,45):(.14,.05,.01),(47,31):(-.14,-.28,-.11),(48,32):(-.10,.065,.12),
        (49,34):(-.09,.10,.15),(9,16):(-.14,-.09,.16)},
        {59:(0,.02,-.12),6:(0,.20,.0),64:(0,.2,-.035),65:(0,.14,-.01),
        5:(0,-.17,-.19),50:(0,.11,.065),4:(0,-.04,.19),62:(0,.16,.15)})


def trim_hair(person_actor):
    g=next(m for m in person_actor.get_components_by_class(u.GroomComponent) if m.get_name()=='Hair')
    p=list(g.groom_groups_desc)
    assert len(p)==2
    for k,d in enumerate(p):
        d.hair_width_override=False
        d.hair_width=.1
        d.hair_length_scale_override=True
        d.hair_length_scale=.05 if k else 1.
    g.set_editor_property('groom_groups_desc',p)
    g.set_hair_length_scale_enable(True)
    log('Groom groups '+str([d.export_text()[-100:] for d in g.groom_groups_desc]))
def last_pass(person):
    skin=person.skin_settings
    skin.accents.lips.saturation=.31
    skin.accents.lips.lightness=.455
    skin.accents.under_eye.lightness=.465
    skin.skin.u=.25
    skin.skin.v=.235
    skin.skin.roughness=.985
    skin.freckles.density=.23
    skin.freckles.strength=.405
    C.commit_skin_settings(person,skin)
    for i in range(2):
        reshape(person,{(67,45):(-.15,.035,.06),(70,74):(-.075,0,.02),
            (47,31):(-.03,-.1,-.09),(9,16):(-.025,-.05,.11),
            (63,43):(-.08,.02,.04),(3,30):(-.11,.01,-.035),
            (77,24):(-.03,.025,-.12),(10,26):(-.02,.02,-.06)},
            {64:(0,-.085,-.025),5:(0,.01,-.08),4:(0,-.03,.085),62:(0,.06,-.08)})
    identify(person,'Model')


def director_pass(person):
    """Settle alar base, chin and brow line against a neutral, unobstructed profile."""
    skin=person.skin_settings
    skin.accents.lips.saturation=.18
    skin.accents.lips.lightness=.445
    skin.accents.nose.redness=.545
    C.commit_skin_settings(person,skin)
    for i in range(2):
        reshape(person,{(10,26):(.025,0,-.165),(77,24):(-.04,.035,-.056),
            (52,36):(.01,.025,-.025),(51,35):(.02,0,-.06),(44,20):(.005,0,-.065),
            (67,45):(.075,.04,-.095),(47,31):(.02,-.095,-.11),
            (9,16):(-.05,.06,.18),(49,34):(-.02,.07,.04),
            (2,29):(-.095,.015,.0),(63,43):(-.1,.02,-.06),(3,30):(-.07,.14,-.04)},
            {64:(0,.04,-.22),65:(0,.045,-.11),5:(0,-.05,-.165),
             50:(0,.08,.055),4:(0,.035,.245),62:(0,.37,-.1)})

    reshape(person,{(44,20):(.00,.02,.123),(51,35):(.02,0,.106),(52,36):(.01,0,.095),(53,37):(.00,.00,-.035),
        (9,16):(.045,-.01,-.12),(47,31):(.055,.01,.077),(48,32):(.105,.03,.025),
        (77,24):(-.025,.018,.025),(67,45):(.02,-.01,.035)}, {5:(0,.015,.104),4:(0,.01,-.145),64:(0,-.07,.027),62:(0,-.015,.02)})


def closeup_pass(person):
    """Fit the approved front and quarter views; keep the ear attachment region fixed."""
    skin=person.skin_settings
    skin.accents.lips.saturation=.24
    skin.accents.lips.lightness=.455
    skin.accents.cheeks.redness=.526
    skin.accents.nose.redness=.533
    skin.skin.roughness=1.025
    skin.freckles.density=.19
    skin.freckles.strength=.342
    C.commit_skin_settings(person,skin)
    eyes=person.eyes_settings
    for eye in (eyes.eye_left,eyes.eye_right):
        eye.pupil.dilation=.735
        eye.iris.global_tint=u.LinearColor(1.,.79,.55,1.)
        eye.iris.primary_color_v=.46
        eye.sclera.use_custom_tint=True
        eye.sclera.tint=u.LinearColor(.78,.73,.69,1.)
    C.commit_eyes_settings(person,eyes)
    for _ in range(2):
        reshape(person,{
            (77,24):(-.01,.035,-.145),(10,26):(.01,.01,-.04),(78,25):(-.02,.015,.06),
            (33,19):(.03,0,-.055),(44,20):(.075,0,-.035),(51,35):(.06,0,.01),
            (52,36):(.075,0,-.065),(53,37):(.085,0,.005),(22,18):(.045,0,.046),
            (47,31):(-.085,.065,.026),(48,32):(-.19,.07,.065),(49,34):(-.09,.06,.06),
            (9,16):(-.07,.01,.125),(3,30):(-.17,.025,.185),(2,29):(-.20,.04,.09),
            (63,43):(-.22,.06,.15),(66,23):(-.145,0,.03),(67,45):(.025,.035,-.018)
        },{5:(0,.085,.045),4:(0,-.015,.14),50:(0,.065,.06),
           62:(0,.005,.22),59:(0,.015,-.075),64:(0,-.16,-.026),65:(0,.09,-.035)})


def profile_pass(person):
    """Narrow the lower face and soften the tip in the left profile."""
    skin=person.skin_settings
    skin.freckles.density=.225
    skin.freckles.strength=.39
    C.commit_skin_settings(person,skin)
    for _ in range(2):
        reshape(person,{
            (67,45):(-.056,.016,.04),(70,74):(-.046,.012,.005),
            (2,29):(-.18,.02,.105),(1,28):(-.16,.025,.14),
            (63,43):(-.205,.09,.165),(3,30):(-.14,.04,.115),
            (47,31):(-.02,.056,.075),(9,16):(-.025,.01,.02),
            (33,19):(.06,.015,-.01),(22,18):(.04,.01,.018),
            (44,20):(.04,0,.032),(52,36):(.034,.01,.03),
            (77,24):(-.01,.0,-.05),(78,25):(.0,.01,.04)
        },{64:(0,-.195,.145),65:(0,-.05,.03),62:(0,-.005,.14),
           4:(0,.03,.015),5:(0,.095,.10),50:(0,.09,.045)})
