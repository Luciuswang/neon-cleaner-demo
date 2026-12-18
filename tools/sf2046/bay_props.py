"""Bay landmarks in metres. Artist interpretations, centered XY, principal facade -Y."""
import bpy
from math import sin, cos, tau, pi
from mathutils import Vector
from random import Random


def make_bay():
    out, mats, verts, faces, ids = {}, [], [], [], []
    rng = Random(2046)

    def paint(label, rgb, metal=0, glow=0):
        m = bpy.data.materials.new("Bay | " + label)
        m.use_nodes = True
        tree = m.node_tree
        p = tree.nodes.get("Principled BSDF")
        color = tuple((v/255)**2.2 for v in bytes.fromhex(rgb))+(1,)
        m.diffuse_color = color
        p.inputs["Base Color"].default_value = color
        p.inputs["Roughness"].default_value = .83-.54*metal
        p.inputs["Metallic"].default_value = metal
        if glow:
            p.inputs["Emission Color"].default_value = color
            p.inputs["Emission Strength"].default_value = glow
        elif metal < .7:
            tex = tree.nodes.new('ShaderNodeTexCoord')
            noise = tree.nodes.new('ShaderNodeTexNoise')
            noise.inputs["Scale"].default_value = .49
            noise.inputs["Detail"].default_value = 6
            ramp = tree.nodes.new('ShaderNodeValToRGB')
            lo, hi = ramp.color_ramp.elements
            lo.position, hi.position = .27, .66
            lo.color, hi.color = tuple(v*.36 for v in color[:3])+(1,), color
            tree.links.new(tex.outputs["Object"], noise.inputs["Vector"])
            tree.links.new(noise.outputs["Fac"], ramp.inputs[0])
            tree.links.new(ramp.outputs[0], p.inputs["Base Color"])
        mats.append(m)
        return len(mats)-1

    stone = paint("Granite", "cabca4")
    pale = paint("Limestone", "f3e9ce")
    roof = paint("Copper oxide", "47746f", .45)
    pane = paint("Bay glass", "274454", .78)
    dark = paint("Recess", "17232a")
    brass = paint("Brass", "edba61", .8)
    iron = paint("Corroded steel", "70483e", .47)
    cliff = paint("Sandstone", "847e71")
    scrub = paint("Salt scrub", "657258")
    lamp = paint("Fresnel", "ffd18b", glow=3)
    dial = paint("Opaline", "ffedc8", glow=.32)

    def poly(points, material):
        n = len(verts)
        verts.extend(points)
        faces.append(tuple(range(n, len(verts))))
        ids.append(material)

    def shell(a, b, m):
        poly(a[::-1], m)
        poly(b, m)
        for k in range(len(a)):
            poly([a[k-1], a[k], b[k], b[k-1]], m)

    def block(x,y,z,w,d,h,m,top=1):
        def ring(t, r):
            return [(x+i*w*r/2,y+j*d*r/2,t) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        shell(ring(z-h/2,1),ring(z+h/2,top),m)

    def beam(a,b,r,m,n=8,tip=1):
        a,b = Vector(a),Vector(b)
        rot = (b-a).to_track_quat("Z","Y").to_matrix()
        circle = [rot @ Vector((r*cos(t*tau/n),r*sin(t*tau/n),0)) for t in range(n)]
        shell([a+v for v in circle],[b+v*tip for v in circle],m)

    def finish(name):
        mesh = bpy.data.meshes.new("Bay | "+name)
        mesh.from_pydata(verts,[],faces)
        for m in mats:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',ids)
        mesh.update()
        out[name] = bpy.data.collections.new("Bay | "+name)
        out[name].objects.link(bpy.data.objects.new(mesh.name, mesh))
        verts.clear()
        faces.clear()
        ids.clear()

    # Alcatraz. Tilted rocky shelves and terraces, a central cellhouse and two skyline markers.
    angles = [i*tau/56 for i in range(56)]
    shore = [1+.09*sin(5*t)+rng.uniform(-.055,.055) for t in angles]
    for z, scale, material in [(-5,1,cliff),(4,.96,cliff),(16,.82,cliff),(33,.60,scrub),(38,.52,scrub)]:
        ring = [(239*cos(t)*k*scale,94*sin(t)*k*scale,
                 z+rng.uniform(-2,2)-abs(cos(t))**6*max(0,z)*.34) for t,k in zip(angles,shore)]
        if z > 0:
            for i in range(len(ring)):
                poly([prev[i-1],prev[i],ring[i]],material)
                poly([prev[i-1],ring[i],ring[i-1]],material)
        prev = ring
    poly(ring,scrub)
    for x,y,w,d,h in [(-6,2,135,45,53),(-126,13,58,28,39),(100,6,47,36,42),
                        (140,-27,42,16,29),(55,-55,36,21,26),(-45,-59,50,17,24)]:
        block(x,y,(h+6)/2,w,d,h-6,stone)
        block(x,y,h,w+1,d+1,.9,cliff)
        for i in range(int(w//4)-1):
            for j in range(3):
                block(x-w/2+4+4*i,y-d/2-.1,h-3-4*j,1.75,.3,2.6,dark)
    for x in (-50,-18,14,46):
        block(x,2,54,7,21,2,pale)
    for i in range(48):
        t = i*tau/48
        x,y = 170*cos(t),58*sin(t)
        if y > 0 or x < -78:
            beam((x,y,14),(x,y,rng.uniform(33,49)),rng.uniform(4,9),scrub,7,.12)
    beam((-49,-32,24),(-49,-32,61),4.4,pale,8,.57)
    for z,r,h,m in [(61,3.7,1,dark),(62,2.1,3,lamp),(65,2.7,.6,dark)]:
        beam((-49,-32,z),(-49,-32,z+h),r,m,12)
    beam((-49,-32,65.6),(-49,-32,68),2.7,dark,12,.03)
    for x in (-1,1):
        for y in (-1,1):
            beam((82+8*x,-11+8*y,30),(82+6*x,-11+6*y,57),.57,iron)
            beam((82+7*x,-11+7*y,39),(82-6*x,-11+6*y,57),.27,iron)
    beam((82,-11,56),(82,-11,69),9,stone,20)
    beam((82,-11,69),(82,-11,71),9.5,iron,20,.1)
    finish("island")

    # Piers, recessed storefronts and individually cut semicircular voussoirs.
    def arch(x,y,z,r,w,d,m,n=14):
        for k in range(n):
            a,b = pi*(k+.012)/n,pi*(k+.988)/n
            def contour(v):
                return [(x+q*cos(t),v,z+q*sin(t)) for q,t in
                        ((r,a),(r+w,a),(r+w,b),(r,b))]
            shell(contour(y+d),contour(y),m)

    block(0,1,9,260,32,18,stone)
    block(0,0,.22,262,38,.44,cliff)
    for z,d,m in [(1,36,cliff),(10,37,pale),(10.55,36,stone),(17.4,36,pale),(18,37,roof)]:
        block(0,0,z,261,d,.42,m)
    block(0,0,19,260,34,2,roof,.84)
    for sign in (-1,1):
        for i in range(15):
            x = sign*(14+8*i)
            block(x,-15.1,5.1,7.85,.35,9.1,dark)
            block(x,-15.35,4,6.8,.2,6.2,pane if i%6 else dial)
            for j in (-2,-1,0,1,2):
                block(x+j*1.17,-15.5,4,.085,.14,6.3,roof)
            block(x,-15.6,4.55,7,.14,.18,brass)
            arch(x,-18,6.1,3.21,.69,2.8,pale)
            for s in (-1,1):
                u = x+s*3.62
                block(u,-16.5,3.3,.81,3,5.9,stone)
                for z in (1,5.95):
                    block(u,-16.6,z,1,3.24,.45,pale)
            block(x,-16.45,9.28,8,2.72,1.4,stone)
            block(x,-16,14,7.92,2,6.6,stone)
            for j in (-1,0,1):
                u = x+2.22*j
                block(u,-17.08,13.96,1.94,.26,4.63,pane)
                block(u,-17.24,14,.09,.12,4.61,roof)
                block(u,-17.25,14.9,2,.12,.14,roof)
                block(u,-17.25,11.61,2.21,.5,.23,pale)
            block(x,-17.46,16.48,7.9,.93,.28,pale)
            block(x,-18.03,8.36,.38,.31,.5,lamp)
    block(0,-10,11,20,16,22,stone)
    block(0,-18.1,7,14,.3,13,dark)
    for x in (-4.4,0,4.4):
        block(x,-18.35,5.5,3.9,.18,9.9,pane)
        arch(x,-19,10,1.95,.4,.65,pale)
        for s in (-1,1):
            block(x+2.17*s,-18.7,5.2,.45,.77,10,pale)
    block(0,-18.16,17.3,16,.35,4.7,pane)
    for i in range(-7,8):
        block(i,-18.45,17.3,.12,.23,4.9,brass)
    block(0,-10,21.9,21,17,.85,pale)
    cy = -8
    block(0,cy,36,12,12,32,stone)
    for z,w,h,m in [(25,13,.5,pale),(39,13,.7,pale),(40,12.7,.3,roof),
                     (51,13,.7,pale),(52,14,.6,roof),(60,13,.8,pale),(61,14,.65,roof)]:
        block(0,cy,z,w,w,h,m)
    block(0,cy,56,9,9,8,dark)
    for s in (-1,1):
        for t in (-1,1):
            block(5.62*s,cy+5.62*t,37,1.04,1.04,27,pale)
            block(5.44*s,cy+5.44*t,56,1.6,1.6,8,pale)
        for j in range(-2,3):
            block(j*1.7,cy+6.03*s,32,1,.18,10,pane)
            block(6.03*s,cy+j*1.7,32,.18,1,10,pane)
            beam((j*1.94,cy+5.51*s,52),(j*1.94,cy+5.51*s,60),.35,pale)
            beam((5.51*s,cy+j*1.94,52),(5.51*s,cy+j*1.94,60),.35,pale)
    for j in range(4):
        def clock(u,v,d):
            a = j*pi/2
            return (u*cos(a)+d*sin(a),cy+u*sin(a)-d*cos(a),45.5+v)
        for d,r,m in [(6.34,4.64,pale),(6.5,4.36,brass),(6.59,4.17,dark),(6.68,3.98,dial)]:
            beam(clock(0,0,d-.34),clock(0,0,d),r,m,48)
        for i in range(60):
            a = i*tau/60
            r = 3.03 if i%5==0 else 3.61
            beam(clock(r*sin(a),r*cos(a),6.74),clock(3.83*sin(a),3.83*cos(a),6.74),
                 .122 if i%5==0 else .041,dark,4)
        for u,v in [(-2,1.23),(2.94,1.73)]:
            beam(clock(0,0,6.84),clock(u,v,6.84),.21,dark,6,.31)
        beam(clock(0,0,6.84),clock(0,0,7),.3,brass)
    block(0,cy,67.5,12.5,12.5,12.5,roof,.09)
    beam((0,cy,73.5),(0,cy,76),.2,brass)
    finish("ferry")
    return out
