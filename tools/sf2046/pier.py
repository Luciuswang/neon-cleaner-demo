"""Instanced pier shed. Quay at Z0, sign faces -Y, +Y runs out to sea."""
import bpy
from mathutils import Vector
from math import sin,cos,tau
from random import Random


def _finish(name,rgb,metal=.0,rough=.6,light=0):
    mat=bpy.data.materials.new("Pier | "+name)
    c=tuple((v/255)**2.2 for v in bytes.fromhex(rgb))+(1.,)
    mat.diffuse_color=c
    mat.use_nodes=True
    tree=mat.node_tree
    bs=tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=c
    bs.inputs["Metallic"].default_value=metal
    bs.inputs["Roughness"].default_value=rough
    if light:
        bs.inputs["Emission Color"].default_value=c
        bs.inputs["Emission Strength"].default_value=light
    elif name!="glass":
        def node(kind,x,y):
            n=tree.nodes.new("ShaderNode"+kind)
            n.location=(x,y)
            return n
        coords=node("TexCoord",-1170,100)
        stretch=node("VectorMath",-965,100)
        stretch.operation="MULTIPLY"
        stretch.inputs[1].default_value=(2.7,2.7,.63)
        noise=node("TexNoise",-750,130)
        noise.inputs["Scale"].default_value=1.27
        noise.inputs["Detail"].default_value=6.
        noise.inputs["Roughness"].default_value=.69
        ramp=node("ValToRGB",-490,330)
        for e,k,p in zip(ramp.color_ramp.elements,(.32,1.19),(.27,.67)):
            e.position=p
            e.color=tuple(v*k for v in c[:3])+(1.,)
        if metal>.42:
            ramp.color_ramp.elements[0].color=(.17,.043,.014,1)
        bump=node("Bump",-380,-75)
        bump.inputs["Distance"].default_value=.049
        bump.inputs["Strength"].default_value=.38
        for a,i,b,j in [(coords,"Object",stretch,0),(stretch,0,noise,"Vector"),(noise,0,ramp,0),
                        (noise,0,bump,"Height"),(bump,0,bs,"Normal"),(ramp,0,bs,"Base Color")]:
            tree.links.new(a.outputs[i],b.inputs[j])
    return mat


