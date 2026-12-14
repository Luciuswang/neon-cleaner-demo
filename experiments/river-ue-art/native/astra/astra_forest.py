"""Forest pass for the saved Astra copy. Only the caller may save the level."""
from collections import Counter, defaultdict
import hashlib
import math
from pathlib import Path
import random
import tempfile

from astra_forest_materials import ROOT, materials
from astra_forest_shape import ENVELOPES, tree, watershed, scrub, palm_flush
from bake_fieldstone import glb


MAP = '/Game/RiverAstra/L_RiverVillage_Astra'
TAG = 'AF_AstraForest'
SOURCE = 'RC_ConceptCanopy'
OUTER = 11100
TROPICAL = {
    'VillagePalm': {'bark': 'bark', 'petioles': 'rib', 'maturepinnae': 'PalmMature',
                    'emergingpinnae': 'PalmYoung'},
    'VillageBanana': {'midribs': 'rib', 'matureblades': 'BananaMature', 'newgrowth': 'BananaYoung'},
}


def _asset(u, name, parts):
    """Immutable, content-addressed GLB import following concept_canopy_assets."""
    e = u.EditorAssetLibrary

    class Buffer:
        def write_bytes(self, value):
            self.data = value

    b = Buffer()
    glb(b, name, parts)
    folder = ROOT+'/'+name+'_'+hashlib.sha256(b.data).hexdigest()[:12]

    def meshes():
        if not e.does_directory_exist(folder):
            return []
        return [m for path in e.list_assets(folder, True, False)
                if isinstance((m := e.load_asset(path)), u.StaticMesh)]

    found = meshes()
    if not found:
        with tempfile.TemporaryDirectory(prefix='AF_Forest_') as tmp:
            source = Path(tmp)/(name+'.glb')
            source.write_bytes(b.data)
            task = u.AssetImportTask()
            for k, v in dict(filename=str(source), destination_path=folder, automated=True,
                             replace_existing=False, save=True).items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        found = meshes()
    if len(found) != 1:
        raise RuntimeError('Expected one saved forest mesh in '+folder)
    mesh = found[0]
    if (not mesh.get_path_name().startswith(folder+'/') or not mesh.get_name().startswith('AF_')
            or len(mesh.get_editor_property('static_materials')) != 1):
        raise RuntimeError('Unexpected forest mesh or slot count '+mesh.get_path_name())
    bb = mesh.get_bounding_box()
    low, high = min(v[2] for v in parts[0]), max(v[2] for v in parts[0])
    if max(abs(low-bb.min.z), abs(high-bb.max.z)) > 2.:
        raise RuntimeError('Forest import changed pivot or units '+name)
    return mesh


def _source_batches(u, actors, rebuild):
    sources, batches, counts, tropical, roots = [], defaultdict(list), Counter(), {}, []
    for a in sorted(actors, key=lambda a: a.get_actor_label()):
        label = a.get_actor_label()
        concept = label.startswith(SOURCE+'_') and a.actor_has_tag(SOURCE)
        if not concept and not label.startswith(('RF5_CoconutGroves', 'RF5_BananaMargins',
                                                 'RVGroveDepth_', 'RiverNative_BendCanopy_')):
            continue
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            m = c.static_mesh
            if not m or not c.get_instance_count() or (not rebuild and not c.is_visible()):
                continue
            name = m.get_name()
            if concept and m.get_path_name().startswith('/Game/RiverConcept/Canopy/SM_LeafStand_'):
                key = name.removeprefix('SM_LeafStand_')
                if not key.isdigit() or int(key) not in ENVELOPES:
                    raise RuntimeError('Unrecognized source tree '+name)
                kind = int(key)
            elif name in TROPICAL and m.get_path_name().startswith('/Game/RiverNative/Hero/'+name+'/'):
                kind = name
                tropical[kind] = m
            else:
                continue
            if c.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION:
                raise RuntimeError('Refusing to mute colliding vegetation '+c.get_path_name())
            sources.append(c)
            for i in range(c.get_instance_count()):
                tr = c.get_instance_transform(i, True)
                p = tr.transform_location(u.Vector())
                roots.append((p.x, p.y))
                if kind=='VillageBanana':
                    # Keep authored root positions, vary neighbouring clonal shoots.
                    factor=.91+.23*math.sin(.13*p.x+.79*p.y+i)
                    sc=tr.scale3d
                    tr.scale3d=u.Vector(sc.x*factor,sc.y*factor,sc.z*(.26+.74*factor))
                batches[kind, math.hypot(p.x, p.y) > OUTER].append(tr)
            counts[str(kind)] += c.get_instance_count()
    if set(tropical) != set(TROPICAL) or any(not counts[str(k)] for k in ENVELOPES):
        raise RuntimeError('Missing baseline forest layers '+str(counts))
    return sources, batches, counts, tropical, roots


