"""Static plait in actor world cm. Run in background Blender 5.3.
The route controls are (x, y, z, half width). Face -Y, left arm -X.
Checks the actor body and fitted garment in the same rest pose.
"""
from pathlib import Path
import json
from math import tau, sin, cos
from random import Random
import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[2]
BODY=ROOT/'.local/lx-actor/probe/Source_Body.fbx'
OUT=ROOT/'.local/lx-actor/braid'
# Move these control points to fit a different collar or groom.
PATH=[
    (-.54,6.43,156.35,2.72),(-1.74,7.1,153.31,2.86),
    (-3.77,7.26,150.8,2.8),(-5.73,6.13,148.64,2.58),
    (-7.15,4.09,146.97,2.35),(-8.18,1.37,145.99,2.20),
    (-9.11,-1.46,145.82,2.07),(-10.34,-4.41,146.59,1.94),
    (-11.77,-6.74,146.99,1.83),(-12.95,-8.58,145.64,1.82),
    (-13.15,-9.11,142.7,1.85),(-12.63,-9.32,139.18,1.97),
    (-11.72,-9.52,135.37,2.03),(-10.94,-10.53,131.55,1.94),
    (-10.42,-12.17,128.04,1.8),(-10.67,-13.25,124.42,1.69),
    (-11.05,-13.85,120.85,1.45),(-11.16,-13.13,118.3,1.09),
    (-11.19,-13.02,117.68,.84)]
STEP=2.33
SEED=1206
rng=Random(SEED)
rand=rng.uniform
parts=[]


def material(name,c,r=.48,m=0):
    parts.append(dict(name=name,color=c,metal=m,rough=r,glow=0,v=[],f=[]))
    return parts[-1]


def add_tube(mat,points,radii,n=5,flatten=1.):
    """Parallel transport with tapered sections and wound end caps."""
    verts,faces=mat['v'],mat['f']
    offset=len(verts)
    axis=None
    for i,(p,r) in enumerate(zip(points,radii)):
        t=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        if axis is None:
            axis=t.orthogonal().normalized()
        else:
            axis=(axis-t*t.dot(axis)).normalized()
        cross=t.cross(axis)
        for j in range(n):
            a=j*tau/n
            pt=p+r*(axis*cos(a)+cross*sin(a)*flatten)
            verts.append([round(q,6) for q in pt])
        if i:
            b=len(verts)-2*n
            for j in range(n):
                k=(j+1)%n
                faces.extend(((b+j,b+k,b+k+n),(b+j,b+k+n,b+j+n)))
    top=len(verts)-n
    for j in range(1,n-1):
        faces.extend(((offset,offset+j+1,offset+j),(top,top+j,top+j+1)))


def path(t):
    p=min(max(0.,t),1.)*(len(PATH)-1)
    i=min(int(p),len(PATH)-2)
    a,b,c,d=[V(PATH[min(len(PATH)-1,max(0,j))]) for j in range(i-1,i+3)]
    x=p-i
    v=b+.5*x*((c-a)+x*((2*a-5*b+4*c-d)+x*(3*(b-c)+d-a)))
    return v.xyz,v.w


def frame(t):
    p,r=path(t)
    tangent=(path(t+.0005)[0]-path(t-.0005)[0]).normalized()
    side=V((1,0,0))
    side=(side-tangent*side.dot(tangent)).normalized()
    normal=tangent.cross(side)
    a=.16*sin(t*tau*1.46)-.12
    return p,r,side*cos(a)+normal*sin(a),normal*cos(a)-side*sin(a)


def closed(mat,rings):
    v,f=mat['v'],mat['f']
    start=len(v)
    n=len(rings[0])
    for k,ring in enumerate(rings):
        for p in ring:
            v.append([round(q,6) for q in p])
        if k:
            b=len(v)-2*n
            for i in range(n):
                a,c=b+i,b+(i+1)%n
                f.extend(((a,c,c+n),(a,c+n,a+n)))
    last=len(v)-n
    for k in range(1,n-1):
        f.extend(((start,start+k+1,start+k),(last,last+k,last+k+1)))


