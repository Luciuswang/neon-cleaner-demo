"""Blender 5.3 background. Tapered, swept middle part and temple wisps.
The head and output share world centimetres, -Y forward and -X actor left.
"""
from pathlib import Path
from math import tau, sin, cos
from random import Random
import json

import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[2]/'.local/lx-actor'
HEAD=ROOT/'fit/Latest_Head.fbx'
OUT=ROOT/'fringe/fringe.json'
rng=Random(38419)
rnd=rng.uniform
# The existing assembly binds exactly these four slots, in this order.
materials=[dict(name='Fringe_'+name,color=rgb,rough=rough,metal=0,glow=0,v=[],f=[])
           for name,rgb,rough in [('NearBlack',(.012,.007,.006),.61),
                                  ('Coffee',(.024,.013,.010),.59),
                                  ('Brown',(.043,.023,.015),.58),
                                  ('Chestnut',(.064,.033,.019),.56)]]
roots={m['name']:[] for m in materials}

# Count, clump spread, strand width in cm, hand-shaped centre guides.
# Positive X guides are mirrored, then independently broken up per side.
GUIDES=[
    (27,.44,.036,[(.17,-8.34,162.27),(.91,-9.08,163.09),(2.35,-8.94,163.54),
                  (3.88,-8.05,163.18),(5.71,-6.45,162.49),(6.63,-4.08,161.9),
                  (6.91,-1.21,161.07),(6.69,.85,160.66)]),
    (24,.39,.032,[(.06,-8.72,161.9),(.95,-9.47,162.55),(2.27,-9.51,162.78),
                 (3.8,-8.69,162.45),(5.15,-7.18,161.32),(6.21,-5.48,160.17),
                 (6.89,-3.19,159.29),(7.18,-.85,158.76),(7.05,.48,158.68)]),
    (28,.32,.032,[(.24,-8.91,161.67),(1.25,-9.77,162.11),(2.62,-9.66,162.04),
                  (3.73,-9.07,161.44),(5.12,-7.61,160.18),(6.04,-6.08,158.79),
                  (6.62,-4.58,158.2),(7.14,-2.54,157.97),(7.13,-1.12,158.16)]),
    (34,.31,.025,[(.26,-8.73,161.6),(1.53,-9.86,161.8),(2.94,-9.71,161.1),
                  (4.25,-8.98,159.86),(5.21,-7.98,158.45),(5.85,-7.03,156.6),
                  (6.08,-6.41,154.47),(6.45,-5.75,152.84),(6.32,-5.5,151.33)]),
    (15,.21,.021,[(2.22,-8.49,161.33),(3.52,-9.24,160.69),(4.58,-8.98,159.36),
                  (5.31,-8.24,157.67),(5.52,-7.88,155.76),(5.95,-7.3,153.6),
                  (6.43,-6.71,151.97),(6.59,-6.74,149.84),(6.32,-6.89,148.1)]),
    (22,.32,.023,[(4.71,-6.83,161.49),(5.71,-6.92,160.17),(6.24,-6.16,158.01),
                  (6.76,-5.14,156.07),(6.86,-4.51,154.22),(6.67,-4.61,152.49),
                  (6.51,-4.65,151.39),(6.71,-4.96,150.16)]),
    (15,.33,.019,[(5.65,-3.8,160.16),(6.76,-4.46,158.94),(7.12,-3.96,157.44),
                  (7.08,-3.55,155.27),(7.28,-3.23,153.55),(7.09,-3.51,151.65),
                  (6.97,-3.91,150.19)]),
    (7,.17,.017,[(1.32,-8.83,161.45),(2.56,-9.87,160.95),(3.45,-9.9,159.97),
                 (4.07,-9.61,158.78),(4.77,-9.13,157.48),(5.41,-8.49,156.41),
                 (5.51,-8.16,155.41)]),
    # Swept rows start along the centre part, lift, and fold back into the
    # bound groom. Staggered crests avoid one continuous outer contour.
    (34,.39,.035,[(.24,-8.38,162.28),(.64,-8.99,163.48),(1.89,-8.58,164.32),
                  (3.52,-7.92,164.26),(5.21,-6.49,163.35),(6.29,-4.38,162.07),
                  (6.95,-1.88,161.23),(6.76,.78,160.7)]),
    (39,.45,.037,[(.18,-8.09,162.91),(.81,-8.31,164.13),(2.15,-7.82,165.21),
                  (3.69,-6.94,165.34),(5.21,-5.38,164.41),(6.57,-3.1,162.84),
                  (7.07,-.59,161.36),(6.72,1.41,160.58)]),
    (38,.44,.039,[(.23,-7.66,163.21),(.58,-7.8,164.54),(1.92,-7.09,165.94),
                  (3.23,-5.99,166.09),(4.84,-4.23,165.22),(5.99,-2.08,164.18),
                  (6.92,.31,162.38),(6.49,2.85,161.36)]),
    (46,.42,.038,[(.15,-6.73,163.92),(.49,-6.59,165.22),(1.53,-5.73,166.34),
                  (2.91,-4.23,166.69),(4.44,-2.97,166.03),(5.91,-1.21,164.78),
                  (6.6,1.36,163.03),(6.25,3.58,161.13)]),
    (43,.38,.037,[(.26,-5.74,164.36),(.54,-5.01,165.74),(1.35,-3.9,166.83),
                  (2.47,-2.16,167.01),(3.83,-.61,166.38),(5.15,1.1,165.22),
                  (5.81,3.25,163.6),(5.85,5,161.73)]),
    (37,.36,.037,[(.13,-4.27,164.98),(.41,-3.12,166.05),(.97,-1.96,166.81),
                  (2.06,-.51,166.92),(3.16,1.29,166.55),(4.4,3.23,165.22),
                  (5.28,4.84,163.35),(5.18,6.61,160.54)]),
    # Soft return over the vertex behind the part. Offset roots and tips
    # let the two fans cross the centreline only at the back of the crown.
    (23,.42,.032,[(.21,-2.37,165.19),(.17,-1.23,166.07),(.12,.15,166.78),
                  (.63,1.88,166.93),(1.55,3.52,166.28),(2.39,4.97,165.08),
                  (3.34,6.41,163.39),(3.68,7.39,161.08)]),
]