def _slots(mesh, mats):
    rules = TROPICAL[mesh.get_name()]
    slots = {}
    for index, slot in enumerate(mesh.get_editor_property('static_materials')):
        label = ''.join(c for c in str(slot.get_editor_property('material_slot_name')).lower()
                        if c.isalnum())
        for match, key in rules.items():
            if match in label:
                slots[index] = mats[key]
    if len(slots) != len(rules):
        raise RuntimeError('Unrecognized tropical slots '+mesh.get_path_name())
    return slots


def _preserve_details(sources, bindings):
    # The native hero banana has a separate layered stem material override.
    # Retain it on the new HISM instead of falling back to the flat GLB colour.
    for c in sources:
        if c.static_mesh.get_name() != 'VillageBanana':
            continue
        for i, slot in enumerate(c.static_mesh.get_editor_property('static_materials')):
            if 'pseudostems' not in str(slot.get_editor_property('material_slot_name')).lower():
                continue
            mat = c.get_material(i)
            if mat and mat.get_path_name().startswith('/Game/RiverNative/Materials/M_BananaSheathProc_'):
                bindings['VillageBanana'][i] = mat
                return


def _infill(u, actors, batches, roots):
    """Root irregular secondary growth on the real hill triangles and channel shoulders."""
    from concept_canopy import H, C, _dry
    terrain = H['supports'](u, actors)
    rng = random.Random(981632)
    occupied = defaultdict(list)
    for x, y in roots:
        occupied[math.floor(x/220), math.floor(y/220)].append((x, y))

    def ground(x, y):
        z = terrain(x, y)
        if abs(x) <= 2500 and abs(y) <= 14000:
            z0 = C['height_at'](x, y)
            return z0 if z is None else max(z, z0)
        return z

    # Understorey between tree trunks and directly behind the returning bends.
    # Probe the real bank edges so the crowns stop short of the stream.
    brush = random.Random(11562)
    added = 0
    # On the old straight axis there are actual raised rock knolls between
    # successive bends. Cover only dry sites with solid support across the
    # canopy footprint. Keep the full signed village rectangle untouched.
    for i in range(380):
        sign = (-1,1)[i%2]
        x = brush.uniform(-1360,1360)
        y = sign*brush.uniform(9570,17300)
        tall = brush.random()<.49
        scale = brush.uniform(.67,1.42)
        radius = (375 if tall else 186)*scale
        if not _dry(x,y,radius+12) or abs(y)-radius<8500:
            continue
        a,b = math.floor(x/220),math.floor(y/220)
        gap = 328 if tall else 173
        if any((x-px)**2+(y-py)**2 < gap*gap for m in range(a-2,a+3)
               for n in range(b-2,b+3) for px,py in occupied.get((m,n),())):
            continue
        z = terrain(x,y)
        if z is None or z < 75:
            continue
        zs = [terrain(x+dx,y+dy) for dx,dy in ((22,0),(-22,0),(0,22),(0,-22))]
        if any(h is None or abs(h-z)>32 for h in zs):
            continue
        rim = [terrain(x+radius*math.cos(k*math.pi/4),y+radius*math.sin(k*math.pi/4))
               for k in range(8)]
        if any(h is None or h < 20 for h in rim):
            continue
        occupied[a,b].append((x,y))
        tr = u.Transform(u.Vector(x,y,min(zs)-6),u.Rotator(yaw=brush.uniform(-180,180)),
                         u.Vector(scale,scale,scale*brush.uniform(.87,1.34)))
        batches['leader' if tall else 'scrub',math.hypot(x,y)>OUTER].append(tr)
        added += 1
    for i in range(1020):
        side = brush.choice((-1, 1))
        if i < 460:
            y = brush.choice((-1, 1))*brush.uniform(4340, 13700)
            left, right = C['edges'](y)
            x = (left if side < 0 else right)+side*brush.uniform(220, 890)
        elif i < 700:
            x = brush.uniform(-1970, 1970)
            y = brush.choice((-1,1))*brush.uniform(14250,19100)
        else:
            x = side*brush.uniform(3610, 5810)
            y = brush.uniform(-4100, 3850)
        tall = i < 700 and brush.random() < .28
        scale = brush.uniform(.71,1.35)
        radius = scale*(375 if tall else 186)
        if not H['clear'](x,y,radius) or not _dry(x,y,radius):
            continue
        a,b = math.floor(x/220), math.floor(y/220)
        gap = 310 if tall else 148
        if any((x-px)**2+(y-py)**2 < gap*gap for m in range(a-2,a+3)
               for n in range(b-2,b+3) for px,py in occupied.get((m,n), ())):
            continue
        zs = [ground(x+dx,y+dy) for dx,dy in ((0,0),(18,0),(-18,0),(0,18),(0,-18))]
        if any(z is None or not math.isfinite(z) for z in zs) or max(zs)-min(zs)>39:
            continue
        if abs(y)>14000 and zs[0]<10:
            continue
        occupied[a,b].append((x,y))
        tr = u.Transform(u.Vector(x,y,min(zs)-6), u.Rotator(yaw=brush.uniform(-180,180)),
                         u.Vector(scale,scale,scale*brush.uniform(.79,1.18)))
        batches['leader' if tall else 'scrub', math.hypot(x,y)>OUTER].append(tr)
        added += 1
    accepted = 0
    # Alternate banks of the valley before the density cap can be reached.
    for i in range(153):
        for sign in (-1, 1):
            # Dense at the narrowing of the two bends, opening towards the village.
            cy = sign*rng.uniform(5000, 19900)
            cx = rng.choice((-1, 1))*rng.uniform(340 if abs(cy)>14300 else 1250, 5700)
            for j in range(6):
                x, y = rng.gauss(cx, 410), rng.gauss(cy, 342)
                species = rng.choice((1221, 1222, 1224))
                scale = rng.uniform(.39, .83)
                xl, yl, _ = ENVELOPES[species]
                width = scale*rng.uniform(.87, 1.10)
                radius = math.hypot(max(map(abs, xl)), max(map(abs, yl)))*width+5
                if not H['clear'](x, y, radius) or not _dry(x, y, radius):
                    continue
                a, b = math.floor(x/220), math.floor(y/220)
                if any((x-px)**2+(y-py)**2 < 188**2 for m in (a-1, a, a+1)
                       for n in (b-1, b, b+1) for px, py in occupied.get((m,n), ())):
                    continue
                zs = [ground(x+dx, y+dy) for dx, dy in ((0,0), (26,0), (-26,0), (0,26), (0,-26))]
                if any(z is None or not math.isfinite(z) for z in zs) or max(zs)-min(zs)>55:
                    continue
                if abs(y)>14000 and zs[0]<10:
                    continue
                occupied[a,b].append((x,y))
                tr = u.Transform(u.Vector(x, y, min(zs)-8), u.Rotator(yaw=rng.uniform(-180, 180)),
                                 u.Vector(width, width, scale))
                batches[species, math.hypot(x, y)>OUTER].append(tr)
                accepted += 1
                if accepted >= 525:
                    return accepted+added
    return accepted+added


