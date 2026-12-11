"""Add the village's outer forest only. The caller owns the level save."""
import math
import random
from collections import defaultdict


LEVEL = '/Game/RiverNative/L_RiverVillage'
TAG = 'RiverNative_GroveDepth'
ROOT = '/Game/RiverNative'
MESHES = {
    'island': '/Foliage/FoliageRevision/IslandTree01/island_tree_01/StaticMeshes/island_tree_01',
    'small': '/Foliage/FoliageRevision/TreeSmall02/tree_small_02/StaticMeshes/tree_small_02',
    'palm': '/Hero/VillagePalm/VillagePalm/StaticMeshes/VillagePalm',
    'banana': '/Hero/VillageBanana/VillageBanana/StaticMeshes/VillageBanana',
}


def clear(x, y, radius):
    """Entire crown stays out of the signed play footprint and the open creek."""
    dx, dy = max(abs(x)-3100, 0), max(-3700-y, y-2900, 0)
    # build_village's water slab ends at Y=-14000. Beyond its end, protect
    # the corners too; a far ridge can screen the channel without occupying it.
    creek_distance = math.hypot(max(abs(x)-540,0), max(-14000-y,0))
    return creek_distance > radius and math.hypot(dx, dy) > radius+170


def planting(ground, width_ratio):
    r = random.Random(190412)
    # Centres follow the shoulders and double back along both sides of the creek.
    # Each tuple: bearing sector, group centres, typical scattering radius (cm).
    belts = [
        ('East', [(4490,-2120), (4660,150), (4180,2430), (4750,4470),
                  (3390,5720), (2370,6760)], 660, .77),
        ('Northeast', [(6530,-1620), (6940,1210), (6330,3350), (6010,5660),
                       (4970,7820), (2960,8490), (1940,9680)], 990, 1.06),
        ('North', [(-2220,5970), (-3940,7820), (-6570,9220), (-2420,11150),
                   (3050,11630), (5820,10930)], 880, .95),
        ('HighEast', [(9080,-890), (9980,2150), (9120,5510), (8520,8200),
                      (7350,10160), (5430,13300), (2750,13900)], 1250, 1.21),
        ('West', [(-5040,-1370), (-5520,1750), (-6270,4380), (-7700,6660)], 790, .84),
        ('SouthShoulderW', [(-2400,-4850),(-1600,-5650),(-2080,-7000),
                            (-2860,-8530),(-2070,-9910),(-1350,-11590)], 550, .72),
        ('SouthShoulderE', [(1950,-4710),(2620,-6050),(1900,-7290),
                            (1360,-8790),(1730,-10350),(2640,-11760)], 540, .76),
        ('SouthBelt', [(-4200,-6720),(-5480,-9020),(-4860,-11100),(-3630,-12200),
                       (4170,-6540),(5340,-8650),(4780,-10480),(3800,-12000)], 990, 1.11),
        # Two overlapping spits in projection, not a transverse wall of trees:
        # low east shoulder upstream, rising west spur behind the end of the water.
        ('SouthBend', [(2410,-12450),(1740,-13320),(1090,-14380),(380,-15430),
                       (-320,-17600),(-1000,-18350),(-2150,-19300),(-3540,-20250),
                       (-5270,-20580)], 760, 1.05),
    ]
    sites, used = [], []
    def place(sector,kind,x,y,h,girth,yaw,rng):
        if sector.startswith('SouthShoulder') and not -12000 <= y <= -4500:
            return False
        radius=h*max(.57,width_ratio[kind]*girth)
        if not clear(x,y,radius) or any(math.hypot(x-px,y-py)<.42*(pr+radius) for px,py,pr in used):
            return False
        z=ground(x,y)
        if z is None or not math.isfinite(z) or (sector=='SouthBend' and y < -14000 and z < 30):
            return False
        used.append((x,y,radius))
        sites.append((sector,kind,x,y,z,h,girth,yaw,rng.randrange(2**31)))
        return True

    for sector, centers, spread, scale in belts:
        for cx, cy in centers:
            turn = r.random()*math.tau
            for j in range(21):
                a, b = r.gauss(0, .85)*spread, r.gauss(0, .52)*spread
                if max(abs(a), abs(b)) > 1.95*spread:
                    continue
                x = cx+a*math.cos(turn)-b*math.sin(turn)
                y = cy+a*math.sin(turn)+b*math.cos(turn)
                if sector.startswith('SouthShoulder') and not -12000 <= y <= -4500:
                    continue
                kind = r.choices(('island','small','palm','banana'), (43,32,10,15))[0]
                low, high = {'island': (840,1490), 'small': (500,950),
                             'palm': (830,1320), 'banana': (320,550)}[kind]
                h = r.uniform(low,high)*scale*(1.15 if j==0 else 1)
                girth, yaw = r.uniform(.79,1.09), r.uniform(-180,180)
                if sector=='SouthBend' and r.random()<(.88 if y < -14000 else .46):
                    kind='island' if yaw>0 else 'small'
                    h=r.uniform(940,1470) if kind=='island' else r.uniform(710,1060)
                    girth=r.uniform(.94,1.06)
                place(sector,kind,x,y,h,girth,yaw,r)

    # Fill gaps around established trunks. Test each neighbour's own root and
    # full mesh footprint; never inherit the anchor's elevation on a ridge.
    for sector,kind,x,y,_,h,_,_,seed in tuple(sites):
        if kind not in ('island','small'):
            continue
        local=random.Random(seed)
        if sector!='SouthBend' and local.random()>.52:
            continue
        remaining=local.randint(2,3) if sector=='SouthBend' else local.randint(1,2)
        for _ in range(8):
            theta=local.random()*math.tau
            reach=local.uniform(.52,1.18)*h
            species=local.choice(('island','small','small'))
            height=local.uniform(610,980) if species=='island' else local.uniform(420,775)
            if place(sector,species,x+reach*math.cos(theta),y+reach*math.sin(theta),
                     height,local.uniform(.94,1.06),local.uniform(-180,180),local):
                remaining-=1
                if not remaining:
                    break
    return sites


