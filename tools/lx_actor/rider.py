"""Blender 5.3 background tailoring, no render.
blender -b --factory-startup --python-exit-code 1 -P tools/lx_actor/rider.py -- [body.fbx]
rider.json uses cm, Z up, -Y anterior, +X anatomical right. The FBX is
a static fitting preview in the input coordinate system, without the body.
"""
import bpy
import bmesh
import json
import sys
import numpy as np
from pathlib import Path
from math import sin, cos, pi, tau, radians
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

root = Path(__file__).resolve().parents[2]
out = root/'.local/lx-actor/rider'
out.mkdir(exist_ok=True, parents=True)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
src = Path(args[0]).resolve() if args else root/'.local/private-sources/metahuman-rider-2026-11-09/body-fitting.fbx'
if not bpy.app.background:
    raise RuntimeError('Use Blender background mode')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(src), use_image_search=False, use_anim=False)
meshes = [o for o in bpy.context.scene.objects if o.type=='MESH']
body = max(meshes,key=lambda o:len(o.data.vertices) if o.dimensions.z>.8 else 0)
arm = body.find_armature() or next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
bones = {b.name.split(':')[-1]:arm.matrix_world@b.head_local*100 for b in arm.data.bones}
sign = 1 if bones['hand_r'].x>0 else -1
front = -1 if bones['ball_r'].y>bones['foot_r'].y else 1
def canonical(v):
    return V((v.x*sign,v.y*front,v.z))
bones = {n:canonical(v) for n,v in bones.items()}
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
scale = bones['pelvis'].z/95.45
assert .75 < scale < 1.3
bones = {n:v/scale for n,v in bones.items()}
bm = bmesh.new()
bm.from_mesh(body.data)
for v in bm.verts:
    v.co = canonical(body.matrix_world@v.co)*(100/scale)
if sign*front<0:
    bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.002)
bmesh.ops.triangulate(bm,faces=list(bm.faces))
bm.normal_update()
bm.verts.index_update()
bodytree = BVHTree.FromBMesh(bm)
print('BODY',body.name,len(bm.verts),len(bm.faces),sign,front,scale)
groups = []
def mat(name,color,metal=0,rough=.38,glow=0):
    groups.append(dict(name=name,color=color,metal=metal,rough=rough,glow=glow,v=[],f=[]))
    return groups[-1]
leather = mat('LX_Rider_Hide',[.026,.022,.025],.04,.51)
panel = mat('LX_Rider_Satin',[.054,.044,.044],.09,.415)
rubber = mat('LX_Rider_Rubber',[.008,.007,.009],.02,.61)
armor = mat('LX_Rider_Carbon',[.041,.039,.042],.38,.39)
gun = mat('LX_Rider_Titanium',[.10,.093,.095],.82,.31)
alloy = mat('LX_Rider_Nickel',[.37,.335,.315],.87,.23)
thread = mat('LX_Rider_Piping',[.179,.132,.103],.18,.54)
rose = mat('LX_Rider_Fuchsia',[.56,.004,.112],.33,.31)
red = mat('LX_Rider_Lanyard',[.315,.006,.011],.06,.45)
aqua = mat('LX_Rider_Cyan',[.027,.87,.86],.03,.25,3.3)
def vert(m,p):
    m['v'].append(tuple(p*scale))
    return len(m['v'])-1
def tri(m,i,j,k):
    a,b,c = (V(m['v'][v]) for v in (i,j,k))
    if (b-a).cross(c-a).length_squared>1e-10:
        m['f'].append((i,j,k))
def mesh(m,rows,closed=False,caps=False,flip=False):
    rings = [[vert(m,p) for p in row] for row in rows]
    if flip:
        rings.reverse()
    for a,b in zip(rings,rings[1:]):
        for j in range(0 if closed else 1,len(a)):
            tri(m,a[j-1],a[j],b[j])
            tri(m,a[j-1],b[j],b[j-1])
    if caps:
        for r in (rings[0][::-1],rings[-1]):
            for j in range(2,len(r)):
                tri(m,r[0],r[j-1],r[j])
