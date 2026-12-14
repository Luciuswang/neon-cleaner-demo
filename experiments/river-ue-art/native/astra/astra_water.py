"""Astra creek, centimetres. Call apply() on the open map copy. No level I/O.

One mesh section. UV0 is a continuous river chart in metres, flowing towards +Y.
UV1 carries a local velocity vector along the actual bend and shoreline.
RGB stores inundation, turbulent energy and entrained air. Detached beads use
negative U outside that chart and carry their launch data in the same channels.
"""
import math
import random
from hashlib import sha256

from meander_creek import ROWS, WZ, edges, smooth, clamp, height_at


LEVEL = '/Game/RiverAstra/L_RiverVillage_Astra'
DIRECTORY = '/Game/RiverAstra/Materials'
LABEL = 'AW_LiveCreek'
Z = WZ + .45
COLS = 41

# All offsets in cm. Launch recycled spray below the waterline at both ends.
OFFSET = """
if (Q.x < -10.) {
    float duration = .26 + .17*C.g;
    float age = frac(T/duration + C.r);
    float h = 490.5*duration*duration*age*(1.-age);
    return float3(Q.y*age, (10.+23.*C.b)*age, h-6.);
}
float a = sin(4.7*Q.y+1.8*Q.x-4.2*T + .58*sin(Q.x*4.9+T));
float b = sin(7.3*Q.y-3.8*Q.x-5.6*T + .72*sin(3.*Q.x-.8*T));
return float3(0.,0.,C.r*((.42+1.40*C.g)*a + (.29+.85*C.g)*b));
"""

# The lower frequencies are shared with the geometric waves. Attenuate short
# wavelengths as they become subpixel, especially along glancing sight lines.
NORMAL = """
if (Q.x < -10.) return float3(0.,0.,1.);
float2 p=Q.xy;
float a=4.7*p.y+1.8*p.x-4.2*T+.58*sin(p.x*4.9+T);
float b=7.3*p.y-3.8*p.x-5.6*T+.72*sin(3.*p.x-.8*T);
float2 slope=float2(1.8,4.7)*cos(a)*(.0042+.014*C.g)
            +float2(-3.8,7.3)*cos(b)*(.0029+.0085*C.g);
// Keep capillaries in world metres. River-chart UVs shear at the tight bends.
float2 w=W.xy*.01;
float2 q=w+float2(.038*sin(6.*w.y-3.*T),.041*sin(5.6*w.x+1.1*T)+.016*sin(b));
float footprint=max(length(ddx(w)),length(ddy(w)));
float3 k=float3(dot(q,float2(8.2,16.3)), dot(q,float2(-14.1,23.7)),dot(q,float2(22.4,39.1)));
float3 waves=cos(k-T*float3(10.3,14.2,21.8)+float3(sin(b),.6*cos(a),sin(a+.3*b)));
waves*=1.-smoothstep(float3(.058,.036,.021),float3(.21,.14,.094),footprint.xxx);
float2 smallWaves=float2(dot(waves,float3(.017,-.021,.014)),dot(waves,float3(.037,.032,.021)));
float gust=.74+.26*sin(1.83*p.y-.87*T+sin(2.1*p.x));
slope+=smallWaves*gust*(1.22+1.72*C.g);
float2 r=float2(dot(q,float2(61.,-24.)),dot(q,float2(29.,77.)));
float2 micro=cos(r-float2(-17.8,31.1)*T+2.*waves.xy);
slope+=micro*(.012+.021*C.g)*(1.-smoothstep(.015,.057,footprint));
return normalize(float3(-slope*(.16+.84*C.r),1.));
"""