def spline(points,t):
    x=t*(len(points)-1)
    i=min(int(x),len(points)-2)
    t=x-i
    a,b,c,d=[points[min(len(points)-1,max(0,j))] for j in range(i-1,i+3)]
    return b+.5*t*((c-a)+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)))


def cm(v):
    return V((-100*v.x,100*v.y,100*v.z))


def strand(mat,path,widths,seed):
    # Thin lenticular section. Flat broad sides, no round cores.
    verts,faces=mat['v'],mat['f']
    start=len(verts)
    roots[mat['name']].append(len(faces))
    w=None
    for i,(p,r) in enumerate(zip(path,widths)):
        tangent=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        if w is None:
            w=tangent.cross(V((0,1,0))).normalized()
        else:
            w=(w-tangent*tangent.dot(w)).normalized()
        n=tangent.cross(w)
        rot=.35*sin(i*.21+seed)+.23*cos(seed)
        wide=(w*cos(rot)+n*sin(rot))*r
        thin=(n*cos(rot)-w*sin(rot))*r*.31
        for delta in (wide,thin,-wide,-thin):
            verts.append([round(v,6) for v in p+delta])
        if i:
            b=len(verts)-8
            for j in range(4):
                k=(j+1)%4
                faces.extend([(b+j,b+k,b+k+4),(b+j,b+k+4,b+j+4)])
    end=len(verts)-4
    faces.extend([(start,start+2,start+1),(start,start+3,start+2),
                  (end,end+1,end+2),(end,end+2,end+3)])


