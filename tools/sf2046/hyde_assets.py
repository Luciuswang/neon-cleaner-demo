"""Russian Hill modular houses. Local street normal -Y, 8 m frontage.
Call make_facades() once, then instance its unlinked collections.
"""
import bpy
import math
from mathutils import Vector, Matrix


def _paint(label, rgb, rough=.65, metal=0., glow=0., weather=False):
    mat = bpy.data.materials.new("Hyde | " + label)
    color = tuple((v / 255) ** 2.2 for v in bytes.fromhex(rgb)) + (1.,)
    mat.diffuse_color = color
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes.get("Principled BSDF")
    def connect(src, output, dst, port):
        tree.links.new(src.outputs[output], dst.inputs[port])
    bs.inputs["Base Color"].default_value = color
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    if glow:
        bs.inputs["Emission Color"].default_value = color
        bs.inputs["Emission Strength"].default_value = glow
    if weather:
        coords = tree.nodes.new("ShaderNodeTexCoord")
        stretch = tree.nodes.new("ShaderNodeVectorMath")
        stretch.operation = "MULTIPLY"
        stretch.inputs[1].default_value = (2.6, 2.6, .74)
        connect(coords, "Object", stretch, 0)
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.42
        noise.inputs["Detail"].default_value = 6.
        connect(stretch, 0, noise, "Vector")
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        for stop, pos, factor in zip(ramp.color_ramp.elements, (.24,.59), (.41,1.02)):
            stop.position = pos
            stop.color = tuple(v * factor for v in color[:3]) + (1.,)
        connect(noise, "Fac", ramp, "Fac")
        connect(ramp, "Color", bs, "Base Color")
        grain = tree.nodes.new("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value = 62
        grain.inputs["Detail"].default_value = 2.
        connect(coords, "Object", grain, "Vector")
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .24
        bump.inputs["Distance"].default_value = .012
        connect(grain, "Fac", bump, "Height")
        connect(bump, "Normal", bs, "Normal")
        for n, loc in zip((coords, stretch, noise, ramp, grain, bump),
                          [(-1240,250),(-1010,320),(-790,320),(-520,320),(-790,-90),(-500,-90)]):
            n.location = loc
    return mat


def make_facades():
    specs = {
        "sage": ("8b9a86",), "cream": ("d4c3a7",), "oxide": ("a85e49",),
        "ivory": ("e5d6b8",), "honey": ("be956b",), "ash": ("857967",),
        "wood": ("604239",), "basalt": ("514c46",), "slate": ("45484a",),
    }
    mats = {k:_paint(k,*v,weather=True) for k,v in specs.items()}
    mats.update({
        "iron": _paint("wrought iron","303334",.37,.74),
        "tin": _paint("galvanized","747878",.41,.68),
        "brass": _paint("copper","ad7443",.32,.68),
        "pv": _paint("PV modules","202d3c",.17,.65),
        "glass": _paint("coated glass","3c525b",.115,.63),
        "blue": _paint("sky glass","617987",.16,.53),
        "warm": _paint("drawn curtain","ffb464",.25,.24,1.55),
        "cyan": _paint("charge LED","68e2ef",.29,.1,2.8),
        "bulb": _paint("porch lamp","ffbc73",.24,.1,4.0),
    })
    return [_house(i,mats) for i in range(3)]


def _house(i, mats):
    wall = ("sage","cream","oxide")[i]
    trim = ("ivory","honey","cream")[i]
    accent = ("ash","ash","wood")[i]
    name = ("Greenwich | sage clapboard","Union | cream stucco","Filbert | iron oxide")[i]
    H = (10.42,11.04,10.72)[i]
    vs, fs, ids = [], [], []
    def solid(points, faces, finish):
        start = len(vs)
        vs.extend(points)
        fs.extend(tuple(start+j for j in f) for f in faces)
        ids.extend([finish]*len(faces))

    def box(x,y,z,w,d,h,m,rot=None):
        if isinstance(rot,(int,float)):
            rot = Matrix.Rotation(rot,3,"Z")
        center = Vector((x,y,z))
        pts=[]
        for c in (-1,1):
            for a,b in ((-1,-1),(1,-1),(1,1),(-1,1)):
                v=Vector((a*w/2,b*d/2,c*h/2))
                pts.append(center+(rot@v if rot is not None else v))
        solid(pts, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)

    def tube(a,b,r,m="iron",n=8):
        direction=Vector(b)-Vector(a)
        q=direction.to_track_quat("Z","Y").to_matrix()
        ring=[q@Vector((r*math.cos(j*math.tau/n),r*math.sin(j*math.tau/n),0)) for j in range(n)]
        solid([Vector(p)+v for p in (a,b) for v in ring],
              [tuple(reversed(range(n))),tuple(range(n,2*n))]+
              [(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)],m)

    # Recessed porch cut out at street level, solid party walls above.
    box(0,6,-.8,8,12,1.6,"basalt")
    box(0,7,1.53,8,10,3.06,"ash")
    box(-1.46,1,1.53,5.08,2,3.06,"ash")
    box(3.62,1,1.53,.76,2,3.06,"ash")
    box(0,6,(H+3.06)/2,8,12,H-3.06,wall)
    for k in range(6):
        for x,w in ((-1.46,5.07),(3.62,.75)):
            box(x,-.035,.23+k*.48,w,.085,.455,"ash")
    # Garage door with stamped panels, peepholes and service channel.
    box(-1.48,-.105,1.29,4.37,.09,2.58,"iron")
    for side in (-1,1):
        box(-1.48+side*2.2,-.13,1.31,.16,.15,2.62,trim)
    for row in range(5):
        for col in range(4):
            x=-3.04+col*1.04
            z=.28+row*.495
            box(x,-.164,z,1.026,.065,.482,accent)
            box(x,-.204,z,.91,.032,.34,"wood" if row!=4 else "glass")
            if row!=4:
                box(x,-.226,z,.825,.023,.25,accent)
    box(-1.48,-.18,2.69,4.69,.34,.16,trim)
    for j in range(6):
        box(2.16,1.08+j*.16,(j+1)*.077,2.04,1.84-j*.32,(j+1)*.154,"basalt")
        box(2.16,.16+j*.32,(j+1)*.154,2.05,.063,.04,"ash")
    for x in (1.23,3.09):
        for j in range(6):
            y=.29+j*.32
            tube((x,y,.156*(j+1)),(x,y,1.03+.154*j),.022)
        tube((x,.16,.97),(x,1.96,1.84),.035)
    box(2.16,1.94,1.95,1.37,.12,2.08,"wood")
    box(2.16,1.84,2.43,1,.09,.73,"warm")
    for x in (1.76,2.16,2.56):
        box(x,1.78,2.43,.045,.05,.74,"brass")
    box(2.6,1.8,1.71,.085,.07,.31,"brass")
    box(2.16,.18,2.96,.55,.31,.086,"bulb")
    box(3.53,-.12,1.48,.32,.21,.67,"iron")
    box(3.53,-.234,1.65,.21,.025,.04,"cyan")

    # Sash and casement modules in each local bay plane.
    def sash(x,y,z,width,height,angle,lit,div=1):
        def panel(u,out,v,w,d,h,m):
            box(x+u*math.cos(angle)+out*math.sin(angle),
                y+u*math.sin(angle)-out*math.cos(angle),z+v,w,d,h,m,angle)
        panel(0,.024,0,width,.063,height,"wood")
        for j in range(div):
            col=(j+.5)*width/div-width/2
            span=width/div-.085
            for side in (-1,1):
                finish="warm" if lit and j==0 else ("blue" if side==1 else "glass")
                panel(col,.068,side*height*.235,span,.04,height*.447,finish)
            panel(col,.113,height*.375,.031,.037,height*.216,trim)
            panel(col,.114,height*.27,span,.044,.035,trim)
        for j in range(div+1):
            panel(j*width/div-width/2,.111,0,.079,.086,height+.08,trim)
        for sgn in (-1,1):
            panel(0,.117,sgn*height/2,width+.11,.10,.103,trim)
        panel(0,.117,0,width,.092,.067,trim)
        panel(0,.129,-height/2-.085,width+.19,.208,.083,accent)
        panel(0,.125,height/2+.11,width+.21,.19,.095,trim)

    if i==0:
        for k in range(39):
            box(0,-.019,3.16+k*.18,7.89,.054,.166,wall)
    pitch=(H-3.38)/2
    # Three-sided projecting bay. Outer moulding projection stays below 0.8 m.
    def bay(x,w):
        points=[(x-w/2,0),(x-w/2+.79,-.565),(x+w/2-.79,-.565),(x+w/2,0)]
        solid([(a,b,z) for z in (3.02,H-.21) for a,b in points],
              [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],wall)
        for k,((a,b),(c,d)) in enumerate(zip(points,points[1:])):
            length=math.hypot(c-a,d-b)
            angle=math.atan2(d-b,c-a)
            for row in range(2):
                floor=3.12+pitch*row
                sash((a+c)/2,(b+d)/2,floor+1.81,length-.21,2.15,angle,
                     k==1 and row==i%2 and x<0,2 if k==1 else 1)
                for off,depth,h,m in [(0,.33,.19,accent),(.14,.27,.09,trim),
                                      (.52,.22,.084,trim),(3.17,.24,.12,trim)]:
                    box((a+c)/2,(b+d)/2,floor+off,length+.08,depth,h,m,angle)
        for a,b in points:
            tube((a,b,3.1),(a,b,H-.22),.082,trim)
            for z in (3.29,3.12+pitch,H-.42):
                box(a,b,z,.22,.21,.19,accent)

    bay(-1.58,3.87)
    if i==2:
        bay(1.98,3.29)
    for row in range(2):
        z=4.93+row*pitch
        if i!=2:
            sash(2.08,-.05,z,1.91,2.21,0,i==1 and row==0,2)
            if row==1 or i==1:
                for j in range(7):
                    box(2.08,-.3,z+1.11-j*.091,2.13,.185,.032,"tin",
                        Matrix.Rotation(-.32,3,"X"))
        if i!=0:
            center=2.08 if i==1 else -1.58
            depth=.52 if i==1 else .76
            box(center,-depth/2,z-1.25,2.55,depth,.114,"iron")
            for j in range(17):
                x=center-1.2+.15*j
                tube((x,-depth,z-1.23),(x,-depth,z-.31),.014)
            for h in (-.31,-.51,-1.1):
                tube((center-1.24,-depth,z+h),(center+1.24,-depth,z+h),.023)

    for side in (-1,1):
        x=side*3.825
        box(x,-.062,6.65,.25,.17,7.17,trim)
        tube((x,-.21,.15),(x,-.21,H-.23),.046,"tin")
        for j in range(6):
            tube((x,-.21,.42+j*1.85),(x,-.21,.49+j*1.85),.063,"iron")
        for j in range(3):
            box(x,-.12,H-.86+j*.22,.32,.31,.092,accent)
    for z,d,h,m in [(3,.36,.19,trim),(H-.3,.42,.21,accent),
                    (H-.12,.68,.13,trim),(H,.8,.13,"slate")]:
        box(0,-d*.44,z,8,d,h,m)
    for j in range(26):
        box(-3.75+.3*j,-.197,H-.48,.14,.35,.22,trim)
    # Roof parapet, conduit, solar rack, inverter and exhaust.
    box(0,6,H+.02,7.99,11.99,.074,"slate")
    for side in (-1,1):
        box(side*3.91,6,H+.23,.18,12,.46,wall)
        box(0,6+side*5.91,H+.23,8,.18,.46,wall)
        box(0,6+side*5.88,H+.48,8,.235,.074,"tin")
    for k in range(3):
        x=-2.6+k*1.73
        R=Matrix.Rotation(.26,3,"X")
        box(x,3,H+.58,1.64,2.65,.09,"tin",R)
        for j in range(4):
            y=2.1+j*.60
            box(x,y,H+.64+(y-3)*math.tan(.26),1.56,.59,.035,"pv",R)
        for y in (2.,4.):
            box(x,y,H+.24+(y-2)*.12,.11,.12,.38+(y-2)*.27,"iron")
    box(2.56,3,H+.54,.9,1.4,1.02,"tin")
    for j in range(9):
        box(2.56,2.28,H+.25+j*.071,.72,.045,.031,"iron")
    for x in (2.5,2.96):
        tube((x,6,H),(x,6,H+1.43),.145,"tin")
        tube((x,6,H+1.37),(x,6,H+1.51),.23,"iron")
    # Single indexed mesh per archetype, with shared finishes.
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vs,[],fs)
    slots={key:j for j,key in enumerate(dict.fromkeys(ids))}
    for key in slots:
        mesh.materials.append(mats[key])
    mesh.polygons.foreach_set("material_index",[slots[m] for m in ids])
    mesh.update()
    collection=bpy.data.collections.new(name)
    collection.use_fake_user=True
    collection.objects.link(bpy.data.objects.new(name,mesh))
    return collection
