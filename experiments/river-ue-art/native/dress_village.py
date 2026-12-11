def _river_village_decorate():
    import os, math, random
    import unreal

    P = '[RiverDeco] '
    TAG = 'RiverNativeDeco'
    LEVEL = '/Game/RiverNative/L_RiverVillage'
    ROOT = '/Game/RiverNative/Foliage'
    MAX_TREES = 200
    # species: (file under RIVER_ASSETS, content dir (bundle/species), normalised height in metres)
    SPECIES = {
        'island_tree': ('foliage-revision/island_tree_01.glb', ROOT + '/FoliageRevision/IslandTree01', 9.5),
        'small_tree': ('foliage-revision/tree_small_02.glb', ROOT + '/FoliageRevision/TreeSmall02', 5.5),
        'grass_upright': ('wild-grass/wild_upright_a.glb', ROOT + '/WildGrass/WildUprightA', 0.75),
        'grass_leafy': ('wild-grass/wild_leafy_b.glb', ROOT + '/WildGrass/WildLeafyB', 0.45),
    }
    TREES, GRASSES = ('island_tree', 'small_tree'), ('grass_upright', 'grass_leafy')
    # grass tier: (patches per cluster, cluster radius m, muted value/tint multiplier)
    TIERS = {'dense': (14, 2.6, (0.60, 0.66, 0.52)),
             'mid': (8, 2.8, (0.74, 0.76, 0.62)),
             'sparse': (4, 4.0, (0.86, 0.84, 0.70))}

    log, warn, err = unreal.log, unreal.log_warning, unreal.log_error
    eal = unreal.EditorAssetLibrary
    mel = unreal.MaterialEditingLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    rng = random.Random(1211)

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if not world or not world.get_path_name().startswith(LEVEL):
        raise RuntimeError(P + 'open %s first (current: %s)' % (LEVEL, world.get_path_name() if world else None))
    assets_dir = os.environ.get('RIVER_ASSETS')
    if not assets_dir or not os.path.isdir(assets_dir):
        raise RuntimeError(P + 'env RIVER_ASSETS is not a directory: %r' % assets_dir)

    # ---------------------------------------------------------------- import
    def setp(obj, name, val):
        try:
            obj.set_editor_property(name, val)
        except Exception as e:
            warn(P + 'import option %s not applied: %s' % (name, e))

    def import_options():
        try:
            pipe = unreal.InterchangeGenericAssetsPipeline()
            common = pipe.get_editor_property('common_meshes_properties')
            setp(common, 'force_all_mesh_as_type', unreal.InterchangeForceMeshType.IFMT_STATIC_MESH)
            setp(common, 'bake_meshes', True)
            mesh = pipe.get_editor_property('mesh_pipeline')
            setp(mesh, 'import_static_meshes', True)
            setp(mesh, 'combine_static_meshes', False)   # keep trunk/leaf parts, grouped by bbox below
            setp(mesh, 'import_skeletal_meshes', False)
            setp(mesh, 'build_nanite', False)
            setp(pipe.get_editor_property('animation_pipeline'), 'import_animations', False)
            setp(pipe.get_editor_property('material_pipeline'), 'import_materials', True)
            setp(pipe.get_editor_property('texture_pipeline'), 'import_textures', True)
            stack = unreal.InterchangePipelineStackOverride()
            stack.add_pipeline(pipe)
            return stack
        except Exception as e:
            warn(P + 'Interchange pipeline override unavailable, using project defaults: %s' % e)
            return None

    def meshes_in(path):
        out = []
        if eal.does_directory_exist(path):
            for p in sorted(eal.list_assets(path, recursive=True, include_folder=False)):
                a = eal.load_asset(p)
                if isinstance(a, unreal.StaticMesh):
                    out.append(a)
        return out

    def import_species(key):
        rel, dest, _ = SPECIES[key]
        found = meshes_in(dest)
        if found:
            log(P + '%s: reusing %d imported mesh part(s) in %s' % (key, len(found), dest))
            return found
        src = os.path.join(assets_dir, *rel.split('/'))
        if key in TREES:
            src=os.path.join(os.environ['NATIVE_RIVER_QA'],'unpacked-trees',os.path.basename(rel))
        if not os.path.isfile(src):
            err(P + 'MISSING SPECIES %s: file not found %s' % (key, src))
            return []
        task = unreal.AssetImportTask()
        task.set_editor_property('filename', src)
        task.set_editor_property('destination_path', dest)
        task.set_editor_property('automated', True)
        task.set_editor_property('save', True)
        task.set_editor_property('replace_existing', True)
        opts = import_options()
        if opts is not None:
            task.set_editor_property('options', opts)
        try:
            tools.import_asset_tasks([task])
        except Exception as e:
            err(P + '%s: glTF import raised: %s' % (key, e))
        found = meshes_in(dest)
        if not found:
            try:
                objs = list(task.get_objects())
            except Exception:
                objs = [eal.load_asset(str(p)) for p in task.get_editor_property('imported_object_paths')]
            found = sorted((o for o in objs if isinstance(o, unreal.StaticMesh)), key=lambda o: o.get_path_name())
        if not found:
            err(P + 'MISSING SPECIES %s: import of %s produced no static meshes' % (key, src))
        return found

    def force_masked(mesh):
        """Foliage must render opaque/masked; convert translucent glTF instances, warn otherwise."""
        ok = (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED)
        for i in range(len(mesh.get_editor_property('static_materials'))):
            mat = mesh.get_material(i)
            if not mat:
                warn(P + '%s slot %d has no material' % (mesh.get_name(), i))
                continue
            try:
                if mat.get_blend_mode() in ok:
                    continue
                if not isinstance(mat, unreal.MaterialInstanceConstant):
                    raise TypeError('not a material instance')
                o = mat.get_editor_property('base_property_overrides')
                for k, v in (('override_blend_mode', True), ('blend_mode', unreal.BlendMode.BLEND_MASKED),
                             ('override_two_sided', True), ('two_sided', True),
                             ('override_opacity_mask_clip_value', True), ('opacity_mask_clip_value', 0.4)):
                    o.set_editor_property(k, v)
                mat.set_editor_property('base_property_overrides', o)
                mel.update_material_instance(mat)
                log(P + '%s: forced masked two-sided' % mat.get_name())
            except Exception as e:
                warn(P + '%s is translucent and could not be forced to masked: %s' % (mat.get_name(), e))

    def build_variants(key, meshes, height_m):
        """Group parts by bbox; parts sharing a footprint are one plant, placed at one transform."""
        items = []
        for m in meshes:
            b = m.get_bounding_box()
            d = (b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z)
            log(P + '%s part %s size cm %.1f x %.1f x %.1f, z %.1f..%.1f'
                % (key, m.get_name(), d[0], d[1], d[2], b.min.z, b.max.z))
            if max(d) <= 1e-3:
                warn(P + '%s part %s has an empty bbox, skipped' % (key, m.get_name()))
                continue
            force_masked(m)
            items.append((m, b))
        if not items:
            return []
        lo = min(b.min.z for _, b in items)
        tot = max(b.max.z for _, b in items) - lo

        def overlap(a, b):
            return not (a.max.x < b.min.x or b.max.x < a.min.x or a.max.y < b.min.y or b.max.y < a.min.y)

        groups = []
        for it in items:
            hit = [g for g in groups if any(overlap(it[1], o[1]) for o in g)]
            for h in hit:
                groups.remove(h)
            groups.append([it] + [o for h in hit for o in h])

        def whole(g):  # grounded and a substantial fraction of the full height => real separate variant
            gl, gh = min(b.min.z for _, b in g), max(b.max.z for _, b in g)
            return gl - lo <= 0.1 * tot and gh - gl >= 0.5 * tot

        if len(groups) > 1 and not all(whole(g) for g in groups):
            log(P + '%s: disjoint parts are not standalone plants (e.g. detached canopy); merged into one' % key)
            groups = [items]
        out = []
        for g in groups:
            x0, x1 = min(b.min.x for _, b in g), max(b.max.x for _, b in g)
            y0, y1 = min(b.min.y for _, b in g), max(b.max.y for _, b in g)
            z0, z1 = min(b.min.z for _, b in g), max(b.max.z for _, b in g)
            if z1 - z0 <= 1e-3:
                warn(P + '%s: flat group skipped' % key)
                continue
            px = py = 0.0
            if not (x0 <= 0.0 <= x1 and y0 <= 0.0 <= y1):
                px, py = (x0 + x1) * 0.5, (y0 + y1) * 0.5
                warn(P + '%s: origin outside bbox, pivot recentred to (%.1f, %.1f)' % (key, px, py))
            s = height_m * 100.0 / (z1 - z0)
            out.append({'meshes': [m for m, _ in g], 's': s, 'minz': z0, 'px': px, 'py': py})
            log(P + '%s variant: %d part(s), source height %.1f cm, uniform scale %.4f -> %.2f m'
                % (key, len(g), z1 - z0, s, height_m))
        return out

    variants, missing = {}, []
    for key in sorted(SPECIES):
        v = build_variants(key, import_species(key), SPECIES[key][2])
        if v:
            variants[key] = v
        else:
            missing.append(key)
    if missing:
        msg = P + 'species unavailable (no primitive substitutes are generated): ' + ', '.join(missing)
        if os.environ.get('RIVER_DECO_ALLOW_PARTIAL') != '1':
            raise RuntimeError(msg + ' -- nothing placed; set RIVER_DECO_ALLOW_PARTIAL=1 to place the rest')
        err(msg + ' -- continuing with remaining species only')

    # ---------------------------------------------------------------- materials
    def color_mi(name, folder, parent, param, rgb):
        path = folder + '/' + name
        m = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(
            name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(m, parent)
        if not mel.set_material_instance_vector_parameter_value(m, param, unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)):
            warn(P + '%s: vector parameter %s not set' % (name, param))
        mel.update_material_instance(m)
        return m

    tint_cache = {}

    def tinted(mat, tier):
        """Muted per-tier value via the glTF BaseColorFactor; falls back to the source material with a warning."""
        if not mat:
            return None
        ck = (mat.get_path_name(), tier)
        if ck not in tint_cache:
            res = mat
            try:
                names = [str(n) for n in mel.get_vector_parameter_names(mat.get_base_material())]
                if 'BaseColorFactor' not in names:
                    raise KeyError('no BaseColorFactor parameter')
                base = (1.0, 1.0, 1.0)
                if isinstance(mat, unreal.MaterialInstanceConstant):
                    c = mel.get_material_instance_vector_parameter_value(mat, 'BaseColorFactor')
                    base = (c.r, c.g, c.b)
                t = TIERS[tier][2]
                res = color_mi('MI_%s_%s' % (mat.get_name(), tier), ROOT + '/Tints', mat, 'BaseColorFactor',
                               (base[0] * t[0], base[1] * t[1], base[2] * t[2]))
            except Exception as e:
                warn(P + 'tier tint %s not applied to %s (density still differs): %s' % (tier, mat.get_name(), e))
            tint_cache[ck] = res
        return tint_cache[ck]

    # ---------------------------------------------------------------- pools
    for a in list(eas.get_all_level_actors()):
        if a and a.actor_has_tag(TAG):
            eas.destroy_actor(a)

    state = {'ism': True}
    ZERO, NOROT = unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0)

    def tag_actor(a, label):
        a.set_actor_label(label)
        a.set_editor_property('tags', [unreal.Name(TAG)])
        a.set_folder_path('RiverDeco')

    def dress(comp, mesh, mats):
        comp.set_static_mesh(mesh)
        for i, m in mats.items():
            if m:
                comp.set_material(i, m)
        comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

    class Pool(object):
        def __init__(self, label, mesh, mats=None):
            self.label, self.mesh, self.mats, self.n, self.comp = label, mesh, mats or {}, 0, None
            if not state['ism']:
                return
            host = eas.spawn_actor_from_class(unreal.StaticMeshActor, ZERO, NOROT)
            try:
                cls = unreal.InstancedStaticMeshComponent
                before = set(c.get_name() for c in host.get_components_by_class(cls))
                sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
                root = sds.k2_gather_subobject_data_for_instance(host)[0]
                sds.add_new_subobject(unreal.AddNewSubobjectParams(
                    parent_handle=root, new_class=cls, blueprint_context=None))
                comp = [c for c in host.get_components_by_class(cls) if c.get_name() not in before][0]
                comp.set_editor_property('mobility', unreal.ComponentMobility.STATIC)
                dress(comp, mesh, self.mats)
                tag_actor(host, 'RVDeco_' + label)
                self.comp = comp
            except Exception as e:
                eas.destroy_actor(host)
                state['ism'] = False
                warn(P + 'ISM component creation failed (%s); using pooled StaticMeshActors instead' % e)

        def add(self, loc, rot, scale):
            if self.comp is not None:
                self.comp.add_instance(unreal.Transform(loc, rot, scale), True)
            else:
                a = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
                a.set_actor_scale3d(scale)
                dress(a.static_mesh_component, self.mesh, self.mats)
                tag_actor(a, 'RVDeco_%s_%04d' % (self.label, self.n))
            self.n += 1

    pools = {}

    def plant_pool(key, tier, mesh):
        ck = (key, tier, mesh.get_path_name())
        if ck not in pools:
            mats = {}
            if tier:
                mats = {i: tinted(mesh.get_material(i), tier)
                        for i in range(len(mesh.get_editor_property('static_materials')))}
            pools[ck] = Pool('%s_%s_%s' % (key, tier or 'base', mesh.get_name()), mesh, mats)
        return pools[ck]

    def put(key, x, z, ground=0.0, k=1.0, tier=None):
        """x,z,ground in web metres; native (X,Y,Z) = web (x,z,y) * 100. All parts share one transform."""
        vs = variants[key]
        g = vs[rng.randrange(len(vs))]
        yaw = rng.uniform(0.0, 360.0)
        r, S = math.radians(yaw), g['s'] * k
        px, py = g['px'] * S, g['py'] * S
        loc = unreal.Vector(x * 100.0 - (px * math.cos(r) - py * math.sin(r)),
                            z * 100.0 - (px * math.sin(r) + py * math.cos(r)),
                            ground * 100.0 - g['minz'] * S)
        rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)
        for m in g['meshes']:
            plant_pool(key, tier, m).add(loc, rot, unreal.Vector(S, S, S))

    # ---------------------------------------------------------------- layout rules (web metres)
    HOUSES = [(sx * 17.0, z) for sx in (-1, 1) for z in (-23.0, -3.0, 17.0)]
    CABINS = [(-26.0, 9.0), (26.0, -17.0)]
    FX, FZ0, FZ1 = 31.0, -37.0, 29.0          # original play footprint
    ALCOVES = [(-28.0, -12.0), (-28.0, 22.0), (28.0, 2.0), (28.0, 22.0)]

    def clear_of(x, z, rh, rc):
        return (all(math.hypot(x - hx, z - hz) >= rh for hx, hz in HOUSES) and
                all(math.hypot(x - cx, z - cz) >= rc for cx, cz in CABINS))

    def inside(x, z):
        return abs(x) <= FX and FZ0 <= z <= FZ1

    def tree_ok(x, z, alcove):
        if abs(x) < 8.0 or not clear_of(x, z, 8.5, 6.5):
            return False
        return (abs(x) >= 25.0) if alcove else not inside(x, z)

    def ground_ok(x, z):  # grass and rocks: off water, lanes, hut outlines
        if abs(x) < 5.7 or not clear_of(x, z, 7.0, 4.8):
            return False
        return (abs(x) <= 7.6 or abs(x) >= 23.5) if inside(x, z) else True

    tree_keys = [k for k in TREES if k in variants]
    grass_keys = [k for k in GRASSES if k in variants]
    stats = {'trees': 0, 'grass': 0, 'rocks': 0, 'ridges': 0}
    placed = []

    def tree(x, z, ground=0.0, k=1.0, small_bias=0.4):
        if not tree_keys or stats['trees'] >= MAX_TREES:
            return False
        key = 'small_tree' if ('small_tree' in variants and
                               (rng.random() < small_bias or 'island_tree' not in variants)) else tree_keys[0]
        put(key, x, z, ground, k * rng.uniform(0.82, 1.18))
        stats['trees'] += 1
        placed.append((x, z))
        return True

    # tree clumps: (x, z, count, spread, alcove)
    clumps = []
    for sx in (-1, 1):
        for i in range(9):
            clumps.append((sx * rng.uniform(35.0, 57.0), -38.0 + i * 8.4 + rng.uniform(-2.5, 2.5),
                           rng.randint(5, 7), 3.2, False))
    for sz in (-45.0, 37.0):
        for sx in (-1, 1):
            clumps.append((sx * rng.uniform(12.0, 27.0), sz + rng.uniform(-2.0, 2.0), 4, 2.6, False))
    for ax, az in ALCOVES:
        clumps.append((ax, az, 3, 1.5, True))

    for cx, cz, n, sd, alc in clumps:
        for _ in range(n):
            for _try in range(10):
                x, z = cx + rng.gauss(0, sd), cz + rng.gauss(0, sd)
                if tree_ok(x, z, alc) and all(math.hypot(x - a, z - b) >= 1.8 for a, b in placed):
                    tree(x, z, small_bias=0.75 if alc else 0.35)
                    break

    # grass: irregular elongated clusters, three densities / values
    def grass_cluster(cx, cz, tier):
        if not grass_keys:
            return
        n, r, _ = TIERS[tier]
        ang = rng.uniform(0.0, math.pi)
        ca, sa = math.cos(ang), math.sin(ang)
        for _ in range(n + rng.randint(-(n // 4), n // 4)):
            u, v = rng.gauss(0, r * 0.6), rng.gauss(0, r * 0.3)
            x, z = cx + u * ca - v * sa, cz + u * sa + v * ca
            if ground_ok(x, z):
                put(grass_keys[rng.randrange(len(grass_keys))], x, z, 0.0, rng.uniform(0.7, 1.25), tier)
                stats['grass'] += 1

    for cx, cz, n, sd, alc in clumps:                      # dense under trees
        grass_cluster(cx + rng.uniform(-1.5, 1.5), cz + rng.uniform(-1.5, 1.5), 'dense')
    for sx in (-1, 1):                                     # medium, broken up along both banks
        z = -33.0 + rng.uniform(0.0, 3.0)
        while z < 25.0:
            if rng.random() > 0.3:
                grass_cluster(sx * rng.uniform(6.0, 7.2), z, 'mid')
            z += rng.uniform(2.5, 6.5)
    for _ in range(64):                                    # sparse on non-playable outer borders
        x, z = rng.uniform(-62.0, 62.0), rng.uniform(-50.0, 42.0)
        if not inside(x, z) and abs(x) >= 7.0:
            grass_cluster(x, z, 'sparse')

    # slate rock clusters (angular slabs from the engine cube, slate value)
    shape_mat = eal.load_asset('/Engine/BasicShapes/BasicShapeMaterial')
    cube = eal.load_asset('/Engine/BasicShapes/Cube')
    sphere = eal.load_asset('/Engine/BasicShapes/Sphere')
    if cube and shape_mat:
        rocks = Pool('SlateRocks', cube, {0: color_mi('MI_Slate', ROOT + '/Env', shape_mat, 'Color', (0.10, 0.11, 0.125))})
        spots = [(sx * rng.uniform(5.9, 7.2), rng.uniform(-32.0, 24.0)) for sx in (-1, 1) for _ in range(4)]
        spots += [(sx * rng.uniform(32.0, 37.0), rng.uniform(-40.0, 32.0)) for sx in (-1, 1) for _ in range(5)]
        for cx, cz in spots:
            for _ in range(rng.randint(3, 6)):
                x, z = cx + rng.gauss(0, 0.9), cz + rng.gauss(0, 1.3)
                if not ground_ok(x, z):
                    continue
                s = (rng.uniform(0.5, 1.7), rng.uniform(0.35, 1.0), rng.uniform(0.18, 0.55))
                rocks.add(unreal.Vector(x * 100.0, z * 100.0, 50.0 * s[2] * 0.6),
                          unreal.Rotator(roll=rng.uniform(-12, 12), pitch=rng.uniform(-12, 12), yaw=rng.uniform(0, 360)),
                          unreal.Vector(*s))
                stats['rocks'] += 1
    else:
        warn(P + 'engine cube/basic material not found: slate rocks skipped')

    # mid/far layered ridges: long smooth half-buried ellipsoids, mid layer carries tree clumps
    if sphere and shape_mat:
        layers = ((100.0, 2, 62.0, 24.0, 19.0, (0.070, 0.105, 0.075), 'RidgeMid'),
                  (175.0, 2, 125.0, 42.0, 40.0, (0.150, 0.190, 0.200), 'RidgeFar'))
        for li, (dist, n, a0, b0, c0, col, name) in enumerate(layers):
            pool = Pool(name, sphere, {0: color_mi('MI_' + name, ROOT + '/Env', shape_mat, 'Color', col)})
            for side in range(4):
                for k in range(n):
                    along = (k - (n - 1) / 2.0) * a0 * 1.15 + rng.uniform(-10.0, 10.0)
                    d = dist + rng.uniform(-8.0, 8.0) + (k % 2) * b0 * 0.5
                    a, b, c = a0 * rng.uniform(0.85, 1.15), b0 * rng.uniform(0.9, 1.15), c0 * rng.uniform(0.75, 1.2)
                    if side < 2:
                        cx, cz, yaw = (-d if side == 0 else d), -4.0 + along, 90.0 + rng.uniform(-9.0, 9.0)
                    else:
                        cx, cz, yaw = along, -4.0 + (d + 20.0) * (-1 if side == 2 else 1), rng.uniform(-9.0, 9.0)
                    pool.add(unreal.Vector(cx * 100.0, cz * 100.0, -0.3 * c * 100.0),
                             unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
                             unreal.Vector(2.0 * a, 2.0 * b, 2.0 * c))   # sphere radius 50cm -> semi-axes a,b,c m
                    stats['ridges'] += 1
                    if li == 0:
                        th = math.radians(yaw)
                        u0, v0 = rng.uniform(-0.55, 0.55), rng.uniform(-0.25, 0.25)
                        for _ in range(rng.randint(5, 6)):
                            u, v = u0 + rng.gauss(0, 0.07), v0 + rng.gauss(0, 0.07)
                            h = 1.0 - u * u - v * v
                            if h <= 0.2:
                                continue
                            tree(cx + u * a * math.cos(th) - v * b * math.sin(th),
                                 cz + u * a * math.sin(th) + v * b * math.cos(th),
                                 ground=-0.3 * c + c * math.sqrt(h) - 1.0, k=1.6, small_bias=0.2)
    else:
        warn(P + 'engine sphere/basic material not found: ridges skipped')

    if not tree_keys:
        err(P + 'no tree species available: zero trees placed')
    if not grass_keys:
        err(P + 'no grass species available: zero grass placed')
    log(P + 'done (unsaved): %d trees (cap %d), %d grass patches, %d rocks, %d ridge bodies, %d pools, mode=%s, missing=%s'
        % (stats['trees'], MAX_TREES, stats['grass'], stats['rocks'], stats['ridges'], len(pools) + 3,
           'ISM' if state['ism'] else 'pooled actors', missing or 'none'))
    return stats


_river_village_decorate()
