"""upper_gallery.py - native additive upper gallery (west ochre house) + open lane gate.
UE 5.8 editor script: child('upper_gallery.py'). plan() is pure/offline; run() needs unreal.
"""
import math

MAP = '/Game/RiverNative/L_RiverVillage'
TAG = 'NC_UpperGallery_Decor_v1'
LABEL = 'UpperGallery_WestHouse_Native'
ROOF_LABEL = 'Roof_0_Ridge'
REQUIRE_ROOF = True
_H = '/Game/RiverNative/Heritage/Materials/M_Heritage_%s_01'
MATS = {'Ochre': _H % 'Ochre', 'Lime': _H % 'Lime', 'Jade': _H % 'Jade', 'Clay': _H % 'Clay',
        'Fired': _H % 'Fired',
        'Timber': '/Game/RiverNative/Hero/TimberHut/TimberHut/Materials/TimberDark'}
HX, HY, HALF = -1700.0, -2300.0, 350.0            # house centre / half width
XF, XA, XB, XR = -1380.0, -1430.0, -1505.0, -1840.0  # front, arcade rear, back wall, room rear
GW, DECK, SOFFIT, SPRING = 250.0, 600.0, 825.0, 750.0
PIER, BAY, NBAY = 44.0, 108.0, 3
GX, GY, GZ, G_HALF, G_SPRING, G_RISE, G_TOP = 1450.0, -3900.0, 0.0, 145.0, 270.0, 60.0, 360.0


def _p(ax, a, b, c):
    return (c, a, b) if ax == 'x' else (a, c, b) if ax == 'y' else (a, b, c)


def _face(S, m, pts, n):
    """Convex polygon; winding forced clockwise seen from outside (UE front face)."""
    v, t, ns, uv = S.setdefault(m, ([], [], [], []))
    a, b, c = pts[0], pts[1], pts[2]
    e, f = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
    cr = (e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0])
    if cr[0] * n[0] + cr[1] * n[1] + cr[2] * n[2] > 0.0:
        pts = pts[::-1]
    i0 = len(v)
    for q in pts:
        v.append(tuple(float(k) for k in q))
        ns.append(n)
        uv.append(((q[1] if abs(n[0]) > 0.5 else q[0]) * 0.01,
                   (q[1] if abs(n[2]) > 0.5 else q[2]) * 0.01))
    for k in range(1, len(pts) - 1):
        t.extend((i0, i0 + k, i0 + k + 1))


def _prism(S, m, prof, ax, c0, c1, skip=()):
    """Extrude convex 2D profile along ax from c0 to c1. skip: edge indices, 'lo', 'hi'."""
    n = len(prof)
    ca, cb = sum(q[0] for q in prof) / n, sum(q[1] for q in prof) / n
    for i in range(n):
        if i in skip:
            continue
        (a0, b0), (a1, b1) = prof[i], prof[(i + 1) % n]
        na, nb = b1 - b0, a0 - a1
        ln = math.hypot(na, nb)
        if (0.5 * (a0 + a1) - ca) * na + (0.5 * (b0 + b1) - cb) * nb < 0.0:
            na, nb = -na, -nb
        _face(S, m, [_p(ax, a0, b0, c0), _p(ax, a1, b1, c0), _p(ax, a1, b1, c1),
                     _p(ax, a0, b0, c1)], _p(ax, na / ln, nb / ln, 0.0))
    for key, c, s in (('lo', c0, -1.0), ('hi', c1, 1.0)):
        if key not in skip:
            _face(S, m, [_p(ax, a, b, c) for a, b in prof], _p(ax, 0.0, 0.0, s))


def _box(S, m, x0, x1, y0, y1, z0, z1, skip=()):
    _prism(S, m, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'z', z0, z1, skip)


def _arch(S, ax, c0, c1, ctr, zc, r, a0, top, n=10):
    """Real curved arch header: ochre spandrel faces + lime intrados, open hole below."""
    for i in range(n):
        t0 = a0 + (math.pi - 2.0 * a0) * i / n
        t1 = a0 + (math.pi - 2.0 * a0) * (i + 1) / n
        q = [(ctr + r * math.cos(t0), zc + r * math.sin(t0)),
             (ctr + r * math.cos(t1), zc + r * math.sin(t1)),
             (ctr + r * math.cos(t1), top), (ctr + r * math.cos(t0), top)]
        _prism(S, 'Ochre', q, ax, c0, c1, (0, 1, 2, 3))
        _prism(S, 'Lime', q, ax, c0, c1, (1, 2, 3, 'lo', 'hi'))


