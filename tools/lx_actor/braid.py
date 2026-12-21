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
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from neckline import drop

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
    # The opaque underlayers are deliberately diffuse. Reserve the lighter
    # chestnut tones for narrow strands, never a whole crossing.
    colors=[material('Espresso',(.038,.024,.020),.70),
            material('Chestnut',(.057,.035,.027),.65),
            material('BlackTea',(.024,.015,.013),.79),
            material('Auburn',(.078,.045,.035),.64),
            material('Silk',(.097,.065,.047),.58)]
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
    for i in range(73):
        p,r,u,w=along(length*i/72)
        core.append([p+r*(.69*cos(k*tau/10)*u+.418*sin(k*tau/10)*w) for k in range(10)])
    closed(colors[2],core)
    start=0.
    j=0
    while start<length-1.45:
        sign=(-1)**j
        step=STEP*(.52+.48*along(start)[1]/2.3)*rand(.84,1.17)
        span=min(length-start,step*rand(2.77,3.28))
        phase=rand(-.37,.37)
        fullness=rand(.92,1.045)
        roll=rand(-.45,.45)
        drift=rand(-.15,.15)
        # Each broad lock emerges from behind its neighbour and folds inward.
        # Same coordinates drive its incised fibre ridges and the loose edges.
        def section(t):
            p,r,u,w=along(start+t*span)
            swell=sin(t*tau*.5)**.76
            center=.09+.456*sin(t*tau*.5+.58+drift)+.072*sin(t*tau+phase)
            depth=-.18+.595*sin(t*tau*.5-.31)+.04*sin(t*tau+phase)
            c=p+r*(sign*center*u+depth*w)
            twist=sign*(.30*sin(t*tau-1)+phase)
            a=u*cos(twist)+w*sin(twist)
            b=w*cos(twist)-u*sin(twist)
            return c,r*(.09+.50*fullness*swell)*a,r*(.08+.35*swell)*b
        # More samples on the outward arc. Sweep the shallow longitudinal
        # grooves with the lock so the highlights follow the weave.
        angles=[k*tau/48 for k in range(24)]+[tau*(.5+k/16) for k in range(8)]
        ribs=[rand(.955,1.048) for _ in angles]
        def surface(t,q):
            return q+roll*(t-.5)+.105*sin(5*t+phase)*sin(q+.73)
        rings=[]
        for i in range(14):
            t=i/13
            c,a,b=section(t)
            ring=[]
            for k,q in enumerate(angles):
                angle=surface(t,q)
                rib=ribs[k]+.016*sin(7*q+5*t+phase)
                ring.append(c+rib*(a*cos(angle)+b*sin(angle)))
            rings.append(ring)
        closed(colors[rng.choice([0,0,0,2])],rings)
        # Differently tapered individual filaments fan across each crossing.
        for k in range(35):
            fly=k>=30
            # Strands cluster in twos and threes. Drift across grooves
            # slightly and tuck both ends into the body of the same lock.
            if not k%3:
                cluster=(k/30)*3.57-.19+rand(-.06,.06)
                sweep=rand(-.27,.27)
            angle=cluster+rand(-.09,.09) if not fly else rand(-.54,3.67)
            twist=sweep+rand(-.08,.08) if not fly else rand(-.52,.52)
            h=rand(.005,.010) if fly else rand(.009,.021)
            rise=rand(.15,.49) if fly else rand(.014,.076)
            offset=rand(.015,.20)
            stop=rand(.80,.985)
            pts,thick=[],[]
            for i in range(11):
                f=i/10
                t=offset+(stop-offset)*f
                c,a,b=section(t)
                q=surface(t,angle+twist*(t-.5)+.044*sin(8*t+k))
                d=.87+(.16+rise)*sin(tau*f*.5)**.36+.018*cos(12*t+k)
                px=c+(a*cos(q)+b*sin(q))*d
                pts.append(px)
                thick.append(h*(.21+.79*sin(f*tau*.5)**.56))
            tone=rng.choices(colors,[18,28,25,21,8])[0]
            add_tube(tone,pts,thick,3,.78)
        start+=step
        j+=1
    print('Woven locks',j)
    # Finer broken hairs drift along the silhouette across multiple locks.
    # Keep the collar side tucked in, vary the ends to avoid a combed fringe.
    for k in range(62):
        s=rand(.2,length-4)
        duration=min(rand(3.4,10.3),length-s)
        phase=rand(0,tau)
        side=rng.choice([-1,1])
        seed=rand(.45,1.34)
        width=rand(.004,.010)
        pts,radii=[],[]
        for i in range(16):
            t=i/15
            c,r,u,w=along(s+t*duration)
            bulge=sin(tau*t*.5)**.65
            x=.51+(.37+.19*seed)*bulge+.09*sin(t*9+phase)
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
    for k in range(66):
        a=rand(0,tau)
        far=k>=24
        tail=rand(6.2,10.8)
        radius=rand(.13,.81)
        thickness=rand(.006,.019) if far else rand(.098,.219)
        pts,radii=[],[]
        for i in range(17):
            t=i/16
            b=a+.42*sin(4*t)+.22*sin(9*t+a)
            fan=radius*(.8+1.18*sin(t*2.04))+.13*t*sin(t*13+a)
            pts.append(knot+V((fan*cos(b)-.26*sin(4*t),
                               fan*sin(b)-.28*sin(t*3.2)+.34*t*t,.2-tail*t)))
            radii.append(thickness*(1.04-.99*t**2.6))
        add_tube(rng.choice(colors if far else colors[:3]),pts,radii,3 if far else 5,.62)