class Surface:
    """Index the imported ridge's actual projected LOD0 triangles once per mesh."""
    def __init__(self, vertices, indices):
        self.cells = defaultdict(list)
        self.step = (max(v[0] for v in vertices)-min(v[0] for v in vertices))/32
        if self.step <= 0 or not indices:
            raise ValueError('Empty ridge surface')
        for i in range(0,len(indices),3):
            a,b,c = (vertices[indices[i+j]] for j in range(3))
            bx,by,bz = (b[j]-a[j] for j in range(3))
            cx,cy,cz = (c[j]-a[j] for j in range(3))
            det = bx*cy-by*cx
            if abs(det)<1e-8:
                continue
            tri = (a, bx,by,bz, cx,cy,cz, 1/det)
            xx,yy = [v[0] for v in (a,b,c)], [v[1] for v in (a,b,c)]
            for col in range(self.col(min(xx)),self.col(max(xx))+1):
                for row in range(self.col(min(yy)),self.col(max(yy))+1):
                    self.cells[col,row].append(tri)

    def col(self,v):
        return math.floor(v/self.step)

    def height(self,x,y):
        best = None
        for a,bx,by,bz,cx,cy,cz,inv in self.cells.get((self.col(x),self.col(y)),()):
            dx,dy = x-a[0],y-a[1]
            u,v = (dx*cy-dy*cx)*inv, (bx*dy-by*dx)*inv
            if min(u,v,1-u-v)>=-1e-7:
                z = a[2]+u*bz+v*cz
                best = z if best is None else max(best,z)
        return best


def supports(u,actors):
    banks, ridges, surfaces = [], [], {}
    V = u.Vector
    for a in actors:
        label = a.get_actor_label()
        if label in ('Ground_TerrainE','Ground_TerrainW','Ground_VergeE','Ground_VergeW'):
            o,e = a.get_actor_bounds(False)
            banks.append((o.x-e.x,o.x+e.x,o.y-e.y,o.y+e.y,o.z+e.z))
        if not label.startswith(('RVDeco_RidgeMid','RVDeco_RidgeFar')):
            continue
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            mesh = c.static_mesh
            if not mesh or not c.get_instance_count():
                continue
            key = mesh.get_path_name()
            if key not in surfaces:
                verts,ix,*_ = u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,0)
                surfaces[key] = Surface([(p.x,p.y,p.z) for p in verts],ix)
            for i in range(c.get_instance_count()):
                t = c.get_instance_transform(i,True)
                o,ex,ey,ez = [u.MathLibrary.transform_location(t,V(*p)) for p in
                              ((0,0,0),(1,0,0),(0,1,0),(0,0,1))]
                ax,ay,bx,by = ex.x-o.x,ex.y-o.y,ey.x-o.x,ey.y-o.y
                det = ax*by-ay*bx
                if abs(det)<1e-6 or max(abs(ex.z-o.z),abs(ey.z-o.z),abs(ez.x-o.x),abs(ez.y-o.y))>.01:
                    raise RuntimeError('Unexpected tilt on '+label)
                ridges.append((o.x,o.y,o.z,ax,ay,bx,by,1/det,ez.z-o.z,surfaces[key]))
    if not banks or not ridges:
        raise RuntimeError('Expected the saved village banks and instanced karst ridges')

    def ground(x,y):
        best = max((z for x0,x1,y0,y1,z in banks if x0<=x<=x1 and y0<=y<=y1), default=None)
        for ox,oy,oz,ax,ay,bx,by,inv,sz,surface in ridges:
            dx,dy = x-ox,y-oy
            v = surface.height((dx*by-dy*bx)*inv,(ax*dy-ay*dx)*inv)
            if v is not None:
                z=oz+v*sz
                best=z if best is None else max(best,z)
        return best
    return ground