def plait():
    from bisect import bisect_left
    colors=[material('Espresso',(.042,.021,.012),.61),
            material('Chestnut',(.066,.032,.017),.59),
            material('BlackTea',(.024,.012,.008),.64),
            material('Auburn',(.096,.047,.024),.61),
            material('Silk',(.133,.072,.038),.58)]
    # Resample by arc length, avoiding tight, regular coils at the collar.
    distance=[0.]
    for i in range(1,401):
        distance.append(distance[-1]+(path(i/400)[0]-path((i-1)/400)[0]).length)
    length=distance[-1]
    def along(s):
        s=min(length,max(0,s))
        i=max(1,bisect_left(distance,s))
        return frame((i-1+(s-distance[i-1])/(distance[i]-distance[i-1]))/400)
    # A single shadowed, flattened backbone disappears behind overlapping fans.
    core=[]
    for i in range(93):
        p,r,u,w=along(length*i/92)
        core.append([p+r*(.755*cos(k*tau/10)*u+.526*sin(k*tau/10)*w) for k in range(10)])
    closed(colors[2],core)
    start=0.
    j=0
    while start<length-1.45:
        sign=(-1)**j
        step=STEP*(.52+.48*along(start)[1]/2.3)*rand(.87,1.12)
        span=min(length-start,step*rand(2.68,3.08))
        phase=rand(-.28,.28)
        # Each broad lock emerges from behind its neighbour and folds inward.
        # Same coordinates drive its incised fibre ridges and the loose edges.
        def section(t):
            p,r,u,w=along(start+t*span)
            swell=sin(t*tau*.5)**.76
            center=.145+.425*sin(t*tau*.5+.54)+.074*sin(t*tau+phase)
            depth=-.145+.57*sin(t*tau*.5-.37)
            c=p+r*(sign*center*u+depth*w)
            twist=sign*(.30*sin(t*tau-1)+phase)
            a=u*cos(twist)+w*sin(twist)
            b=w*cos(twist)-u*sin(twist)
            return c,r*(.175+.39*swell)*a,r*(.15+.27*swell)*b
        rings=[]
        for i in range(18):
            t=i/17
            c,a,b=section(t)
            ring=[]
            for k in range(14):
                angle=tau*k/14
                rib=1+.075*sin(angle*5+3*t)+.061*cos(angle*7+phase)
                ring.append(c+rib*(a*cos(angle)+b*sin(angle)))
            rings.append(ring)
        closed(colors[rng.choice([0,0,0,1,2])],rings)
        # Differently tapered individual filaments fan across each crossing.
        for k in range(28):
            fly=k>=21
            angle=(k/21)*tau+phase if not fly else rand(-.54,3.67)
            twist=rand(-.77,.77)
            h=rand(.005,.017) if fly else rand(.016,.039)
            rise=rand(.19,.84) if fly else rand(.025,.115)
            offset=rand(.01,.13)
            stop=rand(.82,1.)
            pts,thick=[],[]
            for i in range(14):
                f=i/13
                t=offset+(stop-offset)*f
                c,a,b=section(t)
                q=angle+twist*t+.084*sin(9*t+k)
                d=.84+(.21+rise)*sin(tau*f*.5)**.51+.031*cos(17*t+k)
                px=c+(a*cos(q)+b*sin(q))*d
                pts.append(px)
                thick.append(h*(.21+.79*sin(f*tau*.5)**.56))
            tone=rng.choices(colors,[25,27,27,16,5])[0]
            add_tube(tone,pts,thick,3,.56)
        start+=step
        j+=1
    print('Woven locks',j)
    # Finer broken hairs drift along the silhouette across multiple locks.
    # Keep the collar side tucked in, vary the ends to avoid a combed fringe.
    for k in range(97):
        s=rand(.2,length-4)
        duration=min(rand(3.4,10.3),length-s)
        phase=rand(0,tau)
        side=rng.choice([-1,1])
        seed=rand(.45,1.34)
        width=rand(.005,.013)
        pts,radii=[],[]
        for i in range(20):
            t=i/19
            c,r,u,w=along(s+t*duration)
            bulge=sin(tau*t*.5)**.65
            x=.51+.56*bulge+.09*sin(t*9+phase)
            y=.32*sin(5*t+phase)+.24*bulge
            pts.append(c+r*(side*x*u+y*w)+seed*.17*sin(12*t+phase)*w)
            radii.append(width*(.22+.78*bulge))
        add_tube(rng.choice(colors[:4]),pts,radii,3,.73)
    knot=path(1)[0]
    elastic=material('WineThread',(.235,.008,.014),.45)
    shadow=material('ThreadShadow',(.078,.004,.006),.57)
    for k in range(6):
        z=.67-.172*k
        add_tube(shadow if k in (0,5) else elastic,
                 [knot+V((0,-z*.09,z+h)) for h in (.116,.068,-.068,-.116)],
                 [.89,1.003+.035*sin(k),1.007,.906],24,.9)
    # A soft uneven brush below the red tie. Layer in thin filaments.
    for k in range(54):
        a=rand(0,tau)
        far=k>=28
        length=rand(6.2,10.8)
        radius=rand(.13,.81)
        thickness=rand(.009,.033) if far else rand(.104,.252)
        pts,radii=[],[]
        for i in range(23):
            t=i/22
            b=a+.42*sin(4*t)+.22*sin(9*t+a)
            fan=radius*(.8+1.18*sin(t*2.04))+.13*t*sin(t*13+a)
            pts.append(knot+V((fan*cos(b)-.26*sin(4*t),
                               fan*sin(b)-.28*sin(t*3.2)+.34*t*t,.2-length*t)))
            radii.append(thickness*(1.04-.99*t**2.6))
        add_tube(rng.choice(colors if far else colors[:3]),pts,radii,3 if far else 5,.62)