def polar(a):
    return V((sin(a),-cos(a),0))
def rod(m,points,r,seg=7,cap=True):
    pts = [V(p) for p in points]
    rows=[]
    for j,p in enumerate(pts):
        t=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
        if not j:
            u=t.orthogonal().normalized()
        v=t.cross(u).normalized()
        u=v.cross(t).normalized()
        rr=r if isinstance(r,(float,int)) else r[j]
        rows.append([p+(u*cos(tau*i/seg)+v*sin(tau*i/seg))*rr for i in range(seg)])
    mesh(m,rows,True,cap)
def plate(m,p,x,y,z,w,d,h,chamfer=.13):
    # x,y,z are right handed orthogonal local axes.
    a,b=w*.5,d*.5
    e=min(a*.55,b*.55,chamfer)
    ring=[(a-e,-b),(a,-b+e),(a,b-e),(a-e,b),(-a+e,b),(-a,b-e),(-a,-b+e),(-a+e,-b)]
    mesh(m,[[p+x*(s*i)+y*(s*j)+z*k for i,j in ring] for k,s in
            [(-h*.5,.91),(-h*.31,1),(h*.31,1),(h*.5,.91)]],True,True)
def clip(poly,values):
    result=[]
    for i,b in enumerate(poly):
        a=poly[i-1]
        u,v=values[i-1],values[i]
        if (u<0)!=(v<0):
            result.append(a.lerp(b,u/(u-v)))
        if v>=0:
            result.append(b)
    return result

# Shell cut from the fitted body. Reuse shared vertices to preserve smooth tangents.
limits = {}
for side,suffix in [(1,'r'),(-1,'l')]:
    wrist=bones['hand_'+suffix]
    elbow=bones['lowerarm_'+suffix]
    axis=(wrist-elbow).normalized()
    limits[side]=(wrist,axis,(wrist-elbow).length)
def waist(p):
    return 101.15+max(-1,min(1,p.y/10))*.72
cache={}
for f in bm.faces:
    c=f.calc_center_median()
    if c.z>110 or c.z<12: continue
    hand=abs(c.x)>25
    if hand:
        wrist,axis,_=limits[1 if c.x>0 else -1]
        dst=[(v.co-wrist).dot(axis) for v in f.verts]
        if max(dst)<-1.7 or min(dst)>10: continue
        thickness=.23
        material=leather
    else:
        thickness=.52
        material=leather
    def ease(v):
        if hand:
            return thickness
        x,y,z=v.co
        # Angled compression folds soften the hip and knee silhouette.
        t=abs(x)-10
        w=max(0,1-abs(t)/8)
        hip=max(0,1-abs(z-84)/6)
        knee=max(0,1-abs(z-58)/5)
        calf=max(0,1-abs(z-36)/5)
        return thickness+w*(.15*hip*sin(2.1*z-.83*t+.13*y)+
                            .12*knee*sin(3.12*z+.57*t)+.10*calf*cos(3*z-.52*t))
    poly=[v.co+v.normal*ease(v) for v in f.verts]
    if hand:
        poly=clip(poly,[d+1.7 for d in dst])
        poly=clip(poly,[9.5-(p-wrist).dot(axis) for p in poly])
    else:
        poly=clip(poly,[waist(p)-p.z for p in poly])
        poly=clip(poly,[p.z-13 for p in poly])
    if len(poly)<3: continue
    ids=[]
    for p in poly:
        key=tuple(round(x,5) for x in p)
        if key not in cache:
            cache[key]=vert(material,p)
        ids.append(cache[key])
    for j in range(2,len(ids)):
        tri(material,ids[0],ids[j-1],ids[j])

def skin(origin,direction,margin):
    p,n,_,_=bodytree.ray_cast(origin,direction,32)
    if p is None:
        raise ValueError(('open body cross section',origin,direction))
    return p+direction*margin
