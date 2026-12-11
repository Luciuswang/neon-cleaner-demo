import random, unreal

MAP = "/Game/RiverNative/L_RiverVillage"
MAT_DIR, MAT_NAME = "/Game/RiverNative/Materials", "M_RiverBendSurface"
WZ, Y0, Y1, SEED = -18.0, -2700.0, 1900.0, 1211  # water z, assumed creek y span (cm)
AVOID = ((-400, 190), (-2300, 205), (1500, 205))
SPEC = {  # prefix: (min h, max h, max crown radius, min ground above water, (setback min, max)) cm
    "RF4_Sedges": (30, 55, 45, 3, (8, 60)),
    "RF4_Sward": (35, 75, 55, 8, (30, 130)),
    "RF5_BananaMargins": (160, 340, 150, 45, (120, 300))}
HLSL = """float2 p=P.xy*.01,w=p+float2(sin(p.y*.37+T*.21)+.5*sin(p.y*1.3-T*.4)+.35*sin(p.y*2.9+p.x*1.7+T*.6),.6*sin(p.x*.9+T*.17))*.8;
float2 g=0;float f=1.4;
for(int i=0;i<7;i++){float2 d=normalize(float2(.75*sin(i*2.4+1.),1.));
g+=d*(.6+.4*sin(i*5.1))*cos(dot(w,d)*f-T*(1.1+.35*i)+i*1.7+1.5*sin(p.x*(.6+.3*i)+T*.13*i));f*=1.75;}
float m=.55+.45*sin(w.x*.8+2.*sin(w.y*.5+T*.1))*sin(w.y*.33+1.3);
return normalize(float3(-g*.10*(.40+m),1.));"""


