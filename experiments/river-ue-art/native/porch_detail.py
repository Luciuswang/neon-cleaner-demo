"""Western TimberHut drying veranda. Main owns the editor session and level save."""
import math


LEVEL = '/Game/RiverNative/L_RiverVillage'
HUT = '/Game/RiverNative/Hero/TimberHut/TimberHut/StaticMeshes/TimberHut.TimberHut'
TAG = 'RiverNativeWestDryingPorch'
WOOD, ZINC, LINEN, CORD = range(4)
AGED = (.223, .146, .083)
BLEACHED = (.331, .241, .154)
SILL = (.142, .090, .052)


def plus(a, b): return tuple(x+y for x, y in zip(a, b))
def minus(a, b): return tuple(x-y for x, y in zip(a, b))
def times(a, s): return tuple(x*s for x in a)
def length(v): return math.sqrt(sum(x*x for x in v))
def unit(v): return times(v, 1./length(v))
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def tint(c, s): return tuple(min(1., x*s) for x in c)


def geometry():
    """Local UE cm: Interchange (glX, glZ, glY); +Y is the door side, +X the visible gable."""
    faces = []

    def face(group, kind, color, a, b, c, d, uv=None):
        if uv is None:
            w, h = length(minus(b, a)), length(minus(d, a))
            uv = ((0, 0), (w, 0), (w, h), (0, h))
        faces.append((group, kind, color, (a, b, c, d), uv))

    def beam(group, a, b, width, depth, color=AGED, kind=WOOD, round_section=False):
        # Grain follows each sawn piece: U across the board and V along its length.
        axis = unit(minus(b, a))
        right = unit(cross((0, 0, 1) if abs(axis[2]) < .95 else (1, 0, 0), axis))
        up = cross(axis, right)
        ring = ([(math.cos(i*math.tau/6), math.sin(i*math.tau/6)) for i in range(6)]
                if round_section else [(-1, -1), (1, -1), (1, 1), (-1, 1)])
        offsets = [plus(times(right, u*width/2), times(up, v*depth/2)) for u, v in ring]
        lo = [plus(a, o) for o in offsets]
        hi = [plus(b, o) for o in offsets]
        for i in range(len(ring)):
            j = (i+1) % len(ring)
            face(group, kind, color, lo[i], lo[j], hi[j], hi[i])
        if not round_section:
            face(group, kind, tint(color, .77), *reversed(lo))
            face(group, kind, tint(color, .86), *hi)

    # Existing rail ends at X=176; stairs and door occupy X=-195..-20.
    # The new covered work bay terminates before the gable plane at X=400.
    for x in (189, 376):
        beam('frame', (x, 253, 1), (x, 253, 67), 11, 12, SILL)
        beam('frame', (x, 446, 1), (x, 446, 311), 12, 12)
        beam('frame', (x, 249, 373), (x, 461, 307), 9, 11, BLEACHED)
        beam('frame', (x, 446, 246), (x, 402, 315), 7, 8)
    for y in (253, 446):
        beam('frame', (177, y, 58), (390, y, 58), 11, 15, SILL)
    beam('frame', (178, 446, 303), (390, 446, 303), 12, 14, BLEACHED)
    beam('frame', (179, 246, 375), (389, 246, 375), 11, 12, AGED)
    for i in range(15):
        x = 184+14*i
        beam('deck', (x, 248, 67), (x, 453, 67), 13.2, 4.5, tint(AGED, .85+(i*7 % 9)*.034))
    for z, w in ((101, 4), (155, 7)):
        beam('rail', (376, 365, z), (376, 446, z), w, w, BLEACHED)
        beam('rail', (189, 446, z), (237, 446, z), w, w)
    for x, y in ((376, 365), (237, 446)):
        beam('rail', (x, y, 69), (x, y, 159), 7, 7, AGED)

    # Three hand-lapped sheets. Corrugations, lifted corners and a turned-down
    # drip edge read in silhouette, independent of material resolution.
    for panel in range(3):
        start = 174+panel*72
        col = ((.24, .224, .173), (.269, .245, .173), (.22, .212, .171))[panel]

        def sheet(i, edge):
            x = start+i*3.
            y = (241, 356, 473)[edge] + (panel-1)*.65
            z = 382-(y-241)*.306 + 1.7*math.cos(i*math.pi/2) + panel*.12
            if edge == 2:
                z += 2.6*(i/24)**4*(panel-1)
            return x, y, z

        for i in range(24):
            for j in range(2):
                face('canopy', ZINC, col, sheet(i,j), sheet(i+1,j), sheet(i+1,j+1), sheet(i,j+1))
            a, b = sheet(i,2), sheet(i+1,2)
            face('canopy', ZINC, tint(col,.76), b, a, plus(a,(0,1,-3)), plus(b,(0,1,-3)))

    def line(t):
        return (189+187*t, 447+1.8*math.sin(math.pi*t), 289-4*t-13*4*t*(1-t))

    for i in range(16):
        beam('line', line(i/16), line((i+1)/16), 1.35, 1.35, (.244,.182,.095), CORD, True)
    # A short indigo checked towel and a longer madder wrap. Pinned corners,
    # a drooping fold between the pins and a scalloped free hem, not flat cards.
    for idx, (t0, t1, drop, col) in enumerate((
            (.12,.40,69,(.112,.235,.235)), (.53,.89,97,(.37,.177,.117)))):
        def cloth(s, v):
            p = line(t0+(t1-t0)*s)
            fall = math.sin(math.pi*s)
            return (p[0]+v*(2.8*math.sin(3*s+idx)+1.2*fall),
                    p[1]+1+v*(4+5.1*math.sin(12*s+idx)+2.4*math.sin(19*s-v)),
                    p[2]-4.8*fall-v*(drop+3.1*math.sin(8*s+idx)+3*fall))
        for i in range(12):
            for j in range(14):
                stripe = (idx == 0 and (i in (2,8) or j in (10,12))) or (idx == 1 and j in (11,13))
                pigment = tint(col, 1.48 if stripe else 1.)
                a,b,c,d = i/12,(i+1)/12,j/14,(j+1)/14
                face('laundry', LINEN, pigment, cloth(a,c), cloth(b,c), cloth(b,d), cloth(a,d),
                     tuple((s*(t1-t0)*187, v*drop) for s,v in ((a,c),(b,c),(b,d),(a,d))))
        for t in (t0,t1):
            p = line(t)
            beam('pegs', plus(p,(0,0,-3)), plus(p,(.8,0,4)), 2, 2, BLEACHED)

    # One open slatted produce crate, on the floor and behind the end rail.
    x, y, z = 333, 399, 69.3
    for sx in (-1,1):
        for sy in (-1,1):
            p = (x+sx*27, y+sy*19, z)
            beam('crate', p, plus(p,(0,0,44)), 4, 4, AGED)
    for j in range(3):
        level = z+7+14*j
        for s in (-1,1):
            beam('crate', (x-30,y+s*22,level),(x+30,y+s*22,level),2,9, BLEACHED)
            beam('crate', (x+s*30,y-21,level),(x+s*30,y+21,level),2,9, tint(BLEACHED,.9))
    for j in range(5):
        beam('crate', (x-27,y-16+j*8,z+2), (x+27,y-16+j*8,z+2),7.6,3,AGED)
    return faces


