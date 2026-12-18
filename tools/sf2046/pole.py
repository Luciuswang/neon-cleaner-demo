"""Hyde Street storm-damaged utility post with a red distress marker."""
from math import cos, sin, tau
from random import Random
from mathutils import Vector
import bpy


def make_pole():
    rng = Random(242)
    rnd = rng.uniform
    mats, verts, faces, ids, smooth = [], [], [], [], []

    def mat(name,color,metal=0,rough=.52,light=0,grain=0):
        m=bpy.data.materials.new('HydePost.'+name)
        m.use_nodes=True
        nodes=m.node_tree.nodes
        link=m.node_tree.links.new
        p=nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*color,1)
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        if light:
            p.inputs['Emission Color'].default_value=(*color,1)
            p.inputs['Emission Strength'].default_value=light
        if grain:
            coord=nodes.new('ShaderNodeTexCoord')
            vec=nodes.new('ShaderNodeVectorMath')
            vec.operation='MULTIPLY'
            vec.inputs[1].default_value=(1,1,.13 if grain==36 else 1)
            link(coord.outputs['Object'],vec.inputs[0])
            tex=nodes.new('ShaderNodeTexNoise')
            tex.inputs['Scale'].default_value=grain
            tex.inputs['Detail'].default_value=5
            tex.inputs['Roughness'].default_value=.69
            link(vec.outputs[0],tex.inputs['Vector'])
            ramp=nodes.new('ShaderNodeValToRGB')
            for stop,f,t in zip(ramp.color_ramp.elements,[.16,1.6],[.31,.69]):
                stop.position=t
                stop.color=(*(v*f for v in color),1)
            link(tex.outputs['Fac'],ramp.inputs[0])
            link(ramp.outputs[0],p.inputs['Base Color'])
            bump=nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value=.35
            bump.inputs['Distance'].default_value=.006
            link(tex.outputs['Fac'],bump.inputs['Height'])
            link(bump.outputs[0],p.inputs['Normal'])
        if name.startswith('Cotton'):
            p.inputs['Sheen Weight'].default_value=.24
            p.inputs['Subsurface Weight'].default_value=.03
        mats.append(m)
        return len(mats)-1

    oak=mat('Creosote',(.134,.058,.021),grain=36)
    tar=mat('Pitch',(.015,.011,.009))
    iron=mat('Oxide',(.078,.076,.067),.8,.35,grain=64)
    zinc=mat('Galvanized',(.36,.337,.284),.77,.26)
    rust=mat('Rust',(.29,.087,.016),.41,.57,grain=75)
    paint=mat('Switchbox',(.39,.342,.261),.28,.44,grain=62)
    black=mat('Rubber',(.009,.011,.014))
    paper=mat('Label',(.628,.528,.348),grain=65)
    ochre=mat('Hazard',(.927,.433,.043))
    red=mat('Cotton',(.47,.012,.018),rough=.68,grain=185)
    faded=mat('Cotton washed',(.643,.033,.021),rough=.73,grain=185)
    dark=mat('Cotton fold',(.26,.006,.008),rough=.75,grain=185)
    light=mat('Beacon',(1,.224,.034),light=7)

    def face(m,f,s=False):
        faces.append(f)
        ids.append(m)
        smooth.append(s)

    def rod(m,a,b,r,n=9,r2=None):
        a,b=Vector(a),Vector(b)
        i=len(verts)
        d=(b-a).normalized()
        u=d.orthogonal().normalized()
        v=d.cross(u)
        for p,w in [(a,r),(b,r if r2 is None else r2)]:
            for j in range(n):
                t=tau*j/n
                verts.append(p+w*(u*cos(t)+v*sin(t)))
        face(m,list(range(i+n-1,i-1,-1)))
        face(m,list(range(i+n,i+2*n)))
        for j in range(n):
            l,k=i+j,i+(j+1)%n
            face(m,[l,k,k+n,l+n],n>7)

    def box(m,x,y,z,w,d,h):
        i=len(verts)
        for k in (-1,1):
            for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                verts.append(Vector((x+a*w*.5,y+b*d*.5,z+k*h*.5)))
        for q in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            face(m,[i+j for j in q])

    def radius(z):
        return .223-.007*z

    def surface(t,z,offset=0):
        r=radius(z)+offset
        return Vector((r*sin(t),-r*cos(t),z))

    rod(oak,(0,0,0),(0,0,8.8),radius(0),40,radius(8.8))
    for i in range(76):
        a,z=rnd(0,tau),rnd(.06,8.3)
        rod(tar,surface(a,z),surface(a,z+rnd(.07,.87)),rnd(.001,.004),4,.0002)
    for z,h in [(.052,.103),(.65,.058),(1.57,.04),(3.52,.047),(4.34,.056),(4.55,.052),(7.45,.092)]:
        r=radius(z)+.016
        rod(iron,(0,0,z-h/2),(0,0,z+h/2),r,36)
        rod(zinc,(0,0,z+h*.32),(0,0,z+h*.42),r+.001,36)
        for j in range(8):
            a=j*tau/8
            rod(zinc,surface(a,z,.015),surface(a,z,.029),.012,6)
    for t in (-.83,1.18,2.3):
        for a,b in [(0,2.25),(2.52,8.63)]:
            rod(black,surface(t,a,.019),surface(t,b,.019),.015)
    for j in range(108):
        z=rnd(.07,4.6)
        t=rnd(-1.0,2.02)
        r=rnd(.002,.012)
        rod(rng.choice([rust,tar,paint]),surface(t,z,-.003),surface(t,z,.002),r,5)

    # Peeling municipal inspection labels, fine print and torn edges.
    for t,z,w,h in [(.65,.97,.127,.23),(.46,1.88,.16,.256),(.84,2.82,.098,.12),(.31,3.79,.153,.242)]:
        for j in range(11):
            a,b=t+(j/11-.5)*w/.21,t+((j+1)/11-.5)*w/.21
            i=len(verts)
            verts.extend([surface(a,z-h*.5+rnd(0,.023),.002),surface(b,z-h*.5,.002),
                          surface(b,z+h*.5-rnd(0,.018),.002),surface(a,z+h*.5,.002)])
            face(paper,[i,i+1,i+2,i+3])
        for j in range(7):
            y=z+h*(.31-.093*j)
            rod(tar,surface(t-.15,y,.005),surface(t+rnd(-.02,.17),y,.005),.005 if j==0 else .002,5)

    for x,y,z in [(-.087,-.224,1.21),(.232,-.098,3.03)]:
        box(iron,x,y,z,.205,.16,.37)
        box(paint,x,y-.065,z,.219,.061,.385)
        for i in (-1,1):
            for j in (-1,1):
                rod(zinc,(x+.087*i,y-.096,z+.166*j),(x+.087*i,y-.107,z+.166*j),.011,6)
            rod(black,(x+.057*i,y,z-.17),(x+.057*i,y,z-.24),.023)
        box(black,x,y-.102,z+.045,.115,.021,.119)
        box(ochre,x,y-.114,z+.045,.094,.005,.097)
        for j in range(4):
            box(iron,x,y-.1,z-.057-j*.016,.098,.012,.007)
        for i in range(26):
            a,b=rnd(-.1,.1),rnd(-.18,.18)
            rod(rust,(x+a,y-.093,z+b),(x+a,y-.098,z+b),rnd(.001,.008),5)
    rod(iron,(.041,-.16,3.33),(.231,-.224,3.33),.026)
    for z,h,r,m in [(3.356,.054,.092,iron),(3.447,.135,.073,light),(3.526,.032,.096,iron)]:
        rod(m,(.231,-.224,z-h*.5),(.231,-.224,z+h*.5),r,20)
    for i in range(6):
        x,y=.231+.079*cos(i*tau/6),-.224+.079*sin(i*tau/6)
        rod(iron,(x,y,3.37),(x,y,3.52),.005,6)
    # Wrapped strips. Bias and puckering gather at the knot.
    for j in range(6):
        start=len(verts)
        for i in range(57):
            t=1.47+tau*i/56
            for k in range(6):
                u=k/5-.5
                z=2.395+.032*(j-2.5)+.071*sin(t*1.5+j*1.19)+u*.129
                offset=.029+.006*j+.009*cos(u*9)+.006*sin(4*t+j)
                verts.append(surface(t,z,offset))
                if i and k:
                    n=len(verts)-1
                    face([dark,red,red,dark,red,red][j],[n-7,n-1,n,n-6],True)
    for j in range(4):
        rod(red if j%2 else dark,(.203+j*.025,-.103,2.323),(.302-j*.03,-.054,2.477),.067,12)
    for j in range(2):
        def point(t,u):
            x=.259+(1.65-.216*j)*t
            y=-.086+(.119+.031*j)*sin(t*7+j*.52)+.037*sin(t*14+u*2)*t
            z=2.401-(.764-.298*j)*t-.094*sin(4.41*t)-.049*sin(t*8.7+j*.17)
            width=(.196-.045*j)*(.39+.61*sin(t*2.24))
            return Vector((x,y+width*(.25*u+.117*sin(9*u+4*t)),z+width*u+.015*cos(u*8+t*6)))
        lengths=[rnd(.74,.99) if k%4 else rnd(.88,1.04) for k in range(17)]
        for i in range(49):
            for k in range(17):
                u=k/16-.5
                t=i/48
                verts.append(point(t+(lengths[k]-1)*t**7,u))
                if i and k:
                    n=len(verts)-1
                    if i<36 or rnd(0,1)>.074:
                        face(faded if k in (1,16) else red,[n-18,n-1,n,n-17],True)
        for k in range(12):
            u=rnd(-.5,.5)
            t=rnd(.79,.9)
            a=point(t,u)
            for i in range(5):
                b=point(t+.038*(i+1),u)+Vector((0,rnd(-.012,.012),rnd(-.022,.022)))
                rod(rng.choice([faded,red]),a,b,.0022,4)
                a=b
    for v in verts:
        v.x+=v.z*.082
    mesh=bpy.data.meshes.new('HydePost')
    mesh.from_pydata(verts,[],faces)
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',ids)
    mesh.polygons.foreach_set('use_smooth',smooth)
    mesh.update()
    collection=bpy.data.collections.new('HydePost')
    collection.objects.link(bpy.data.objects.new('HydePost',mesh))
    return collection
