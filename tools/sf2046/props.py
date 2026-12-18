"""Instanced street furniture for Hyde Street. All units are metres."""
from math import sin, cos, tau
from mathutils import Vector, Matrix
import bpy


def make_props():
    materials = []
    output = {}

    def mat(name, color, metal=.4, rough=.32, glow=0):
        m = bpy.data.materials.new('Hyde.' + name)
        m.use_nodes = True
        nodes = m.node_tree.nodes
        p = nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value = (*color,1)
        p.inputs['Metallic'].default_value = metal
        p.inputs['Roughness'].default_value = rough
        if glow:
            p.inputs['Emission Color'].default_value = (*color,1)
            p.inputs['Emission Strength'].default_value = glow
        else:
            n = nodes.new('ShaderNodeTexNoise')
            n.inputs['Scale'].default_value = 38
            n.inputs['Detail'].default_value = 4
            r = nodes.new('ShaderNodeMapRange')
            r.inputs['To Min'].default_value = rough*.47
            r.inputs['To Max'].default_value = rough*1.65
            link = m.node_tree.links.new
            link(n.outputs['Fac'],r.inputs[0])
            link(r.outputs[0],p.inputs['Roughness'])
        materials.append(m)
        return len(materials)-1

    black = mat('Black enamel',(.016,.021,.027),.68,.22)
    iron = mat('Graphite',(.054,.069,.078),.83)
    steel = mat('Nickel',(.36,.39,.4),.9,.23)
    gold = mat('Brass',(.62,.32,.075),.82,.23)
    rubber = mat('Tyre',(.012,.013,.015),0,.62)
    wood = mat('Mahogany',(.22,.065,.022),0)
    oak = mat('Oak',(.4,.17,.053),0)
    red = mat('Oxblood',(.39,.021,.014),.18)
    ivory = mat('Cream',(.84,.67,.4),.14)
    glass = mat('Smoked glass',(.029,.085,.107),.55,.1)
    white = mat('Ceramic',(.42,.45,.43))
    blue = mat('Telemetry',(.015,.74,1),glow=4)
    amber = mat('Warning',(1,.19,.013),glow=5)
    warm = mat('Tungsten',(1,.65,.3),glow=6)
    pink = mat('Halo',(1,.014,.32),glow=8)

    verts, faces, ids, smoothing = [],[],[],[]
    X,Y,Z = [Vector(v) for v in Matrix.Identity(3)]
    sides = (-1,1)

    def face(m, indices, smooth=False):
        faces.append(indices)
        ids.append(m)
        smoothing.append(smooth)

    def box(m,x,y,z,a,b,c,rot=0):
        start = len(verts)
        R = Matrix.Rotation(rot,3,'X')
        for k in sides:
            for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                verts.append(Vector((x,y,z))+R@Vector((i*a/2,j*b/2,k*c/2)))
        for f in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            face(m,[start+i for i in f])

    def revolve(m,p,d,profile,n,loop=False,caps=False):
        start = len(verts)
        w = Vector(d).normalized()
        u = w.orthogonal().normalized()
        v = w.cross(u)
        for h,r in profile:
            for i in range(n):
                t = i*tau/n
                verts.append(Vector(p)+h*w+r*(u*cos(t)+v*sin(t)))
        for k in range(len(profile) if loop else len(profile)-1):
            a,b = start+n*k,start+n*((k+1)%len(profile))
            for i in range(n):
                j = (i+1)%n
                face(m,(a+i,a+j,b+j,b+i),True)
        if caps:
            face(m,list(reversed(range(start,start+n))))
            face(m,list(range(len(verts)-n,len(verts))))

    def rod(m,a,b,r,n=12):
        d = Vector(b)-Vector(a)
        revolve(m,a,d,[(0,r),(d.length,r)],n,caps=True)

    def cyl(m,x,y,z,r,h,d=Z,n=20):
        p = Vector((x,y,z))
        rod(m,p-d*h/2,p+d*h/2,r,n)

    def ring(m,x,y,z,r,t,d=Z,n=32):
        revolve(m,(x,y,z),d,[(t*sin(i*tau/10),r+t*cos(i*tau/10)) for i in range(10)],n,True)

    def cable(m,r,*points):
        for a,b in zip(points,points[1:]):
            rod(m,a,b,r,8)

    def finish(key, bevel):
        c = bpy.data.collections.new('Hyde.'+key)
        mesh = bpy.data.meshes.new(c.name)
        mesh.from_pydata(verts,[],faces)
        for m in materials:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',ids)
        mesh.polygons.foreach_set('use_smooth',smoothing)
        mesh.update()
        obj = bpy.data.objects.new(c.name,mesh)
        c.objects.link(obj)
        mod = obj.modifiers.new('Edge highlights','BEVEL')
        mod.width, mod.segments, mod.angle_limit = bevel,2,.82
        mod.use_clamp_overlap = False
        output[key] = c
        for buf in (verts,faces,ids,smoothing):
            buf.clear()

    # Double-ended car, enclosed central saloon and two open platforms.
    box(iron,0,0,.49,1.87,7.54,.29)
    box(wood,0,0,.69,2.21,7.74,.2)
    box(red,0,0,1.12,2.12,3.75,.74)
    box(ivory,0,0,2.59,2.23,7.76,.24)
    box(wood,0,0,2.75,2.45,8,.11)
    box(black,0,0,2.83,2.45,8,.055)
    box(wood,0,0,2.96,1.43,6.86,.23)
    box(iron,0,0,3.12,1.62,7.03,.11)
    for s in sides:
        for i in range(15):
            box(glass,s*.72,(i-7)*.44,2.97,.03,.38,.15)
        for y in (-2.48,-1.54,1.54,2.48):
            cyl(iron,s*.72,y,.285,.285,.16,X,32)
            cyl(steel,s*.811,y,.285,.17,.03,X)
            cyl(black,s*.85,y,.285,.09,.08,X)
        box(wood,s*1.09,0,.48,.27,7.4,.085)
        box(gold,s*1.09,0,1.48,.08,3.8,.063)
        for i in range(7):
            y=(i-3)*.52
            box(glass,s*1.035,y,1.99,.042,.48,.94)
            box(oak,s*1.07,y,2.3,.046,.52,.04)
            box(red,s*1.069,y,1.13,.03,.48,.51)
        for i in range(8):
            box(ivory,s*1.06,(i-3.5)*.52,2,.085,.066,1.05)
        for z in (.85,1.39,2.51,2.69):
            box(gold,s*1.115,0,z,.025,3.8 if z<2 else 7.72,.027)
        box(red,0,s*3.74,1.1,2.13,.12,.75)
        box(ivory,0,s*3.74,1.46,2.17,.16,.086)
        box(black,0,s*3.87,2.58,1.52,.055,.192)
        box(iron,0,s*3.84,.62,2.22,.25,.17)
        for i in range(19):
            box(wood,(i-9)*.107,s*3.81,1.09,.093,.02,.53)
        for r,y,m in [(.193,3.84,black),(.158,3.9,gold),(.129,3.94,warm)]:
            cyl(m,0,s*y,1.17,r,.063,Y)
        for q in sides:
            for y in (1.86,2.76,3.7):
                cyl(gold,q*1.035,s*y,1.644,.029,1.73)
            for i in range(6):
                box(wood if i%2 else oak,q*(.23+.092*i),s*2.8,1.164,.083,1.69,.058)
                box(oak,q*.2,s*2.8,1.26+i*.091,.054,1.69,.08)
            for y in (2.12,3.45):
                box(wood,q*.47,s*y,.965,.39,.087,.37)
            box(wood,q*.58,s*1.86,1.98,.91,.074,1)
            box(glass,q*.58,s*1.91,1.98,.78,.044,.85)
            cyl(amber,q*.86,s*3.84,1.32,.05,.047,Y)
    finish('tram',.009)

    revolve(iron,(0,0,0),Z,[(0,.23),(.13,.23),(.18,.165),(.93,.135),(1.08,.094),(6.58,.058)],16,caps=True)
    for z,r in ((.2,.17),(.86,.15),(1,.122),(5.66,.093),(6.48,.082)):
        cyl(steel,0,0,z,r,.048)
    cable(iron,.062,(0,0,6.54),(-.36,0,6.9),(-1.86,0,7.1))
    rod(steel,(0,0,5.71),(-1.43,0,7.02),.029)
    box(iron,-2.02,0,7.08,.9,.39,.152)
    box(warm,-2.02,0,6.985,.74,.31,.052)
    box(black,0,.135,5.46,.21,.29,.26)
    cyl(glass,0,.294,5.46,.084,.064,Y)
    cyl(blue,.065,.295,5.55,.014,.03,Y)
    finish('light',.012)

    # Inspection gantry with offset processing blades.
    for s in sides:
        x = s*6.08
        box(iron,x,0,.38,1.14,1.42,.76)
        box(black,x,0,3.48,.65,.71,5.6)
        for q in sides:
            box(iron,x,q*.39,3.55,.74,.13,5.71)
            box(steel,x+s*.32,q*.48,3.5,.048,.058,5.48)
            for i in range(7):
                box(amber if i in (1,5) else black,x,q*.462,1.09+i*.135,.55,.03,.061)
            cable(black,.047,(x,q*.48,4.2),(x-s*.18,q*.55,5.41),(x-s*.29,q*.56,6.24),(x-s*1.67,q*.5,6.51))
            for i in range(6):
                u=s*(.53+i*.92)
                box(iron,u,q*.432,6.46,.88,.11,.55)
                box(blue if i<4 else amber,u,q*.499,6.33,.44,.027,.034)
                cyl(steel,u+.31,q*.494,6.61,.03,.025,Y)
            box(black,x-s*.415,q*.27,4.73,.27,.45,.92)
            box(blue,x-s*.554,q*.27,4.73,.021,.14,.62)
    box(black,0,0,6.47,12.94,.82,.81)
    for i in range(9):
        x = -4.69+i*.29
        h = .41+(i*7%5)*.144
        box(iron,x,0,6.81+h/2,.23,.78,h)
        box(steel,x,0,6.82+h,.22,.78,.046)
    for i in (-1,0,1):
        cyl(iron,3.26*i,0,6.08,.32,.118)
        cyl(glass,3.26*i,0,6.032,.24,.064)
        ring(blue,3.26*i,0,6.019,.205,.014)
    finish('gate',.013)

    revolve(black,(0,0,.31),Z,[(-.21,.17),(-.1,.43),(.1,.46),(.22,.24)],8,caps=True)
    cyl(glass,0,0,.095,.164,.19)
    ring(amber,0,0,.037,.164,.015)
    cyl(blue,0,.426,.292,.074,.081,Y)
    for s in sides:
        for q in sides:
            x,y=s*.904,q*.463
            rod(iron,(0,0,.29),(x,y,.34),.087,8)
            ring(iron,x,y,.34,.307,.039)
            ring(blue,x,y,.331,.277,.009)
            cyl(black,x,y,.34,.075,.1)
            for i in range(3):
                t=i*tau/3
                rod(steel,(x,y,.34),(x+.264*cos(t),y+.264*sin(t),.34),.019)
        for i in range(5):
            box(iron,s*(.18+i*.054),-.23,.443,.041,.49,.19-i*.022,-.34)
    finish('drone',.006)

    for s in sides:
        y = s*.81
        ring(rubber,0,y,.34,.258,.082,X,48)
        ring(black,0,y,.34,.192,.028,X,48)
        cyl(iron,0,y,.34,.072,.238,X)
        for q in sides:
            ring(steel,q*.047,y,.34,.122,.016,X)
            cyl(gold,q*.117,y,.34,.036,.021,X)
            for i in range(8):
                t=i*tau/8
                rod(iron,(q*.037,y,.34),(q*.047,y+.187*cos(t),.34+.187*sin(t)),.013)
        rod(iron,(s*.106,-.81,.34),(s*.106,.085,.39),.041)
        rod(iron,(s*.106,-.81,.34),(s*.106,-.26,.72),.027)
        rod(steel,(s*.107,.81,.34),(s*.107,.563,1.046),.026)
        rod(black,(s*.107,.81,.34),(s*.107,.67,.736),.038)
        cable(black,.035,(s*.134,.588,.899),(s*.134,.275,.237),(s*.134,-.225,.237),(s*.134,-.53,.802),(s*.134,.588,.899))
        cable(gold,.009,(s*.123,.798,.34),(s*.15,.482,.582),(s*.16,.471,.94),(s*.28,.49,1.053))
        cyl(iron,s*.164,-.064,.425,.144,.047,X)
        ring(steel,s*.194,-.064,.425,.108,.009,X)
        rod(rubber,(s*.226,.52,1.028),(s*.378,.471,1.005),.027)
        rod(iron,(s*.252,.52,1.028),(s*.335,.56,1.16),.009)
        cyl(black,s*.335,.56,1.16,.056,.023,Y)
        for i in range(8):
            box(steel,s*.159,.163,.351+i*.036,.024,.155,.013)
        for i in range(13):
            a=(i-6)*.088
            box(black,0,s*.81-.36*sin(a),.34+.36*cos(a),.155,.037,.019,a)
    box(black,0,.03,.46,.306,.53,.44)
    revolve(black,(0,.14,.823),Y,[(-.338,.067),(-.2,.148),(.088,.18),(.256,.143),(.319,.073)],24,caps=True)
    cyl(steel,0,.205,1.001,.047,.015)
    box(rubber,0,-.343,.819,.294,.453,.091,.073)
    box(black,0,-.532,.789,.265,.374,.112,-.13)
    box(pink,0,-.727,.804,.172,.025,.026)
    cyl(iron,0,.53,1.026,.019,.533,X)
    cyl(black,0,.706,.876,.131,.177,Y,32)
    cyl(glass,0,.802,.876,.11,.032,Y,32)
    ring(pink,0,.821,.876,.099,.01,Y,48)
    rod(iron,(-.14,-.203,.29),(-.35,-.306,.011),.012)
    finish('bike',.005)
    return output