# Advect ragged streaks through stationary hydraulic jumps. Coverage drives
# the native water/foam BSDF balance, never an emissive white overlay.
FOAM = """
if (Q.x < -10.) return .43;
float2 worldM=W.xy*.01;
float pixel=max(length(ddx(worldM)),length(ddy(worldM)));
[branch] if (C.b < .003 && C.g < .015) return 0.;
struct AWCells {
    float noise(float2 p) {
        float2 i=floor(p), f=frac(p);
        f=f*f*(3.-2.*f);
        float4 h=frac((i.x+float4(0,1,0,1))*.1031+(i.y+float4(0,0,1,1))*.11369);
        h*=h+33.33;
        h=frac((h+h)*h);
        return lerp(lerp(h.x,h.y,f.x),lerp(h.z,h.w,f.x),f.y);
    }
    float patch(float2 p,float t,float pixelSize) {
        float2 warp=float2(noise(p*3.8+1.7),noise(p.yx*4.4+9.2))-.5;
        p+=warp*.129;
        float cloud=noise(p*4.9+float2(.21,-.17)*t);
        float clump=noise(float2(p.x+p.y,p.y-p.x)*8.9-11.7);
        float grain=lerp(noise(p*35.7+.26*t),.5,smoothstep(.012,.048,pixelSize));
        float holes=lerp(noise(p.yx*71.3+5.2),.5,smoothstep(.006,.026,pixelSize));
        return .38*cloud+.31*clump+.21*grain+.10*holes;
    }
};
AWCells cells;
// Two short advections overlap so an eddy can change direction without
// stretching an entire bank of foam into permanent parallel threads.
float age=frac(T*.96+.15*sin(.47*worldM.x+.61*worldM.y));
float2 velocity=Flow.xy*(.69+.29*C.g);
float fieldA=cells.patch(worldM-velocity*age,T,pixel);
float fieldB=cells.patch(worldM+float2(4.37,-8.21)-velocity*frac(age+.5),T,pixel);
// Maintain variance through the crossfade so the entire reach cannot pulse.
float blend=.5-.5*cos(6.283185*age);
float n=.5+(lerp(fieldB,fieldA,blend)-.5)*rsqrt(1.-2.*blend*(1.-blend));
float bubbles=smoothstep(.51,.79,n+.23*C.b);
float lace=smoothstep(.60,.81,n+.115*C.g);
return saturate(C.b*(.018+.74*bubbles)*smoothstep(.31,.61,n+.19*C.b)+.081*C.g*lace);
"""

# Shader edits get a fresh package. Increment the graph revision for pin edits.
MATERIAL = 'AW_ShoalWater_03_' + sha256((OFFSET+NORMAL+FOAM).encode()).hexdigest()[:8]