def check():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(BODY),use_image_search=False,use_anim=False)
    body=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    pts=[V((-100*p.x,100*p.y,100*p.z)) for p in (body.matrix_world@v.co for v in body.data.vertices)]
    torso=BVHTree.FromPolygons(pts,[list(f.vertices) for f in body.data.polygons])
    fit=ROOT/'.local/lx-actor/garment/jacket.json'
    clothing={}
    if fit.is_file():
        clothing={p['name']:BVHTree.FromPolygons(p['v'],p['f'],all_triangles=True)
                  for p in json.loads(fit.read_text())}
    for sub in ('ear/fitted','fringe/fringe'):
        for p in json.loads((ROOT/'.local/lx-actor'/(sub+'.json')).read_text()):
            clothing[sub+p['name']]=BVHTree.FromPolygons(p['v'],p['f'],all_triangles=True)
    # Settle the crossing onto the actual illuminated piping. The crown of
    # each eight-vertex section is a support, with a soft falloff to the sides.
    if fit.is_file():
        led=next(p for p in json.loads(fit.read_text()) if p['name']=='LX_OrchidEL')
        rim=[]
        for i in range(0,len(led['v']),8):
            ring=led['v'][i:i+8]
            x,y,z=sum((V(v) for v in ring),V())/len(ring)
            if x<-7 and y<0:
                rim.append((x,y,max(p[2] for p in ring)))
        def support(v):
            x,y,z=v
            if x>-8 or y>0 or not 143.8<z<149:
                return
            surface=max(h+.072-1.07*((x-a)**2+(y-b)**2) for a,b,h in rim)
            # Gently compress the lock on approach, without changing the
            # underlying braid phase, radial ordering or attachment points.
            z-=.215*max(0,1-((x+11.6)/3.95)**2-((y+6.8)/3.85)**2)*max(0,1-((z-146.4)/2.6)**2)
            v[2]=round(z,6)
            gap=surface-z
            if gap>-.25:
                v[2]=round(z+(gap if gap>.25 else (gap+.25)**2),6)
        for part in parts:
            for pt in part['v']:
                support(pt)
    count=0
    clashes=0
    for mat in parts:
        faces,verts=mat['f'],mat['v']
        count+=len(faces)
        tree=BVHTree.FromPolygons(verts,faces,all_triangles=True)
        overlap=tree.overlap(torso)
        assert not overlap,(mat['name'],len(overlap),verts[faces[overlap[0][0]][0]])
        for name,mesh in clothing.items():
            hits=tree.overlap(mesh)
            if hits:
                zs=[verts[faces[a][0]][2] for a,b in hits]
                clashes+=len(hits)
                print("Contact",name,mat['name'],len(hits),min(zs),max(zs))
        edges=set()
        for tri in faces:
            for a,b in zip(tri,tri[1:]+tri[:1]):
                if (b,a) in edges:
                    edges.remove((b,a))
                else:
                    assert (a,b) not in edges
                    edges.add((a,b))
        assert not edges
    print('Braid cm bounds',[(min(vals),max(vals)) for vals in zip(*(v for mat in parts for v in mat['v']))])
    print('Triangles',count,'materials',len(parts))
    assert count<100000 and not clashes
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'braid.json').write_text(json.dumps(parts,separators=(',',':')),encoding='ascii')


if __name__=='__main__':
    plait()
    check()