def porch_material(u):
    folder, name = '/Game/RiverNative/PorchDetail', 'M_DryingVeranda_02'
    lib, ed = u.EditorAssetLibrary, u.MaterialEditingLibrary
    path = folder+'/'+name
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    if not m:
        raise RuntimeError('Porch material creation failed')
    m.set_editor_property('two_sided', True)
    def expr(cls, x, y): return ed.create_material_expression(m, cls, x, y)
    vc = expr(u.MaterialExpressionVertexColor,-600,-220)
    uv = expr(u.MaterialExpressionTextureCoordinate,-600,-40)
    mode = expr(u.MaterialExpressionTextureCoordinate,-600,140)
    mode.set_editor_property('coordinate_index',1)
    n = expr(u.MaterialExpressionCustom,-300,0)
    n.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in ('Dye','UV','Kind'):
        pin = u.CustomInput()
        pin.set_editor_property('input_name',name)
        pins.append(pin)
    n.set_editor_property('inputs',pins)
    n.set_editor_property('code','''
float2 p=UV; float k=Kind.x;
float patina=.5+.5*sin(p.x*.14+sin(p.y*.061))*cos(.052*p.y+.35*sin(p.x*.42));
float grain=sin(4.2*p.x+.68*sin(.059*p.y)+.9*patina);
float yarn=sin(p.x*5.)*sin(p.y*4.4);
float3 c=Dye.rgb;
if(k<.5) return lerp(c*.71,c*1.22,patina)*(.94+.06*grain);
if(k<1.5) return lerp(c*1.05,float3(.255,.112,.065),.45*smoothstep(.55,.91,patina));
if(k<2.5) return lerp(c,c*.84+float3(.085,.067,.048),.48*patina)*(.97+.03*yarn);
return c*(.9+.10*grain);''')
    for node, out, pin in ((vc,'','Dye'),(uv,'','UV'),(mode,'','Kind')):
        if not ed.connect_material_expressions(node,out,n,pin):
            raise RuntimeError('Porch material missing pin '+pin)
    rr = expr(u.MaterialExpressionConstant,-300,230)
    rr.set_editor_property('r',.84)
    if not (ed.connect_material_property(n,'',u.MaterialProperty.MP_BASE_COLOR) and
            ed.connect_material_property(rr,'',u.MaterialProperty.MP_ROUGHNESS)):
        raise RuntimeError('Porch material outputs disconnected')
    ed.recompile_material(m)
    if not lib.save_loaded_asset(m,False):
        raise RuntimeError('Porch material was not saved')
    return m


