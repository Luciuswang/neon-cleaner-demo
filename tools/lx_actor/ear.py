"""Build Linxia's left ear assembly with Blender 5.3 in background mode.
Run blender -b --factory-startup --python-exit-code 1 -P tools/lx_actor/ear.py.
Axes are anatomical +X forward, +Y right and +Z up. One unit = one cm.
"""
import json
from math import cos, sin, tau
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

OUT = Path(__file__).resolve().parents[2] / '.local/lx-actor/ear'
# Right-hand detail of LeftEar.png: pin (1138,670), helix to lobe 158..690.
CM = 6.2 / 532
parts = []
silver = ((.56, .535, .515), .94, .305, 0)
bezel = ((.28, .275, .27), .91, .245, 0)
gun = ((.094, .101, .109), .87, .29, 0)
black = ((.024, .027, .031), .69, .39, 0)
recess = ((.005, .009, .012), .32, .53, 0)
mint = ((.025, .98, .565), .05, .18, 3.4)


def v(x, z, depth):
    return Vector((1138-x, depth, 670-z))*CM


def sections(name, rings, material, bevel=0, closed=False):
    """Connect equal-length sections, cap the ends, then round hard edges."""
    color, metal, rough, glow = material
    bm = bmesh.new()
    loops = [[bm.verts.new(pt) for pt in row] for row in rings]
    for a, b in zip(loops, loops[1:]+loops[:int(closed)]):
        for i in range(len(a)):
            bm.faces.new([a[i-1], a[i], b[i], b[i-1]])
    if not closed:
        bm.faces.new(loops[0][::-1])
        bm.faces.new(loops[-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bevel:
        edges = [e for e in bm.edges if e.calc_face_angle() > .65]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel*CM, segments=3,
                        affect='EDGES', clamp_overlap=True, profile=.54)
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method='BEAUTY')
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges), name
    assert min(f.calc_area() for f in bm.faces)>1e-12, name
    assert bm.calc_volume(signed=True)>1e-9, name
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = e.calc_face_angle()<.60
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    assert not mesh.validate(), name
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color,1)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color,1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if glow:
        p.inputs['Emission Color'].default_value = (*color,1)
        p.inputs['Emission Strength'].default_value = glow
    mesh.materials.append(m)
    parts.append(dict(name=name, color=color, metal=metal, rough=rough, glow=glow,
                      v=[[round(t,7) for t in a.co] for a in mesh.vertices],
                      f=[list(t.vertices) for t in mesh.polygons]))


def spline(keys,n=6):
    keys=[Vector(k) for k in keys]
    out=[]
    for i in range(len(keys)-1):
        a,b,c,d=keys[max(0,i-1)],keys[i],keys[i+1],keys[min(len(keys)-1,i+2)]
        for j in range(n):
            t=j/n
            out.append(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a))))
    return out+[keys[-1]]


def arc():
    # Centreline, half width and signed depth of front surface in detail pixels.
    track=spline([(1141,699,6,-11),(1180,687,9,-12),(1220,666,10,-14),
                  (1254,643,11,-15),(1285,623,12,-16),(1308,597,12,-16),
                  (1329,570,12,-16),(1348,539,11,-15),(1373,493,10,-13),
                  (1391,446,8,-11),(1399,405,4,-9)],8)
    axes=[]
    for i,(x,z,r,y) in enumerate(track):
        dx,dz,*_=track[min(i+1,len(track)-1)]-track[max(0,i-1)]
        axes.append(Vector((-dz,dx)).normalized())

    def strip(name,material,profile,b):
        rings=[]
        for (x,z,r,y),(u,w) in zip(track,axes):
            rings.append([v(x+u*(a*r+o),z+w*(a*r+o),y+d) for a,o,d in profile])
        sections(name,rings,material,b)
    strip('GunmetalRail',gun,[(-1,0,0),(1,0,0),(1,0,16),(-1,0,16)],1.38)
    strip('ShadowSpine',black,[(-1,-4,5),(-.4,0,5),(.65,0,19),(-1,-6,22)],1.14)
    strip('MachinedLip',bezel,[(-1,0,.55),(-1,1.15,-.45),(-1,2.1,.07),(-1,2,2)],.22)
    strip('OuterEdge',bezel,[(1,0,.82),(1,-1,-.2),(1,-1.52,.62),(1,-1,2)],.2)
    # The lens blocks sit in individual gaskets and have short rounded corners.
    for j,(x,z,ang,length) in enumerate([(1285,623,.785,26),(1308,597,.88,25),
                                        (1329,570,.94,26),(1348,539,1.024,31)],1):
        for label,mat,hw,hl,start,end,rounding in [
            ('Socket',recess,9.7,length/2+1.7,-17.8,-11,1.45),
            ('Mint',mint,7.95,length/2,-20.2,-16.6,1.57)]:
            def pt(a,b,d):
                return v(x+a*cos(ang)+b*sin(ang),z-a*sin(ang)+b*cos(ang),d)
            sections(f'{label}_{j:02}',[[pt(a,b,d) for a,b in
                     [(-hl,-hw),(hl,-hw),(hl,hw),(-hl,hw)]] for d in [start,end]],mat,rounding)
    # Crescent bracket leading into the lobe pin.
    keys=spline([(1134,667,1137,697),(1157,662,1161,692),
                 (1180,657,1184,679),(1203,646,1208,665),(1241,623,1246,640)])
    sections('PinBracket',[[v(x,z,-6),v(a,b,-6),v(a,b,11),v(x,z,11)] for x,z,a,b in keys],black,1.54)
    keys=spline([(1391,354,1408,353),(1384,381,1395,379),(1382,397,1402,406),
                 (1378,418,1390,427),(1372,439,1382,447)])
    sections('CuffAnchor',[[v(x,z,0),v(a,b,0),v(a,b,15),v(x,z,15)] for x,z,a,b in keys],black,1.3)


