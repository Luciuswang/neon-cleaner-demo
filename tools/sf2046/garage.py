"""Side-yard repair shop in metres. Instance once, translated to local curb datum.
The front faces -X. Bike and surrounding pavement belong to the street scene.
"""
import bpy
from mathutils import Matrix, Vector
from math import sin, cos, pi, atan2
from random import Random


def _surface(name, rgb, rough=.48, metal=0., emit=0., wear=False, wet=False):
    m = bpy.data.materials.new("Shop | " + name)
    m.use_nodes = True
    color = tuple((x/255)**2.2 for x in bytes.fromhex(rgb))+(1.,)
    m.diffuse_color = color
    nt=m.node_tree
    bs=nt.nodes.get("Principled BSDF")
    def link(a,s,b,t):
        nt.links.new(a.outputs[s],b.inputs[t])
    def node(kind,x,y):
        n=nt.nodes.new("ShaderNode"+kind)
        n.location=(x,y)
        return n
    bs.inputs["Base Color"].default_value=color
    bs.inputs["Metallic"].default_value=metal
    bs.inputs["Roughness"].default_value=rough
    if emit:
        bs.inputs["Emission Color"].default_value=color
        bs.inputs["Emission Strength"].default_value=emit
    if wear or wet:
        pos=node("TexCoord",-1230,40)
        def noise(scale,y):
            n=node("TexNoise",-970,y)
            n.inputs["Scale"].default_value=scale
            n.inputs["Detail"].default_value=5.5
            link(pos,"Object",n,"Vector")
            return n
        stain=noise(1.65,470)
        grain=noise(48,-300)
        ramp=node("ValToRGB",-640,480)
        for ele,p,k in zip(ramp.color_ramp.elements,(.28,.64),(.49,1.12)):
            ele.position=p
            ele.color=tuple(v*k for v in color[:3])+(1.,)
        link(stain,"Fac",ramp,"Fac")
        link(ramp,"Color",bs,"Base Color")
        bump=node("Bump",-320,-300)
        bump.inputs["Strength"].default_value=.29
        bump.inputs["Distance"].default_value=.014
        link(grain,"Fac",bump,"Height")
        link(bump,"Normal",bs,"Normal")
        if wet:
            puddles=noise(.74,80)
            mask=node("ValToRGB",-630,80)
            for ele,p,k in zip(mask.color_ramp.elements,(.435,.592),(.048,.49)):
                ele.position=p
                ele.color=(k,k,k,1)
            link(puddles,"Fac",mask,"Fac")
            link(mask,"Color",bs,"Roughness")
            link(mask,"Color",bs,"Coat Roughness")
            bs.inputs["Coat Weight"].default_value=.72
            bs.inputs["Coat IOR"].default_value=1.333
            link(mask,"Color",bump,"Strength")
            link(bump,"Normal",bs,"Coat Normal")
    if name=="skylight":
        # Thin panes transmit sky rays even at low path depth.
        transparent=node("BsdfTransparent",30,-420)
        mix=node("MixShader",320,100)
        mix.inputs[0].default_value=.76
        link(bs,0,mix,1)
        link(transparent,0,mix,2)
        link(mix,0,nt.nodes.get("Material Output"),"Surface")
    return m


