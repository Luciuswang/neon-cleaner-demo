"""Grounded hill canopy and village flank groves for the concept copy. Main owns the save.

Gateway production: concept1211-canopy-author, concept1211-leafmass-{shape,integrate}.
Only the concept copy receives forest materials, rooted broadleaf meshes and visible-host changes.
"""
import hashlib
import math
import random
import runpy
from collections import Counter, defaultdict
from pathlib import Path

MAP = '/Game/RiverConcept/L_RiverVillage_Concept'
TAG = 'RC_ConceptCanopy'
NATIVE = Path(__file__).resolve().parents[1]
H = runpy.run_path(str(NATIVE / 'grove_depth.py'), run_name='concept_helpers')
C = runpy.run_path(str(NATIVE / 'meander_creek.py'), run_name='concept_helpers')
BAND = {'island': (890, 1560, 1.01, 1.25), 'small': (490, 920, .94, 1.17),
        'banana': (300, 535, .94, 1.23), 'palm': (850, 1230, .92, 1.05),
        'spreading': (850,1380,1.13,1.34),'column': (580,1010,.89,1.07)}
FOREST={'island','small','spreading','column'}


def _dry(x, y, r):
    """Conservative crown vs actual meander, including extrema between cross-sections."""
    if abs(x) - r > 2500 or abs(y) - r > 14000:
        return True
    ya, yb = max(-14000, y-r), min(14000, y+r)
    ys = [ya, yb] + [a for a in C['YS'] if ya < a < yb]
    # Unperturbed edges interpolate monotonically in each knot interval. The
    # actual perturbations are bounded by +/-29 and +/-40cm on the two banks.
    from bisect import bisect_right
    lines = []
    for yy in ys:
        i = max(0, min(len(C['YS'])-2, bisect_right(C['YS'], yy)-1))
        a, b = C['NODES'][i:i+2]
        f = C['smooth']((yy-a[0])/(b[0]-a[0]))
        mid, width = (a[j]+(b[j]-a[j])*f for j in (1, 2))
        lines.append((mid-width-29, mid+width+40))
    return x+r+90 < min(p[0] for p in lines) or x-r-90 > max(p[1] for p in lines)


def _ridges(u, actors):
    out, cache = [], {}
    for a in sorted(actors, key=lambda obj: obj.get_actor_label()):
        label = a.get_actor_label()
        if not label.startswith(('RVDeco_RidgeMid', 'RVDeco_RidgeFar')):
            continue
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            mesh = c.static_mesh
            if not mesh or mesh.get_name() != 'KarstRidge':
                continue
            name = mesh.get_path_name()
            if name not in cache:
                vs, ix, *_ = u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)
                pts = [(v.x, v.y, v.z) for v in vs]
                surface = H['Surface'](pts, ix)
                bottom, top = min(p[2] for p in pts), max(p[2] for p in pts)
                high = sorted({p for p in pts if p[2] >= bottom+.63*(top-bottom)}, key=lambda p: (-p[2], p[0], p[1]))
                cache[name] = (surface, high, mesh.get_bounding_box())
            for i in range(c.get_instance_count()):
                out.append((label+'#'+str(i), c.get_instance_transform(i, True), *cache[name]))
    if len(out) != 16 or len({p[0] for p in out}) != len(out):
        raise RuntimeError('Expected the saved layout of 16 distinct mid/far karst instances; found '+str(len(out)))
    return out


def _inherited(u, actors):
    """Only named, noncolliding native twig pools on the concept copy, never hero palms or authored props."""
    source={'/Game/RiverNative'+H['MESHES'][k] for k in ('island','small')}
    pools=[]; sites=[]
    for a in sorted(actors,key=lambda obj:obj.get_actor_label()):
        label=a.get_actor_label()
        if not any(a.actor_has_tag(tag) and label.startswith(prefix) for tag,prefix in (
                ('RiverNativeDeco','RVDeco_'),('RiverNative_GroveDepth','RVGroveDepth_'),
                ('RiverNative_BendCanopy','RiverNative_BendCanopy_'))):
            continue
        for c in sorted(a.get_components_by_class(u.InstancedStaticMeshComponent),key=lambda obj:obj.get_name()):
            m=c.static_mesh
            if not m or m.get_path_name().split('.')[0] not in source or c.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION:
                continue
            tags=list(c.get_editor_property('component_tags'))
            if not c.is_visible() and TAG+'_retired' not in map(str,tags): continue
            bb=m.get_bounding_box()
            for i in range(c.get_instance_count()):
                tr=c.get_instance_transform(i,True)
                p=tr.transform_location(u.Vector((bb.min.x+bb.max.x)*.5,(bb.min.y+bb.max.y)*.5,bb.min.z))
                sites.append((label,p.x,p.y,(bb.max.z-bb.min.z)*abs(tr.scale3d.z)))
            pools.append(c)
    return pools,sites