def cuff():
    # An open spring sleeve wraps over the rear rim of the helix.
    loop=spline([(1339,312,-26),(1352,313,-34),(1374,316,-36),
                 (1392,320,-31),(1406,327,-17),(1409,331,1),
                 (1405,334,19),(1394,337,31),(1376,338,34),(1358,336,30)])
    rings=[]
    for i,(x,z,y) in enumerate(loop):
        a=loop[min(i+1,len(loop)-1)]-loop[max(i-1,0)]
        u,w=Vector((-a.z,a.x)).normalized()
        rings.append([v(x+u*r,z+h,y+w*r) for r,h in [(0,0),(0,37),(4,37),(4,0)]])
    sections('SilverCuff',rings,silver,1.45)
    for side,h in enumerate([2,35]):
        rail=[]
        for row in rings:
            p,q,r,s=row
            outer=p.lerp(q,h/37)
            du=(p-s).normalized()*CM
            dh=(q-p).normalized()*CM
            rail.append([outer+du*k+dh*j for k,j in [(-.4,-.54),(.45,-.54),(.45,.54),(-.4,.54)]])
        sections('CuffLip_'+str(side+1),rail,bezel,.21)


def pin():
    def turned(name,mat,profile,through=True,n=56):
        sections(name,[[v(1138+r*cos(tau*j/n),670+r*sin(tau*j/n),d)
                        for j in range(n)] for r,d in profile],mat,closed=through)
    turned('PivotHousing',black,[(19,11),(21,8),(21,-11),(20,-14),(15,-14),(15,11)])
    turned('PivotSilver',silver,[(18,-12),(18,-15),(17.7,-16.1),(16,-18),
           (12,-20.3),(9,-21.1),(8,-20.45),(7.3,-19.6),(7.3,-13)])
    turned('PivotChamfer',bezel,[(8.1,-20),(7.45,-20.6),(6.5,-20),(6,-17),(6,-12),(8,-12)])
    turned('PivotAxle',gun,[(6.52,-18),(6.52,12),(5.9,14)],False)
    turned('PivotHex',recess,[(4.4,-18.2),(4.6,-17.9)],False,6)
    turned('PivotBack',bezel,[(15,10),(14,13),(10,14),(6,14),(6,10)])


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    scene.unit_settings.length_unit='CENTIMETERS'
    arc()
    cuff()
    pin()
    OUT.mkdir(exist_ok=True,parents=True)
    assert len([p for p in parts if p['glow']])==4
    from mathutils.bvhtree import BVHTree
    trees={p['name']:BVHTree.FromPolygons(p['v'],p['f'],all_triangles=True) for p in parts}
    for p in parts:
        tree=trees[p['name']]
        assert all(set(p['f'][a]).intersection(p['f'][b]) for a,b in tree.overlap(tree)),p['name']
    reached={'GunmetalRail'}
    for _ in parts:
        more={name for name,t in trees.items() if name not in reached and any(t.overlap(trees[u]) for u in reached)}
        if not more:
            break
        reached.update(more)
    assert reached==set(trees),set(trees)-reached
    fbx=str(OUT/'ear.fbx')
    bpy.ops.export_scene.fbx(filepath=fbx, object_types={'MESH'}, axis_forward='Y',
        axis_up='Z', apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS',
        use_space_transform=False, bake_anim=False, mesh_smooth_type='EDGE')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    bpy.ops.import_scene.fbx(filepath=fbx, use_custom_normals=True)
    assert len(scene.objects)==len(parts)
    for p in parts:
        obj=scene.objects[p['name']]
        assert len(obj.data.polygons)==len(p['f'])
        assert len(obj.data.vertices)==len(p['v'])
        err=max((obj.matrix_world@a.co-Vector(b)).length for a,b in zip(obj.data.vertices,p['v']))
        assert err<.0001,(obj.name,err)
    allpts=[pt for p in parts for pt in p['v']]
    print('Ear bounds cm:',[(min(col),max(col)) for col in zip(*allpts)])
    print('Parts',len(parts),'triangles',sum(len(p['f']) for p in parts))
    (OUT/'ear.json').write_text(json.dumps(parts,separators=(',',':')),encoding='ascii')


if __name__=='__main__':
    build()