def leg(d,z,angle,margin=.78):
    if z<47:
        x=np.interp(z,[12,24,34,47],[13,12.6,11.8,10.4])
        y=np.interp(z,[12,24,34,47],[.4,1.3,1,-.95])
    else:
        x=np.interp(z,[47,56,68,83],[10.4,9.4,9.5,10])
        y=np.interp(z,[47,56,68,83],[-.95,-2.1,-2.8,-1])
    return skin(V((d*x,y,z)),polar(angle),margin)
def belt(a,t=0,h=1.05):
    z=99.25-.72*cos(a)+t
    return skin(V((0,-2.4,z)),polar(a),h)
turn=np.linspace(-pi,pi,80,endpoint=False)
mesh(leather,[[belt(a,t,h) for a in turn] for t,h in
              [(-2.1,.46),(-2.08,1.03),(-1.96,1.16),(0,1.2),(1.96,1.16),(2.08,1.03),(2.1,.28)]],True)
for t in (-1.78,1.78):
    rod(thread,[belt(a,t,1.19) for a in np.linspace(-pi,pi,100)],.043,5)
for a in (-2.52,-1.5,-.65,.65,1.5,2.52):
    mesh(panel,[[belt(u,t,h) for u in (a-.051,a,a+.051)]
                for t,h in [(-2.9,.53),(-2,1.42),(0,1.49),(2,1.4),(2.1,.35)]])
    p=belt(a,-1.54,1.5)
    rod(gun,[p,p+polar(a)*.15],.23,10)
c=belt(0,0,1.56)
plate(rubber,c,X,Y,Z,6.2,.66,3.83)
for k in [-1,1]:
    plate(alloy,c-Y*.43+X*(k*2.92),X,Y,Z,.52,.64,3.86)
    plate(alloy,c-Y*.43+Z*(k*1.75),X,Y,Z,5.92,.64,.44)
plate(gun,c-Y*.58,X,Y,Z,3.2,.35,2.05)
plate(alloy,c-Y*.82,X,Y,Z,1.93,.14,.44)
for i in range(3):
    p=belt(.27+i*.098,0,1.21)
    rod(gun,[p,p+polar(.27+i*.098)*.13],.2,10)
# Red double-strand tether on anatomical left, clevises at both ends.
ends=[]
for a in (-.86,-1.69):
    p=belt(a,-1,1.69)
    t=polar(a+pi/2)
    p+=polar(a)*.57
    plate(gun,p,t,-polar(a),Z,1.49,1.36,3.92)
    rod(alloy,[p+polar(a)*.79+t*(.78*cos(b))+Z*(1.08*sin(b)-2.1)
               for b in np.linspace(0,tau,19)],.17)
    ends.append(p+polar(a)*.79-Z*3)
for j in range(2):
    strand=[]
    for t in np.linspace(0,1,110):
        phase=t*tau*14+j*pi
        p=ends[0].lerp(ends[1],t)
        p+=V((-4.3*sin(pi*t)+.28*cos(phase),-2.8*sin(pi*t)+.28*sin(phase),-9.7*sin(pi*t)))
        strand.append(p)
    rod(red,strand,.31,6)
for p in ends:
    rod(gun,[p+Z*.14,p-Z*1.75],.66,10)
    rod(alloy,[p-Z*1.36,p-Z*1.68],.68,12)

# Right thigh racing slashes. Surface conforming patch with a pointed tip.
for i in range(2):
    rows=[]
    for t in np.linspace(0,1,25):
        a=.08+1.79*t
        z=71.7+7.8*i-11.2*t
        w=2.46*max(.025,sin(t*pi)**.65)
        rows.append([leg(1,z+s*w,a,.83) for s in (-1,-.5,0,.5,1)])
    mesh(rose,rows,flip=True)