def _material(u):
    lib, assets = u.MaterialEditingLibrary, u.EditorAssetLibrary
    path = DIRECTORY + '/' + MATERIAL
    if assets.does_asset_exist(path):
        m = assets.load_asset(path)
        if not isinstance(m, u.Material) or assets.get_metadata_tag(m, 'AstraCreek') != MATERIAL:
            raise RuntimeError('Unexpected asset at ' + path)
        return m
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(
        MATERIAL, DIRECTORY, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError('Could not create ' + path)

    def node(kind, x, y, **props):
        expr = lib.create_material_expression(m, getattr(u, 'MaterialExpression'+kind), x, y)
        for key, val in props.items():
            expr.set_editor_property(key, val)
        return expr

    def wire(src, dst, name):
        if not lib.connect_material_expressions(src, '', dst, name):
            raise RuntimeError('AW pin ' + name)

    def output(src, prop):
        if not lib.connect_material_property(src, '', prop):
            raise RuntimeError('AW property ' + str(prop))

    def custom(title, code, width, pins, x, y):
        inputs = []
        for name in pins:
            item = u.CustomInput()
            item.set_editor_property('input_name', name)
            inputs.append(item)
        typ = getattr(u.CustomMaterialOutputType, 'CMOT_FLOAT'+str(width))
        expr = node('Custom', x, y, description=title, code=code, inputs=inputs, output_type=typ)
        for key, value in pins.items():
            wire(value, expr, key)
        return expr

    def scalar(v, x, y):
        return node('Constant', x, y, r=v)

    def rgb(r, g, b, x, y):
        return node('Constant3Vector', x, y, constant=u.LinearColor(r, g, b, 1.))

    mp = u.MaterialProperty
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('tangent_space_normal', True)
    m.set_editor_property('refraction_method', u.RefractionMode.RM_PIXEL_NORMAL_OFFSET)
    pins = dict(Q=node('TextureCoordinate', -1420, 180),
                C=node('VertexColor', -1420, 390), T=node('Time', -1420, 650, ignore_pause=True))
    pixel = dict(pins, W=node('WorldPosition', -1420, -90))
    foam = custom('Aeration', FOAM, 1, dict(pixel, Flow=node('TextureCoordinate', -1420, -320,
                                                           coordinate_index=1)), -995, 90)
    output(foam, mp.MP_OPACITY)
    output(rgb(.52, .54, .51, -365, -300), mp.MP_BASE_COLOR)
    output(scalar(.295, -365, -90), mp.MP_SPECULAR)
    rough = node('LinearInterpolate', -385, 80, const_a=.081, const_b=.49)
    wire(foam, rough, 'Alpha')
    output(rough, mp.MP_ROUGHNESS)
    output(custom('Capillaries', NORMAL, 3, pixel, -855, 365), mp.MP_NORMAL)
    output(custom('Surface and spray', OFFSET, 3, pins, -855, 660), mp.MP_WORLD_POSITION_OFFSET)
    output(scalar(1.059, -360, 730), mp.MP_REFRACTION)
    # Editing a constant triggers PostEditChange and can compile the whole
    # material. Prepare every source before adding the required custom output.
    # Optical coefficients are in inverse cm. Preserve warm bed transmittance.
    optics = (rgb(.00056, .00086, .00098, -680, 990),
              rgb(.0130, .0090, .0097, -680, 1190),
              scalar(.27, -680, 1400),
              rgb(1., .99, .96, -680, 1530))
    water = node('SingleLayerWaterMaterialOutput', -260, 1180)
    names = list(lib.get_material_expression_input_names(water))
    if len(names) != 4:
        raise RuntimeError('Unexpected water pins ' + repr(names))
    for value, name in zip(optics, names):
        wire(value, water, name)
    m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    lib.recompile_material(m)
    assets.set_metadata_tag(m, 'AstraCreek', MATERIAL)
    if not assets.save_loaded_asset(m, False):
        raise RuntimeError('Could not save ' + path)
    return m


def _section(p, s, q, e):
    """Slice a tilted ellipsoid at Z. Account for the offset of a sloping face."""
    x, y, z, w = q.x, q.y, q.z, q.w
    rx = (1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w))
    ry = (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w))
    rz = (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y))
    squares = ((e.x*s.x)**2, (e.y*s.y)**2, (e.z*s.z)**2)

    def moment(a, b):
        return sum(i*j*k for i,j,k in zip(a,b,squares))

    zz = moment(rz,rz)
    dz = Z-p.z
    if zz < 25 or dz*dz >= zz:
        return None
    xz, yz = moment(rx,rz), moment(ry,rz)
    cx, cy = p.x+dz*xz/zz, p.y+dz*yz/zz
    factor = 1.-dz*dz/zz
    xx = (moment(rx,rx)-xz*xz/zz)*factor
    yy = (moment(ry,ry)-yz*yz/zz)*factor
    xy = (moment(rx,ry)-xz*yz/zz)*factor
    if yy < 36 or xx-xy*xy/yy < 36:
        return None
    return cx, cy, math.sqrt(xx-xy*xy/yy), math.sqrt(yy), xy/yy


