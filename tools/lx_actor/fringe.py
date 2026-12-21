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
# Linear diffuse tints from deep natural brown to occasional copper catchlights.
materials=[dict(name='Fringe_'+name,color=rgb,rough=rough,metal=0,glow=0,v=[],f=[])
           for name,rgb,rough in [('NearBlack',(.012,.007,.006),.61),
                                  ('Coffee',(.024,.013,.010),.59),
                                  ('Brown',(.043,.023,.015),.58),
                                  ('Chestnut',(.064,.033,.019),.56),
                                  ('Glint',(.099,.054,.031),.58)]]

# Count, clump spread, strand width in cm, hand-shaped centre guides.
# Positive X guides are mirrored, then independently broken up per side.
GUIDES=[
    (32,.48,.055,[(.17,-8.34,162.27),(.91,-9.08,163.09),(2.35,-8.94,163.54),
                  (3.88,-8.05,163.18),(5.71,-6.45,162.49),(6.63,-4.08,161.9),
                  (6.91,-1.21,161.07),(6.69,.85,160.66)]),
    (27,.43,.05,[(.06,-8.72,161.9),(.95,-9.47,162.55),(2.27,-9.51,162.78),
                 (3.8,-8.69,162.45),(5.15,-7.18,161.32),(6.21,-5.48,160.17),
                 (6.89,-3.19,159.29),(7.18,-.85,158.76),(7.05,.48,158.68)]),
    (25,.32,.047,[(.24,-8.91,161.67),(1.25,-9.77,162.11),(2.62,-9.66,162.04),
                  (3.73,-9.07,161.44),(5.12,-7.61,160.18),(6.04,-6.08,158.79),
                  (6.62,-4.58,158.2),(7.14,-2.54,157.97),(7.13,-1.12,158.16)]),
    (17,.21,.033,[(.26,-8.73,161.6),(1.53,-9.86,161.8),(2.94,-9.71,161.1),
                  (4.25,-8.98,159.86),(5.21,-7.98,158.45),(5.85,-7.03,156.6),
                  (6.08,-6.41,154.47),(6.45,-5.75,152.84),(6.32,-5.5,151.33)]),
    (11,.21,.024,[(2.22,-8.49,161.33),(3.52,-9.24,160.69),(4.58,-8.98,159.36),
                  (5.31,-8.24,157.67),(5.52,-7.88,155.76),(5.95,-7.3,153.6),
                  (6.43,-6.71,151.97),(6.59,-6.74,149.84),(6.32,-6.89,148.1)]),
    (14,.29,.027,[(4.71,-6.83,161.49),(5.71,-6.92,160.17),(6.24,-6.16,158.01),
                  (6.76,-5.14,156.07),(6.86,-4.51,154.22),(6.67,-4.61,152.49),
                  (6.51,-4.65,151.39),(6.71,-4.96,150.16)]),
    (13,.27,.021,[(5.65,-3.8,160.16),(6.76,-4.46,158.94),(7.12,-3.96,157.44),
                  (7.08,-3.55,155.27),(7.28,-3.23,153.55),(7.09,-3.51,151.65),
                  (6.97,-3.91,150.19)]),
    (7,.17,.017,[(1.32,-8.83,161.45),(2.56,-9.87,160.95),(3.45,-9.9,159.97),
                 (4.07,-9.61,158.78),(4.77,-9.13,157.48),(5.41,-8.49,156.41),
                 (5.51,-8.16,155.41)]),
    (9,.32,.018,[(.36,-8.17,162.19),(.49,-8.55,163.1),(1.02,-8.03,164.1),
                 (2.31,-6.74,165.03),(3.87,-4.4,165.02),(4.63,-2.14,164.52)]),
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
    # The main groom supplies bulk. Only wisps break through its outer roots.
    count=[9,10,11,13,9,10,9,4,4][idx]
    width*=.76 if idx<3 else .85
    if sign>0 and idx==4:
        count=6
    guides=[]
    for j,(x,y,z) in enumerate(points):
        f=j/(len(points)-1)
        x=sign*x+.112*(1-f)
        if long:
            x+=(-.25 if sign>0 else -.13)*sin(4*f+idx)*f
            if sign>0:
                z+=(1.32 if idx==4 else -.61)*f*f
                y+=.37*f
        elif sign<0:
            z+=.21*sin(3*f)
        if idx in (0,1,2,3,7,8):
            bury=max(0.,1-1.96*f)**1.58
            y+=2.48*bury
            z+=1.42*bury
            x+=sign*.81*bury
        guides.append(V((x,y,z)))
    for j in range(count):
        stray=(j%6==0)
        a=rnd(0,tau)
        phi=rnd(0,tau)
        radius=(1.73 if stray else rnd(.15,1.1))*spread
        tip=rnd(.81,.99) if long else rnd(.91,1.)
        if stray:
            tip=rnd(.69,1.)
        half=.5*width*(rnd(.36,.72) if stray else rnd(.63,1.16))
        samples=42 if long else 38
        rnd_bias=rnd(.28,.88)
        seat=rnd(.17,.34) if idx in (0,1,2,3,7,8) else rnd(.07,.15)
        coords=[]
        widths=[]
        for i in range(samples+1):
            t=i/samples
            v=t*tip
            p=spline(guides,v)
            tangent=(spline(guides,min(1,v+.003))-spline(guides,max(0,v-.003))).normalized()
            u=tangent.cross(V((0,1,0))).normalized()
            w=tangent.cross(u)
            # Loosen the tips, with a coherent low-frequency bend per hair.
            theta=a+.44*sin(t*4.2+phi)+.14*sin(t*13+phi)
            drift=radius*(.44+.58*sin(2.49*t)+(.96*t*t if long else .13*t))
            p+=(u*cos(theta)+w*sin(theta))*drift
            p.z+=.055*sin(11*t+a)*t
            p.y-=(.29 if stray else .09)*sin(3.14*t)
            if t<seat:
                p.y+=(1-t/seat)*rnd_bias
            if t>=seat:
                hit,normal,_,distance=tree.find_nearest(p)
                clearance=min(1.,(t-seat)*6)*(.083+.045*sin(a))-.015
                if (p-hit).dot(normal)<clearance:
                    p=hit+normal*clearance
            coords.append(p)
            widths.append(max(.0018,half*(.3+.7*min(1,t*3))*(1-.92*t**3.5)*(.88+.12*sin(a+t*6))))
        # Blend the flight path after scalp projection, leaving the root seated.
        for _ in range(2):
            coords=[coords[0]]+[coords[k]*.58+(coords[k-1]+coords[k+1])*.21
                                for k in range(1,len(coords)-1)]+[coords[-1]]
        mat=rng.choices(materials,weights=[30,38,23,8,1])[0]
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
    active=[m for m in materials if m['f']]
    count=0
    for m in active:
        hair=BVHTree.FromPolygons(m['v'],m['f'],all_triangles=True)
        hits=hair.overlap(tree)
        if hits:
            z=[m['v'][m['f'][i][0]][2] for i,j in hits]
            print('Root contact',m['name'],len(hits),min(z),max(z))
        count+=len(m['f'])
    allv=[pt for m in active for pt in m['v']]
    print('Bounds',[(min(v),max(v)) for v in zip(*allv)])
    print('Temple clearance',min(abs(x) for x,y,z in allv if 154<z<157))
    print('Triangle count',count)
    OUT.parent.mkdir(exist_ok=True,parents=True)
    OUT.write_text(json.dumps(active,separators=(',',':')),encoding='ascii')


if __name__=='__main__':
    main()