def _material():
    L, EAL, path = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, f"{MAT_DIR}/{MAT_NAME}"
    if EAL.does_asset_exist(path):
        m = EAL.load_asset(path)
        if not isinstance(m, unreal.Material):
            raise RuntimeError(f"{path} exists and is not a Material")
        if EAL.get_metadata_tag(m,"RiverBendRevision")=="sky-flow-v4":
            return m
        L.delete_all_material_expressions(m)
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in (("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT),
                 ("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING),
                 ("tangent_space_normal", False), ("two_sided", False)):
        m.set_editor_property(k, v)
    n = [0]

    def E(cls, **props):
        e = L.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -900 + 220 * (n[0] % 4), 160 * (n[0] // 4))
        n[0] += 1
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def C(a, b, pin=""):
        if not L.connect_material_expressions(a, "", b, pin):
            raise RuntimeError(f"connect failed: {b.get_name()}.{pin}")

    def O(e, prop):
        if not L.connect_material_property(e, "", prop):
            raise RuntimeError(f"output connect failed: {prop}")

    MP = unreal.MaterialProperty
    pos = E("WorldPosition")
    t = E("Multiply")
    C(E("Time"), t, "A")
    C(E("ScalarParameter", parameter_name="FlowSpeed", default_value=0.6), t, "B")
    ins = []
    for nm in ("P", "T"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    nrm = E("Custom", code=HLSL, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, inputs=ins, description="RiverBendRipples")
    C(pos, nrm, "P")
    C(t, nrm, "T")
    shore, deep = E("DepthFade", fade_distance_default=14.0), E("DepthFade", fade_distance_default=85.0)
    col = E("LinearInterpolate")
    C(E("Constant3Vector", constant=unreal.LinearColor(0.104, 0.150, 0.121, 1)), col, "A")
    C(E("Constant3Vector", constant=unreal.LinearColor(0.016, 0.075, 0.083, 1)), col, "B")
    C(deep, col, "Alpha")
    body = E("LinearInterpolate", const_a=0.115, const_b=0.59)
    C(deep, body, "Alpha")
    fres = E("Fresnel", exponent=5.0, base_reflect_fraction=0.02)
    C(nrm, fres, "Normal")
    mx = E("Max")
    C(body, mx, "A")
    C(fres, mx, "B")
    op = E("Multiply")
    C(mx, op, "A")
    C(shore, op, "B")
    O(col, MP.MP_BASE_COLOR)
    O(nrm, MP.MP_NORMAL)
    O(op, MP.MP_OPACITY)
    sky=EAL.load_asset('/Game/RiverNative/Daylight/T_RiverPartlyCloudy')
    if sky:
        def custom(code,src,num):
            pins=[]
            for key,node in src:
                i=unreal.CustomInput();i.set_editor_property('input_name',key);pins.append(i)
            expr=E('Custom',code=code,inputs=pins,output_type=getattr(unreal.CustomMaterialOutputType,'CMOT_FLOAT'+str(num)))
            for key,node in src:C(node,expr,key)
            return expr
        cam=E('CameraVectorWS')
        rd=custom('float3 r=reflect(-normalize(V),normalize(N));return normalize(float3(-r.y,r.x,max(.04,r.z*.96+.07)));',[('V',cam),('N',nrm)],3)
        radiance=E('TextureSample',texture=sky,sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        C(rd,radiance,'UVs')
        refl=custom('''float f=.032+.79*pow(1.-saturate(dot(normalize(V),normalize(N))),4.5);
return min(S.rgb,float3(2.4,2.4,2.4))*float3(4900,5600,6900)*f;''',
            [('V',cam),('N',nrm),('S',radiance)],3)
        O(refl,MP.MP_EMISSIVE_COLOR)
    O(E("Constant", r=0.24), MP.MP_ROUGHNESS)
    O(E("Constant", r=0.3), MP.MP_SPECULAR)
    L.recompile_material(m)
    EAL.set_metadata_tag(m,"RiverBendRevision","sky-flow-v4" if sky else "clear-day-v3")
    assert EAL.save_loaded_asset(m, False)
    return m


def run(bank_at, height_at, water_component):
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if not isinstance(water_component, unreal.ProceduralMeshComponent) or water_component.get_num_sections() < 1:
        raise RuntimeError("water_component must be a ProceduralMeshComponent with section 0")
    if world.get_path_name().split('.')[0] != MAP or not water_component.get_owner() in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        raise RuntimeError("wrong map / water component not in editor world")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = eas.get_all_level_actors()
    ISM = unreal.InstancedStaticMeshComponent
    src = {}
    for pre in SPEC:
        cs = [c for a in actors if a.get_actor_label().startswith(pre) for c in a.get_components_by_class(ISM) if c.static_mesh]
        if not cs:
            raise RuntimeError(f"no source ISM for {pre}")
        mesh = cs[0].static_mesh
        mp = mesh.get_path_name()
        ext = mesh.get_bounds().box_extent
        if not mp.startswith("/Game/") or "ParagonPhase" in mp or ext.z < 1 or max(ext.x, ext.y) < 1:
            raise RuntimeError(f"{pre}: mesh not a valid original local asset: {mp}")
        src[pre] = (cs, mesh, 2.0 * ext.z, max(ext.x, ext.y))

    def bk(y):
        try:
            l, r = bank_at(y)
            return (l, r) if l < r else (r, l)
        except Exception:
            return None

    def ok(x, y):
        if abs(x) > 740 or any(abs(y - c) < h for c, h in AVOID):
            return False
        for yy in (y - 35, y, y + 35):
            b = bk(yy)
            if not b or b[0] - 10 < x < b[1] + 10:
                return False
        return True

    rng = random.Random(SEED)
    out = {p: [] for p in SPEC}

    def group(pre, yc, side, n, spread, hk=1.0):
        lo, hi, cr, up, (d0, d1) = SPEC[pre]
        H, R = src[pre][2], src[pre][3]
        g = []
        for _ in range(n):
            loose = rng.random() < 0.22
            y = rng.gauss(yc, spread * (2.2 if loose else 1.0))
            d = rng.uniform(d0, d1) * (1.6 if loose else 1.0)
            for _ in range(8):
                b = bk(y)
                if not b:
                    break
                x = b[0] - d if side < 0 else b[1] + d
                if ok(x, y):
                    z = height_at(x, y)
                    if z >= WZ + up:
                        s = min(rng.uniform(lo, hi) * hk / H, cr / R)
                        g.append(unreal.Transform(location=unreal.Vector(x, y, z - 2.0 * s),
                                                  rotation=unreal.Rotator(roll=0, pitch=0, yaw=rng.uniform(0, 360)),
                                                  scale=unreal.Vector(s * rng.uniform(0.9, 1.1), s * rng.uniform(0.9, 1.1), s)))
                        break
                d += 25
        if len(g) >= 3:
            out[pre] += g
            return True
        return False

    for side in (-1, 1, -1, 1):  # rocky overlook and opposing bank
        group(rng.choice(("RF4_Sedges", "RF4_Sward")), 400 + rng.uniform(-70, 70), side, rng.randint(4, 10), rng.uniform(40, 110))
    y = Y0
    while y < Y1:
        y += rng.uniform(150, 330)
        if rng.random() < 0.3:
            continue
        for side in rng.sample((-1, 1), rng.choice((1, 1, 2))):
            group(rng.choice(("RF4_Sedges", "RF4_Sward", "RF4_Sward")), y + rng.uniform(-50, 50), side, rng.randint(3, 12), rng.uniform(35, 150))
    y = Y0 + 150
    while y < Y1 - 150:  # sparse low sedges on point bars (inner bank of bends)
        a, b, c = bk(y - 150), bk(y), bk(y + 150)
        if a and b and c and rng.random() < 0.55:
            cv = (a[0] + a[1] + c[0] + c[1]) / 2 - (b[0] + b[1])
            if abs(cv) > 25:
                group("RF4_Sedges", y, 1 if cv > 0 else -1, rng.randint(3, 5), 95, 0.7)
        y += rng.uniform(110, 190)
    used = []
    for _ in range(60):  # a few banana clusters on higher ground
        if len(used) >= 4:
            break
        yc = rng.uniform(Y0, Y1)
        if all(abs(yc - u) > 550 for u in used) and group("RF5_BananaMargins", yc, rng.choice((-1, 1)), rng.randint(3, 4), 70):
            used.append(yc)

    res = {"material": None, "placed": {}, "originalRootsRefit": {}}
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    with unreal.ScopedEditorTransaction("RiverBend riparian"):
        mat = _material()
        water_component.modify()
        water_component.set_material(0, mat)
        res["material"] = water_component.get_material(0).get_path_name()
        for pre, (cs, mesh, H, R) in src.items():
            label = "RB_Host_" + pre
            host = next((a for a in actors if a.get_actor_label() == label), None)
            if host is None:
                host = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
                host.set_actor_label(label)
            elif not isinstance(host, unreal.StaticMeshActor):
                raise RuntimeError(f"{label} is not a StaticMeshActor host")
            comps = host.get_components_by_class(ISM)
            if not comps:
                hs = sds.k2_gather_subobject_data_for_instance(host)
                sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=hs[0], new_class=ISM, blueprint_context=None))
                comps = host.get_components_by_class(ISM)
                if not comps:
                    raise RuntimeError(f"{label}: ISM subobject not created")
            c = comps[0]
            c.modify()
            c.clear_instances()
            c.set_mobility(unreal.ComponentMobility.STATIC)
            c.set_static_mesh(mesh)
            for i in range(cs[0].get_num_materials()):
                c.set_material(i, cs[0].get_material(i))
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            if out[pre]:
                c.add_instances(out[pre], False, True)
            got = c.get_instance_count()
            if got != len(out[pre]) or c.static_mesh != mesh:
                raise RuntimeError(f"{label}: readback {got} != {len(out[pre])}")
            res["placed"][pre] = got
            fl = tot = 0
            for s in cs:
                s.modify()
                bottom=mesh.get_bounding_box().min.z
                for i in range(s.get_instance_count()):
                    tr = s.get_instance_transform(i, True)
                    p = tr.translation
                    tot += 1
                    b = bk(p.y) if abs(p.x) < 830 else None
                    if b:
                        # Keep original plan positions and scales. Plants in the
                        # new thalweg sit below the bed instead of floating.
                        z=height_at(p.x,p.y)-bottom*tr.scale3d.z-2.
                        if b[0]+8<p.x<b[1]-8:
                            z-=H*tr.scale3d.z+12.
                        if abs(p.z-z)>.1:
                            tr.translation=unreal.Vector(p.x,p.y,z)
                            s.update_instance_transform(i,tr,True,True,True)
                            fl+=1
            res["originalRootsRefit"][pre] = {"adjusted": fl, "total": tot}
    unreal.log(f"[RiverBend] {res}")
    return res
