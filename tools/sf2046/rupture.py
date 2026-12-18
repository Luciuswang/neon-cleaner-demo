"""Obsidian intrusion. Local X into wall, +Y down street, ground at origin."""
from math import sin, cos, tau
from random import Random
from mathutils import Vector
import bpy


def _material(name,c,metal,rough,fire=0):
    mat=bpy.data.materials.new("Intrusion | "+name)
    mat.use_nodes=True
    mat.diffuse_color=(*c,1)
    nt=mat.node_tree
    bs=nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*c,1)
    bs.inputs["Metallic"].default_value=metal
    bs.inputs["Roughness"].default_value=rough
    if fire:
        bs.inputs["Emission Color"].default_value=(*c,1)
        bs.inputs["Emission Strength"].default_value=fire
    else:
        bs.inputs["Coat Weight"].default_value=.34
        bs.inputs["Coat Roughness"].default_value=rough*.77
        noise=nt.nodes.new("ShaderNodeTexNoise")
        noise.location=(-710,-150)
        noise.inputs["Scale"].default_value=42
        noise.inputs["Detail"].default_value=4
        tex=nt.nodes.new("ShaderNodeTexCoord")
        tex.location=(-940,-110)
        bump=nt.nodes.new("ShaderNodeBump")
        bump.location=(-350,-90)
        bump.inputs["Strength"].default_value=.23
        bump.inputs["Distance"].default_value=.009
        for a,i,b,j in [(tex,"Object",noise,"Vector"),(noise,0,bump,"Height"),(bump,0,bs,"Normal")]:
            nt.links.new(a.outputs[i],b.inputs[j])
    return mat


def make_rupture(grade=0.):
    """Return a single-mesh, unlinked collection. Optional grade is signed dz/dy."""
    rng=Random(956)
    R=rng.uniform
    V=Vector
    mats=[_material(*args) for args in [
        ("basalt",(.013,.016,.023),.72,.29),("jet",(.005,.008,.013),.61,.21),
        ("cleavage",(.036,.043,.057),.77,.24),("mica",(.072,.077,.081),.85,.19),
        ("cinder",(.093,.066,.052),.33,.59),("plaster",(.26,.218,.174),.09,.72),
        ("ember",(1.,.213,.018),.27,.31,9.2),("fissure",(.73,.092,.004),.35,.24,3.9)]]
    points,faces,ids=[],[],[]
    def face(p,m):
        off=len(points)
        points.extend(p)
        faces.append(tuple(range(off,off+len(p))))
        ids.append(m)

    def seam(a,b,c,width):
        n=(b-a).cross(c-a).normalized()
        # Trace an interrupted vein inside a single triangular cleavage plane.
        if n.dot(V((-7,-16,3))-a)<0:
            return
        def pos(t,u):
            return a.lerp(b.lerp(c,u),t)+n*.006
        side=(c-b).normalized()
        u=R(.16,.79)
        start=R(.055,.29)
        end=R(.52,.96)
        p=pos(start,u)
        for j in range(9):
            t=start+(end-start)*(j+1)/9
            u=max(.09,min(.91,u+R(-.146,.146)))
            q=pos(t,u)
            w=width*R(.85,1.78)
            if rng.random()>.12:
                face((p-side*w,p+side*w,q+side*w*.64,q-side*w*.64),rng.choice([6,7,7]))
            if j in (2,6):
                face((q-side*w,q+side*w,pos(t+.077,u*.41)),7)
            p=q

    def lance(a,b,r,facets=6,lit=False,rock=None):
        a,b=V(a),V(b)
        direction=(b-a).normalized()
        u=direction.cross(V((0,1,0))).normalized()
        v=direction.cross(u)
        start=R(0,tau)
        rays=[u*cos(start+tau*i/facets)+v*sin(start+tau*i/facets)*.79 for i in range(facets)]
        rings=[]
        for t,w,s in ((.018,.56,.014),(.245,1,.073),(.717,.61,.128)):
            rings.append([a.lerp(b,t+R(-s,s))+ray*r*w*R(.83,1.13) for ray in rays])
        for k in range(facets):
            nxt=(k+1)%facets
            shade=rng.choice((0,0,1,2,2,3)) if rock is None else rock
            for row in range(2):
                p,q=rings[row][k],rings[row][nxt]
                x,y=rings[row+1][k],rings[row+1][nxt]
                face((p,q,x),shade)
                face((x,q,y),rng.choice([shade,0,2]) if rock is None else shade)
                if lit and rng.random()<.27:
                    seam(p,q,x,min(.012,r*.048))
                if lit and rng.random()<.19:
                    seam(y,x,q,min(.009,r*.039))
            face((a,rings[0][nxt],rings[0][k]),shade)
            face((rings[2][k],rings[2][nxt],b),shade)
            if lit and rng.random()<.34:
                seam(b,rings[2][k],rings[2][nxt],min(.008,r*.028))

    # Long black splinters break through the bay, beyond the nominal X=2.8 wall.
    for a,b,r in [
        ((.11,.42,-.46),(3.21,-1.31,10.54),.72),
        ((.12,.76,-.28),(2.48,-1.74,9.92),.42),
        ((.64,1.25,-.23),(3.54,.54,8.62),.68),
        ((-.14,-.09,-.17),(2.13,-1.73,7.28),.37),
        ((.27,-1.21,-.32),(3.31,-2.28,6.95),.42),
        ((.64,1.79,-.34),(2.91,1.86,5.89),.54),
        ((1.76,.04,1.73),(3.77,.93,9.38),.51),
        ((1.56,-.61,4.41),(2.04,-1.76,9.41),.226)]:
        lance(a,b,r,lit=True)
    for k in range(52):
        t=R(0,.79)
        x=.05+2.84*t
        y=.28-1.68*t
        z=10.18*t
        a=V((x+R(-.45,.42),y+R(-.82,.83),z-.22))
        h=R(.58,3.35)*(1-t*.54)
        lance(a,a+V((h*R(.14,.47),-h*R(.07,.54),h)),R(.062,.221),5,k%4==0)
    for k in range(54):
        y=R(-2.27,2.24)
        x=R(-.44,2.34)
        a=V((x,y,grade*y-.11))
        h=R(.31,1.72)
        lance(a,a+V((R(.08,.67),R(-.39,.24),h)),R(.082,.239),5,k%5==0)
    # Rubble pile and pavement chips are grounded at the street grade.
    for k in range(335):
        y=R(-2.4,2.4)
        x=R(-.88,2.42)
        size=R(.034,.204)*(.7 if x<-.46 else 1.)
        z=grade*y
        a=V((x,y,z-size*.35))
        lance(a,a+V((size*R(-.46,1.),size*R(-.6,.5),size*R(.71,2.2))),
              size*.76,4,False,rng.choice((0,0,1,2,4,5)))
    mesh=bpy.data.meshes.new("Obsidian | splintered bay")
    mesh.from_pydata(points,[],faces)
    for mat in mats:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index",ids)
    mesh.update()
    col=bpy.data.collections.new("Hyde | breach")
    col.use_fake_user=True
    col.objects.link(bpy.data.objects.new(mesh.name,mesh))
    return col