for d in (-1,1):
    # Raised longitudinal piping, pocket welts, knee armor with accordion flex ribs.
    for a in [1.99,-.68]:
        rod(panel,[leg(d,z,d*a,.8) for z in np.arange(16,82,1.55)],.117)
    for a in (1.99,):
        rod(thread,[leg(d,z,d*(a+.045),.8) for z in np.arange(18,81,1.3)],.046,5)
    for k in range(2):
        rod(panel,[leg(d,81+t*12,d*(1.91-1.13*t+.075*k),.78)
                   for t in np.linspace(0,1,14)],.126 if not k else .071)
    for z0 in (42.2,52.4):
        for i in range(6):
            z=z0+(i*.77 if z0>47 else -i*.77)
            mesh(panel,[[leg(d,z+t,a,h) for a in np.linspace(-1.37,1.37,17)]
                        for t,h in [(-.38,.66),(-.16,.93),(.16,.96),(.38,.66)]])
    for m,w,h,offset in [(rubber,1.27,6,.93),(panel,1.11,5.4,1.31),(armor,.94,4.74,1.58)]:
        rows=[]
        for t in np.linspace(-1,1,11):
            rows.append([leg(d,47.38+h*t,u*w*(1-.39*abs(t)**3),
                             offset+.46*(1-u*u)*(1-t*t)) for u in np.linspace(-1,1,15)])
        mesh(m,rows)
        for edge in (0,-1):
            rod(m,[r[edge] for r in rows],.11)
    for i in range(2):
        a=d*(.66+.11*i)
        rod(gun,[leg(d,z,a,1.84) for z in np.linspace(45,49.5,8)],.08)
    for width,hei,m,h in [(.48,8.8,armor,.87),(.34,7,gun,1.06),(.17,5.7,rubber,1.17),(.075,4.85,aqua,1.31)]:
        mesh(m,[[leg(d,29.5+t*hei,d*1.01+width*u*(1-.57*t*t),h)
                 for u in np.linspace(-1,1,6)] for t in np.linspace(-1,1,14)])
    for t in (-1,1):
        for z in (23.5,35.8):
            p=leg(d,z,d*(1.01+t*.19),1.16)
            rod(alloy,[p,p+polar(d*(1.01+t*.19))*.2],.16,8)
