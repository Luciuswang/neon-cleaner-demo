"""The floating silicon colony. Instance at sea level facing -Y."""
from math import cos, sin, tau
from random import Random
import bpy
from mathutils import Vector, Matrix


def make_ark():
    rng = Random(117)
    rand, pick = rng.uniform, rng.choice
    collection = bpy.data.collections.new('SF2046.Ark')
    mats = []

    def metal(name, color, rough, glow=0, opacity=1):
        m = bpy.data.materials.new('Ark.'+name)
        m.use_nodes = True
        nodes, links = m.node_tree.nodes, m.node_tree.links
        p = nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value = (*color,1)
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = .76
        if glow:
            p.inputs['Emission Color'].default_value = (*color,1)
            p.inputs['Emission Strength'].default_value = glow
            p.inputs['Alpha'].default_value = opacity
        mats.append(m)
        return len(mats)-1

    deep = metal('Hollow',(.008,.011,.015),.46)
    dark = metal('Silicon',(.026,.032,.043),.23)
    slate = metal('Basalt',(.055,.063,.078),.32)
    edge = metal('Iridium',(.16,.178,.19),.21)
    gold = metal('Copper',(.34,.161,.052),.29)
    ember = metal('Windows',(1,.342,.069),.4,3.8)
    beam = metal('Column',(1,.456,.163),.3,14)
    haze = metal('Vapor',(1,.41,.135),.3,2.2,.068)
    v,f,ids = [],[],[]
    origin, R = Vector(),Matrix.Identity(3)

    def face(m,indices):
        f.append(indices)
        ids.append(m)

    def plate(m,x,y,z,w,d,h,cut=.1,rim=None):
        # Asymmetric sheared ends and a clipped trailing corner.
        i = len(v)
        for t in [-.5,.5]:
            for a,b in [(-.5,-.08),(-.5+cut,-.5),(.39,-.5),(.5,-.29),(.5-cut,.5),(-.43,.5)]:
                v.append(origin+R@Vector((x+a*w,y+b*d,z+t*h)))
        face(m,list(range(i+6,i+12)))
        face(deep,list(range(i+5,i-1,-1)))
        for j in range(6):
            a,b=i+j,i+(j+1)%6
            face(rim if rim is not None else m,[a,b,b+6,a+6])

    def block(m,x,y,z,w,d,h):
        i = len(v)
        for k in (-1,1):
            for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                v.append(origin+R@Vector((x+a*w*.5,y+b*d*.5,z+k*h*.5)))
        for q in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            face(m,[i+j for j in q])

    def frame(p,tilt,sweep=0,roll=0):
        nonlocal origin,R
        origin = Vector(p)
        R = Matrix.Rotation(tilt,3,'Y')@Matrix.Rotation(sweep,3,'Z')@Matrix.Rotation(roll,3,'X')

    def wing(p,w,d,h,slope,sweep,roll,small=False):
        frame(p,slope,sweep,roll)
        plate(dark,0,0,0,w*.9,d*.9,h*.61,.23,deep)
        plate(slate,0,0,h*.33,w,d,h*.13,.19,dark)
        plate(dark,w*.038,0,-h*.34,w*.81,d*.93,h*.11,.14)
        # Fitted armour over vent channels, along three tapering decks.
        for j in range(3):
            n = 3 if small else 9
            for k in range(n):
                t=(k+.5)/n-.5
                x,y=t*w*.94,(j-1)*d*.284
                z=h*(.41+rand(.02,.095)-abs(t)*.09)
                plate(pick((dark,slate,slate,dark)),x,y,z,w*.919/n,d*.267,h*.129,.14,deep)
                if not small:
                    block(pick((dark,dark,edge,gold)),x,y-d*.076,z+h*.067,
                          w*rand(.024,.092),1,.55)
        for j in range(7 if small else 32):
            x,y=rand(-.4,.396)*w,-d*rand(.41,.5)
            z=rand(-.27,.25)*h
            b=rand(.008,.062)*w
            block(pick((deep,slate,dark)),x,y,z,b,.09*d,h*rand(.08,.36))
            if j%2==0:
                block(pick((ember,ember,gold)),x,y-.047*d,z,b*.185,.006*d,max(.32,h*.011))
        for side in (-1,1):
            plate(slate,w*.425*side,0,h*.412,w*.265,d*.52,h*.068,.22,edge)
            plate(dark,w*.463*side,-.06*d,h*.39,w*.26,d*.18,h*.046,.2)
        if small:
            return
        for j in range(22):
            x,y=rand(-.43,.35)*w,rand(-.4,.4)*d
            plate(pick((dark,deep)),x,y,-h*.46,w*rand(.058,.25),d*.16,h*rand(.12,.29))
        for j in range(50):
            x,y=rand(-.36,.33)*w,rand(-.45,.16)*d
            drop=h*rand(.27,1.02)*(1-abs(x/w))
            b=rand(1.3,6)
            block(deep,x,y,-h*.33-drop/2,b,b,drop)
            if j%4==0:
                block(ember,x,y,-h*.33-drop,b*.76,b*.76,.95)

    frame((0,0,320),0)
    plate(deep,-20,0,0,468,267,69,.21)
    # Densely packed hanging towers, with empty space around the emitter.
    for i in range(176):
        a = rand(0,tau)
        r = rand(.11,1)
        x,y = 196*r*cos(a),114*r*sin(a)
        b = rand(2,18)
        length = (1.05-r*.61)*rand(30,160)
        block(pick((deep,dark,slate)),x,y,-length/2,b,b*.79,length)
        if i%2:
            block(dark,x,y,-length,b*.2,b*.2,rand(14,55))
        for j in range(rng.randrange(4)):
            block(ember,x,y-b*.401,-length*rand(.38,.97),b*.3,.38,.82)

    for j in range(110):
        x = rand(-165,165)
        y = rand(-145,-127)
        z = rand(-43,27)
        block(pick((slate,deep,dark)),x,y,z,rand(8,44),rand(5,25),rand(4,25))
        if j%4==0:
            block(ember,x,y-13,z,rand(1,5),.5,.7)
    wing((-248,24,326),562,209,38,.073,-.15,.075)
    wing((-186,-56,347),503,154,31,.11,.12,-.2)
    wing((224,75,337),592,208,49,-.066,.15,-.13)
    wing((18,-31,370),467,212,69,.225,-.16,.11)
    wing((123,5,399),698,264,51,.271,.09,.118)
    for x,y,z,length,slope in [(-504,23,459,67,-1.12),(-416,-65,492,90,-1.34),
                               (-337,28,457,73,-.93),(-269,4,477,33,-1.06),
                               (182,39,521,57,1.27),(238,-18,528,109,1.29),
                               (331,25,457,97,.87),(387,72,509,40,-1.02),
                               (431,-45,469,101,-1.05),(514,6,431,88,-.43)]:
        wing((x,y,z),length,length*.41,length*.17,slope,rand(-.21,.21),-.21,True)

    def shaft(m,z1,z2,r1,r2):
        i=len(v)
        for z,r in [(z1,r1),(z2,r2)]:
            for j in range(10):
                v.append(Vector((r*cos(j*tau/10),r*sin(j*tau/10),z)))
        for j in range(10):
            a,b=i+j,i+(j+1)%10
            face(m,[a,b,b+10,a+10])
    shaft(beam,0,301,1.15,.89)
    shaft(haze,0,285,5,2)
    shaft(beam,.1,4,12,1)
    shaft(haze,0,7,28,1)

    mesh = bpy.data.meshes.new('Ark.Hull')
    mesh.from_pydata(v,[],f)
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',ids)
    mesh.update()
    obj = bpy.data.objects.new(mesh.name,mesh)
    collection.objects.link(obj)
    return collection