def make_pier():
    group=bpy.data.collections.new("2046 | Pier transit shed")
    group.use_fake_user=True
    rng=Random(1915)
    mats={k:_finish(k,*args) for k,args in {
        "concrete":("948b79",),"lime":("d6c5a4",),"brick":("8d5442",),
        "roof":("4e676a",.56,.39),"rust":("864b32",.67,.54),
        "steel":("363c3d",.71,.38),"tin":("8a8f8c",.65,.32),
        "rubber":("202425",),"gate":("426465",.4,.44),"hazard":("dda446",.14),
        "glass":("345061",.57,.13),"amber":("ffb76d",.23,.23,1.9),
        "dim":("ce854c",.21,.32,.66),"cyan":("52f6fa",.1,.2,4.),
        "sign":("ffe5b9",.14,.3,.81),"red":("ff5528",.16,.3,5.)}.items()}
    verts,faces,ids=[],[],[]
    cube=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    def poly(p,f,m):
        offset=len(verts)
        verts.extend(p)
        faces.extend(tuple(offset+k for k in face) for face in f)
        ids.extend([m]*len(f))
    def box(x,y,z,w,d,h,m,R=None):
        o=Vector((x,y,z))
        p=[]
        for c in (-1,1):
            for a,b in ((-1,-1),(1,-1),(1,1),(-1,1)):
                v=Vector((a*w/2,b*d/2,c*h/2))
                p.append(o+(R@v if R else v))
        poly(p,cube,m)
    def beam(a,b,w,m,h=None):
        a,b=Vector(a),Vector(b)
        box(*((a+b)/2),w,h or w,(a-b).length,m,(b-a).to_track_quat("Z","Y").to_matrix())
    def pipe(a,b,r,m,n=10):
        q=(Vector(b)-Vector(a)).to_track_quat("Z","Y").to_matrix()
        ring=[q@Vector((r*cos(tau*i/n),r*sin(tau*i/n),0)) for i in range(n)]
        poly([Vector(o)+v for o in (a,b) for v in ring],
             [tuple(reversed(range(n))),tuple(range(n,2*n))]+
             [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],m)
    def panes(x,y,z,cols,rows,pitch,rise,side=0):
        def local(u,depth,h,w,d,t,m):
            if side:
                box(x+depth*side,y+u,z+h,d,w,t,m)
            else:
                box(x+u,y-depth,z+h,w,d,t,m)
        width=cols*pitch
        height=rows*rise
        local(0,0,0,width+.17,.11,height+.17,"steel")
        for i in range(cols):
            lit=rng.random()
            for j in range(rows):
                m=("amber" if j else "dim") if lit>.52 else ("dim" if lit>.26 else "glass")
                local((i-(cols-1)/2)*pitch,.066,(j-(rows-1)/2)*rise,pitch-.073,.04,rise-.069,m)
        for s in (-1,1):
            local(0,.08,s*(height/2+.102),width+.31,.26,.14,"concrete")
    # Dock edge, piles and modular tidal barriers.
    box(0,30,-.46,50,60,.92,"concrete")
    for x in range(-23,24,5):
        for y in (1.3,16,32,48,58.6):
            pipe((x,y,-7),(x,y,-.81),.54,"concrete")
            pipe((x,y,-1.88),(x,y,-1.36),.601,"steel")
    for d in (-1,1):
        for j in range(12):
            y=2.5+j*5
            box(d*24.37,y,.52,1.23,4.96,1.05,"concrete")
            box(d*24.37,y,1.17,1.14,4.85,.26,"steel")
            box(d*24.45,y,1.59,.31,4.85,.68,"gate")
            box(d*24.45,y,1.97,.39,4.89,.08,"tin")
            box(d*24.54,y-2.24,1.24,.89,.37,2.56,"steel")
            box(d*24.54,y-2.24,2.56,.78,.31,.12,"hazard")
            box(d*24.85,y,-.43,.295,.78,2.67,"rubber")
            if j%3==0:
                box(d*24.62,y,1.75,.061,2.93,.047,"cyan")
            for k in range(3):
                box(d*23.74,y-2.22,.36+k*.275,.085,.36,.14,"hazard")
        for j in range(7):
            y=2.3+9*j
            pipe((22.86*d,y,0),(22.86*d,y,.64),.185,"steel")
            pipe((22.86*d,y,.57),(22.86*d,y,.71),.282,"hazard")
    # Shed envelope and five north-light roof bays.
    box(0,31,4.18,41.6,54,8.36,"brick")
    for j in range(5):
        a=4+10.8*j
        b=a+10.8
        tri=[(x,y,h) for x in (-20.8,20.8) for y,h in [(a,8.35),(a,11.46),(b,8.35)]]
        poly(tri,[(0,1,2),(5,4,3),(0,3,4,1),(1,4,5,2),(0,2,5,3)],"concrete")
        poly([(x,y,h+dz) for dz in (0,.15) for x,y,h in
              [(-21.1,a,11.46),(21.1,a,11.46),(21.1,b,8.35),(-21.1,b,8.35)]],cube,"roof")
        for x in range(-20,21):
            beam((x,a,11.66),(x,b,8.55),.064,"tin")
        for u in range(-2,3):
            panes(u*8.17,a-.045,9.81,9,2,.86,1.07)
        for d in (-1,1):
            x=20.94*d
            for k in range(8):
                y=a+k*1.35
                h=11.46-k*3.11/8
                beam((x,y,h),(x,y,8.29),.13,"rust")
                beam((x,y,h),(x,y+1.35,8.29),.10,"steel")
            beam((x,a,8.29),(x,b,8.29),.21,"rust")
            pipe((x,a,0),(x,a,8.41),.113,"tin")
            for k in (-1,1):
                y=a+5.4+k*2.61
                panes(d*20.84,y,5.75,5,3,.887,1.04,d)
                box(d*20.94,y-2.43,4.18,.3,.29,8.36,"lime")
                for p in range(8):
                    box(d*20.813,y,1.86+.24*p,.064,4.81,.055,"rust")
            for k in (1,2):
                pipe((16.74*d,a+1.6*k,10.7),(16.74*d,a+1.6*k,12.15),.26,"tin")
                pipe((16.74*d,a+1.6*k,12.12),(16.74*d,a+1.6*k,12.27),.37,"steel")
    # Riveted waterfront frontage with glazed upper hall.
    for d in (-1,1):
        for k in range(3):
            x=d*(8.91+4.64*k)
            box(x,3.93,4.05,4.61,.21,8.10,"concrete")
            panes(x,3.735,5.44,5,3,.765,.96)
            box(x,3.738,1.81,3.88,.22,3.37,"steel")
            box(x,3.593,1.70,3.61,.096,3.23,"gate")
            for h in range(14):
                box(x,3.513,.16+.224*h,3.58,.058,.033,"tin")
            box(x,3.53,3.53,4.04,.52,.135,"rust")
            for side in (-1,1):
                box(x+2.21*side,3.55,4.17,.28,.66,8.34,"lime")
            for side in (-1,1):
                beam((x+side*1.65,3.29,4.13),(x+side*1.65,2,3.57),.078,"steel")
        box(13.74*d,2.78,3.53,13.95,1.94,.122,"roof")
        box(13.74*d,1.83,3.46,14,.094,.19,"steel")
        box(13.74*d,3.36,7.88,14.04,.45,.39,"lime")
        for k in range(11):
            x=d*(6.87+1.25*k)
            beam((x,3.04,7.44),(x+1.25*d,3.04,8.53),.094,"rust")
            beam((x,3.04,8.53),(x,3.04,7.44),.091,"steel")
            box(x,2.968,7.51,.19,.055,.23,"tin")
        for h in (7.44,8.53):
            box(13.75*d,3.04,h,13.92,.24,.138,"rust")
    # Central vehicle portal, raised coaming, collision bollards and fins.
    box(0,3.88,3.87,12.6,.25,7.74,"rubber")
    for d in (-1,1):
        box(d*2.94,3.67,3.48,5.78,.23,6.96,"gate")
        for j in range(16):
            box(d*(.27+j*.36),3.52,3.46,.091,.093,6.84,"steel")
        for z in (.28,3.71,6.73):
            box(d*2.94,3.43,z,5.8,.138,.19,"tin")
        beam((d*.17,3.37,.36),(d*5.71,3.37,3.63),.152,"steel")
        panes(d*2.94,3.29,5.49,7,2,.737,.79)
        box(6.21*d,2.76,5.94,.85,2.53,11.88,"lime")
        box(6.21*d,1.42,5.94,.42,.17,11.89,"rust")
        box(6.21*d,1.31,3.52,.059,.061,5.69,"cyan")
        box(6.21*d,2.76,11.96,1.08,2.82,.33,"steel")
        for y in (.61,2.18):
            pipe((5.33*d,y,.03),(5.33*d,y,1.28),.155,"hazard")
            for z in (.29,.69,1.1):
                pipe((5.33*d,y,z),(5.33*d,y,z+.11),.163,"rubber")
    box(0,2.66,9.41,12.04,2.72,4.17,"concrete")
    box(0,1.224,9.45,11.83,.265,3.28,"steel")
    for z in (7.68,11.24):
        box(0,1.17,z,12.83,.64,.276,"lime")
    box(0,1.025,7.42,9.73,.071,.054,"cyan")
    # Stroke lettering is mesh geometry, independent of installed fonts.
    letters={
        "P":[(0,0),(0,1),(.84,1),(1,.82),(1,.6),(.84,.49),(0,.49)],
        "I":[(0,1),(1,1),(.5,1),(.5,0),(0,0),(1,0)],
        "E":[(1,0),(0,0),(0,1),(1,1)],
        "R":[(0,0),(0,1),(.84,1),(1,.82),(1,.6),(.84,.49),(0,.49)]}
    for j,key in enumerate("PIER"):
        path=letters[key]
        segments=list(zip(path,path[1:]))
        if key=="E":
            segments.append(((0,.51),(.79,.51)))
        if key=="R":
            segments.append(((.53,.49),(1,0)))
        def at(point):
            return ((j-1.5)*2.63+(point[0]-.5)*1.61,.912,8.41+point[1]*2.14)
        for a,b in segments:
            beam(at(a),at(b),.213,"sign")
    # Radio hardware and lanterns on the headhouse.
    for x,h in [(-5.23,4.7),(-4.14,2.9),(5.31,2.35)]:
        pipe((x,2.78,11.38),(x,2.78,11.61+h),.059,"steel")
        for j in range(3):
            pipe((x-.47,2.78,11.1+h-.38*j),(x+.47,2.78,11.1+h-.38*j),.034,"tin")
        pipe((x,2.78,11.61+h),(x,2.78,11.78+h),.101,"red")
    mesh=bpy.data.meshes.new("Pier | unified shed")
    mesh.from_pydata(verts,[],faces)
    slots={key:i for i,key in enumerate(dict.fromkeys(ids))}
    for k in slots:
        mesh.materials.append(mats[k])
    mesh.polygons.foreach_set("material_index",[slots[k] for k in ids])
    mesh.update()
    group.objects.link(bpy.data.objects.new(mesh.name,mesh))
    return group
