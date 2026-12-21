"""Lin Xia, cropped riding leathers. Blender 5.3 -b -P wardrobe.py -- BODY.fbx OUTPUT_DIR [HEAD.fbx [POSED.fbx]]
All construction is in Blender world cm, +Z up, looking -Y, anatomy right -X.
The delivery JSON reflects X and reverses face winding: anatomical right +X.
The FBX stores Blender's native handedness using its standard unit conversion.
"""
from pathlib import Path
import bpy
import sys
import json
import math
import hashlib
from math import pi, sin, cos, sqrt, exp
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from random import Random
import numpy as np

if not bpy.app.background:
    raise RuntimeError("Use a dedicated Blender background session")
args=sys.argv[sys.argv.index("--")+1:]
source=Path(args[0]).resolve()
out=Path(args[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source),use_anim=False)
body=max((o for o in bpy.context.scene.objects if o.type=="MESH"),key=lambda o:len(o.data.vertices))
arm=next(o for o in bpy.context.scene.objects if o.type=="ARMATURE")
bones={b.name:(arm.matrix_world@b.head_local)*100 for b in arm.data.bones}
if not bones["hand_r"].x<0 or bones["ball_r"].y>=0:
    raise ValueError("Expected Blender -X right arm and -Y forward")
pts=[body.matrix_world@v.co*100 for v in body.data.vertices]
topology=[list(f.vertices) for f in body.data.polygons]
bvh=BVHTree.FromPolygons(pts,topology)
head_path=Path(args[2]).resolve() if len(args)>2 else None
head_bvh=None
head_contacts={}
head_dist=[]
if head_path:
    before=set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(head_path),use_anim=False)
    head_v,head_f=[],[]
    for ob in bpy.context.scene.objects:
        if ob in before or ob.type!="MESH":
            continue
        start=len(head_v)
        head_v.extend(ob.matrix_world@v.co*100 for v in ob.data.vertices)
        head_f.extend([start+i for i in f.vertices] for f in ob.data.polygons)
    if not head_f:
        raise ValueError("Head FBX contains no mesh")
    head_bvh=BVHTree.FromPolygons(head_v,head_f)
    head_bounds=[np.min(head_v,axis=0).tolist(),np.max(head_v,axis=0).tolist()]
    print("Head",len(head_v),head_bounds)
    if not head_bounds[0][2]<bones["neck_01"].z<head_bounds[1][2]:
        raise ValueError("Head not positioned at neck")
pose_path=Path(args[3]).resolve() if len(args)>3 else None
pose_bvh=None
pose_contacts={}
if pose_path:
    before=set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(pose_path),use_image_search=False,use_anim=False)
    ob=next(o for o in bpy.context.scene.objects if o not in before and o.type=="MESH")
    posed_v=np.array([ob.matrix_world@v.co for v in ob.data.vertices])*[-100.,-100.,100.]
    posed_f=[list(f.vertices) for f in ob.data.polygons]
    pose_bvh=BVHTree.FromPolygons(posed_v.tolist(),posed_f)
print("Body",body.name,len(pts),list(bones["upperarm_r"]),list(bones["neck_01"]))
# Body-specific lift and lateral scale, anchored to A-pose shoulder and upper waist.
S=(bones["neck_01"].z-bones["spine_03"].z)/34.5
W=abs(bones["upperarm_r"].x)/12.8
def Z(h):
    return bones["spine_03"].z+(h-106.1)*S
def Y(h):
    return (bones["spine_03"].y+3.5)*max(0,min(1,(138-h)/32))+(bones["neck_01"].y-2.1)*max(0,min(1,(h-106)/32))
def local(x,y,z):
    return V((x*W,y*W+Y(z),Z(z)))
if not .74<W<1.4 or not .74<S<1.4:
    raise ValueError((W,S))
# Radial profiles: shoulders left open for the upper arm. Raycast through the
# real skin on both sides, rejecting the upper arm in the underarm region.
grid=np.arange(105.,139.01,.5)
h0=[105,107,110,114,117,119,122,125,128,131,134,136,139]
width=np.interp(grid,h0,[13.25,12.7,12.36,12.42,12.91,13.35,13.64,13.85,14.6,15.68,16.4,16.91,16.6])
front=np.interp(grid,h0,[-12.27,-11.84,-11.54,-11.69,-11.84,-12.12,-12.23,-11.81,-10.96,-9.46,-7.89,-6.95,-5.87])
back=np.interp(grid,h0,[5.42,4.96,5.32,6.47,7.39,7.94,8.55,9.22,9.56,9.43,9.04,8.8,8.05])
K=128
profile=np.zeros((len(grid),K,2))
for j,h in enumerate(grid):
    y0=(front[j]+back[j])*.5
    ry=(back[j]-front[j])*.5
    for i in range(K):
        a=i*2*pi/K
        x=width[j]*sin(a)
        y=y0-ry*cos(a)
        if cos(a)>0:
            y-=2.46*exp(-((abs(x)-7.84)/4.45)**2-((h-122)/5.91)**2)*cos(a)**.49
        else:
            y+=.59*exp(-((abs(x)-6.3)/4.55)**2-((h-123)/9.94)**2)
        sign=1 if cos(a)>0 else -1
        if abs(x)<min(width[j]-.16,12.85 if h<126 else 16.83):
            p=bvh.ray_cast(local(x,-40*sign,h),V((0,sign,0)),80)[0]
            if p is not None:
                skin=(p.y-Y(h))/W
                if sign*(y-skin)>-1.07:
                    y=skin-1.07*sign
        profile[j,i]=(x,y)