def _rocks(u, actors):
    """Use visible Astra outcrops when available, otherwise the concept originals."""
    found = []
    for a in actors:
        if a.get_actor_label() not in ('AS_JointedStream', 'RB_FracturedOutcrops', 'RB_DryPointBars'):
            continue
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            if not c.static_mesh or not c.is_visible():
                continue
            b = c.static_mesh.get_bounds()
            for i in range(c.get_instance_count()):
                t = c.get_instance_transform(i, True)
                o, e, s = b.origin, b.box_extent, t.scale3d
                p = u.MathLibrary.transform_location(t, o)
                hit = _section(p, s, t.rotation, e)
                if not hit:
                    continue
                x, y, rx, ry, skew = hit
                left, right = edges(y)
                if rx*ry > 144 and left-.48*rx < x < right+.48*rx:
                    found.append(hit)
    return sorted(found)


def _mid(y):
    return sum(edges(y))*.5


def _field(x, y, across, active):
    wet = smooth(min(across, 1.-across)*9.)
    depth = max(0., Z-height_at(x,y))
    energy = air = rise = 0.
    for cx, rx, dy, phase in active:
        side_sign = -1 if x < cx else 1
        dx = abs(x-cx)/rx
        if dx > 3.4:
            continue
        # A rough asymmetric waterline, separated shoulders and a shedding tail.
        theta = phase+side_sign*1.8
        edge = 1.025+.085*math.sin(phase+x*.055+y*.023)
        bow = math.exp(-((math.hypot(dx,dy)-edge)/.30)**2)*smooth(.68-dy)
        along = max(dy,0.)
        curl = (.083+.067*along)*math.sin(theta+dy*3.84)
        width = .26+.095*along+.046*math.cos(theta+3*dy)
        side = math.exp(-((dx-edge-.14*dy-curl)/width)**2)
        wake = side*smooth(dy+.62)*math.exp(-along*(.87+.21*math.cos(theta)))
        shed = .5+.5*math.sin(theta+dy*4.5+dx*1.23)
        tail = math.exp(-.98*(dx-.37*shed)**2-.47*(dy-1.42)**2)*smooth(dy)
        energy = max(energy, bow, wake, tail)
        aeration = .81+.19*math.sin(x*.076+.041*y+theta)
        air = max(air, aeration*bow, wake*(.56+.41*shed)+tail*(.12+.27*shed))
        rise = max(rise, min(5.2, rx*.105)*(bow+.87*wake+.23*tail)*(.8+.2*shed))
    # Broken diagonal wave trains on the downstream lip of the shallow fords
    # and inside the tight, rocky bend below the bridge.
    for sy, center, width, gain in ((-2130,.49,.32,.73),(-99,.44,.36,.94),
                                     (472,.63,.32,.83),(1670,.41,.30,.78),(2110,.61,.31,.9)):
        if abs(y-sy) > 310:
            continue
        f = (across-center)/width
        v = y-sy-49*f-21*math.sin(4*f+sy)+8*math.sin(.042*x+sy)
        env = gain*math.exp(-1.56*f*f-(v/109.)**2)
        wave = (.5+.5*math.cos(v*.084+.98*math.sin(x*.044)+.57*math.sin(y*.051)))**3
        energy = max(energy, env)
        air = max(air, env*(.09+.91*wave)*(.73+.27*math.sin(x*.087-y*.036)))
        rise = max(rise, 5.6*env*wave)
    # Damp the undulation over exposed gravel without suppressing rock boils.
    amplitude = wet*(.43+.57*max(smooth(depth/42.),clamp(energy)))
    return Z+wet*rise, (amplitude, wet*clamp(energy), wet*clamp(air))