def groom(tree,sign,idx,guide):
    count,spread,width,points=guide
    # Different distribution and length to avoid mirrored loops.
    long=3<=idx<=7
    crown=idx>=8
    if sign<0 and long:
        count=int(.72*count)
    if sign>0 and crown:
        count+=6
    guides=[]
    for j,(x,y,z) in enumerate(points):
        f=j/(len(points)-1)
        x=sign*x-.14*(1-f)
        if long:
            x+=(-.32 if sign>0 else -.18)*sin(4*f+idx)*f
            if sign<0:
                z+=(1.93 if idx==4 else .88)*f*f
                y+=.4*f
            elif idx==4:
                x+=.49*f
                y-=.35*f
        elif crown:
            z+=(.22 if sign>0 else -.08)*sin(3.14*f)+.13*sin(7*f+sign*idx)*sin(3.14*f)
            y+=sign*.31*sin(4*f+idx)
            x+=sign*.17*sin(6*f+idx)*sin(3.14*f)
        elif sign>0:
            z+=.15*sin(3*f)
        guides.append(V((x,y,z)))
    # Bridge neighbouring rows in depth, so the profile shows a single
    # broken silhouette even where the native side part falls away.
    fill=29 if crown else (26 if idx<=2 and sign>0 else 0)
    bridge=idx+1 if idx in (0,1,2,8,9,10,11,12,13) else idx-1
    neighbour=[V((sign*x-.14,y,z)) for x,y,z in GUIDES[bridge][3]]
    for j in range(count+fill):
        inner=j>=count
        stray=not inner and (j%13==0 if crown else j%7==0)
        blend=rnd(.18,.88) if inner else rnd(.0,.36)
        back=rnd(1.46,2.52)
        emerge=rnd(.38,.59)
        offset=rnd(-.46,.8)
        bend=idx*3.28+sign*1.74+(j//9)*1.37
        sink=rnd(.58,1.06) if inner else rnd(.18,.53)
        a=rnd(0,tau)
        phi=rnd(0,tau)
        radius=(1.5 if stray else rnd(.14,1.06))*spread
        tip=rnd(.81,.99) if long else rnd(.91,1.)
        if stray:
            tip=rnd(.69,1.)
        half=.5*width*(rnd(.36,.72) if stray else rnd(.63,1.16))
        if long:
            half*=.85
        if inner:
            half*=1.52
        samples=25 if inner else (40 if long else 32)
        lift=rnd(.2,.47) if stray else rnd(-.13,.09)
        sweep=rnd(-.21,.27)
        # Keep a continuous local frame when the lock turns toward the ears.
        u=None
        coords=[]
        widths=[]
        for i in range(samples+1):
            t=i/samples
            v=t*tip
            p=spline(guides,v)
            if crown or idx<=3:
                weight=blend if crown or idx<2 else blend*max(0.,1-v*2.2)
                p=p.lerp(spline(neighbour,v),weight)
            tangent=(spline(guides,min(1,v+.003))-spline(guides,max(0,v-.003))).normalized()
            if u is None:
                u=tangent.cross(V((0,1,0))).normalized()
            else:
                u=(u-tangent*tangent.dot(u)).normalized()
            w=tangent.cross(u)
            # Loosen the tips, with a coherent low-frequency bend per hair.
            theta=a+.44*sin(t*4.2+phi)+.14*sin(t*13+phi)
            drift=radius*(.44+.58*sin(2.49*t)+(.96*t*t if long else .13*t))
            p+=(u*cos(theta)+w*sin(theta))*drift
            p.z+=.055*sin(11*t+a)*t
            if long and idx in (3,4,5):
                p.x+=.27*sin(9*t+idx+sign)*t
                p.y-=.45*t*t
                p.z-=(1.75+.59*sin(phi))*t**2
            arch=sin(3.14*t)
            if idx<=4 or idx==7:
                # Root the lower sweeps well behind the existing hairline.
                # Their irregular lengths emerge inside the bound hair.
                base=max(0.,1-v/emerge)**1.42
                p.y+=back*base
                p.z+=(back*.79+.28)*base
                p.x+=sign*(.56+offset)*base
                p.z+=.15*sin(t*10+bend)*arch
                p.y+=.12*sin(t*12+bend)*arch
            if crown:
                if idx in (8,9):
                    root_falloff=max(0.,1-v/.32)**1.5
                    p.y+=back*.52*root_falloff
                    p.z+=back*.32*root_falloff
                p.z+=lift*arch+.12*sin(11*t+bend)*arch
                p.x+=sweep*arch+offset*max(0.,1-v*2.1)
                p.y+=.18*sin(t*12+bend)*arch
            elif long:
                p.x+=sign*(sweep*arch+.12*sin(7*t+phi)*t)
                if idx==4:
                    p.x+=sign*sweep*t*t*1.9
            p.y-=(.32 if stray else .07)*arch
            if i==0:
                # Embed every root just inside the actual head, including
                # outlying temple wisps whose guides begin in open air.
                hit,normal,_,_=tree.find_nearest(p)
                p=hit-normal*.09
            else:
                hit,normal,_,distance=tree.find_nearest(p)
                clearance=min(1.,t*7)*(.091+.041*sin(a))+.018
                if crown:
                    depth=(p-hit).dot(normal)
                    if depth>clearance:
                        p-=normal*min(sink*min(1.,t*5),depth-clearance)
                if (p-hit).dot(normal)<clearance:
                    p=hit+normal*clearance
            coords.append(p)
            widths.append(max(.0018,half*(.3+.7*min(1,t*3))*(1-.92*t**3.5)*(.88+.12*sin(a+t*6))))
        # Blend the flight path after scalp projection, leaving the root seated.
        for _ in range(2):
            coords=[coords[0]]+[coords[k]*.58+(coords[k-1]+coords[k+1])*.21
                                for k in range(1,len(coords)-1)]+[coords[-1]]
        weights=[19,40,32,9] if crown else [23,39,31,7]
        mat=rng.choices(materials,weights=[46,42,11,1] if inner else weights)[0]
        strand(mat,coords,widths,phi)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(HEAD),use_image_search=False,use_anim=False)
    obj=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
    verts=[cm(obj.matrix_world@v.co) for v in obj.data.vertices]
    tree=BVHTree.FromPolygons(verts,[list(f.vertices)[::-1] for f in obj.data.polygons])
    for side in [-1,1]:
        for idx,guide in enumerate(GUIDES):
            groom(tree,side,idx,guide)
    active=materials
    count=0
    for m in active:
        hair=BVHTree.FromPolygons(m['v'],m['f'],all_triangles=True)
        hits=hair.overlap(tree)
        touched={i for i,j in hits}
        for first in roots[m['name']]:
            if touched.isdisjoint(range(first,first+8*5)):
                raise ValueError(('Detached root',m['name'],first))
        if hits:
            z=[m['v'][m['f'][i][0]][2] for i,j in hits]
            print('Root contact',m['name'],len(hits),min(z),max(z))
        count+=len(m['f'])
    allv=[pt for m in active for pt in m['v']]
    print('Bounds',[(min(v),max(v)) for v in zip(*allv)])
    print('Temple clearance',min(abs(x) for x,y,z in allv if 154<z<157))
    print('Triangle count',count)
    print('Seated roots',sum(map(len,roots.values())))
    OUT.parent.mkdir(exist_ok=True,parents=True)
    OUT.write_text(json.dumps(active,separators=(',',':')),encoding='ascii')


if __name__=='__main__':
    main()