def run():
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != LEVEL:
        raise RuntimeError('Grove depth requires the saved RiverNative village')
    A=u.get_editor_subsystem(u.EditorActorSubsystem)
    S=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    actors=A.get_all_level_actors()
    old=[a for a in actors if a.actor_has_tag(TAG)]
    meshes={k:u.EditorAssetLibrary.load_asset(ROOT+p) for k,p in MESHES.items()}
    if not all(isinstance(m,u.StaticMesh) for m in meshes.values()):
        raise RuntimeError('Missing local tree, palm or banana mesh')
    boxes={k:m.get_bounding_box() for k,m in meshes.items()}
    # Conservative pivot-relative radius includes off-centre GLB branches at any yaw.
    ratios={k:math.hypot(max(abs(b.min.x),abs(b.max.x)),max(abs(b.min.y),abs(b.max.y)))/
            (b.max.z-b.min.z) for k,b in boxes.items()}
    sites=planting(supports(u,actors),ratios)
    groups=defaultdict(list)
    for site in sites:
        groups[site[0]].append(site)
    required={'East','Northeast','North','HighEast','West','SouthShoulderW','SouthShoulderE','SouthBelt','SouthBend'}
    if set(groups)!=required or len(sites)<160:
        raise RuntimeError('Insufficient grounded forest coverage: %s' % {k:len(v) for k,v in groups.items()})
    if not any(k in ('island','small') and y < -14000 and abs(x)<1450 for _,k,x,y,*_ in groups['SouthBend']):
        raise RuntimeError('No grounded tree screen beyond the creek endpoint')

    made=[]
    def component(host,cls):
        root=S.k2_gather_subobject_data_for_instance(host)[0]
        before={c.get_name() for c in host.get_components_by_class(cls)}
        S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,new_class=cls,blueprint_context=None))
        c,=[c for c in host.get_components_by_class(cls) if c.get_name() not in before]
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_editor_property('can_ever_affect_navigation',False)
        return c

    try:
        for sector,group in groups.items():
            # Keep even the empty host pivot out of the water and play space.
            ox,oy=group[0][2:4]
            host=A.spawn_actor_from_class(u.StaticMeshActor,u.Vector(ox,oy,0),u.Rotator())
            made.append(host)
            host.set_editor_property('tags',[u.Name(TAG)])
            host.set_folder_path('Reference village/Outer forest')
            host.set_actor_enable_collision(False)
            batches=defaultdict(list)
            for _,kind,x,y,z,h,girth,yaw,_ in group:
                b=boxes[kind]; sz=h/(b.max.z-b.min.z); xy=sz*girth
                sink=max(5.,.022*h)
                batches[kind].append(u.Transform(u.Vector(x,y,z-b.min.z*sz-sink),
                    u.Rotator(yaw=yaw),u.Vector(xy,xy,sz)))
            for kind,transforms in batches.items():
                c=component(host,u.InstancedStaticMeshComponent)
                c.set_static_mesh(meshes[kind]); c.set_cast_shadow(sector!='HighEast')
                c.add_instances(transforms,False,True,False)
                if c.get_instance_count()!=len(transforms):
                    raise RuntimeError('Incomplete tree pool: '+sector+'/'+kind)
            host.set_actor_label('RVGroveDepth_'+sector)
    except Exception:
        for host in made:
            if host:
                A.destroy_actor(host)
        raise
    for host in old:
        if not A.destroy_actor(host):
            raise RuntimeError('Could not remove previous tagged grove host')
    u.log('RIVER_GROVE_DEPTH_READY grounded=%d sectors=%s save=caller' %
          (len(sites),{k:len(v) for k,v in groups.items()}))


if __name__=='__main__':
    run()