def nape():
    """Sweep staggered locks into the nape instead of ending at the hair tie."""
    for k in range(2,7):
        side=1 if k%2 else -1
        z0=162.48-1.37*k+.13*sin(k*2.1)
        offset=-.052*k*k
        # Start inside the native swept groom. Fan out, cross, then tuck
        # behind the adjoining lock. Slightly different depth on each pass.
        a=V((side*(4.7-.11*k),4.1,z0))
        b=V((side*(4.6-.16*k)+offset*.36,8.34+.16*sin(k*3),z0-1.27))
        c=V((side*.86+offset,10.68-.10*k,z0-2.58+.22*cos(k)))
        d=V((-side*.87+offset,5.78,z0-4.75))
        if k==6:
            c.x=-2.55
            d=V((-3.64,6.7,151.68))
        if k==5:
            d=V((-2.95,6.19,151.59))
        rings=[]
        frames=[]
        for i in range(15):
            t=i/14
            r=1-t
            p=a*r**3+3*b*r*r*t+3*c*r*t*t+d*t**3
            tangent=((b-a)*r*r+2*(c-b)*r*t+(d-c)*t*t).normalized()
            lateral=tangent.cross(V((0,1,0))).normalized()
            normal=lateral.cross(tangent)
            s=.21+.82*sin(t*tau/2)**.74
            u=lateral*(1.13+.19*sin(k))*s
            v=normal*(.73+.12*sin(k*2.1))*s
            frames.append((p,u,v))
            rings.append([p+u*cos(q*tau/12)+v*sin(q*tau/12) for q in range(12)])
        closed(parts[1 if k in (2,3,5) else 0],rings)
        for j in range(12):
            angle=(j+.32)*tau/24+rand(-.12,.12)
            pts=[]
            for i,(p,u,v) in enumerate(frames):
                q=angle+.38*sin(i*.3+k*.84+j*.11)
                pts.append(p+(u*cos(q)+v*sin(q))*(.89+(.18+.06*sin(j))*sin(i*tau/28)))
            add_tube(parts[rng.choice((0,1,3,4))],pts,[.021*max(.08,sin(i*tau/28)) for i in range(15)],3,.6)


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
            descent=drop(y,z)
            v[2]=round(z-descent,6)
            if x>-8 or y>0 or not 143.8<z<149:
                return
            surface=max(h+.072-1.07*((x-a)**2+(y-b)**2) for a,b,h in rim)
            # Gently compress the lock on approach, without changing the
            # underlying braid phase, radial ordering or attachment points.
            z-=.215*max(0,1-((x+11.6)/3.95)**2-((y+6.8)/3.85)**2)*max(0,1-((z-146.4)/2.6)**2)
            z-=descent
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
    nape()
    check()