def _plan(u, actors, generated, inherited):
    ground = H['supports'](u, actors)
    def land(x, y):
        z = ground(x, y)
        if abs(x) <= 2500 and abs(y) <= 14000:
            g = C['height_at'](x, y)
            return g if z is None else max(z, g)
        return z

    meshes = {}
    sources=dict(generated)
    for k in ('palm','banana'):
        sources[k]=u.EditorAssetLibrary.load_asset('/Game/RiverNative'+H['MESHES'][k])
    for k,m in sources.items():
        if not isinstance(m, u.StaticMesh):
            raise RuntimeError('Missing canopy or native understorey: '+k)
        b = m.get_bounding_box()
        h = b.max.z-b.min.z
        if h <= 1:
            raise RuntimeError('Degenerate mesh: '+k)
        meshes[k] = (m, h, b.min.z, max(abs(b.min.x), abs(b.max.x)), max(abs(b.min.y), abs(b.max.y)))
    plants, rej, per, crest_groups = [], Counter(), defaultdict(Counter), Counter()
    # Avoid duplicate trees where adjacent ridge ISMs overlap.
    buckets = defaultdict(list)
    def place(rng, k, x, y, layer, rid, mul, altitude=None, height=None):
        _, mh, z0, rx, ry = meshes[k]
        lo, hi, w0, w1 = BAND[k]
        sz = (rng.uniform(lo, hi)*mul if height is None else height)/mh
        sx = sz*rng.uniform(w0, w1)
        sy = sx*rng.uniform(.88, 1.12)
        radius = math.hypot(rx*sx, ry*sy)+2
        if not H['clear'](x, y, radius) or not _dry(x, y, radius):
            rej['clearance'] += 1
            return False
        cell = math.floor(x/220), math.floor(y/220)
        if any((x-px)**2+(y-py)**2 < 115**2 for i in (-1,0,1) for j in (-1,0,1)
               for px,py in buckets.get((cell[0]+i,cell[1]+j), ())):
            rej['too_close'] += 1
            return False
        probe = 32.0
        zs = [land(x+dx, y+dy) for dx,dy in ((0,0),(probe,0),(-probe,0),(0,probe),(0,-probe))]
        if any(z is None or not math.isfinite(z) for z in zs) or max(zs)-min(zs) > 2.35*probe:
            rej['unsupported_or_steep'] += 1
            return False
        if altitude is not None and zs[0] < altitude:
            rej['below_crest'] += 1
            return False
        # Ground directly under this trunk, not on its neighbour's peak or a hillside bounding box.
        sink = min(zs[0]-min(zs)+5., 45.) + .012*mh*sz
        plants.append((k, layer, rid, x, y, zs[0]-z0*sz-sink, rng.uniform(-180, 180), sx, sy, sz))
        buckets[cell].append((x,y))
        per[rid][layer] += 1
        return True

    def cluster(rng, x, y, layer, rid, mul, altitude=None):
        ok = place(rng, 'island' if rng.random()<.57 else 'spreading', x, y, layer, rid, mul, altitude)
        if layer=='crest' and not ok:
            return False
        a = rng.random()*math.tau
        d = rng.uniform(230, 475)*mul
        sub = place(rng, 'small' if rng.random()<.55 else 'column', x+math.cos(a)*d, y+math.sin(a)*d, layer, rid, mul, altitude)
        if rng.random() < (.78 if layer=='grove' else .42):
            a += rng.uniform(1.7, 4.3)
            place(rng, 'banana' if layer=='grove' else 'column', x+math.cos(a)*d, y+math.sin(a)*d, layer, rid, .88*mul, altitude)
        if layer=='grove' and rng.random() < .15:
            place(rng, 'palm', x+rng.uniform(-370,370), y+rng.uniform(-370,370), layer, rid, .94)
        return ok or sub

    ridges = _ridges(u, actors)
    for n, (rid, tr, surf, high, b) in enumerate(ridges):
        rng = random.Random(121100+n)
        far = 'RidgeFar' in rid
        mul = 1.06 if far else .91
        world = lambda p: tr.transform_location(u.Vector(*p))
        lx, ly = b.max.x-b.min.x, b.max.y-b.min.y
        wx, wy = abs(lx*tr.scale3d.x), abs(ly*tr.scale3d.y)
        gap = max(420., .055*math.hypot(wx, wy))
        seeds, tried = [], []
        # Start at the actual summit. Test widely separated high vertices first;
        # the low shoulders cannot satisfy the independent crest gate.
        for v in high:
            p = world(v)
            if any((p.x-x)**2+(p.y-y)**2 < gap*gap for x,y in seeds):
                continue
            if any((p.x-x)**2+(p.y-y)**2 < 160**2 for x,y in tried):
                continue
            if len(tried)>=300:
                break
            tried.append((p.x,p.y))
            z = land(p.x,p.y)
            if z is None or abs(z-p.z)>35:
                continue
            if cluster(rng, p.x,p.y,'crest',rid,mul,altitude=p.z-200):
                seeds.append((p.x,p.y))
                if len(seeds)>=12:
                    break
        crest_groups[rid] = len(seeds)
        count = 110 if far else 58
        nx = max(3, round(math.sqrt(count*wx/max(wy,1))))
        ny = max(3, round(count/nx))
        for j in range(ny):
            for i in range(nx):
                ax = (i+.31+.38*(j%2)+rng.uniform(-.30,.30))/nx
                ay = (j+.5+rng.uniform(-.35,.35))/ny
                x, y = b.min.x+ax*lx, b.min.y+ay*ly
                h = surf.height(x,y)
                if h is None:
                    continue
                p = world((x,y,h))
                z = land(p.x,p.y)
                if z is None or abs(z-p.z)>35 or p.z<10:
                    continue
                cluster(rng,p.x,p.y,'slope',rid,mul*rng.uniform(.79,1.14))
    for side, rid in ((-1,'grove_west'), (1,'grove_east')):
        rng = random.Random(121177+side)
        for j in range(14):
            for i in range(4):
                x = side*(4000+420*i+165*(j%2)+rng.uniform(-155,155))
                cluster(rng,x,-3500+j*446+rng.uniform(-165,165),'grove',rid,rng.uniform(.74,1.03))
    weak = [rid for rid,*_ in ridges if crest_groups[rid]<5 or per[rid]['slope']<(30 if 'RidgeFar' in rid else 18)]
    weak += [g for g in ('grove_west','grove_east') if per[g]['grove']<85]
    if weak or not 650 <= len(plants) <= 4100:
        raise RuntimeError('Canopy coverage preflight failed before staging: '+str((len(plants),weak,dict(crest_groups))))
    # Cover the old outer-grove sites as well. Do not transplant an unsafe crown
    # into playable space merely because an old decorative branch was there.
    legacy=Counter()
    rng=random.Random(914411)
    for _,x,y,h in inherited:
        if any(math.hypot(x-px,y-py)<260 for i in (-1,0,1,2,-2) for j in (-1,0,1,2,-2)
               for px,py in buckets.get((math.floor(x/220)+i,math.floor(y/220)+j),())):
            legacy['existing_cover']+=1; continue
        k=rng.choice(('spreading','island','small','column'))
        rid='legacy_'+('west' if x<0 else 'east')+('_south' if y<0 else '_north')
        ok=place(rng,k,x,y,'legacy',rid,1.,height=max(390.,min(1700.,h))*rng.uniform(.93,1.05))
        legacy['new_safe_crown' if ok else 'kept_clear_or_unsupported']+=1
    return meshes, plants, dict(per_ridge={k:dict(v) for k,v in per.items()},
                                crest_clusters=dict(crest_groups), rejected=dict(rej),legacy_sites=dict(legacy))