# Broad toe, two-stage tread, toe cap and buckle straps aligned with each foot.
for d,suffix in [(1,'r'),(-1,'l')]:
    foot=bones['foot_'+suffix]
    ball=bones['ball_'+suffix]
    forward=ball-foot
    forward.z=0
    forward.normalize()
    across=Z.cross(forward)
    center=V((foot.x,foot.y,0))
    def power(x):
        return np.sign(x)*abs(x)**.67
    def boot_ring(z,w,tip,heel,n=40):
        return [center+Z*z+across*(w*power(sin(a)))+
                forward*((tip-heel)/2+(tip+heel)/2*power(cos(a)))
                for a in np.linspace(0,tau,n,endpoint=False)]
    def upper(m,keys):
        rings=[boot_ring(*r) for r in keys]
        if keys[0][0] < -1:
            base=[vert(m,p) for p in rings[0][::-1]]
            for i in range(2,len(base)):
                tri(m,base[0],base[i-1],base[i])
        if keys[-1][0] > 20.5:
            rings.append([skin(center+Z*20.68,(p-center-Z*20.68).normalized(),.32)
                          for p in rings[-1]])
        mesh(m,rings,True)
    upper(rubber,[(-1.62,5.53,20.82,5.73),(-1.45,5.78,21.05,6.2),
                  (-.23,5.84,21.1,6.22),(.17,5.62,21,6)])
    upper(panel,[(-.04,5.86,21.14,6.12),(.39,5.8,21.04,6.17),(.69,5.57,20.83,5.89)])
    upper(leather,[(.42,5.59,20.89,5.8),(1.96,5.74,20.78,5.51),
                   (3.63,5.5,20.23,5.31),(4.72,5.24,18.06,5.28),
                   (5.61,4.97,14.85,5.18),(7.5,4.75,9.54,4.97),
                   (9.63,4.44,5.47,4.94),(11,4.25,4.94,4.96),
                   (14.5,4.2,4.82,4.96),(17.6,4.48,4.91,5.65),
                   (20,4.62,4.99,6.15),(20.4,4.62,4.99,6.15)])
    for a,b in [(1,2.4),(11.5,13.2),(16.8,18.6),(19.85,20.68)]:
        if a==1:
            tip,heel,w=21,5.8,5.9
        else:
            w=4.76 if a<15 else 5.02
            tip,heel=5.21,5.36 if a<15 else 6.45
        upper(armor if a<19 else rubber,[(a,w-.55,tip-.48,heel-.48),(a+.2,w,tip+.15,heel+.15),
                                     (b-.2,w,tip+.15,heel+.15),(b,w-.18,tip,heel)])
    for z in [12.3,17.65]:
        p=center+across*(d*2.45)+forward*4.91+Z*z
        facing=(forward+across*(.42*d)).normalized()
        side=Z.cross(facing)
        plate(gun,p,side,Z,facing,4.2,2.32,.69)
        plate(alloy,p+facing*.38,side,Z,facing,3.82,1.91,.21)
        plate(rubber,p+facing*.55,side,Z,facing,2.92,1.37,.16)
        plate(rose,p+facing*.67,side,Z,facing,1.95,.41,.14)
        for i in (1,2,3):
            p=center+Z*z+forward*5.39-across*(d*(i-.7))
            rod(gun,[p,p+forward*.14],.17,8)
    for z,tip,m,r in [(.45,21.07,thread,.083),(2.3,21.09,gun,.084),(3.32,20.63,panel,.12)]:
        arc=[center+Z*z+forward*(7.43+(tip-7.43)*power(cos(t)))+
             across*(5.76*power(sin(t))) for t in np.linspace(-1.08,1.08,29)]
        rod(m,arc,r)
    for k in (-1,1):
        for i in range(5):
            z=5.14+i*1.11
            p=center+Z*z+across*k*(3.5-i*.19)+forward*(15.7-i*2.29)
            rod(gun,[p-Z*.25,p+Z*.21],.32,8)
            rod(panel,[p+Z*.18,p-across*k*3.6+forward*.84+Z*.52,
                       p-across*k*(6.84-i*.38)+forward*.36+Z*.18],.108,6)
    plate(panel,center+Z*17.39-forward*6.06,across,-forward,Z,2.18,1.07,8.05)
    plate(rose,center+Z*19.02-forward*6.67,across,-forward,Z,.47,.18,3.61)
    for z,tip,wd in [(4.83,17.2,3.6),(5.9,14,3.51),(6.96,11.1,3.29),
                     (7.93,8.86,3.1),(8.94,7,2.87),(9.84,5.72,2.65)]:
        rod(panel,[center+forward*(tip+.46-.95*t*t)+across*(t*wd)+
                   Z*(z+.11-.57*t*t) for t in np.linspace(-1,1,12)],.24)
    p=center+across*(d*4.26)+Z*7
    for r,a,b,m in [(2.48,0,1,armor),(1.97,1,1.26,gun),(1.7,1.26,1.51,alloy),(1.29,1.51,1.56,rubber),
                    (.76,1.56,1.61,gun),(.27,1.61,1.66,rose)]:
        rod(m,[p+across*(d*a),p+across*(d*b)],r,18)
    for i in range(9):
        p=center+forward*(-3.9+i*2.84)-Z*1.64
        plate(rubber,p,across,-forward,Z,9.53 if i not in (0,8) else 7.02,2,.47)