def _gallery(S):
    y0, y1 = HY - GW, HY + GW
    # solid skirt buried in both roof slopes (roof z at |dy|=250 is ~409), lime deck band
    _box(S, 'Ochre', XR, XF, y0, y1, 380.0, 598.0, ('lo', 'hi'))
    _box(S, 'Lime', XR - 8, XF + 8, y0 - 8, y1 + 8, 584.0, DECK)
    for s in (-1.0, 1.0):  # stepped apron riding down the slope at each end
        a, b = sorted((HY + s * 240.0, HY + s * 282.0))
        _box(S, 'Ochre', XR + 40, XF, a, b, 365.0, 470.0, ('lo',))
        a, b = sorted((HY + s * 240.0, HY + s * 266.0))
        _box(S, 'Lime', XR + 90, XF - 30, a, b, 470.0, 528.0, ('lo',))
    # room body; its +X face is the recessed back wall (125 cm behind the arcade front)
    _box(S, 'Ochre', XR, XB, y0, y1, DECK, SOFFIT, ('lo', 'hi'))
    for k in range(NBAY + 1):  # free-standing piers with shaped plinth and capital
        a = y0 + k * (PIER + BAY)
        _box(S, 'Ochre', XA, XF, a, a + PIER, DECK, SOFFIT, ('lo', 'hi'))
        _box(S, 'Lime', XA - 6, XF + 6, a - 6, a + PIER + 6, DECK, 622.0, ('lo',))
        _box(S, 'Lime', XA - 5, XF + 5, a - 5, a + PIER + 5, SPRING - 12, SPRING)
    for k in range(NBAY):
        a = y0 + PIER + k * (PIER + BAY)
        yc = a + BAY * 0.5
        _arch(S, 'x', XA, XF, yc, SPRING, BAY * 0.5, 0.0, SOFFIT)
        zs = DECK if k == 1 else 682.0  # centre shuttered door, side shuttered windows
        _box(S, 'Lime', XB, XB + 3, yc - 46, yc + 46, zs, 800.0, ('lo', 3))
        _box(S, 'Jade', XB, XB + 6, yc - 38, yc + 38, zs, 792.0, ('lo', 3))
        for z0, z1 in ((610.0, 618.0), (688.0, 697.0)):  # modest balustrade rails
            _box(S, 'Timber', XF - 32, XF - 20, a, a + BAY, z0, z1)
        for j in range(4):
            yb = a + BAY * (j + 1) / 5.0
            _box(S, 'Timber', XF - 29, XF - 23, yb - 3, yb + 3, 618.0, 688.0, ('lo', 'hi'))
    # lime cornice / gallery soffit, then short broken-ridge clay roof (ridge along Y)
    _box(S, 'Lime', XR - 10, XF + 10, y0 - 8, y1 + 8, SOFFIT, 837.0)
    xm = 0.5 * (XR + XF)
    for ya, yb, rz in ((HY - 272.0, HY + 96.0, 870.0), (HY + 96.0, HY + 272.0, 856.0)):
        _prism(S, 'Clay', [(XR - 22, 835.0), (XF + 22, 835.0), (XF + 22, 843.0), (xm, rz),
                           (XR - 22, 843.0)], 'y', ya, yb)
        _prism(S, 'Fired', [(xm - 13, rz - 5), (xm + 13, rz - 5), (xm, rz + 4)], 'y',
               ya + 4, yb - 4)
    # compact unequal lean-to accent on the -Y flank, set back from the arcade
    _prism(S, 'Ochre', [(HY - 305, 356.0), (HY - 240, 356.0), (HY - 240, 735.0),
                        (HY - 305, 699.0)], 'x', -1760.0, -1480.0, (0,))
    _prism(S, 'Clay', [(HY - 322, 690.0), (HY - 322, 700.0), (HY - 246, 742.0),
                       (HY - 246, 732.0)], 'x', -1772.0, -1468.0)
    _box(S, 'Jade', -1480.0, -1475.0, HY - 296, HY - 262, 610.0, 680.0, (3,))


def _gate(S):
    ya, yb = GY - 40.0, GY + 40.0
    r = (G_HALF ** 2 + G_RISE ** 2) / (2.0 * G_RISE)
    zc = GZ + G_SPRING + G_RISE - r
    for xa in (GX - G_HALF - 70.0, GX + G_HALF):  # short side piers, lane stays open
        _box(S, 'Ochre', xa, xa + 70.0, ya, yb, GZ - 30.0, GZ + G_TOP, ('lo', 'hi'))
        _box(S, 'Lime', xa - 8, xa + 78.0, ya - 8, yb + 8, GZ - 30.0, GZ + 34.0, ('lo',))
        _box(S, 'Lime', xa - 5, xa + 75.0, ya - 5, yb + 5, GZ + G_SPRING - 14, GZ + G_SPRING)
    _arch(S, 'y', ya, yb, GX, zc, r, math.atan2(GZ + G_SPRING - zc, G_HALF), GZ + G_TOP, 12)
    _prism(S, 'Clay', [(GY - 55, GZ + G_TOP), (GY + 55, GZ + G_TOP), (GY + 55, GZ + G_TOP + 8),
                       (GY, GZ + G_TOP + 36), (GY - 55, GZ + G_TOP + 8)], 'x',
           GX - G_HALF - 85.0, GX + G_HALF + 85.0)


