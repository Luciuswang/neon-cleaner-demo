# foam_wakes.py — concept copy only; does not save the map
import unreal, math, random
from meander_creek import edges, WZ, CROSS
MP = '/Game/RiverConcept/Materials/M_FoamFine'; TAG = 'RB_FoamWakes'; Z = WZ + .95

def _mat():
    if unreal.EditorAssetLibrary.does_asset_exist(MP): return unreal.load_asset(MP)
    L = unreal.MaterialEditingLibrary; d, n = MP.rsplit('/', 1)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(n, d, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('two_sided', True)
    m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('translucency_lighting_mode', unreal.TranslucencyLightingMode.TLM_SURFACE)
    E = lambda c, x: L.create_material_expression(m, c, x, 0)
    c = E(unreal.MaterialExpressionConstant3Vector, -400); c.set_editor_property('constant', unreal.LinearColor(.62, .61, .57, 1))
    r = E(unreal.MaterialExpressionConstant, -400); r.set_editor_property('r', .55)
    no = E(unreal.MaterialExpressionNoise, -700); no.set_editor_property('scale', .05); no.set_editor_property('output_min', 0.)
    lp = E(unreal.MaterialExpressionLinearInterpolate, -500); lp.set_editor_property('const_a', .12); lp.set_editor_property('const_b', .40)
    vc = E(unreal.MaterialExpressionVertexColor, -500); mu = E(unreal.MaterialExpressionMultiply, -300)
    L.connect_material_expressions(no, '', lp, 'Alpha'); L.connect_material_expressions(lp, '', mu, 'A'); L.connect_material_expressions(vc, 'A', mu, 'B')
    L.connect_material_property(c, '', unreal.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(r, '', unreal.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(mu, '', unreal.MaterialProperty.MP_OPACITY)
    L.recompile_material(m); assert unreal.EditorAssetLibrary.save_loaded_asset(m, False); return m

def apply():
    assert unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name().split('.')[0]=='/Game/RiverConcept/L_RiverVillage_Concept'
    S = unreal.get_editor_subsystem(unreal.EditorActorSubsystem); R = random.Random(1211); B = []
    for a in S.get_all_level_actors():
        if a.get_actor_label() == TAG: S.destroy_actor(a); continue
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            if 'RB_FracturedOutcrops' not in a.get_actor_label() + c.get_name() or not c.static_mesh: continue
            e = c.static_mesh.get_bounds().box_extent
            for i in range(c.get_instance_count()):
                t = c.get_instance_transform(i, True); p, s = t.translation, t.scale3d
                rad = max(e.x * abs(s.x), e.y * abs(s.y)); h = e.z * abs(s.z); l, r = edges(p.y)
                if p.z - h < WZ < p.z + h and l + rad * .5 < p.x < r - rad * .5: B.append((rad, p.x, p.y))
    B = sorted(B, reverse=True)[:10]; vs, idx, nm, uv, col = [], [], [], [], []
    def rib(x, y, ln, w, a):
        dx = R.uniform(-.08, .08) * ln; prev = None; n = 6
        for k in range(n + 1):
            t = k / n; yy = y + ln * t; xx = x + dx * t; hw = w * (1 - .85 * t) * .5; l, r = edges(yy)
            if xx - hw < l + 8 or xx + hw > r - 8: break
            b = len(vs); al = a * max(0.,math.sin(math.pi * t)) ** .6
            for q in (-hw, hw):
                vs.append(unreal.Vector(xx + q, yy, Z)); nm.append(unreal.Vector(0, 0, 1))
                uv.append(unreal.Vector2D(float(q > 0), t)); col.append(unreal.LinearColor(1, 1, 1, al))
            if prev is not None: idx.extend([prev, prev + 1, b, prev + 1, b + 1, b])
            prev = b
    for rad, x, y in B:
        for o in (-.75, -.2, .45):
            yy = y + rad * (.85 + R.uniform(0, .3))
            for _ in range(R.randint(2, 3)):                      # broken dashes with gaps
                ln = rad * R.uniform(.35, .7); rib(x + o * rad, yy, ln, rad * R.uniform(.05, .1), R.uniform(.6, 1)); yy += ln + rad * R.uniform(.25, .5)
    def froth(y, side, k):
        for _ in range(k):
            yy = y + R.uniform(-60, 60); l, r = edges(yy); wd = r - l
            rib((l + wd * R.uniform(.06, .2)) if side < 0 else (r - wd * R.uniform(.06, .2)), yy, R.uniform(18, 40), R.uniform(3, 6), R.uniform(.4, .7))
    for cy in (CROSS if isinstance(CROSS, (list, tuple)) else [CROSS]):
        cy = cy if isinstance(cy, (int, float)) else cy[-1]
        froth(cy, -1, 4); froth(cy, 1, 4)
    if B:
        mid = lambda y: sum(edges(y)) * .5; ys = [b[2] for b in B]; y0, y1 = min(ys), max(ys)
        cv = lambda y: mid(y - 150) + mid(y + 150) - 2 * mid(y)
        by = max((y0 + (y1 - y0) * i / 40 for i in range(41)), key=lambda y: abs(cv(y)))
        froth(by, 1 if cv(by) > 0 else -1, 6)
    a = S.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0)); a.set_actor_label(TAG); a.set_actor_enable_collision(False)
    D = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    D.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=D.k2_gather_subobject_data_for_instance(a)[0], new_class=unreal.ProceduralMeshComponent, blueprint_context=None))
    pm = a.get_component_by_class(unreal.ProceduralMeshComponent)
    pm.create_mesh_section_linear_color(0, vs, idx, nm, uv, [], [], [], col, [], False, False)
    pm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION); pm.set_cast_shadow(False); pm.set_material(0, _mat())
    return {'boulders': len(B), 'verts': len(vs), 'tris': len(idx) // 3}