# Raised knuckle scales and flared gauntlet. Axis runs from wrist toward elbow.
for d,suffix in [(1,'r'),(-1,'l')]:
    wrist,axis,length=limits[d]
    along=-axis
    outer=V((d,-.34,0))
    outer=(outer-along*outer.dot(along)).normalized()
    trans=along.cross(outer).normalized()
    def bracer(h,a,extra):
        return skin(wrist+along*h,outer*cos(a)+trans*sin(a),extra)
    def cuff(m,a,b,w):
        mesh(m,[[bracer(t,q,h) for q in np.linspace(0,tau,28,endpoint=False)]
                for t,h in [(a,.17),(a+.13,w-.15),(a+.28,w),(b-.28,w),(b-.13,w-.15),(b,.18)]],True)
    cuff(rubber,-1.94,2.7,.71)
    cuff(armor,-1.38,1.68,1.04)
    for a in (-1.13,1.19):
        cuff(gun,a,a+.55,1.12)
    for i,name in enumerate(('index','middle','ring','pinky')):
        knuckle=bones[name+'_01_'+suffix]
        direction=(knuckle-wrist).normalized()
        p=knuckle-direction*1.39
        contact=skin(p,outer,.64)
        plate(armor,contact,trans,along,outer,1.34,2.07,.49)
        plate(gun,contact+outer*.26,trans,along,outer,1.04,1.17,.23)
        if i in (1,2):
            plate(rose,contact+outer*.39,trans,along,outer,.7,.21,.11)
    if d<0:
        p=bracer(.09,0,1.2)
        plate(gun,p,trans,along,outer,3.71,2.6,.59)
        plate(rubber,p+outer*.32,trans,along,outer,3.02,1.91,.17)
        plate(rose,p+outer*.44,trans,along,outer,1.91,.44,.13)
        continue
    # Aim the status panel toward the frontal portrait camera while leaving
    # the knuckle pads aligned with the back of the hand.
    outer=V((.14,-1,.025))
    outer=(outer-along*outer.dot(along)).normalized()
    trans=along.cross(outer).normalized()
    cuff(leather,1.2,length*.78,.65)
    for a,b in ((2,4),(7.9,9.4),(14.6,16.4),(length*.73,length*.82)):
        cuff(gun,a,b,1.02)
    for a in (-1.12,-.88,.88,1.12):
        rod(gun,[bracer(t,a,1.14) for t in np.linspace(2.7,length*.81,18)],.27)
    for width,m,h in [(1.14,rubber,1.09),(.98,gun,1.23),(.87,armor,1.38)]:
        mesh(m,[[bracer(2.12+t*(length*.78-2),u*width*(.73+.27*sin(t*pi)),h)
                 for u in np.linspace(-1,1,12)] for t in np.linspace(0,1,21)])
    for side in [-1,1]:
        for t in (3.6,8.6,15.8,17.9):
            p=bracer(t,.64*side,1.37)
            rod(alloy,[p,p+outer*.34],.25,10)
    for w,m,h in [(.47,gun,1.55),(.38,rubber,1.68)]:
        mesh(m,[[bracer(t,a,h) for a in np.linspace(-w,w,9)] for t in np.linspace(4,15,13)])
    for i in range(5):
        t=6+i*1.29
        mesh(aqua,[[bracer(t+r,a,1.86) for a in np.linspace(-.275,.275,7)] for r in (-.46,.46)])
    for i in range(3):
        rod(gun,[bracer(13.4+i*.56,a,1.84) for a in np.linspace(-.26,.26,9)],.105)
    p=bracer(17.48,0,1.42)
    rod(alloy,[p,p+outer*.33],.97,12)
    rod(armor,[p+outer*.34,p+outer*.43],.73,12)

# Narrow rear yoke and shaped back pockets with raised edge stitching.
def hip(a,z,h):
    return skin(V((0,-1,z)),polar(a),h)
def seam(fn,count,base=.11,stitch=.063):
    line=[fn(t) for t in np.linspace(0,1,count*2+1)]
    rod(panel,line,base,6)
    for i in range(0,len(line)-1,2):
        rod(thread,line[i:i+2],stitch,5)