def _crest(u, mesh):
    """Anchor wind-pruned tree groups to actual imported ridge triangles.

    A continuous mix of elevations breaks up both skyline and exposed flanks.
    Sampling after import respects the native GLB horizontal basis.
    """
    vs, ids, *_ = u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)
    pts = [(v.x,v.y,v.z) for v in vs]
    r = random.Random(8811)
    candidates, occupied, transforms = [], defaultdict(list), []
    # UE's Nanite CPU fallback can contain fewer facets than the author mesh.
    # Repeat stratified surface sampling to get the same population after import.
    rounds=max(1,min(28,530000//max(1,len(ids))))
    for j0 in range(0,len(ids)*rounds,3):
        i=j0%len(ids)
        a,b,c = [pts[ids[i+j]] for j in range(3)]
        if a[2] < 1470 or r.random()>.32:
            continue
        s,t = r.random(), r.random()
        if s+t > 1:
            s,t = 1-s,1-t
        x,y,z = (a[j]+s*(b[j]-a[j])+t*(c[j]-a[j]) for j in range(3))
        rad = math.hypot(x,y)
        if rad < 23100 or rad > 88000 or z < rad*.069:
            continue
        height = z/rad
        patch = .5+.25*math.sin(x*.00146+y*.00077)+.25*math.cos(y*.0024-x*.00039)
        if height < .131 and r.random()>.12+.48*patch:
            continue
        if rad>54000 and height<.139:
            continue
        candidates.append((height+r.uniform(-.067,.067),x,y,z,patch))
    for _,x,y,z,patch in sorted(candidates,reverse=True):
        outer = math.hypot(x,y)>54000
        col,row = math.floor(x/820),math.floor(y/820)
        gap = (900 if outer else 475)*(1.22-.48*patch)
        if any((x-xx)**2+(y-yy)**2<gap**2 for a in range(col-2,col+3)
               for b in range(row-2,row+3) for xx,yy in occupied.get((a,b),())):
            continue
        occupied[col,row].append((x,y))
        width = r.uniform(.97,1.50)*(1.47 if outer else 1.)
        h = width*r.uniform(.69,1.25)*(.79+.46*patch)
        transforms.append(u.Transform(u.Vector(x,y,z-77*h),u.Rotator(yaw=r.uniform(-180,180)),
                                      u.Vector(width,width,h)))
    if not transforms:
        raise RuntimeError('No imported watershed surface for forest roots')
    return transforms


def _palms(u, mesh, batches):
    # The actual scanned trunk rings establish the attachment in mesh space.
    slot = next(i for i,s in enumerate(mesh.get_editor_property('static_materials'))
                if 'bark' in str(s.get_editor_property('material_slot_name')).lower())
    for index in [slot]+[j for j in range(len(mesh.get_editor_property('static_materials'))) if j!=slot]:
        vs, *_ = u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,index)
        if not vs:
            continue
        z = max(v.z for v in vs)
        # prepare-tropical.mjs normalizes the full palm to 8 metres on
        # export. Only the trunk section spans from ground to the crown.
        if min(v.z for v in vs)<8 and 440<z<650:
            break
    else:
        raise RuntimeError('No matching VillagePalm trunk section for leaf attachment')
    rim = [v for v in vs if v.z>=z-12]
    p = u.Vector(*[(min(getattr(v,k) for v in rim)+max(getattr(v,k) for v in rim))*.5
                   for k in ('x','y')],z-7)
    ratio = z/615.
    rng = random.Random(632)
    for far in (False,True):
        for tr in batches.get(('VillagePalm',far),()):
            s = tr.scale3d
            batches['flush',far].append(u.Transform(tr.transform_location(p),
                    u.Rotator(yaw=rng.uniform(-180,180)),u.Vector(s.x*ratio,s.y*ratio,s.z*ratio)))


def apply():
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != MAP:
        raise RuntimeError('Forest requires the Astra copy '+MAP)
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    prefix = world.get_path_name()+':PersistentLevel.'
    actors = [a for a in eas.get_all_level_actors() if a.get_path_name().startswith(prefix)]
    old = [a for a in actors if a.actor_has_tag(TAG) and a.get_actor_label().startswith('AF_')]
    sources, batches, counts, meshes, roots = _source_batches(u, actors, bool(old))
    infill = _infill(u, actors, batches, roots)
    _palms(u, meshes['VillagePalm'], batches)
    tris, paths = {}, {}
    batches['range', True] = [u.Transform(u.Vector(), u.Rotator(), u.Vector(1,1,1))]
    special = {'range': watershed, 'scrub': lambda: scrub(6194),
               'leader': lambda: scrub(4408, True), 'flush': palm_flush}
    triangles = 0
    for (k, distant), transforms in list(batches.items()):
        if k in TROPICAL:
            continue
        part = special[k]() if k in special else tree(k, distant)
        key = str(k)+('_Outer' if k not in special and distant else '')
        name = 'AF_SM_Watershed' if k == 'range' else 'AF_SM_Evergreen_'+key
        alternate = meshes.get((k, not distant)) if k in special else None
        meshes[k, distant] = alternate or _asset(u, name, part)
        paths[key] = meshes[k, distant].get_path_name()
        tris[key] = len(part[1])
        triangles += len(part[1])*len(transforms)
        del part
    crest = _crest(u, meshes['range',True])
    if ('leader',True) not in meshes:
        part = special['leader']()
        meshes['leader',True] = _asset(u,'AF_SM_Evergreen_leader',part)
        paths['leader'] = meshes['leader',True].get_path_name()
        tris['leader'] = len(part[1])
    batches['leader',True].extend(crest)
    triangles += len(crest)*tris['leader']
    mats, scanned = materials(u)
    # The parent level's karst material has no saved Nanite usage. In -game
    # the two visible ridge groups fall back to the default checkerboard.
    # Only replace slots in the derived level, never save the shared material.
    mountain_count=0
    for a in actors:
        if a.get_actor_label() not in ('RVDeco_RidgeMid','RVDeco_RidgeFar'):
            continue
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            if not c.static_mesh:continue
            assert c.get_material(0).get_name().startswith('M_ForestKarst_')
            c.modify();c.set_material(0,mats['range'])
            assert c.get_material(0)==mats['range']
            mountain_count+=c.get_instance_count()
    assert mountain_count==16,mountain_count
    bindings = {k: _slots(meshes[k], mats) for k in TROPICAL}
    _preserve_details(sources, bindings)
    bindings.update({k: {0: mats['tree']} for k in ENVELOPES})
    bindings.update({k: {0: mats['tree']} for k in ('scrub','leader')})
    bindings['flush'] = {0: mats['PalmMature']}
    bindings['range'] = {0: mats['range']}
    sds = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    hosts, changed, readback = {}, [], {}
    try:
        for (kind, distant), transforms in batches.items():
            group = 'Watershed' if kind == 'range' else ('Highlands' if distant else 'Valley')
            if group not in hosts:
                host = eas.spawn_actor_from_class(u.StaticMeshActor, u.Vector(), u.Rotator())
                hosts[group] = host
                host.set_editor_property('tags', [u.Name(TAG)])
                host.set_actor_label('AF_'+group)
                host.set_folder_path('River Astra/Forest')
                host.set_actor_enable_collision(False)
            host = hosts[group]
            cls = u.HierarchicalInstancedStaticMeshComponent
            before = {c.get_name() for c in host.get_components_by_class(cls)}
            root = sds.k2_gather_subobject_data_for_instance(host)[0]
            sds.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root, new_class=cls,
                                                        blueprint_context=None))
            c, = [c for c in host.get_components_by_class(cls) if c.get_name() not in before]
            c.set_mobility(u.ComponentMobility.STATIC)
            mesh = meshes[kind] if kind in TROPICAL else meshes[kind, distant]
            c.set_static_mesh(mesh)
            c.set_collision_profile_name('NoCollision')
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.set_editor_property('can_ever_affect_navigation', False)
            c.set_cast_shadow(not distant)
            for slot, mat in bindings[kind].items():
                c.set_material(slot, mat)
                if c.get_material(slot) != mat:
                    raise RuntimeError('Forest material readback failed '+str(kind))
            c.add_instances(transforms, False, True, False)
            n = c.get_instance_count()
            if (n != len(transforms) or c.static_mesh != mesh or not c.is_visible()
                    or c.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
                    or c.get_editor_property('can_ever_affect_navigation')):
                raise RuntimeError('Forest batch readback failed '+str(kind))
            readback[group+'/'+str(kind)] = n
        # Only now mute the display components. Original material overrides,
        # roots, instance transforms and collision settings remain intact.
        for c in sources:
            if c.is_visible():
                c.modify()
                changed.append(c)
                c.set_visibility(False, False)
                if c.is_visible():
                    raise RuntimeError('Could not hide '+c.get_path_name())
    except Exception:
        for c in reversed(changed):
            c.set_visibility(True, False)
        for host in hosts.values():
            if host:
                eas.destroy_actor(host)
        raise
    for host in old:
        if not eas.destroy_actor(host):
            raise RuntimeError('Unable to retire previous AF host '+host.get_actor_label())
    report = dict(ok=True, map=MAP, map_saved=False, tag=TAG, replaced=dict(counts),
                  source_components=len(sources), infill=infill, crest_trees=len(crest),nanite_ridges=mountain_count,
                  hosts=len(hosts), instances=readback,
                  mesh_paths=paths, triangles_per_mesh=tris, new_triangles_before_culling=triangles,
                  palm_bark_scan=scanned,
                  materials={k: m.get_path_name() for k, m in mats.items()})
    u.log('AF_FOREST_READY trees=%d infill=%d batches=%d save=caller' %
          (sum(counts[str(k)] for k in ENVELOPES), infill, len(readback)))
    return report