def _geometry(rocks):
    # Keep the exact piecewise-linear shoreline of the baseline mesh.
    verts, indices, uv, colors, normals = [], [], [], [], []
    # Keep half precision UVs near zero through the central camera corridor.
    arc = -sum(math.hypot(_mid(b)-_mid(a), b-a) for a,b in zip(ROWS,ROWS[1:]) if b <= 0)
    prev = None
    for y0, y1 in zip(ROWS, ROWS[1:]):
        density = 4 if -4700 <= y0 < 4550 else 1
        a, b = edges(y0), edges(y1)
        for k in range(density+int(y1 == ROWS[-1])):
            t = k/density
            y = y0+(y1-y0)*t
            l, r = (v+(w-v)*t for v, w in zip(a,b))
            mid = (l+r)*.5
            if prev:
                arc += math.hypot(mid-prev[0], y-prev[1])
            active = []
            for cx, cy, rx, ry, skew in rocks:
                dy = (y-cy)/ry
                if -1.7 < dy < 5:
                    bend = .69*(mid-_mid(cy))
                    drift = skew*(y-cy)
                    phase = .127*cx+.239*cy+rx*.052
                    active.append((cx+drift+(bend-drift)*smooth((dy-.1)*.68), rx, dy, phase))
            for i in range(COLS):
                f = i/(COLS-1)
                x = l+(r-l)*f
                z, rgb = _field(x, y, f, active)
                j = len(verts)
                verts.append((x,y,z))
                uv.append(((f-.5)*7., arc*.01))
                colors.append(rgb)
                if i and prev:
                    indices.extend((j-COLS-1,j-1,j-COLS, j-COLS,j-1,j))
            prev = (mid,y)
    # Smooth the standing wave normals across rows, accounting for sheared bends.
    for j, (x,y,z) in enumerate(verts):
        left = verts[j-1] if j%COLS else verts[j]
        right = verts[j+1] if j%COLS != COLS-1 else verts[j]
        back = verts[j-COLS] if j >= COLS else verts[j]
        front = verts[j+COLS] if j+COLS < len(verts) else verts[j]
        dx = (right[2]-left[2])/(right[0]-left[0])
        dy = (front[2]-back[2]-dx*(front[0]-back[0]))/(front[1]-back[1])
        length = math.sqrt(dx*dx+dy*dy+1.)
        normals.append((-dx/length,-dy/length,1./length))
    count = len(verts)
    rng = random.Random(1214)
    beads = 0
    for cx,cy,rx,ry,skew in rocks:
        if rx*ry < 23**2 or abs(cy) > 4400:
            continue
        for sign in (-1,1):
            for _ in range(rng.randint(3,8)):
                y = cy+ry*rng.uniform(-.48,.44)
                x = cx+sign*rx*rng.uniform(.9,1.21)+skew*(y-cy)
                l,r = edges(y)
                if not l+32 < x < r-32:
                    continue
                size = rng.uniform(.38,1.17)
                params = (rng.random(),rng.random(),rng.random())
                drift = _mid(y+10.+23.*params[2])-_mid(y)
                launch = (-12.,sign*rng.uniform(2.,12.)+.55*drift)
                j = len(verts)
                for nx,ny,nz in ((1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,1),(0,0,-1)):
                    verts.append((x+nx*size,y+ny*size,Z+nz*size*1.43))
                    normals.append((nx,ny,nz))
                    uv.append(launch)
                    colors.append(params)
                for i in range(4):
                    n = (i+1)%4
                    indices.extend((j+i,j+4,j+n, j+i,j+n,j+5))
                beads += 1
    stats = dict(rocks=len(rocks), spray=beads, surfaceVertices=count, triangles=len(indices)//3,
                 crestCm=round(max(p[2] for p in verts[:count])-Z,2))
    return verts, indices, normals, uv, colors, stats


def _currents(verts, surface_count):
    # Smooth across roughly a metre to avoid pinching at cross-section knots.
    flow = []
    for j, (x,y,_) in enumerate(verts[:surface_count]):
        offset = j % COLS
        a = verts[max(offset, j-4*COLS)]
        b = verts[min(surface_count-COLS+offset, j+4*COLS)]
        dx, dy = b[0]-a[0], b[1]-a[1]
        speed = .68+.32*math.sin(math.pi*offset/(COLS-1))
        scale = speed/math.hypot(dx,dy)
        flow.append((dx*scale,dy*scale))
    return flow+[(0.,0.)]*(len(verts)-surface_count)