def run():
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != LEVEL:
        raise RuntimeError('Expected the saved native river village')
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    scene = actors.get_all_level_actors()
    def west(a):
        if not isinstance(a,u.StaticMeshActor) or not a.get_actor_label().startswith('RF4_TimberHut'):
            return False
        p, mesh = a.get_actor_location(), a.static_mesh_component.static_mesh
        return mesh and mesh.get_path_name()==HUT and math.hypot(p.x+2600,p.y-900)<30
    huts = [a for a in scene if west(a)]
    if len(huts)!=1:
        raise RuntimeError('Expected exactly one original west TimberHut, found %d' % len(huts))
    hut = huts[0]
    box = hut.static_mesh_component.static_mesh.get_bounding_box()
    actual = (box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z)
    if max(abs(a-b) for a,b in zip(actual,(-437.39,-443.65,-11.80,437.39,603.16,709.50))) > 3:
        raise RuntimeError('Imported hut axes/scale/pivot differ; refusing guessed placement: %s' % (actual,))
    faces = geometry()
    verts, normals, indices, uv0, uv1, colors = [], [], [], [], [], []
    for _, kind, col, corners, tex in faces:
        offset = len(verts)
        normal = unit(cross(minus(corners[1],corners[0]),minus(corners[3],corners[0])))
        verts.extend(u.Vector(*p) for p in corners)
        normals.extend([u.Vector(*normal)]*4)
        uv0.extend(u.Vector2D(*p) for p in tex)
        uv1.extend([u.Vector2D(kind,0)]*4)
        colors.extend([u.LinearColor(*col,1)]*4)
        indices.extend(offset+i for i in (0,2,1,0,3,2))  # UE clockwise front
    mat = porch_material(u)
    if not mat:
        raise RuntimeError('Missing worn porch material')
    old = [a for a in scene if a.actor_has_tag(TAG)]
    host = actors.spawn_actor_from_class(u.StaticMeshActor,hut.get_actor_location(),hut.get_actor_rotation())
    if not host:
        raise RuntimeError('Could not spawn decorative porch host')
    try:
        host.set_actor_scale3d(hut.get_actor_scale3d())
        host.set_actor_enable_collision(False)
        host.set_editor_property('tags',[u.Name(TAG)])
        host.set_folder_path('River Heritage/West Hut')
        sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
        root = sub.k2_gather_subobject_data_for_instance(host)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,
                              new_class=u.ProceduralMeshComponent,blueprint_context=None))
        comp, = host.get_components_by_class(u.ProceduralMeshComponent)
        comp.set_relative_transform(u.Transform(),False,False)
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property('can_ever_affect_navigation',False)
        comp.create_mesh_section_linear_color(0,verts,indices,normals,uv0,uv1,[],[],colors,[],False,False)
        comp.set_material(0,mat)
        if comp.get_num_sections()!=1:
            raise RuntimeError('Porch geometry registration failed')
    except Exception:
        actors.destroy_actor(host)
        raise
    for a in old:
        if not actors.destroy_actor(a):
            raise RuntimeError('Previous porch layer could not be replaced')
    host.set_actor_label('RF_WestHut_DryingVeranda')
    u.log('RF_PORCH_READY west_hut=1 clothes=2 crates=1 sections=1 tris=%d '
          'door_side=local+Y collision=off navigation=off level_save=caller' % (len(indices)//3))


if __name__ == '__main__':
    run()