def make_garage():
    col=bpy.data.collections.new("Hyde 2046 | Garage and apron")
    col.use_fake_user=True
    rng=Random(2046)
    mats={n:_surface(n,c,r,m,wear=True) for n,c,r,m in [
        ("iron","393c3b",.32,.78),("steel","8c9190",.31,.82),
        ("rust","824635",.51,.56),("brick","7c6356",.81,0),
        ("stone","a49582",.73,0),("wood","896142",.54,.04),
        ("teal","367675",.42,.42),("red","9c4236",.41,.53),
        ("ochre","dd9a3b",.49,.45),("tin","64767a",.36,.71)]}
    mats.update({n:_surface(n,c,r,m,e) for n,c,r,m,e in [
        ("black","141918",.56,.15,0),("screen","132628",.14,.59,0),
        ("skylight","719199",.15,.52,0),("copper","bf7d45",.24,.75,0),
        ("neon","ff167f",.19,.1,6),("ice","56f3ff",.2,.1,4),
        ("lamp","ffb265",.21,.13,6),("white","f6e8cf",.38,.14,0)]})
    mats["wet"]=_surface("wet","73695f",wet=True)
    mats["apron"]=_surface("apron","91867a",wet=True)
    verts,faces,finishes=[],[],[]
    def poly(v,f,mat):
        start=len(verts)
        verts.extend(v)
        faces.extend(tuple(start+k for k in face) for face in f)
        finishes.extend([mat]*len(f))
    cube=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    def box(x,y,z,w,d,h,m,rot=None):
        o=Vector((x,y,z))
        p=[]
        for c in (-1,1):
            for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                v=Vector((a*w*.5,b*d*.5,c*h*.5))
                p.append(o+(rot@v if rot is not None else v))
        poly(p,cube,m)
    def beam(a,b,w,m,h=None):
        a,b=Vector(a),Vector(b)
        box(*((a+b)/2),w,h or w,(a-b).length,m,(b-a).to_track_quat("Z","Y").to_matrix())
    def tube(a,b,r,m="iron",n=10,r2=None):
        q=(Vector(b)-Vector(a)).to_track_quat("Z","Y").to_matrix()
        ring=[q@Vector((cos(2*pi*j/n),sin(2*pi*j/n),0)) for j in range(n)]
        poly([Vector(o)+r0*u for o,r0 in ((a,r),(b,r2 if r2 is not None else r)) for u in ring],
             [tuple(reversed(range(n))),tuple(range(n,2*n))]+
             [(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)],m)
    def coil(center,r,gauge,m,axis="Y",n=24):
        for j in range(n):
            def pt(k):
                a=2*pi*k/n
                return Vector(center)+Vector((r*cos(a),0,r*sin(a)) if axis=="Y" else (0,r*cos(a),r*sin(a)))
            tube(pt(j),pt(j+1),gauge,m,6)
    def area(label,p,to,size,power,color,height=None):
        light=bpy.data.lights.new("Shop | "+label,"AREA")
        light.energy=power
        light.color=color
        light.shape="RECTANGLE" if height else "DISK"
        light.size=size
        if height:
            light.size_y=height
        ob=bpy.data.objects.new(light.name,light)
        ob.location=p
        ob.rotation_euler=(Vector(to)-Vector(p)).to_track_quat("-Z","Y").to_euler()
        col.objects.link(ob)
    amber=(1,.49,.19)
    aqua=(.13,.85,1)
    rose=(1,.012,.19)

    # Foundations and 0.25 m tessellated, flush driveway.
    box(28,-4,-1,16,18,2,"wet")
    for a,b,c,d in [(14,20,-13,5),(8,14,-13,-3),(8,14,3,5)]:
        box((a+b)/2,(c+d)/2,-1,b-a,d-c,2,"apron")
    def ramp(x,y):
        return -(14-x)*y*.04484/6
    for i in range(24):
        x=8+i*.25
        for j in range(24):
            y=-3+j*.25
            p=[(x,y),(x+.25,y),(x+.25,y+.25),(x,y+.25)]
            poly([(a,b,ramp(a,b)) for a,b in p],[(0,1,2),(0,2,3)],"apron")
    for y in (-3,3):
        poly([(8,y,-2),(14,y,-2),(14,y,0),(8,y,ramp(8,y))],[(0,1,2,3)],"stone")
        beam((8.025,y*.947,ramp(8.025,y*.947)+.006),(14,y*.947,.006),.012,"ochre",.079)
    for y in (-9.68,-6.7,-3.72):
        for k in range(20):
            if rng.random()>.1:
                box(14.64+.248*k,y,.003,.246,.087,.004,"white")
    for y in (-8.19,-5.21):
        box(19.05,y,.101,.21,1.86,.201,"black")
        for d in (-1,1):
            box(19.05,y+.51*d,.207,.21,.31,.014,"ochre")
    for y in (-13,5):
        yy=y+(.105 if y<0 else -.105)
        box(14,yy,-.22,12,.16,2.83,"brick")
        box(14,yy,1.225,12,.18,.09,"stone")
        for x in (8.16,12,16,19.84):
            box(x,yy,1,.24,.2,1.05,"stone")
    for a,b in ((-13,-3),(3,5)):
        def curb(y):
            return max(0,-y*.04484+.14*min(1,abs(y)-3))
        for j in range(a,b):
            pts=[(8,j),(8.23,j),(8.23,j+1),(8,j+1)]
            poly([(x,y,-2) for x,y in pts]+[(x,y,curb(y)+.18) for x,y in pts],cube,"stone")
            for h in (.23,.94,1.06):
                lo,hi=max(a+.03,j),min(b-.03,j+1)
                tube((8.12,lo,curb(lo)+h),(8.12,hi,curb(hi)+h),.022)
            for k in range(7):
                y=j+(k+.5)/7
                tube((8.12,y,curb(y)+.18),(8.12,y,curb(y)+1.10),.015)
        for y in (a+.18,b-.18):
            z=curb(y)
            box(8.17,y,z+.65,.31,.3,1.35,"stone")
            box(8.17,y,z+1.37,.329,.34,.10,"iron")
            box(8.17,y,z+1.54,.17,.17,.28,"lamp")
            box(8.17,y,z+1.7,.22,.22,.061,"iron")
    # Saw cuts, service drains and grated thresholds.
    for x in (16,20,24,28,32):
        box(x,-4,.001, .014,17.86,.002,"black")
    for y in (-10,-7,-4,-1,2):
        box(25,y,.001,21.97,.018,.002,"black")
    for x,y in ((26,-1.92),(22,-7),(18,-2.24)):
        box(x,y,.003,.45,.63,.006,"black")
        for j in range(14):
            box(x,y-.293+j*.045,.009,.43,.021,.012,"steel")
        for d in (-1,1):
            box(x+.22*d,y,.012,.028,.65,.022,"iron")
    for y in (-11.5,3.5):
        box(20.14,y,3.2,.28,3,6.4,"brick")
    box(20.14,-4,5.95,.28,12,.9,"brick")
    box(35.865,-4,3.2,.27,18,6.4,"brick")
    for y in (-10.1,2.1):
        box(19.91,y,2.76,.23,.19,5.52,"iron")
        box(19.77,y,2.76,.05,.055,5.52,"neon")
        for j in range(13):
            box(19.765,y+.074,.22+j*.42,.035,.029,.085,"steel")
    box(19.88,-4,5.73,.35,12.41,.43,"iron")
    box(19.69,-4,5.71,.048,12.3,.063,"neon")
    tube((20.5,-10,5.69),(20.5,2,5.69),.22,"steel",20)
    for k in range(24):
        y=-9.9+k*.507
        tube((20.5,y,5.69),(20.5,y+.035,5.69),.235,"iron")
    # Glazed side walls, exposed columns and utility runs.
    for d in (-1,1):
        y=-4+8.88*d
        for z,h in ((1.06,2.12),(5.72,1.36)):
            box(28,y,z,16,.24,h,"brick")
        box(28,y,3.58,16,.022,2.92,"skylight")
        for k in range(25):
            x=20.06+k*.66
            box(x,y,3.58,.061,.16,2.96,"iron")
        for k in range(5):
            box(28,y,2.12+.73*k,16,.14,.057,"iron")
        for x in (20.42,24,28,32,35.66):
            box(x,y-.17*d,3.2,.28,.31,6.4,"iron")
            for h in (.15,2.05,4.95,5.95):
                box(x,y-.17*d,h,.41,.39,.19,"steel")
        for k in range(3):
            tube((20.4,y-.36*d,4.68+k*.11),(35.6,y-.36*d,4.68+k*.11),.042,
                 ("copper","steel","red")[k])
    # Three actual skylight strips separated by opaque roof zones.
    for a,b in ((-13,-10.5),(-7.5,-5.5),(-2.5,-.5),(2.5,5)):
        box(28,(a+b)/2,6.55,16,b-a,.3,"tin")
    for y in (-9,-4,1):
        for x in (21.25,34.75):
            box(x,y,6.55,2.5,3,.3,"tin")
        box(28,y,6.96,11,3,.018,"skylight")
        for d in (-1,1):
            box(28,y+1.48*d,6.74,11,.105,.55,"iron")
            box(28+5.48*d,y,6.74,.12,3,.55,"iron")
        for j in range(12):
            box(22.5+j,y,6.97,.056,3,.099,"iron")
        for k in range(3):
            box(28,y-.75+k*.75,6.97,11,.054,.077,"iron")
    for d in (-1,1):
        box(28,-4+8.91*d,6.8,16,.18,.49,"brick")
        box(28+7.91*d,-4,6.8,.18,18,.49,"brick")
    for x in (20.5,24,28,32,35.6):
        box(x,-4,6.18,.2,17.66,.19,"iron")
        for d in (-1,1):
            def arch(t):
                return (x,-4+8.7*d*t,6.17-1.52*t*t)
            for j in range(8):
                beam(arch(j/8),arch((j+1)/8),.16,"iron")
                beam(arch((j+1)/8),(x,-4+8.7*d*j/8,6.18),.064,"steel")
    # Service gallery and open stair, rising away from the camera.
    box(21.29,-4,4.92,1.94,17.25,.18,"iron")
    for y in (-12.46,-9.96,1.96,4.46):
        box(21.35,y,2.44,.18,.18,4.88,"iron")
    for j in range(70):
        y=-12.4+j*.244
        tube((22.22,y,4.96),(22.22,y,6.04),.021)
    for z in (5.12,5.53,6.04):
        tube((22.22,-12.54,z),(22.22,4.54,z),.043)
    for j in range(27):
        x=21.95+j*.3
        z=(j+1)*5/27
        box(x,-11.18,z-.041,.306,1.68,.082,"iron")
        box(x-.144,-11.18,z,.043,1.68,.031,"steel")
        if j%3==0:
            for y in (-11.96,-10.4):
                tube((x,y,z),(x,y,z+.91),.031)
    for y in (-11.96,-10.4):
        beam((21.83,y,-.05),(29.93,y,4.95),.14,"steel")
        for h in (.61,1.04):
            tube((21.83,y,h),(29.93,y,5+h),.039)
    box(30.86,-11.18,4.90,1.89,1.91,.20,"iron")
    box(26.98,-12.47,4.90,9.75,.81,.20,"iron")
    for j in range(27):
        x=21.95+j*.3
        box(x-.157,-11.18,(j+1)*5/27-.023,.018,1.61,.021,"lamp" if j%3==0 else "ochre")
    area("step lights",(25.28,-10.09,3.4),(24.12,-11.05,.56),2.7,125,amber,.23)
    box(22.284,-2.37,5.14,.14,2.71,.174,"iron")
    for z in (5.12,5.19):
        tube((22.37,-3.67,z),(22.37,-1.08,z),.021,"ice")
    area("mezzanine",(22.48,-2.37,5.11),(23.8,-2.37,1.4),2.6,65,aqua,.12)
    for j in range(20):
        x=22.23
        y=rng.uniform(-9.6,1.4)
        if j%4==0:
            coil((x,y,5.47),.298,.04,"ochre" if j==8 else "black","X")
        else:
            box(21.35,y,5.24,.56,.59,.46,rng.choice(("tin","wood","iron")))
    # Bench chests, pegboard, sockets, printed diagnostic panels.
    def chest(x,y,z,side,finish):
        box(x,y,z+.455,1.27,.74,.91,finish)
        for j in range(5):
            box(x,y-.389*side,z+.15+j*.155,1.17,.05,.136,finish)
            box(x,y-.427*side,z+.17+j*.155,.64,.044,.029,"steel")
        for dx in (-.51,.51):
            tube((x+dx,y-.26,z+.067),(x+dx,y-.39,z+.067),.067,"black")
    # A separate mobile diagnostic cart stays outside the bike footprint.
    chest(23.04,2.26,0,1,"teal")
    box(23.04,2.26,.946,1.34,.81,.081,"steel")
    for j in range(6):
        box(23.49,2.05,.994+j*.022,.21,.24,.019,"black")
    tube((22.73,2.48,.96),(22.73,2.48,1.62),.044)
    box(22.73,2.43,1.53,.72,.1,.47,"black")
    box(22.73,2.376,1.53,.657,.016,.41,"screen")
    for j in range(8):
        box(22.56,2.359,1.37+j*.044,.196-.009*(j%3),.012,.009,"ice")
    coil((22.86,2.351,1.55),.132,.009,"neon")
    for x in (22.46,24,25.53,27.1,28.66,30.22):
        chest(x,3.99,0,1,rng.choice(("iron","teal","red")))
    for x in (26.8,28.23,29.64):
        chest(x,-11.62,0,-1,"tin")
    box(26.46,3.97,1.018,9.9,1.26,.161,"wood")
    box(26.46,3.334,1.01,9.94,.049,.085,"steel")
    box(26.46,4.476,1.754,9.9,.11,1.33,"iron")
    for j in range(5):
        box(26.46,4.38,1.21+j*.24,9.85,.06,.038,"steel")
    for j in range(39):
        x=21.71+j*.242
        h=rng.uniform(.24,.56)
        tube((x,4.24,2.16-h),(x,4.24,2.16),.018,"steel")
        tube((x,4.24,2.08-h),(x,4.24,2.25-h),.043,rng.choice(("red","teal","ochre","black")))
        if j%2:
            coil((x,4.24,2.2),.052,.013,"steel",n=10)
        else:
            box(x,4.24,2.17,.168,.07,.069,"steel")
    for j in range(46):
        x=rng.uniform(21.76,31.1)
        y=rng.uniform(3.52,4.14)
        h=rng.uniform(.09,.41)
        tube((x,y,1.1),(x,y,1.1+h),.064,rng.choice(("teal","steel","red","ochre","iron")))
        tube((x,y,1.1+h),(x,y,1.143+h),.031,"black")
    for x in (22.49,26.18,29.18):
        box(x,3.94,1.89,1.04,.145,.69,"black")
        box(x,3.859,1.89,.969,.024,.615,"screen")
        for j in range(10):
            box(x-.25,3.84,1.66+.048*j,rng.uniform(.12,.39),.012,.009,"ice")
        coil((x+.212,3.831,1.89),.184,.009,"ice")
        coil((x+.212,3.83,1.89),.124,.006,"neon")
    for x in (23.31,25.49,28.32):
        tube((x,4.09,1.11),(x-.29,3.93,1.68),.027,"steel")
        tube((x-.29,3.93,1.68),(x+.04,3.62,1.9),.026,"iron")
        tube((x+.04,3.62,1.9),(x+.04,3.62,1.76),.05,"iron",16,.174)
        tube((x+.04,3.62,1.762),(x+.04,3.62,1.747),.137,"lamp")
        area("articulated lamp",(x+.04,3.62,1.73),(x,3.43,1.11),.2,18,amber)
    for i in range(3):
        x=29.58+i*.44
        y=2.95
        tube((x,y,.034),(x,y,1.48),.186,("teal","red","tin")[i],20)
        tube((x,y,1.48),(x,y,1.64),.186,"tin",20,.072)
        tube((x,y,1.64),(x,y,1.8),.066,"copper")
        tube((x,y,1.8),(x,y,1.844),.09,"red")
        coil((x,y-.21,1.32),.252,.023,"black")
    # Narrow laser alignment gantry, its aperture and illuminated cross slide.
    box(22.1,2.92,1.38,.41,.44,2.74,"iron")
    box(22.1,2.661,1.52,.14,.047,2.24,"neon")
    box(22.37,2.667,1.52,.071,.088,2.53,"steel")
    box(22.51,2.667,2.01,.31,.35,.33,"teal")
    tube((22.51,2.52,2.01),(22.51,2.43,2.01),.089,"black")
    tube((22.51,2.43,2.01),(22.51,2.43,.13),.005,"neon",6)
    box(22.51,2.43,.11,.56,.74,.19,"iron")
    for j in range(9):
        box(22.51,2.22+j*.054,.217,.45,.017,.012,"steel")
    area("alignment",(22.3,2.44,1.63),(24,-1,0),.46,95,rose,2.1)
    for x in (23.64,27.46):
        box(x,3.69,3.646,3.52,.43,.12,"iron")
        for y in (3.53,3.74):
            tube((x-1.68,y,3.55),(x+1.68,y,3.55),.031,"ice")
        area("cold bench",(x,3.63,3.48),(x,2.94,.6),3.3,105,aqua,.24)
    for x in (25.63,29.46):
        for y in (-8.31,1.29):
            tube((x,y,4.57),(x,y,6.3),.012,"iron")
            tube((x,y,4.68),(x,y,4.42),.095,"iron",24,.32)
            tube((x,y,4.42),(x,y,4.369),.224,"lamp",24)
            area("pendant",(x,y,4.33),(x,y,0),.46,95,amber)
    for y in (-10.16,2.16):
        area("entry trim",(19.58,y,2.45),(15,y,.4),.21,51,rose,3.9)
    for y in (-9,-4,1):
        area("sky bounce",(28,y,6.34),(27,y,.2),7.8,205,(.68,.81,1),2.65)
    # Exterior conduit, roll-up jambs, anchors and roof service boxes.
    for y in (-12.6,4.6):
        tube((19.85,y,0),(19.85,y,6.93),.094,"tin")
        for k in range(8):
            tube((19.85,y,k*.85+.1),(19.85,y,k*.85+.18),.12,"iron")
        for k in range(4):
            box(20.31,y-.48 if y>0 else y+.48,1+k*1.31,.12,.63,1.25,"iron")
    for y in (-10.21,2.21):
        for k in range(18):
            box(20.35,y,.18+k*.296,.19,.28,.241,"iron")
            tube((20.445,y,.18+k*.296),(20.493,y,.18+k*.296),.045,"steel")
    for j in range(2):
        x=28+j*2
        box(x,-11.77,7.16,1.61,1.22,.91,"tin")
        for k in range(9):
            box(x,-12.39,6.91+k*.068,1.4,.06,.029,"iron")
        tube((x,-11.77,7.61),(x,-11.77,7.72),.51,"iron",24)
    # Single render mesh, shared material slots. Only lights remain separate.
    mesh=bpy.data.meshes.new("Repair shop | structure and dressing")
    mesh.from_pydata(verts,[],faces)
    slots={name:i for i,name in enumerate(dict.fromkeys(finishes))}
    for key in slots:
        mesh.materials.append(mats[key])
    mesh.polygons.foreach_set("material_index",[slots[name] for name in finishes])
    mesh.update()
    col.objects.link(bpy.data.objects.new(mesh.name,mesh))
    return col