# Fair the interpolated envelope and remove sampling noise at the armscye.
for _ in range(4):
    p=profile[:,:,1]
    p[:]=.55*p+.225*(np.roll(p,1,1)+np.roll(p,-1,1))
    p[1:-1,:]=.55*p[1:-1,:]+.225*(p[:-2,:]+p[2:,:])

def coat(a,h,lift=0):
    v=min(len(grid)-1.00001,max(0.,(h-105)*2))
    u=(a*K/(2*pi))%K
    i,j=int(u),int(v)
    d,e=u-i,v-j
    p=(1-e)*((1-d)*profile[j,i]+d*profile[j,(i+1)%K])+e*((1-d)*profile[j+1,i]+d*profile[j+1,(i+1)%K])
    x,y=p
    fold=(.083*sin(a*17+h*.21)+.067*sin(a*31-h*.69)+.044*sin(a*8+h*2.34))
    waist=exp(-((h-112.8)/5.1)**2)
    fold+=waist*(.16*sin(h*2.3+3*sin(a*4))+.108*sin(h*3.7-a*4))*sin(a)**2
    fold+=.11*sin(a*13+h*1.41)*exp(-((h-129)/5)**2)*sin(a)**2
    return local(x+(lift+fold)*sin(a),y-(lift+fold)*cos(a),h)

groups={}
def stock(name,c,m=.08,r=.39,g=0):
    groups[name]=dict(name=name,color=c,metal=m,rough=r,glow=g,v=[],f=[])
    return name
hide=stock("LX_BlackNappa",[.020,.018,.024],.12,.436)
panel=stock("LX_GraphitePanels",[.037,.034,.041],.19,.407)
edge=stock("LX_WaxedEdges",[.053,.042,.045],.18,.318)
rib=stock("LX_RibbedHem",[.011,.009,.014],.025,.58)
lining=stock("LX_SuedeLining",[.014,.009,.014],.03,.63)
clasp=stock("LX_Gunmetal",[.146,.127,.122],.84,.28)
metal=stock("LX_BrushedNickel",[.387,.322,.286],.86,.238)
zipper=stock("LX_ZipTeeth",[.226,.192,.161],.81,.26)
stitch=stock("LX_FlaxStitches",[.178,.112,.089],.08,.61)
pink=stock("LX_RaspberryInlay",[.478,.008,.094],.21,.36)
pinkdark=stock("LX_BurgundyWelt",[.167,.006,.034],.2,.297)
led=stock("LX_OrchidEL",[1.,.038,.321],.04,.244,5.1)
cyan=stock("LX_TurquoiseLED",[.014,.805,1.],.1,.191,4.3)
web=stock("LX_CarbonStrap",[.017,.016,.019],.06,.479)
grille=stock("LX_Intake",[.005,.005,.006],.39,.61)
rng=Random(121821)

def mesh(mat,verts,faces,flip=False):
    g=groups[mat]
    base=len(g["v"])
    g["v"].extend([tuple(p) for p in verts])
    for f in faces:
        for j in range(1,len(f)-1):
            tri=[base+f[0],base+f[j],base+f[j+1]]
            if flip:
                tri.reverse()
            g["f"].append(tri)

def patch(mat,fn,nu,nv,flip=False,closed=False):
    stride=nu if closed else nu+1
    vs=[fn(i/nu,j/nv) for j in range(nv+1) for i in range(stride)]
    fs=[]
    for j in range(nv):
        for i in range(nu):
            p=j*stride+i
            q=j*stride+(i+1)%stride
            fs.append((p,q,q+stride,p+stride))
    mesh(mat,vs,fs,flip)

