import math, random, unreal
from meander_creek import edges, height_at, WZ, CROSS

MAP = '/Game/RiverConcept/L_RiverVillage_Concept'
TAG = 'RC_CutbankRoots'
V3, V2 = unreal.Vector, unreal.Vector2D
R = random.Random(1211)

def _mat(*keys):
    for a in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path('/Game', True):
        n = str(a.asset_name).lower()
        if 'Material' in str(a.asset_class_path.asset_name) and all(k in n for k in keys):
            return a.get_asset()

def _host(world):
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        if a.get_actor_label() == TAG:
            c = a.get_components_by_class(unreal.ProceduralMeshComponent)
            if c:
                return c[0]
            break
    else:
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.StaticMeshActor, V3())
        a.set_actor_label(TAG)
    a.set_actor_enable_collision(False)
    s = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    s.add_new_subobject(unreal.AddNewSubobjectParams(
        parent_handle=s.k2_gather_subobject_data_for_instance(a)[0],
        new_class=unreal.ProceduralMeshComponent, blueprint_context=None))
    return a.get_components_by_class(unreal.ProceduralMeshComponent)[0]

def _emit(pm, sec, V, U, T, mat):
    n = len(V); V = V + V; U = U + U          # back faces: reversed winding
    T = T + [i + n for i in T[::-1]]
    N = [V3() for _ in V]
    for i in range(0, len(T), 3):
        a, b, c = T[i:i + 3]
        f = (V[c] - V[a]).cross(V[b] - V[a])
        for k in (a, b, c):
            N[k] = N[k] + f
    pm.create_mesh_section_linear_color(sec,V,T,[v.normal() for v in N],U,[],[],[],[],[],False,False)
    if mat:
        pm.set_material(sec, mat)

def _strand(V, U, T, p, dr, r, d, dp, cnt):
    cnt[0] += 1
    J = [R.uniform(-.3, .3) for _ in range(5)]
    K = [R.uniform(.7, 1.3) for _ in range(5)]
    ph, prev, v = R.uniform(0, 6.28), None, 0
    while r > .35 and p.z > WZ - 5 and v < 40:
        a = dr.cross(V3(.2, 1, .1)).normal(); b = dr.cross(a)
        base = len(V)
        for i in range(6):
            t = ph + (i % 5) * 1.257 + J[i % 5]; rr = r * K[i % 5]
            V.append(p + a * (math.cos(t) * rr) + b * (math.sin(t) * rr))
            U.append(V2(i / 5, v * .3))
        if prev is not None:
            for i in range(5):
                T += [prev + i, prev + i + 1, base + i, prev + i + 1, base + i + 1, base + i]
        prev = base
        if dp < 2 and v > 1 and R.random() < .14:
            _strand(V, U, T, p, (dr + V3(R.uniform(-.5, .5), R.uniform(-.7, .7), -.2)).normal(), r * .6, d, dp + 1, cnt)
        dr = (dr + V3(R.uniform(-.3, .3) - d * .05, R.uniform(-.3, .3), -.28)).normal()
        p = p + dr * R.uniform(9, 15); r *= R.uniform(.86, .95)
        ph += R.uniform(-.25, .25); v += 1

def apply():
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if w.get_path_name().split('.')[0]!=MAP:
        raise RuntimeError('wrong world')
    c = CROSS.values() if isinstance(CROSS, dict) else CROSS if hasattr(CROSS, '__iter__') else [CROSS]
    CS = [float(v[1] if hasattr(v, '__len__') else v) for v in c]
    ok = lambda y: all(abs(y - q) >= 185 for q in CS)
    mud = _mat('m_mud'); bark = _mat('palm', 'bark') or mud
    pm = _host(w); pm.clear_all_mesh_sections()
    pm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    RV, RU, RT, cnt, faces = [], [], [], [0], 0
    for sec, (y0, y1) in enumerate(((720, 1120), (250, 510))):
        ys = list(range(y0, y1 + 1, 20)); V, U, T = [], [], []
        for j, y in enumerate(ys):
            l, r = edges(y)[:2]; d = -1 if l < r else 1
            e = math.sqrt(max(0.,math.sin(math.pi * j / (len(ys) - 1))))
            xt = l + d * R.uniform(18, 34); zt = min(height_at(xt, y), WZ + 260)
            for k in range(5):
                t = k / 4
                V.append(V3(xt - d * t ** 1.4 * (45 + 30 * e) + R.uniform(-5, 5),
                            y + R.uniform(-6, 6), zt + (WZ - 6 - zt) * t + R.uniform(-4, 4)))
                U.append(V2(y / 150, t))
            if not ok(y):
                continue
            for _ in range(R.randint(1, 2)):
                x = l + d * R.uniform(8, 38); yy = y + R.uniform(-9, 9)
                _strand(RV, RU, RT, V3(x, yy, height_at(x, yy) + 3),
                        V3(-d * .6, R.uniform(-.3, .3), -.5).normal(), R.uniform(2.2, 4.5), d, 0, cnt)
            if j and ok(ys[j - 1]):
                for k in range(4):
                    q = j * 5 + k
                    T += [q - 5, q - 4, q, q - 4, q + 1, q]; faces += 2
        _emit(pm, sec, V, U, T, mud)
    _emit(pm, 2, RV, RU, RT, bark)
    return {'bank_tris': faces * 2, 'root_strands': cnt[0], 'root_tris': len(RT) // 3 * 2, 'sections': 3}
