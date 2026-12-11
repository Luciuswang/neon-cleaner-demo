"""Outside-bank canopy. All positions and bounds are UE world/local centimetres."""
import math
import random

TAG = 'RiverNative_BendCanopy'
MAP = '/Game/RiverNative/L_RiverVillage'
MESHES = {
    'island': '/Game/RiverNative/Foliage/FoliageRevision/IslandTree01/island_tree_01/StaticMeshes/island_tree_01',
    'small': '/Game/RiverNative/Foliage/FoliageRevision/TreeSmall02/tree_small_02/StaticMeshes/tree_small_02',
    'banana': '/Game/RiverNative/Hero/VillageBanana/VillageBanana/StaticMeshes/VillageBanana',
}
HEIGHTS = {'island': (620, 1050), 'small': (400, 640), 'banana': (200, 420)}
Y_MIN, Y_MAX, X_ROOT = -7400, -3800, 2300
PLAY_S, PLAY_PAD, CH_PAD, GATE_LEN = -3700, 120, 60, 1500
STEP, PROBE, MAX_DZ = 25, 80, 36


def _clumps(bank, rng):
    """Follow curvature rather than a straight row; alternate on straight reaches."""
    mid = lambda y: sum(bank(y)) * .5
    out, prev, y = [], rng.choice((-1, 1)), Y_MIN + 250
    while y < Y_MAX - 250:
        seg = rng.uniform(420, 760)
        best = (0, min(y + seg / 2, Y_MAX - 250))
        for i in range(int(seg // 50)):
            yy = min(y + i * 50, Y_MAX - 250)
            k = mid(yy - 250) + mid(yy + 250) - 2 * mid(yy)
            if abs(k) > abs(best[0]):
                best = (k, yy)
        prev = (-1 if best[0] > 0 else 1) if abs(best[0]) > 15 else -prev
        out.append((best[1], prev))
        y += seg
    return out


def plan(bank_at, height_at, bounds, seed=1211, cap=45):
    """Pure planner. Bounds per mesh are (xmin,ymin,zmin,xmax,ymax,zmax)."""
    rng, cache, out = random.Random(seed), {}, []

    def bank(y):
        if y not in cache:
            left, right = bank_at(y)
            if not (math.isfinite(left) and math.isfinite(right) and left < right):
                raise ValueError('Invalid bank edges at y=%s: %r' % (y, (left, right)))
            cache[y] = (left, right)
        return cache[y]

    for b in bounds.values():
        if not all(map(math.isfinite, b)) or b[5] - b[2] <= 1:
            raise ValueError('Invalid imported plant bounds: %r' % (b,))
    foot = {k: max(math.hypot(x, y) for x in (b[0], b[3]) for y in (b[1], b[4])) for k, b in bounds.items()}
    for cy, side in _clumps(bank, rng):
        quota, up, dn, got = rng.randint(4, 9), rng.uniform(90, 330), rng.uniform(90, 330), 0
        bananas = 0
        for _ in range(115):
            if got >= quota or len(out) >= cap:
                break
            t = abs(rng.gauss(0, 1))
            y = cy + (t * up if rng.random() < .5 else -t * dn)
            kind = rng.choices(('island', 'small', 'banana'), (4, 2, 4))[0]
            yaw, band, frac = rng.uniform(0, 360), rng.choice((120, 320, 620)), rng.random() ** 1.5
            g = min(1, max(0, (y - (Y_MAX - GATE_LEN)) / GATE_LEN))
            if kind == 'island' and g > .3:
                kind = 'small'
            if kind == 'small' and g > .6:
                kind = 'banana'
            if kind == 'banana' and bananas >= max(1, quota // 3):
                continue
            lo, hi = HEIGHTS[kind]
            h = lo + (rng.uniform(lo, hi) - lo) * (1 - .75 * g)
            b = bounds[kind]
            scale = h / (b[5] - b[2])
            radius = foot[kind] * scale
            if y > Y_MAX or y - radius < Y_MIN or y + radius > PLAY_S - PLAY_PAD:
                continue
            pad = CH_PAD + 320 * g
            n = max(1, math.ceil(2 * radius / STEP))
            need = -math.inf
            for i in range(n + 1):
                dy = -radius + 2 * radius * i / n
                width = math.sqrt(max(0, radius**2 - dy**2))
                left, right = bank(y + dy)
                need = max(need, (right if side > 0 else -left) + pad + width)
            x = side * (need + 5 + band * frac)
            if abs(x) >= X_ROOT:
                continue
            z = height_at(x, y)
            probes = [height_at(x + dx, y + dy) for dx, dy in ((PROBE, 0), (-PROBE, 0), (0, PROBE), (0, -PROBE))]
            if any(a is None or not math.isfinite(a) for a in [z, *probes]):
                continue
            dz = max(abs(a - z) for a in probes)
            if dz > MAX_DZ or any(math.hypot(x-p['x'], y-p['y']) < max(70, (.22 if 'banana' in
                    (kind, p['kind']) else .40) * (radius+p['r'])) for p in out):
                continue
            out.append(dict(kind=kind, x=x, y=y, z=z-.5*dz-b[2]*scale, yaw=yaw, scale=scale, r=radius, h=h))
            bananas += kind == 'banana'
            got += 1
    return out


def run(bank_at, height_at):
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if world is None or world.get_path_name().split('.')[0] != MAP:
        raise RuntimeError('bend_canopy: expected editor world ' + MAP)
    meshes, bounds = {}, {}
    for k, path in MESHES.items():
        mesh = u.EditorAssetLibrary.load_asset(path)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError('bend_canopy: missing mesh ' + path)
        b = mesh.get_bounding_box()
        meshes[k], bounds[k] = mesh, (b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z)
    items = plan(bank_at, height_at, bounds)
    if not any(p['kind'] == 'island' for p in items) or not any(p['kind'] == 'banana' for p in items):
        raise RuntimeError('bend_canopy: insufficient supported sites for layered planting')
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    old = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    staged, counts = [], {}
    try:
        for k, mesh in meshes.items():
            mine = [p for p in items if p['kind'] == k]
            if not mine:
                continue
            p = mine[0]
            host = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(p['x'], p['y'], p['z']), u.Rotator())
            if not host:
                raise RuntimeError('bend_canopy: missing host for ' + k)
            staged.append(host)
            host.set_actor_label(TAG + '_' + k)
            host.set_editor_property('tags', [u.Name(TAG)])
            host.set_actor_enable_collision(False)
            root = sub.k2_gather_subobject_data_for_instance(host)[0]
            sub.add_new_subobject(u.AddNewSubobjectParams(
                parent_handle=root, new_class=u.InstancedStaticMeshComponent, blueprint_context=None))
            comp, = host.get_components_by_class(u.InstancedStaticMeshComponent)
            comp.set_static_mesh(mesh)
            comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            comp.set_editor_property('can_ever_affect_navigation', False)
            comp.add_instances([u.Transform(u.Vector(p['x'], p['y'], p['z']), u.Rotator(yaw=p['yaw']),
                                            u.Vector(*([p['scale']] * 3))) for p in mine], False, True, False)
            counts[k] = comp.get_instance_count()
            if counts[k] != len(mine):
                raise RuntimeError('bend_canopy: instance count mismatch for ' + k)
    except Exception:
        for a in staged:
            actors.destroy_actor(a)
        raise
    for a in old:
        if not actors.destroy_actor(a):
            raise RuntimeError('bend_canopy: could not replace previous tagged grove')
    total = sum(counts.values())
    u.log('RIVER_BEND_CANOPY_READY total=%d species=%s hosts=%d replaced=%d' % (total, counts, len(staged), len(old)))
    return total
