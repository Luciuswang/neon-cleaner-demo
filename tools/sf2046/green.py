"""Wind-swept street planting, Blender 5.3. Local wind blows toward +X.
One indexed mesh per species. Place collection instances with root Z at soil level.
"""
import bpy
from math import sin, cos, pi
from mathutils import Vector
from random import Random

UP = Vector((0, 0, 1))
GOLD = pi * (3 - 5**.5)


def radial(a):
    return Vector((cos(a),sin(a),0))


def material(name, hex_code, leaf=False):
    mat=bpy.data.materials.new("Hyde planting | "+name)
    color=tuple((v/255)**2.2 for v in bytes.fromhex(hex_code))+(1.,)
    mat.diffuse_color=color
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=color
    bs.inputs["Roughness"].default_value=.43 if leaf else .86
    if leaf:
        bs.inputs["Coat Weight"].default_value=.11
        bs.inputs["Coat Roughness"].default_value=.36
        trans=nt.nodes.new("ShaderNodeBsdfTranslucent")
        trans.location=(-20,-390)
        trans.inputs["Color"].default_value=tuple(min(1,v*k) for v,k in zip(color,(1.4,1.85,.93)))+(1.,)
        mix=nt.nodes.new("ShaderNodeMixShader")
        mix.location=(330,100)
        mix.inputs[0].default_value=.34
        nt.links.new(bs.outputs[0],mix.inputs[1])
        nt.links.new(trans.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get("Material Output").inputs["Surface"])
    else:
        def node(kind,x,y):
            n=nt.nodes.new("ShaderNode"+kind)
            n.location=(x,y)
            return n
        tex=node("TexCoord",-1200,20)
        stretch=node("VectorMath",-980,20)
        stretch.operation="MULTIPLY"
        stretch.inputs[1].default_value=(3.7,3.7,.69)
        noise=node("TexNoise",-750,20)
        noise.inputs["Scale"].default_value=7
        noise.inputs["Detail"].default_value=5
        noise.inputs["Roughness"].default_value=.72
        ramp=node("ValToRGB",-500,280)
        for stop,position,k in zip(ramp.color_ramp.elements,(.28,.72),(.24,1.55)):
            stop.position=position
            stop.color=tuple(v*k for v in color[:3])+(1.,)
        bump=node("Bump",-335,-160)
        bump.inputs["Distance"].default_value=.028
        bump.inputs["Strength"].default_value=.51
        for a,i,b,j in [(tex,"Object",stretch,0),(stretch,0,noise,"Vector"),(noise,0,ramp,0),
                        (noise,0,bump,"Height"),(bump,0,bs,"Normal"),(ramp,0,bs,"Base Color")]:
            nt.links.new(a.outputs[i],b.inputs[j])
    return mat


class Plant:
    def __init__(self,seed):
        self.rng=Random(seed)
        self.v=[]
        self.f=[]
        self.ids=[]
        self.smooth=[]

    def add(self,pts,polys,shade,smooth=False):
        i=len(self.v)
        self.v.extend(pts)
        self.f.extend(tuple(i+k for k in p) for p in polys)
        self.ids.extend([shade]*len(polys))
        self.smooth.extend([smooth]*len(polys))

    def branch(self,path,radii,shade="bark",n=6,flute=0):
        # Transport the radial frame along the branch to avoid twisted joints.
        pts=[]
        faces=[]
        prev=None
        for j,(p,r) in enumerate(zip(path,radii)):
            tangent=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
            u=(prev or tangent.orthogonal())
            u=(u-tangent*u.dot(tangent)).normalized()
            v=tangent.cross(u)
            prev=u
            for k in range(n):
                a=2*pi*k/n
                rr=r*(1+flute*(sin(5*a+.22*j)+.45*sin(9*a-.1*j)))
                pts.append(p+(u*cos(a)+v*sin(a))*rr)
                if j:
                    lo=(j-1)*n
                    b=(k+1)%n
                    faces.append((lo+k,lo+b,lo+n+b,lo+n+k))
        self.add(pts,faces,shade,True)

    def blade(self,p,axis,w,width,shade,fold=.18):
        # Folded, pointed blades show different values on the two sides of the midrib.
        axis=Vector(axis)
        cross=axis.cross(w).normalized()*width
        ridge=p+axis*.46+w.normalized()*width*fold
        self.add([p,p+axis*.39+cross,ridge,p+axis,p+axis*.52-cross],
                 [(0,1,2),(2,1,3),(0,2,4),(4,2,3)],shade)

    def finish(self,name,mats,target):
        mesh=bpy.data.meshes.new(name)
        scale=target/max(p.z for p in self.v)
        mesh.from_pydata([v*scale for v in self.v],[],self.f)
        slots={k:i for i,k in enumerate(dict.fromkeys(self.ids))}
        for k in slots:
            mesh.materials.append(mats[k])
        mesh.polygons.foreach_set("material_index",[slots[k] for k in self.ids])
        mesh.polygons.foreach_set("use_smooth",self.smooth)
        mesh.update()
        group=bpy.data.collections.new(name)
        group.use_fake_user=True
        group.objects.link(bpy.data.objects.new(name,mesh))
        return group