for d in (-1,1):
    # Perforated-looking welt, topstitched lip and structured hip insert.
    mesh(panel,[[hip(d*(.32+t*1.06),97.1-8.8*t+q*2.36*sin(pi*t),.86)
                 for t in np.linspace(.015,.985,20)] for q in (-1,-.55,0,.55,1)],flip=d<0)
    seam(lambda t:hip(d*(.32+t*1.06),97.1-8.8*t,1.0),19,.146,.085)
    rod(rubber,[hip(d*(.35+t*.99),96.64-8.8*t,.98) for t in np.linspace(0,1,21)],.12)
    for t in (.12,.89):
        a=d*(.32+t*1.06)
        p=hip(a,97.1-8.8*t,1.06)
        rod(alloy,[p,p+polar(a)*.14],.23,10)
    # Two forward-facing leg panels with asymmetric curvature and piping.
    mesh(panel,[[leg(d,59+24*t,d*(-.69+.36*u+.31*t*t),.8)
                 for u in np.linspace(0,1,5)] for t in np.linspace(0,1,21)],flip=d<0)
    for a in (-.72,-.29):
        seam(lambda t:leg(d,59+24*t,d*(a+.31*t*t),.87),24,.115,.076)
    for j in range(4):
        def crease(t,h):
            z=78.8+1.87*j+2.65*t+.46*sin(t*pi)+h
            return leg(d,z,d*(-.33+t*1.55),.68+(.34-.21*abs(h))*sin(pi*t))
        mesh(leather,[[crease(t,h) for t in np.linspace(.01,.99,14)]
                      for h in (-.65,-.2,0,.34,.67)],flip=d<0)
    for j in range(3):
        rod(panel,[leg(d,58.25+j*1.07-1.66*t,d*(-.58+t*1.48),.71)
                   for t in np.linspace(0,1,17)],
            [.04+.14*sin(t*pi) for t in np.linspace(0,1,17)],6)
    for a in (-.76,.76):
        seam(lambda t:leg(d,42.55+9.6*t,a*(1-.31*abs(2*t-1)**3),1.92),10,.104,.072)
        for z in (44.2,50.6):
            p=leg(d,z,a*.94,2.06)
            rod(gun,[p,p+polar(a)*.14],.224,9)
    for i in range(3):
        rod(gun,[leg(d,45.4+i*.79+.8*abs(t),t,2.18)
                 for t in np.linspace(-.54,.54,12)],.089,6)
    # Short broken highlights on worn knee edges and on the calf seams.
    for t in (.06,.14,.71,.85):
        rod(thread,[leg(d,42.9+8.8*u,.67*d,2.02) for u in (t,t+.059)],.061,5)
    seam(lambda t:leg(d,20.5+t*17.1,d*(.06+.43*t),.82),16,.097,.064)
    seam(lambda t:leg(d,21.1+t*16.9,d*(2.58+.25*t),.8),16,.086,.06)
    seam(lambda t:leg(d,57.4+22*t,d*(2.49+.26*t),.83),20,.096,.066)
    # Belt top-stitch, raised keeper and brushed accent stripe.
    for a in (.44,1.26,2.84):
        mesh(panel,[[belt(d*a+q,t,h) for q in (-.057,0,.057)]
                    for t,h in [(-2.73,.79),(-2.04,1.49),(1.86,1.53),(2.12,.46)]])
        rod(thread,[belt(d*a-.04,t,1.55) for t in np.linspace(-1.93,1.85,6)],.058,5)
    for i in range(18):
        a=.23+i*.069
        rod(thread,[belt(d*(a+q),-1.69,1.26) for q in (0,.04)],.072,5)
for a in (-.086,.011):
    rod(panel,[hip(a,z,.92) for z in np.linspace(86,96.8,16)],.135)
for i in range(18):
    p=hip(-.023,87.21+i*.51,.91)
    plate(gun,p,X,Y,Z,.38,.23,.17)

for d in (-1,1):
    def pocket(u,v,h):
        return hip(pi+d*(.84+u*.31),86.2+v*8.7-1.52*(1-abs(u))*(1-v)+.6*u,h)
    mesh(panel,[[pocket(u,v,.76) for u in np.linspace(-1,1,17)]
                for v in np.linspace(0,1,12)],flip=d<0)
    for a in (-1,1):
        rod(panel,[pocket(a,v,.89) for v in np.linspace(0,1,14)],.137)
        rod(thread,[pocket(.96*a,v,.93) for v in np.linspace(0,1,14)],.071,5)
    for t,m,r in [(0,panel,.091),(.954,thread,.04),(1,leather,.126)]:
        rod(m,[pocket(u,t,.82) for u in np.linspace(-1,1,22)],r)
    for a in (-.9,.9):
        p=pocket(a,.88,.81)
        rod(gun,[p,p+polar(pi+d*(.84+a*.31))*.13],.15,9)
    rod(panel,[hip(pi+d*t*1.52,94.7+2.38*t,.73) for t in np.linspace(0,1,26)],.117)
    rod(panel,[hip(d*(.45+t*1.17),96.8-7.7*t,.74) for t in np.linspace(0,1,22)],.167)
    for i in range(17):
        ts=(i/17,(i+.52)/17)
        rod(thread,[hip(d*(.45+t*1.17),96.31-7.7*t,.82) for t in ts],.046,5)