def cord(mat,path,r,n=6,loop=False):
    pts=[V(p) for p in path]
    vs=[];fs=[];prev=None
    for j,p in enumerate(pts):
        d=(pts[(j+1)%len(pts) if loop else min(j+1,len(pts)-1)]-pts[j-1 if j or loop else 0]).normalized()
        u=prev if prev is not None else d.orthogonal()
        u=(u-d*d.dot(u)).normalized()
        v=d.cross(u)
        prev=u
        radius=r[j] if isinstance(r,list) else r
        for i in range(n):
            a=i*2*pi/n
            vs.append(p+radius*(cos(a)*u+sin(a)*v))
    for j in range(len(pts) if loop else len(pts)-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n
            fs.append((a,b,(b+n)%len(vs),(a+n)%len(vs)))
    if not loop:
        fs.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
    mesh(mat,vs,fs)

def trace(mat,fn,n,r,N=5):
    cord(mat,[fn(i/n) for i in range(n+1)],r,N)
def dash(fn,n,mat=stitch,r=.023):
    for i in range(n):
        cord(mat,[fn((i+.12)/n),fn((i+.75)/n)],r,3)

def interpolate(knots,u):
    i=min(len(knots)-2,int(u*(len(knots)-1)))
    return np.array(knots[i])+(np.array(knots[i+1])-knots[i])*(u*(len(knots)-1)-i)

def disc(mat,p,axis,r,h,n=8):
    axis=V(axis).normalized()
    cord(mat,[p-axis*h*.5,p+axis*h*.5],r,n)

def plate(mat,center,x,z,w,h,thick,bevel=.09):
    # Rounded rectangular hard surface fitting, face normal x cross z.
    x=V(x).normalized()
    y=x.cross(V(z)).normalized()
    z=y.cross(x).normalized()
    vs=[]
    b=min(bevel,.39*min(w,h))
    if mat==zipper:
        pts=[center+x*(w*.5*a)+z*(h*.5*c)+y*(thick*.5*f)
             for f in (-1,1) for a,c in ((-1,-1),(1,-1),(1,1),(-1,1))]
        mesh(mat,pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        return
    for d,inset in ((-thick*.5,b*.33),(thick*.25,0),(thick*.5,b*.44)):
        for k in range(4):
            a=k*pi*.5
            sx,sz=[(1,1),(-1,1),(-1,-1),(1,-1)][k]
            for j in range(3):
                b0=a+j*pi/4
                vs.append(center+d*y+x*(sx*(w*.5-b)+(b-inset)*cos(b0))+z*(sz*(h*.5-b)+(b-inset)*sin(b0)))
    fs=[]
    for k in range(2):
        for j in range(12):
            a=k*12+j;c=k*12+(j+1)%12
            fs.append((a,c,c+12,a+12))
    fs.extend([tuple(reversed(range(12))),tuple(range(24,36))])
    mesh(mat,vs,fs)

def limit(h):
    return pi/2-.655*sqrt(max(0,min(1,(h-119.5)/6.9)))+.077*max(0,(h-130)/7)
def opening(h):
    return .026+max(0,h-130)*.028

# Separate front panels and a centre-back yoke, with fitted armhole cutouts.
for side in (-1,1):
    for backview in (False,True):
        def p(u,v):
            h=106.35+30.65*v
            a=limit(h)*u
            return coat(pi+side*a if backview else side*(opening(h)*(1-u)+a),h)
        patch(hide,p,30,49,side<0)
        if not backview:
            trace(edge,lambda u:p(0,u),57,.075)
        trace(edge,lambda u:coat((pi if backview else 0)+side*limit(119.5+17.5*u),119.5+17.5*u,.03),31,.24,7)
        dash(lambda u:coat((pi if backview else 0)+side*(limit(119.5+17.5*u)-.034),119.5+17.5*u,.078),24)
# Compression waistband, double-thickness hem and twin rows of topstitch.
patch(rib,lambda u,v:coat(2*pi*u,105.9+1.88*v,.24),112,4,closed=True)
for h,r in [(105.94,.139),(106.37,.066),(107.48,.083),(107.79,.12)]:
    cord(edge,[coat(i*pi/64,h,.265) for i in range(128)],r,6,True)
dash(lambda q:coat(q*pi*2,107.12,.297),121)
for side in (-1,1):
    for b in (0,pi):
        def seam(t,extra=0):
            a,h=interpolate([(.74,107.76),(.82,112),(.91,115.6),(1.14,120.6),(.98,126.4),(.89,131.5),(.76,136.92)],t)
            return coat(b+side*(a+extra),h,.109)
        trace(edge,seam,43,.089)
        dash(lambda t:seam(t,-.019),39)
        for k in range(5):
            z=110.21+k*1.48
            trace(panel,lambda t:coat(b+side*(1.23+t*.34),z+t*.78,.165),8,.102)
    # Contoured chest seam and vent.
    trace(edge,lambda t:coat(side*(.071+.928*t),114.61+3.15*t-1.42*sin(pi*t),.12),31,.083)
    def vent(u,v):
        return coat(side*(.48+.475*u),128.21+1.51*u+v*(3.31-.97*u),.167)
    patch(grille,vent,12,5,side<0)
    for k in range(12):
        trace(clasp,lambda t:vent((k+.4+t*.49)/12,t),3,.036,4)
    for j in range(7):
        trace(edge,lambda t:vent(t,(j+.47)/7),9,.026,4)
    for k in (0,1):
        trace(edge,lambda t:vent(t,k),12,.109)
        trace(edge,lambda t:vent(k,t),6,.117)
# Shoulder cap: swept from the anterior deltoid over the sleeve opening.
for side in (-1,1):
    def cap(u,v,lift=0):
        t=(v-.5)*2
        h=131.37+8.08*(1-t*t)**.5+(.94-1.88*u)+.4*sin(pi*u)
        x=9.92+8.52*u-1.11*t*t+.49*sin(pi*v)
        y=1.50+t*(8.61-3.03*u)-.19*cos(u*pi)
        return local(side*(x+lift*.28),y+lift*t,h+lift*(1-abs(t)))
    patch(panel,cap,14,26,side<0)
    # Shaped, bound gussets between open sleeves and the three protective leaves.
    for rear in (0,1):
        def gusset(u,v):
            h=119.5+12.05*v
            a=limit(h)
            seam=coat(side*(pi-a if rear else a),h,.086)
            cuff=cap(u,rear)
            corner=coat(side*(pi-limit(119.5) if rear else limit(119.5)),119.5,.09)
            # An outward curl clears the upper-arm muscle when raised in A-pose.
            edgept=corner.lerp(cap(1,rear),v)
            edgept.y+=(1 if rear else -1)*3.71*sin(pi*v)**.56
            edgept.x-=side*1.08*sin(pi*v)
            point=seam.lerp(edgept,u)
            point+=(cuff-seam.lerp(cap(1,rear),u))*v**4
            point.y+=(1 if rear else -1)*(.22*sin(pi*u)+.13*sin(3*pi*v))*sin(pi*v)
            return point
        patch(hide,gusset,9,18,(side<0)^bool(rear))
        # Recessed leather return, shaped to sit in the actual armpit cleft.
        # Knots run from the side seam up to the front/back deltoid fold.
        frontcut=[(13.42,.46),(13.44,.59),(13.41,.63),(13.39,.57),
                  (13.36,.54),(13.38,.46),(13.46,.29),(13.67,.025),
                  (14.18,-.66),(14.78,-1.42),(15.1,-2.03),(15.22,-2.94),(16.1,-3.21)]
        rearcut=[(13.42,.46),(13.44,.59),(13.41,.63),(13.39,.57),
                 (13.36,.54),(13.38,.46),(13.38,1.86),(13.41,4.32),
                 (13.46,5.64),(13.74,6.03),(14.25,6.18),(14.96,6.49),(16.15,6.8)]
        def liner(u,v):
            x,y=interpolate(rearcut if rear else frontcut,v)
            root=gusset(1,v)
            lip=local(x*side,y,119.48+12.09*v)
            p=root.lerp(lip,u)
            p.x+=side*(.117*sin(pi*u)+.038*sin(14*v)*sin(pi*u))
            return p
        patch(lining,liner,5,24,(side<0)^bool(rear))
        trace(edge,lambda v:liner(1,v),24,.095,5)
        dash(lambda v:liner(.89,v),18,stitch,.024)
        trace(edge,lambda t:gusset(1,t),23,.208,7)
        trace(panel,lambda t:gusset(.83,t),19,.109)
        dash(lambda t:gusset(.76,t),22,stitch,.033)
        for j in range(3):
            trace(clasp,lambda t:gusset(.24+.54*t,.72+.076*j-.081*t),8,.049,4)
    # Thick returned perimeter of the pad, hiding the open sheet in a low view.
    def return_edge(u,v):
        p=cap(1,u)
        p.x-=side*.34*v
        p.y+=(.5-u)*.59*v
        p.z-=.34*v
        return p
    patch(lining,return_edge,27,2,side>0)
    trace(clasp,lambda t:return_edge(t,1),28,.071)
    for k in (0,1):
        trace(edge,lambda t:cap(k,t),27,.241,7)
        dash(lambda t:cap(.032+.935*k,t,.076),26,stitch,.026)
        trace(edge,lambda t:cap(t,k),15,.17)
    # Articulated brushed shoulder facets and flush fasteners.
    for j in range(3):
        def armor(u,v):
            a=.065+u*.814
            b=.082+j*.268+.244*v+.057*u
            return cap(a,b,.345+.174*sin(pi*v)+.106*sin(pi*u))
        patch(clasp if j==1 else panel,armor,9,7,side<0)
        for k in (0,1):
            trace(clasp,lambda t:armor(t,k),10,.095)
            trace(edge,lambda t:armor(k,t),8,.093)
            c=armor(.12+.76*k,.24)
            normal=(armor(.23,.4)-armor(.17,.4)).cross(armor(.17,.5)-armor(.17,.4)).normalized()*side
            disc(metal,c+normal*.081,normal,.177,.153)
            disc(grille,c+normal*.173,normal,.069,.034,6)
    # Narrow break between padded deltoid and main torso.
    patch(hide,lambda u,v:cap(.02+.83*u,.4+.23*v,.6),8,4,side<0)
    for k in range(5):
        trace(edge,lambda t:cap(.18+.57*t,.418+.044*k,.65),9,.083)

# Half folded storm hood with irregular rockered rim, suede interior and EL piping.
def hood(u,v,r=0):
    angle=.187+.194*v
    a=angle+(2*pi-2*angle)*u
    rear=(1-cos(a))*.5
    xrad=10.09+4.62*v+1.28*sin(v*pi)
    yrad=9.01+3.33*v+rear*(2.69+2.27*v)
    h=133.31+(11.29+1.12*rear)*v-4.18*rear*(1-v)+.84*sin(a)**2
    h+=9.67*sin(a)**4*(1-v)**1.14+.26*sin(a*3+.55)*v+.17*sin(a*6)*v
    wrinkle=.27*sin(a*8+v*2)+.13*sin(a*16-v*5)+.16*sin(13*v+3*a)
    fold=.16*sin(pi*v*2.9)*sin(2*a-.31)
    return local((xrad+r+wrinkle)*sin(a),1.15-(yrad+r+wrinkle+fold)*cos(a)+max(0,-cos(a))*(2.2+9.6*sin(a)**2)*(1-v),h)
patch(hide,hood,88,18)
patch(lining,lambda u,v:hood(u,v,-.51),63,9,True)
for k in (0,1):
    trace(edge,lambda t:hood(k,t,-.201),24,.321,8)
    trace(edge,lambda t:hood(t,k,-.19),83,.318,7)
    if k==1:
        trace(clasp,lambda t:hood(t,.971,.058),87,.053)
    dash(lambda t:hood(k*.978+.011,t,.073),18)
    for j in range(3):
        h=.16+.119*j
        p=hood(.009+.982*k,h,.184)
        disc(metal,p,V(((2*k-1)*-.21,-1,.18)),.14,.18)
trace(led,lambda t:hood(t,1,.063)+V((0,0,.195)),104,.162,7)
for u in (.13,.391,.609,.87):
    trace(edge,lambda t:hood(u,t,.036),24,.092)
    dash(lambda t:hood(u+.004,t,.087),18)
# Close folded hood corners into front lapels.
for side in (-1,1):
    def lap(u,v):
        p=hood((u*.127 if side>0 else 1-u*.127),0,.146)
        q=coat(side*(.03+.873*u),129.17+3.23*u,.311)
        return q.lerp(p,v)+V((0,-.45*sin(v*pi),0))
    patch(panel,lap,13,7,side<0)
    trace(edge,lambda t:lap(0,t),12,.123)
    trace(edge,lambda t:lap(1,t),12,.117)

# Soft inner stand collar. Its V folds over the lower neck and hides the undershirt.
def stand(u,v):
    a=.043+.09*v+(2*pi-.086-.18*v)*u
    c=cos(a)
    h=132.32+v*(9.38-1.8*max(0,c)**9)+1.28*max(0,-c)
    h+=8.32*sin(a)**4*(1-v)**1.04
    rx=13.75-6.46*v
    front=8.32-2.28*v
    back=11.93-2.76*v
    return local(rx*sin(a),(.52+.79*v)-(front+1 if c>0 else back)*c,h)
patch(rib,stand,64,12)
for u in (0,1):
    trace(edge,lambda t:stand(u,t),19,.128)
trace(edge,lambda t:stand(t,1),73,.153)
trace(clasp,lambda t:stand(t,.934),57,.053)
dash(lambda t:stand(t,.887),57,stitch,.031)
for side in (-1,1):
    def facing(u,v):
        a=side*(.02+.74*u)
        b=coat(a,129.49+u*1.97,.111)
        c=stand(.118*u if side>0 else 1-.118*u,.36)
        return b.lerp(c,v)+V((0,-.37*sin(pi*v),0))
    patch(panel,facing,13,7,side<0)
    trace(edge,lambda t:facing(0,t),17,.15)
    dash(lambda t:facing(.114,t),13,stitch,.027)
# Inset raspberry blades follow the convex surface, not a planar decal.
def dart(A,B,mat,lift=.239):
    def strip(u,v):
        a,z=interpolate(A,v)*(1-u)+interpolate(B,v)*u
        return coat(a,z,lift)
    # Angular order can be reversed on opposite panels.
    flip=sum(p[0] for p in A)>sum(p[0] for p in B)
    patch(mat,strip,7,21,flip)
    for k in (0,1):
        trace(pinkdark,lambda t:strip(k,t),27,.047,5)
dart([(.158,108),(.151,112.3),(.189,116.38),(.327,120.14),(.51,122.17)],
     [(.174,108.1),(.298,113.67),(.517,117.62),(.778,121.44),(.942,125.51)],pink)
dart([(.325,113.4),(.368,116.1),(.616,120.34),(.901,124.8)],
     [(.347,113.6),(.473,116.25),(.657,120.56),(.932,124.8)],hide,.315)
dart([(.074,119.7),(.187,123.9),(.378,126.73),(.733,131.04)],
     [(.097,119.8),(.694,123.58),(.702,127.6),(.781,131.34)],pink,.277)
dart([(.243,123.09),(.342,124.54),(.469,125.94),(.621,127.68)],
     [(.265,123.17),(.461,124.65),(.601,125.79),(.647,127.78)],hide,.37)
dart([(-.346,107.88),(-.527,110.68),(-.748,113.79)],
     [(-.32,107.96),(-.449,110.62),(-.726,113.85)],pink)
for side in (-1,1):
    dart([(pi+side*.57,107.92),(pi+side*.79,110.78),(pi+side*1.021,114.2)],
         [(pi+side*.59,107.94),(pi+side*.903,110.76),(pi+side*1.041,114.4)],pink)
    trace(edge,lambda t:coat(pi+side*(.04+t*1.01),126.16+5.1*t,.145),27,.109)
    dash(lambda t:coat(pi+side*(.04+t*1.01),125.81+5.1*t,.139),28)
# Central asymmetric zip, lower and upper sliders.
def zipface(u,v):
    h=106.23+26.22*v
    return coat((u-.5)*.148-.007*(1-v),h,.258)
patch(rib,zipface,5,46)
for k in (0,1):
    trace(edge,lambda t:zipface(k,t),45,.119)
    dash(lambda t:zipface(.102+.796*k,t)+V((0,-.112,0)),41,stitch,.034)
    for j in range(58):
        v=(j+.19+.46*k)/58
        p=zipface(.426+.148*k,v)
        plate(zipper,p+V((0,-.057,0)),(1,0,0),(0,0,1),.344,.229,.191,.041)
for v in (.048,.471,.943):
    p=zipface(.5,v)+V((0,-.22,0))
    plate(metal,p,(1,0,0),(0,0,1),.78,1.19,.34,.155)
    plate(grille,p+V((0,-.21,0)),(1,0,0),(0,0,1),.269,.431,.097,.064)
    cord(metal,[p+V((x,y,h)) for x,y,h in [(-.14,-.22,.15),(-.23,-.42,-1.23),(.25,-.42,-1.23),(.14,-.22,.15)]],.082,6,True)

# Diagonal load strap passes from anatomical left shoulder to right waist.
def band(u,v,back=False,dz=0):
    a,z=interpolate([(-1.531,113.16),(-1.306,118.34),(-.986,121.46),(-.578,123.5),
                     (-.19,125.47),(.26,128.63),(.648,131.58),(.962,135.87)],v)
    a-=(u-.5)*(.138 if v>.36 else .204)
    z+=(u-.5)*(2.96 if v>.31 else 1.87)
    return coat(pi-a if back else a,z,.784+.085*cos((u-.5)*pi)+dz)
for back in (False,True):
    patch(web,lambda u,v:band(u,v,back),8,58,not back)
    for k in (0,1):
        trace(edge,lambda t:band(k,t,back),63,.135,7)
        dash(lambda t:band(.067+.866*k,t,back,.042),53)
    for v in ([.378,.478,.823] if not back else [.33,.641]):
        def b(t):
            u,w=interpolate([(-.086,-.027),(1.086,-.027),(1.086,.027),(-.086,.027),(-.086,-.027)],t)
            return band(u,v+w,back,.179)
        trace(metal,b,16,.127,7)
        trace(clasp,lambda t:band(t,v,back,.143),7,.088,5)
for v in (.157,.256,.32,.559,.873):
    disc(metal,band(.51,v,False,.113),(0,-1,0),.155,.17)
# Teal charge gauge in two nickel bezels.
v=.686
p=band(.5,v,False,.53)
x=(band(.5,v+.056)-band(.5,v-.056)).normalized()
z=(band(.92,v)-band(.08,v)).normalized()
n=x.cross(z).normalized()
plate(clasp,p,x,z,6.13,2.52,.68,.52)
plate(metal,p+n*.292,x,z,5.79,2.13,.31,.44)
plate(grille,p+n*.45,x,z,5.39,1.82,.22,.35)
for j in range(6):
    plate(cyan,p+n*.612+x*((j-2.5)*.654),x,z,.349,1.065,.127,.077)
for side in (-1,1):
    disc(metal,p+n*.588+x*(side*2.38),n,.109,.115)
# The folded rear of the hood sits against a contoured crescent yoke.
def yoke(u,v):
    a=(u-.5)*1.84
    bottom=coat(pi+a,128.5+3.3*abs(a),.16)
    upper=hood(.5+a/(2*pi-.374),0,-.06)
    return bottom.lerp(upper,v)+V((0,.34*sin(pi*v),0))
patch(hide,yoke,42,5)
trace(edge,lambda t:yoke(t,0),39,.093)
dash(lambda t:yoke(t,.09),43)
# A continuous load loop around the ribs and over the left clavicle.
def side_connector(u,v):
    a=band(u,0,False)
    b=band(u,0,True)
    return a.lerp(b,v)+V((-.17*sin(pi*v),0,0))
patch(web,side_connector,7,4,True)
def shoulder_connector(u,v):
    a=band(u,1,False)
    b=band(u,1,True)
    mid=local(13.55-3.02*u,1.2,141.13+.54*u)
    k=v*2
    p=a.lerp(mid,k) if v<.5 else mid.lerp(b,k-1)
    return p+V((.36*sin(v*pi),0,.63*sin(2*pi*v)**2))
patch(web,shoulder_connector,8,18,True)
for k in (0,1):
    trace(edge,lambda t:shoulder_connector(k,t),23,.121)
    dash(lambda t:shoulder_connector(.058+k*.88,t),19)
# Tiny inset notches break the clean printed racing stripe.
for j in range(30):
    a=rng.uniform(.17,.25)
    h=rng.uniform(110.74,114.6)
    if j>9:
        a=rng.uniform(.46,.62)
        h=rng.uniform(124.03,125.2)
    da=rng.uniform(.001,.005)
    dh=rng.uniform(.014,.091)
    mesh(pinkdark,[coat(a-da,h,.317),coat(a+da,h,.316),coat(a+da*.2,h+dh,.316)],[(0,1,2)])
# Shallow wear in the wax finish, concentrated near stitch lines and edge folds.
patina=stock("LX_BurnishedGrain",[.118,.088,.077],.21,.527)
for i in range(260):
    a=rng.choice((-1,1))*rng.uniform(.14,.93)+rng.choice((0,0,pi))
    z=rng.uniform(108.2,132.0)
    dl=rng.uniform(.05,.58)
    da=rng.uniform(-.024,.024)
    radius=rng.uniform(.0006,.0024)
    lift=.071 if abs(a)>.91 or a<0 or z<109 else .108
    mesh(patina,[coat(a-radius,z,lift),coat(a+radius,z,lift),
                 coat(a+da+radius*.76,z+dl*.5,lift),coat(a+da*2,z+dl,lift)],
         [(0,1,2),(0,2,3)])
# Preserve native coordinate geometry for FBX, reflect centimetre data for UE.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from neckline import drop
for group in groups.values():
    group["v"]=[(x,y,z-drop(y,z)) for x,y,z in group["v"]]
for ob in list(bpy.context.scene.objects):
    bpy.data.objects.remove(ob,do_unlink=True)
deliver=[]
overlaps={}
for name,g in groups.items():
    if not g["f"]:
        continue
    vs=np.asarray(g["v"],dtype=float)
    fs=np.asarray(g["f"],dtype=np.int32)
    tri=vs[fs]
    keep=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>1.e-6
    fs=fs[keep]
    if not np.all(np.isfinite(vs)):
        raise ValueError(name)
    surface=BVHTree.FromPolygons(vs.tolist(),fs.tolist(),all_triangles=True)
    if head_bvh:
        hfids=sorted(set(a for a,b in surface.overlap(head_bvh)))
        if hfids:
            head_contacts[name]=len(hfids)
            coords=vs[fs[hfids]].mean(1)
            print("HEADCONTACT",name,len(hfids),np.round(coords.min(0),2),np.round(coords.max(0),2))
        for p in vs[vs[:,2]>Z(128)]:
            hit,n,_,d=head_bvh.find_nearest(p)
            head_dist.append(d)  # Open neck boundaries invalidate a global signed-distance test.
    if pose_bvh:
        phits=sorted(set(a for a,b in surface.overlap(pose_bvh)))
        if phits:
            pose_contacts[name]=len(phits)
            print("POSECONTACT",name,len(phits),np.round(vs[fs[phits]].mean(1)[::max(1,len(phits)//6)],2).tolist())
    collisions=surface.overlap(bvh)
    if collisions:
        fids=list(set(a for a,b in collisions))
        coords=vs[fs[fids]].mean(1)
        print(name,len(fids),np.round(coords.min(0),2),np.round(coords.max(0),2))
        overlaps[name]=len(fids)
        print("clusters",np.round(coords[::max(1,len(coords)//5)],2).tolist())
    meshdata=bpy.data.meshes.new(name)
    meshdata.from_pydata((vs/100).tolist(),[],fs.tolist())
    meshdata.update()
    if meshdata.validate():
        raise ValueError("Invalid mesh "+name)
    for poly in meshdata.polygons:
        poly.use_smooth=name not in (metal,clasp,zipper)
    obj=bpy.data.objects.new(name,meshdata)
    bpy.context.scene.collection.objects.link(obj)
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*g["color"],1.)
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=m.diffuse_color
    bs.inputs["Metallic"].default_value=g["metal"]
    bs.inputs["Roughness"].default_value=g["rough"]
    bs.inputs["Emission Color"].default_value=m.diffuse_color
    bs.inputs["Emission Strength"].default_value=g["glow"]
    meshdata.materials.append(m)
    deliver.append({**g,"v":np.round(vs*[-1,1,1],5).tolist(),"f":fs[:,[0,2,1]].tolist()})
count=sum(len(g["f"]) for g in deliver)
print("TOTAL",count)
# Signed distances to real skin, restricted to torso below cutouts.
shell=[V(p) for p in groups[hide]["v"] if p[2]<Z(130) and abs(p[0])<11.81*W]
dist=[]
for p in shell:
    hit,n,_,d=bvh.find_nearest(p)
    dist.append(d if n.dot(p-hit)>=0 else -d)
audit=dict(source=str(source),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
           blender_fbx="metres Z up, -Y forward, anatomical right -X",
           json_cm="centimetres Z up, -Y forward, anatomical right +X, reversed winding",
           upperarm_r=list(bones["upperarm_r"]),neck_01=list(bones["neck_01"]),
           intersecting_faces=overlaps,materials=len(deliver),triangles=count,waist_cm=Z(105.9),nape_cm=Z(145.6),
           torso_samples=len(dist),torso_negative=sum(d<0 for d in dist),
           torso_clearance_cm=np.percentile(dist,[0,5,50,95,100]).tolist())
if head_path:
    audit["head"]=dict(source=str(head_path),sha256=hashlib.sha256(head_path.read_bytes()).hexdigest(),
                       vertices=len(head_v),bounds_cm=head_bounds,intersecting_faces=head_contacts,
                       samples=len(head_dist),sample_region="garment vertices above nominal Z128",
                       unsigned_distances_cm=np.percentile(head_dist,[0,5,50,95,100]).tolist())
if pose_path:
    audit["pose"]=dict(source=str(pose_path),sha256=hashlib.sha256(pose_path.read_bytes()).hexdigest(),
                       vertices=len(posed_v),intersecting_faces=pose_contacts)
    allverts=[];allfaces=[]
    for g in groups.values():
        n=len(allverts)
        allverts.extend(g["v"])
        allfaces.extend([[n+i for i in tri] for tri in g["f"]])
    cloth=BVHTree.FromPolygons(allverts,allfaces,all_triangles=True)
    # Sample both lateral views through the previously visible gray underarm
    # patch. Exclude rays that hit the exposed upper arm first.
    for side in (-1,1):
        missed=[]
        total=0
        for z in np.arange(119.75,127.76,.125):
            for y in np.arange(-7.5,-.49,.125):
                origin=(26*side,float(y),float(z))
                direction=(-side,0,0)
                a=pose_bvh.ray_cast(origin,direction,24)[0]
                if a is None or abs(a.x)>14.6:
                    continue
                total+=1
                b=cloth.ray_cast(origin,direction,24)[0]
                if b is None or side*b.x<side*a.x:
                    missed.append([round(float(y),3),round(float(z),3)])
        audit["pose"]["underarm_"+str(side)]=dict(samples=total,exposed=len(missed))
        print("RAY",side,total,len(missed),missed[:6])
print("AUDIT",json.dumps(audit))
if overlaps or head_contacts or pose_contacts:
    raise RuntimeError("Penetration found, keeping prior delivery. Inspect contact bounds above.")
if count>90000:
    raise ValueError("Face budget")
(out/"audit.json").write_text(json.dumps(audit,indent=2),encoding="utf8")
(out/"jacket.json").write_text(json.dumps(deliver,separators=(",",":")),encoding="utf8")
bpy.ops.export_scene.fbx(filepath=str(out/"jacket.fbx"),object_types={'MESH'},use_selection=False,
                         axis_forward='-Z',axis_up='Y',bake_anim=False,add_leaf_bones=False,
                         apply_unit_scale=True,mesh_smooth_type='FACE')

# Round-trip the actual disk outputs. Match named bounds per material, in cm.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(out/"jacket.fbx"),use_anim=False)
disk=json.loads((out/"jacket.json").read_text(encoding="utf8"))
objects={ob.name:ob for ob in bpy.context.scene.objects if ob.type=="MESH"}
assert set(objects)=={g["name"] for g in disk}
max_change=0.
for g in disk:
    ob=objects[g["name"]]
    assert len(ob.data.polygons)==len(g["f"])
    assert all(len(f)==3 and min(f)>=0 and max(f)<len(g["v"]) for f in g["f"])
    fbx=np.array([ob.matrix_world@v.co for v in ob.data.vertices])*[-100.,100.,100.]
    expected=np.asarray(g["v"])
    for data in (fbx,expected):
        surface=BVHTree.FromPolygons((data*[-1,1,1]).tolist(),
            g["f"] if data is expected else [list(poly.vertices) for poly in ob.data.polygons],
            all_triangles=True)
        assert not surface.overlap(bvh),("body collision after export",g["name"])
        assert not pose_bvh or not surface.overlap(pose_bvh),("pose collision after export",g["name"])
        assert not head_bvh or not surface.overlap(head_bvh),("head collision after export",g["name"])
    for a,b in [(fbx.min(0),expected.min(0)),(fbx.max(0),expected.max(0))]:
        max_change=max(max_change,float(np.max(np.abs(a-b))))
assert max_change<.001,max_change
audit["fbx_bounds_delta_cm"]=max_change
audit["fbx_reimport"]="PASS"
audit["disk_collision_test"]="body+head+pose PASS" if pose_bvh else ("body+head PASS" if head_bvh else "body only PASS")
(out/"audit.json").write_text(json.dumps(audit,indent=2),encoding="utf8")
print("ROUNDTRIP PASS",len(objects),max_change)