def broadleaf(mats):
    t=Plant(7139)
    R=t.rng.uniform
    wind=Vector((1,.14,0))
    trunk=[Vector(v) for v in [(0,0,-.13),(0,0,.09),(.04,-.01,.42),(.04,.02,1.12),
           (.16,.09,1.95),(.13,.04,2.51),(.32,.08,3.02),(.36,.21,3.66),
           (.73,.15,4.21),(.9,.21,4.74),(1.18,.16,5.24),(1.41,.31,5.81)]]
    t.branch(trunk,[.32,.278,.21,.18,.173,.164,.143,.12,.097,.072,.045,.016],n=21,flute=.083)
    for j in range(7):
        v=radial(j*GOLD)
        t.branch([UP*.42,v*.23+UP*.092,v*R(.4,.67)-UP*.05],[.102,.105,.022],n=7)
    for j in range(11):
        a=j*GOLD+.46
        out=radial(a)
        side=radial(a+pi/2)
        start=trunk[5+j//2]
        reach=R(1.22,1.73)*(1-.045*j)
        rise=R(.79,1.37)
        b=start+out*reach*.44+side*R(-.2,.2)+UP*rise*.45
        c=start+out*reach*.81+UP*rise*.62+wind*.13
        end=start+out*reach+UP*rise+wind*.24
        t.branch([start,b,c,end],[.092-.004*j,.061,.037,.013],n=8,flute=.035)
        for k in range(5):
            origin=b.lerp(c,k*.5) if k<3 else c.lerp(end,(k-2)*.5)
            az=a+(-1 if k%2 else 1)*R(.47,1.48)
            v=radial(az)
            crown=origin+v*R(.43,.78)+UP*R(.17,.72)+wind*.24
            mid=origin.lerp(crown,.54)+UP*R(-.16,.06)
            t.branch([origin,mid,crown],[.028,.017,.006],"twig",5)
            for q in range(5):
                base=mid.lerp(crown,q*.246)
                direction=radial(az+GOLD*q)*R(.23,.48)+wind*.24+UP*R(-.11,.55)
                tip=base+direction
                t.branch([base,tip],[.011,.0035],"twig",4)
                for l in range(3):
                    shoot=base.lerp(tip,.38+.31*l)
                    vec=radial(az+q+l*GOLD)*R(.15,.31)+wind*.13+UP*R(-.07,.31)
                    # One connected shoot carrying staggered leaves.
                    t.branch([shoot,shoot+vec],[.0042,.001],"twig",3)
                    shade=t.rng.choice(("deep","olive","leaf","leaf","olive","sun"))
                    for h in range(8):
                        p=shoot+vec*((h+.55)/8)
                        angle=h*GOLD+az+l
                        axis=(radial(angle)*.69+vec.normalized()*.6+wind*.45+
                              UP*R(-.63,.31)).normalized()*R(.145,.237)
                        normal=UP+radial(angle+1.31)*R(-1.8,1.8)
                        t.blade(p,axis,normal,R(.034,.056),
                                shade if h<6 else t.rng.choice((shade,"sun","leaf")),.33)
    return t.finish("Russian Hill | windswept evergreen",mats,7.55)


def palm(mats):
    t=Plant(635)
    R=t.rng.uniform
    def stem(z):
        return Vector((.009*z*z+.085*sin(z*.71),.13*sin(z*.39),z))
    def radius(z):
        return .236+.163*max(0,1-z/1.02)**2+.095*max(0,z-8.32)**2
    heights=[-.18,0]+[j*.19 for j in range(1,51)]
    t.branch([stem(z) for z in heights],[radius(z) for z in heights],"palm",18,.032)
    for j in range(1,70):
        z=j*.135
        r=radius(z)
        t.branch([stem(z-.028),stem(z),stem(z+.026)],[r*.972,r+.018,r*.983],
                 "scar" if j%4 else "palm",12)
    head=stem(9.42)
    for j in range(92):
        a=j*GOLD
        z=8.25+j*.016
        e=radial(a)
        p=stem(z)+e*radius(z)*.71
        t.branch([p,p+e*.16+UP*.13,p+e*.202+UP*.24],[.105,.127,.061],
                 "scar" if j%3 else "dry",5)
    for j in range(32):
        # Short, senescent leaves tucked below the younger crown.
        a=j*GOLD
        v=radial(a)
        side=radial(a+pi/2)
        start=head+v*.31+UP*R(-.46,.14)
        tip=start+v*R(.21,.79)-UP*R(.58,1.47)
        mid=start.lerp(tip,.36)+v*.29
        t.branch([start,mid,tip],[.055,.034,.006],"dry",5)
        for k in range(7):
            p=mid.lerp(tip,k/7)
            t.blade(p,-UP*R(.25,.57)+side*R(-.25,.25),v,.059,"dry" if k%3 else "scar")
    for j in range(39):
        a=j*GOLD+R(-.08,.08)
        v=radial(a)
        side=radial(a+pi/2)
        initial=head+v*.19+UP*(j/39*.5)
        age=j/38
        span=R(2.74,3.39)*(1-.72*age**3)
        arc=R(1.43,1.92)+2.0*age
        drop=R(2.73,3.38)*(1-.89*age)
        wind=Vector((R(.26,.79),.1,0))
        def frond(f):
            return initial+v*(span*f)+UP*(arc*f-drop*f*f)+wind*f*f
        t.branch([frond(i/10) for i in range(11)],[.057-.053*i/10 for i in range(11)],"rachis",5)
        shade=t.rng.choice(("olive","leaf","deep") if j<27 else ("leaf","sun","olive"))
        for k in range(28):
            for sign in (-1,1):
                f=.178+(k+(.34 if sign==1 else 0))*.029
                p=frond(f)
                length=(.29+.61*sin(pi*f))*(1-f*.35)*R(.86,1.08)
                axis=(side*sign*(.82-.46*f)+v*(.24+.56*f)+UP*R(-.41,.03))*length
                mid=p+axis*.57+UP*(.077*length)
                tip=p+axis-UP*length*(.13+.32*f)
                width=(v*sign*.8-side*.42)*(.038*R(.75,1.22))
                t.add([p-width*.42,p+width*.42,mid+width,mid-width,tip],
                      [(0,1,2,3),(3,2,4)],shade if k%6 else "sun")
    return t.finish("North waterfront | feather palm",mats,12.95)


def make_trees():
    mats={k:material(k,c,k in ("deep","olive","leaf","sun","dry")) for k,c in {
        "bark":"655445","twig":"604931","deep":"30412b","olive":"5f6b32",
        "leaf":"466039","sun":"8c9946","dry":"917141","palm":"88735e",
        "scar":"584233","rachis":"738047"}.items()}
    return {"tree":broadleaf(mats),"palm":palm(mats)}