def apply():
    """Install only on the already-open concept world. Raises on failure so main cannot save a false pass."""
    import unreal as u
    w = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not w or w.get_path_name().split('.')[0] != MAP:
        raise RuntimeError('Open the concept copy first: '+MAP)
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    prefix=w.get_path_name()+':PersistentLevel.'
    actors = [a for a in eas.get_all_level_actors() if a.get_path_name().startswith(prefix)]
    old = [a for a in actors if a.actor_has_tag(TAG)]
    from concept_canopy_assets import assets,bind_ridges
    trees,crown,slope=assets(u)
    pools,sites=_inherited(u,actors)
    if not pools or not sites: raise RuntimeError('No native decorative twig pools matched; refusing partial replacement')
    meshes, plants, report = _plan(u,actors,trees,sites)
    batches = defaultdict(list)
    for k,layer,rid,x,y,z,yaw,sx,sy,sz in plants:
        region = rid.split('#')[0]
        batches[region,k].append(u.Transform(u.Vector(x,y,z), u.Rotator(yaw=yaw), u.Vector(sx,sy,sz)))
    sds = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    hosts, read, undo = {}, {}, []
    try:
        for (region,k), trs in sorted(batches.items()):
            if region not in hosts:
                host = eas.spawn_actor_from_class(u.StaticMeshActor, u.Vector(), u.Rotator())
                hosts[region] = host
                host.set_editor_property('tags',[u.Name(TAG)])
                host.set_actor_label(TAG+'_'+region)
                host.set_folder_path('River concept/Canopy')
                host.set_actor_enable_collision(False)
            host = hosts[region]
            cls = u.HierarchicalInstancedStaticMeshComponent
            before = {c.get_name() for c in host.get_components_by_class(cls)}
            root = sds.k2_gather_subobject_data_for_instance(host)[0]
            sds.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,new_class=cls,blueprint_context=None))
            c, = [c for c in host.get_components_by_class(cls) if c.get_name() not in before]
            c.set_mobility(u.ComponentMobility.STATIC)
            c.set_static_mesh(meshes[k][0])
            if k in FOREST:
                c.set_material(0,crown)
                if c.get_material(0)!=crown: raise RuntimeError('Leaf material was not bound: '+region)
            if region=='RVDeco_RidgeFar': c.set_cast_shadow(False)
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.set_editor_property('can_ever_affect_navigation',False)
            c.add_instances(trs,False,True,False)
            read[region+'/'+k] = c.get_instance_count()
            if (c.static_mesh != meshes[k][0] or read[region+'/'+k] != len(trs)
                    or c.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
                    or c.get_editor_property('can_ever_affect_navigation')):
                raise RuntimeError('Incomplete canopy readback: '+region+'/'+k)
        report['slope_bindings']=bind_ridges(u,actors,slope,undo)
        # Reversible component visibility only. No source foliage, collision, material
        # asset, actor transform or instance buffer is changed on these legacy hosts.
        for c in pools:
            visible=c.is_visible(); tags=list(c.get_editor_property('component_tags'))
            c.modify()
            def restore(c=c,v=visible,t=tags):
                c.set_visibility(v,False); c.set_editor_property('component_tags',t)
            undo.append(restore)
            if TAG+'_retired' not in map(str,tags):
                c.set_editor_property('component_tags',tags+[u.Name(TAG+'_retired')])
            c.set_visibility(False,False)
            if c.is_visible(): raise RuntimeError('Twig batch still visible: '+c.get_path_name())
    except Exception:
        for back in reversed(undo): back()
        for h in hosts.values():
            if h:
                eas.destroy_actor(h)
        raise
    for a in old:
        if not eas.destroy_actor(a):
            raise RuntimeError('Could not retire previous canopy: '+a.get_actor_label())
    report.update(ok=True,map=MAP,tag=TAG,planted=len(plants),hosts=len(hosts),readback=read,
                  opaque_trees=sum(k in FOREST for k,*_ in plants),legacy_twig_pools_muted=len(pools),
                  mesh_assets={k:m.get_path_name() for k,m in trees.items()},
                  materials=[crown.get_path_name(),slope.get_path_name()],
                  checksum=hashlib.sha256(repr(plants).encode()).hexdigest(),saved=False)
    u.log('CONCEPT_CANOPY_READY instances=%d crest_clusters=%d save=caller'%(
        len(plants),sum(report['crest_clusters'].values())))
    return report