def apply():
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != LEVEL:
        raise RuntimeError('AW requires the open Astra level copy')
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    prefix = world.get_path_name()+':PersistentLevel.'
    actors = [a for a in editor.get_all_level_actors() if a.get_path_name().startswith(prefix)]
    old = [a for a in actors if a.get_actor_label() in ('RB_ContinuousCurrent', 'RB_FoamWakes')]
    if sum(a.get_actor_label() == 'RB_ContinuousCurrent' for a in old) != 1:
        raise RuntimeError('Expected one river surface')
    layers = [c for a in old for c in a.get_components_by_class(u.ProceduralMeshComponent)]
    if len(layers) != len(old):
        raise RuntimeError('Unexpected river display layers')
    existing = [a for a in actors if a.get_actor_label() == LABEL]
    if existing:
        if len(existing) != 1 or not existing[0].actor_has_tag(LABEL):
            raise RuntimeError('Unexpected actor named '+LABEL)
        pm = existing[0].get_component_by_class(u.ProceduralMeshComponent)
        if (pm and pm.is_visible() and pm.get_num_sections() == 1 and pm.get_material(0)
                and pm.get_material(0).get_path_name().split('.')[0] == DIRECTORY+'/'+MATERIAL
                and pm.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION
                and not any(c.is_visible() for c in layers)):
            return dict(ok=True, actor=LABEL, material=pm.get_material(0).get_path_name(),
                        reused=True, levelSaved=False)
        raise RuntimeError('Different AW layer present. Use a fresh concept copy.')
    vs, ids, nm, uv, rgb, stats = _geometry(_rocks(u, actors))
    current = _currents(vs,stats['surfaceVertices'])
    if not stats['rocks'] or not stats['spray']:
        raise RuntimeError('No visible streamstone contacts for AW')
    mat = _material(u)
    muted = []
    a = editor.spawn_actor_from_class(u.StaticMeshActor,u.Vector(0,0,0),u.Rotator())
    if not a:
        raise RuntimeError('Could not spawn '+LABEL)
    try:
        a.set_actor_label(LABEL)
        a.set_folder_path('Astra/Current')
        a.set_editor_property('tags',[u.Name(LABEL)])
        a.set_actor_enable_collision(False)
        a.static_mesh_component.set_collision_profile_name('NoCollision')
        sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
        sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=sub.k2_gather_subobject_data_for_instance(a)[0],
            new_class=u.ProceduralMeshComponent, blueprint_context=None))
        pm = a.get_component_by_class(u.ProceduralMeshComponent)
        pm.set_collision_profile_name('NoCollision')
        pm.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        pm.set_editor_property('can_ever_affect_navigation',False)
        pm.set_mobility(u.ComponentMobility.STATIC)
        pm.set_cast_shadow(False)
        pm.create_mesh_section_linear_color(0, [u.Vector(*p) for p in vs], ids,
            [u.Vector(*p) for p in nm], [u.Vector2D(*p) for p in uv],
            [u.Vector2D(*p) for p in current], [], [],
            [u.LinearColor(*c,1.) for c in rgb], [], False, False)
        pm.set_material(0,mat)
        if (pm.get_num_sections() != 1 or pm.get_material(0) != mat or
                pm.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION or not pm.is_visible()):
            raise RuntimeError('AW mesh readback failed')
        for c in layers:
            if c.is_visible():
                c.modify()
                muted.append(c)
                c.set_visibility(False, False)
                if c.is_visible():
                    raise RuntimeError('AW could not hide ' + c.get_path_name())
    except Exception:
        for c in muted:
            c.set_visibility(True, False)
        editor.destroy_actor(a)
        raise
    stats.update(ok=True, actor=LABEL, material=mat.get_path_name(),
                 replaced=[a.get_actor_label() for a in old], levelSaved=False)
    return stats