def plan():
    """Deterministic plain geometry (UE cm, world space) batched by material."""
    S = {}
    _gallery(S)
    n_gallery = {m: len(d[0]) for m, d in S.items()}
    _gate(S)
    secs = [{'material': m, 'verts': d[0], 'tris': d[1], 'normals': d[2], 'uvs': d[3],
             'gallery_vert_count': n_gallery.get(m, 0)} for m, d in S.items()]
    meta = {'map': MAP, 'tag': TAG,
            'house_footprint': (HX - HALF, HX + HALF, HY - HALF, HY + HALF),
            'gallery_min_z': 340.0, 'deck_z': DECK, 'soffit_z': SOFFIT, 'top_z_range': (840.0, 875.0),
            'arcade_openings_y': [(HY - GW + PIER + k * (PIER + BAY),
                                   HY - GW + PIER + k * (PIER + BAY) + BAY) for k in range(NBAY)],
            'arcade_recess_cm': XF - XB, 'gate_min_x': 1050.0, 'free_x': (-950.0, 950.0),
            'gate_clear_box': (GX - G_HALF, GX + G_HALF, GZ, GZ + G_SPRING),
            'gate_required_clear': (270.0, 265.0), 'gate_y': GY,
            'tri_count': sum(len(s['tris']) // 3 for s in secs),
            'vert_count': sum(len(s['verts']) for s in secs)}
    return {'sections': secs, 'meta': meta}


def run():
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if world is None or world.get_outermost().get_name() != MAP:
        raise RuntimeError('upper_gallery: editor world is not exactly %s' % MAP)
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    actors = list(eas.get_all_level_actors())
    if REQUIRE_ROOF and not any(a.get_actor_label() == ROOF_LABEL for a in actors):
        raise RuntimeError('upper_gallery: %s not found; refusing orphan decor' % ROOF_LABEL)
    old = [a for a in actors if any(str(t) == TAG for t in a.tags)]
    mats = {k: u.EditorAssetLibrary.load_asset(p) for k, p in MATS.items()}
    if mats['Timber'] is None:
        mats['Timber'] = mats['Fired']
    missing = [k for k, m in mats.items() if m is None]
    if missing:
        raise RuntimeError('upper_gallery: missing materials %s' % missing)
    data = plan()
    host = eas.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    if host is None:
        raise RuntimeError('upper_gallery: host spawn failed')
    try:
        host.set_actor_enable_collision(False)
        host.set_actor_label(LABEL)
        host.set_editor_property('tags', [u.Name(TAG)])
        sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
        root = sub.k2_gather_subobject_data_for_instance(host)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=root, new_class=u.ProceduralMeshComponent, blueprint_context=None))
        comp = host.get_components_by_class(u.ProceduralMeshComponent)[0]
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property('generate_overlap_events', False)
        comp.set_editor_property('can_ever_affect_navigation', False)
        for i, s in enumerate(data['sections']):
            comp.create_mesh_section_linear_color(
                i, [u.Vector(*p) for p in s['verts']], list(s['tris']),
                [u.Vector(*n) for n in s['normals']], [u.Vector2D(*t) for t in s['uvs']],
                [], [], [], [], [], False, False)
            comp.set_material(i, mats[s['material']])
        if comp.get_num_sections() != len(data['sections']):
            raise RuntimeError('upper_gallery: section count mismatch')
    except Exception:
        eas.destroy_actor(host)
        raise
    removed = 0
    for a in old:  # only our exact tagged previous decor, after the replacement validated
        if a != host:
            if not eas.destroy_actor(a):
                eas.destroy_actor(host)
                raise RuntimeError('upper_gallery: previous tagged decor could not be replaced')
            removed += 1
    m = data['meta']
    u.log('upper_gallery: host=%s sections=%d verts=%d tris=%d removed_old=%d (unsaved)' % (
        host.get_actor_label(), len(data['sections']), m['vert_count'], m['tri_count'], removed))
    return host


if __name__ == '__main__':
    run()