# Resolve small normal-offset overlaps at concave areas without moving rigid
# hardware in bulk. Check vertices and centroids separately, in fitted cm.
def clearance(p):
    near,n,_,_=bodytree.find_nearest(p)
    return (p-near).dot(n),n

def lift(m):
    for i,xyz in enumerate(m['v']):
        p=V(xyz)/scale
        for _ in range(5):
            depth,n=clearance(p)
            if depth>=.05:
                break
            p+=n*(.065-depth)
        m['v'][i]=tuple(p*scale)

bpy.ops.object.select_all(action='DESELECT')
nf=0
audit={}
for m in groups:
    lift(m)
    v=np.array(m['v'])
    f=np.array(m['f'],dtype=np.int32)
    assert np.isfinite(v).all() and f.max()<len(v) and f.min()>=0
    edge=np.linalg.norm(v[f]-v[np.roll(f,1,axis=1)],axis=2)
    print(m['name'],len(v),len(f),v.min(0).round(2),v.max(0).round(2),'edge',round(edge.max(),2))
    assert edge.max()<35
    vertex_clear=np.array([clearance(V(x)/scale)[0] for x in v])
    face_clear=np.array([clearance(V(x)/scale)[0] for x in v[f].mean(1)])
    dressed=BVHTree.FromPolygons((v.round(5)/scale).tolist(),f.tolist(),all_triangles=True)
    audit[m['name']]=dict(vertices=len(v),faces=len(f),min_vertex_cm=float(vertex_clear.min()*scale),
                          min_centroid_cm=float(face_clear.min()*scale),
                          body_triangle_overlaps=len(bodytree.overlap(dressed)),
                          inside_vertices=int(sum(vertex_clear<0)),inside_centroids=int(sum(face_clear<0)))
    nf+=len(f)
    if m is aqua:
        assert v[v[:,2]>60*scale,0].min()>0
    if m is red:
        assert v[:,0].max()<0
    data=bpy.data.meshes.new(m['name'])
    data.from_pydata((v*[sign*.01,front*.01,.01]).tolist(),[],
                     (f[:,::-1] if sign*front<0 else f).tolist())
    assert not data.validate()
    data.update()
    data.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    obj=bpy.data.objects.new(m['name'],data)
    bpy.context.scene.collection.objects.link(obj)
    matl=bpy.data.materials.new(m['name'])
    matl.use_nodes=True
    matl.diffuse_color=(*m['color'],1)
    p=matl.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=matl.diffuse_color
    p.inputs['Metallic'].default_value=m['metal']
    p.inputs['Roughness'].default_value=m['rough']
    p.inputs['Emission Color'].default_value=matl.diffuse_color
    p.inputs['Emission Strength'].default_value=m['glow']
    data.materials.append(matl)
    obj.select_set(True)
    m['v']=v.round(5).tolist()
assert nf<120000
print('EXPORT',nf)
print('CLEARANCE',audit)
(out/'fit-audit.json').write_text(json.dumps(dict(source=src.name,scale=scale,groups=audit,
  checks='Static A pose. Body BVH triangle intersections and signed normal distances at vertices and face centroids.',
  faces=nf),indent=2),encoding='utf8')
bpy.ops.export_scene.fbx(filepath=str(out/'rider.fbx'),use_selection=True,object_types={'MESH'},
                         bake_anim=False,add_leaf_bones=False,axis_forward='-Z',axis_up='Y')
(out/'rider.json').write_text(json.dumps(groups,separators=(',',':'),allow_nan=False),encoding='utf8')
