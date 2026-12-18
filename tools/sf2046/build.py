"""Assemble the North Beach run. Blender 5.3, Cycles, metres, Z up.
blender -b -t 12 --factory-startup --python-exit-code 1 -P build.py -- [folder] [draft|final|save] [view ...]
"""
import bpy, sys, json, os
from pathlib import Path
import numpy as np
from math import *
from mathutils import Vector, Matrix
from random import Random
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import garage, hyde_assets, bay_props, props, green, terrain, ark
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
folder=Path(args[0]).resolve() if args else D.parents[1]/'.local/sf2046'
mode=args[1] if len(args)>1 else 'save'
draft=mode=='draft'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name="NEON CLEANER   /   2046     •     NORTH WATERFRONT"
scene.render.engine="CYCLES"
scene.unit_settings.system='METRIC'
scene.render.fps=30
scene.render.resolution_x,scene.render.resolution_y=1920,1080
scene.render.resolution_percentage=50 if draft else 100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.image_settings.color_depth='8'
scene.render.use_file_extension=True
scene.cycles.samples=4 if draft else 48
scene.cycles.use_denoising=True
scene.cycles.max_bounces=5
scene.cycles.diffuse_bounces=2
scene.cycles.glossy_bounces=3
scene.cycles.transparent_max_bounces=6
scene.cycles.sample_clamp_indirect=8
scene.cycles.adaptive_threshold=.022
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
try:
    cp=bpy.context.preferences.addons['cycles'].preferences
    cp.compute_device_type='OPTIX'
    cp.get_devices()
    for d in cp.devices:d.use=d.type=='OPTIX'
    if any(d.use for d in cp.devices):scene.cycles.device='GPU'
except Exception: pass
print("Render device",scene.cycles.device,flush=True)
rng=Random(431)
route=json.loads((folder/'route.json').read_text())
P=np.array(route['points'])
try:
    import ride
    P[:,:2]=ride.smooth_xy(P)
except (ImportError,AttributeError):
    for _ in range(8):
        P[1:-1,:2]=P[1:-1,:2]*.5+(P[:-2,:2]+P[2:,:2])*.25
S=P[:,3];end=S[-1]
V=np.gradient(P[:,:2],S,axis=0)
V/=np.linalg.norm(V,axis=1)[:,None]
def loc(s,x=0,h=0):
    i=min(len(S)-2,max(int(np.searchsorted(S,s))-1,0))
    f=(s-S[i])/(S[i+1]-S[i])
    a=P[i,:3]*(1-f)+P[i+1,:3]*f
    u=V[i]*(1-f)+V[i+1]*f
    return Vector((a[0]+x*u[1],a[1]-x*u[0],a[2]+h))
def heading(s):
    a=loc(s+1)-loc(s-1)
    return -atan2(a.x,a.y)
nodes=[n['s'] for n in route['intersections']]
def cross(s):return min(abs(s-v) for v in nodes)
def width(s):return 5.6+min(max((s-1477)/80,0),1)*5.7
def group(name):
    c=bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c
street=group('01   /   Asphalt, rails and junctions')
hood=group('02   /   Russian Hill • homes and shop')
bay=group('03   /   Shoreline and surveyed volumes')
kit=group('04   /   Utility grid, patrols, roadside')
sky=group('05   /   Silicon occupation')
shots=group('06   /   CAMERAS    •    stills + ride')
def add(c,name,data=None):
    o=bpy.data.objects.new(name,data)
    c.objects.link(o)
    return o
def place(c,model,at,rot=0,scale=1,pitch=0):
    o=add(c,model.name)
    o.instance_type='COLLECTION'
    o.instance_collection=model
    o.empty_display_size=.18
    o.location=at
    o.rotation_euler=(pitch,0,rot)
    o.scale=(scale,)*3 if isinstance(scale,(int,float)) else scale
    return o
def light(name,p,col,w,size=1,aim=None):
    l=bpy.data.lights.new(name,'AREA' if aim is not None else 'POINT')
    l.color=col;l.energy=w
    a=add(kit,name,l);a.location=p
    if aim is None:l.shadow_soft_size=size
    else:
        l.shape='DISK';l.size=size
        a.rotation_euler=(Vector(aim)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    return a
mats=[]
def mat(name,c,r=.46,m=.08,e=0,tex=None,dark=1,bump=.48):
    t=bpy.data.materials.new(name)
    t.diffuse_color=(*c,1)
    t.use_nodes=True
    bs=t.node_tree.nodes.get('Principled BSDF')
    b=bs.inputs
    b['Base Color'].default_value=(*c,1);b['Roughness'].default_value=r
    b['Metallic'].default_value=m
    if e:b['Emission Color'].default_value=(*c,1);b['Emission Strength'].default_value=e
    new=t.node_tree.nodes.new;link=t.node_tree.links.new
    def node(typ,x,y):
        q=new('ShaderNode'+typ);q.location=(x,y);return q
    if tex:
        coord=node('TexCoord',-1550,0)
        v=node('VectorMath',-1350,0)
        v.operation='SCALE';v.inputs[3].default_value=1/(4.5 if tex=='road' else 3)
        link(coord.outputs['Object'],v.inputs[0])
        for j in [0,1]:
            inp=node('TexImage',-1080,460-j*370)
            inp.image=bpy.data.images.load(str(folder/'tex'/(tex+('_nor' if j else '')+'.jpg')),check_existing=True)
            link(v.outputs[0],inp.inputs['Vector'])
            if j:
                inp.image.colorspace_settings.name='Non-Color'
                norm=node('NormalMap',-490,30);norm.space='OBJECT'
                norm.inputs['Strength'].default_value=bump
                link(inp.outputs[0],norm.inputs['Color']);link(norm.outputs[0],b['Normal'])
            else:
                mul=node('VectorMath',-500,460);mul.operation='SCALE'
                mul.inputs[3].default_value=dark
                link(inp.outputs[0],mul.inputs[0]);link(mul.outputs[0],b['Base Color'])
        puddle=node('TexNoise',-940,-370);puddle.inputs['Scale'].default_value=.66;puddle.inputs['Detail'].default_value=6
        link(coord.outputs['Object'],puddle.inputs[0])
        ramp=node('ValToRGB',-510,-320)
        for k,pos,shade in zip(ramp.color_ramp.elements,(.447,.551),(.059,r)):
            k.position=pos;k.color=(shade,shade,shade,1)
        link(puddle.outputs['Fac'],ramp.inputs[0]);link(ramp.outputs[0],b['Roughness'])
    if name=='Salt water':
        u=node('TexCoord',-980,0)
        n=node('TexNoise',-670,0);n.inputs['Scale'].default_value=.49
        n.inputs['Detail'].default_value=5
        link(u.outputs['Object'],n.inputs[0])
        bk=node('Bump',-300,0);bk.inputs['Distance'].default_value=.105
        bk.inputs['Strength'].default_value=.4
        link(n.outputs['Fac'],bk.inputs['Height']);link(bk.outputs[0],b['Normal'])
    mats.append(t)
    return len(mats)-1
road=mat('Patched macadam',(.12,.13,.14),.52,.14,tex='road',dark=.38,bump=.37)
walk=mat('Damp granite',(.22,.24,.27),.64,.08,tex='walk',dark=.62,bump=.41)
wall=mat('Bulkhead',(.16,.16,.15))
coal=mat('Wire',(.012,.015,.018),.32,.53)
nickel=mat('Steel',(.35,.33,.28),.19,.94)
caution=mat('Traffic yellow',(.83,.43,.073),.45)
salt=mat('Lane',(.66,.64,.55),.36)
ruby=mat('Fire curb',(.44,.038,.018))
aqua=mat('Inductive lane',(.018,.68,1),.2,.1,3.8)
signal=mat('Evacuation lamps',(1,.18,.019),.18,.1,8)
red=mat('Search',(.97,.002,.045),.24,.2,6)
steel=mat('Iron',(.058,.071,.084),.36,.74)
water=mat('Salt water',(.028,.084,.107),.165,.36)
glass=mat('Glass',(.054,.102,.128),.21,.65)
bulb=mat('Dusk',(.93,.44,.17),.24,.2,1.15)
dwell=[mat('SF stucco '+str(i),c) for i,c in enumerate([(.33,.246,.176),(.29,.29,.25),(.17,.23,.2),(.43,.41,.36),(.195,.135,.118),(.21,.22,.24)])]
class Geo:
    def __init__(self):
        self.v=[];self.f=[];self.m=[]
    def face(self,m,points):
        i=len(self.v);self.v.extend([tuple(p) for p in points])
        self.f.append(tuple(range(i,len(self.v))));self.m.append(m)
    def box(self,m,pos,size,rot=0):
        x,y,z=pos;w,d,h=size
        a,b=cos(rot),sin(rot)
        i=len(self.v)
        self.v.extend((x+w*.5*u*a-d*.5*v*b,y+w*.5*u*b+d*.5*v*a,z+.5*h*k)
            for k in (-1,1) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)))
        for f in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            self.f.append(tuple(i+j for j in f));self.m.append(m)
    def rod(self,m,a,b,r,k=6):
        a=Vector(a);b=Vector(b);d=(b-a).normalized()
        u=d.orthogonal().normalized()*r;v=d.cross(u)
        i=len(self.v)
        for p in [a,b]:
            for j in range(k):
                t=tau*j/k;self.v.append(tuple(p+u*cos(t)+v*sin(t)))
        for j in range(k):
            f=(j+1)%k
            self.f.append((i+j,i+f,i+k+f,i+k+j));self.m.append(m)
    def finish(self,c,name):
        if not self.v:return
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f)
        for m in mats:mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.m)
        mesh.update()
        o=add(c,name,mesh)
        self.__init__()
        return o

g=Geo()
def strip(a,b,l,r,m,h=.004,z=None):
    if z is None:z=h
    def edge(q,x):
        if 1474<a<1560 and abs(x)>4.6:
            return loc(q,x+copysign(1,x)*(width(q)-width((a+b)*.5)),h if x==l else z)
        return loc(q,x,h if x==l else z)
    if l==r and h!=z:
        for_height=lambda q:l+(copysign(1,l)*(width(q)-width((a+b)*.5)) if 1474<a<1560 else 0)
        g.face(m,[loc(a,for_height(a),h),loc(a,for_height(a),z),loc(b,for_height(b),z),loc(b,for_height(b),h)])
    else:g.face(m,[edge(a,l),edge(a,r),edge(b,r),edge(b,l)])
def band(s,x,w,m,h=.004):
    strip(s,s+2,x-w/2,x+w/2,m,h)
for s in range(-26,3972,2):
    w=width(s+1)
    strip(s,s+2,-w-.22,w+.22,road,0)
    gap=cross(s+1)<7 and min(abs(s+1-j) for j in (527,1256,1461))>12
    for k in [-1,1]:
        ex=k==1 and abs(s+1-42)<3.1
        h=0 if ex or gap else .145
        # Sidewalk tab, curb return, vertical concrete edge at cuts.
        lo,hi=sorted([k*w,k*(w+4.7)])
        matl=road if gap else walk
        strip(s,s+2,lo,hi,matl,h+.001)
        edge=k*8 if ex else k*(w+4.7)
        if ex: # keep the ramp flush all the way from the bay gate
            g.f.pop();g.m.pop();del g.v[-4:]
            strip(s,s+2,w,8.03,walk,.001)
        if h:
            for u in (s,s+2):
                g.face(wall,[loc(u,k*width(u),0),loc(u,k*width(u),h),loc(u,k*(width(u)+4.7),h),loc(u,k*(width(u)+4.7),0)])
            strip(s,s+2,k*w,k*w,ruby if 8<cross(s+1)<15 else wall,0,.151)
            strip(s,s+2,min(k*w,k*(w+.18)),max(k*w,k*(w+.18)),ruby if cross(s+1)<15 else wall,.153)
        strip(s,s+2,edge,edge,wall,h,-5.5)
        if cross(s+1)>8:
            band(s,k*(w-.54),.102,salt)
            if s%6!=0:band(s,k*(w-.32),.045,aqua if k>0 else signal,.008)
        if s<514:
            for q in (-.719,0,.719):
                t=k*1.72+q
                band(s,t,.16,coal,.007)
                if q:band(s,t,.079,nickel,.012)
                else:
                    for r in [-.058,.058]:band(s,t+r,.026,nickel,.011)
        if cross(s+1)>8 or min(abs(s-j) for j in [527,1256,1461])<12:band(s,k*.104,.085,caution,.006)
        if s>1560 and s%12<4:
            for u in [3.7,7.35]:band(s,u*k,.123,salt)
    if s%400==0:g.finish(street,'Transit   /   '+str(s))
for s in nodes:
    if min(abs(s-j) for j in (527,1256,1461))<12:continue
    w=width(s)
    for side in [-1,1]:
        # stitch each cross street into the sloped main street
        for j in range(-6,6,2):
            for d1,d2 in [(w+4.67,24),(24,60)]:
                a=loc(s+j,side*d1,-.008);b=loc(s+j+2,side*d1,-.008)
                c=loc(s+j,side*d2,-.008);d=loc(s+j+2,side*d2,-.008)
                if d1>22:a.z=b.z=loc(s).z-.013
                d.z=c.z=loc(s).z-.013
                g.face(road,[a,c,d,b][::side])
        for i in range(-int(w)+1,int(w)):
            for a in [s+side*6.8]:
                strip(a-.92,a+.92,i-.26,i+.26,salt,.015)
        if s<1480:
            strip(s+side*9-.15,s+side*9+.15,-w+.5 if side>0 else .3,-.3 if side>0 else w-.5,salt,.016)
g.finish(street,'Crossings and zebra bars')
geo=terrain.make_terrain(folder)
g.face(water,[(-12500,-12500,0),(12500,-12500,0),(12500,12500,0),(-12500,12500,0)])
g.finish(bay,'Bay at datum')
print('Surface ready',flush=True)
anchor=loc(42)
houses=hyde_assets.make_facades()
tr=green.make_trees()
items=props.make_props()
place(hood,garage.make_garage(),anchor)
place(hood,items['bike'],anchor+Vector((24,-1,.004)),1.93,1.08)
for side in [-1,1]:
    for s in range(-17,517,8):
        if cross(s)<11 or side>0 and 23<=s<=51:continue
        place(hood,rng.choice(houses),loc(s,side*rng.uniform(9.86,10.3),.12),heading(s)-side*pi/2,(.997,1,rng.uniform(.92,1.2)))
    for s in range(548,1245,8):
        if cross(s)<11 or 624<s<712: continue
        if s>760 and side==-1:continue
        place(hood,rng.choice(houses),loc(s,side*10.1,.139),heading(s)-side*pi/2,(.99,1,rng.uniform(.9,1.42)))
# Lower Hyde continues down to the turnaround, beyond the player's turn.
# The lower block is closed. Tie the approach into a solid retaining apron
# and show the right turn before a rider reaches the bend.
for y in range(530,751,2):
    t=20.86-(y-524)*.081
    for k in [-1,1]:
        g.face(wall,[(k*8,y,t),(k*8,y+2,t-.162),(k*8,y+2,t-6),(k*8,y,t-6)])
        g.face(walk,[(k*5.5,y,t),(k*8,y,t),(k*8,y+2,t-.162),(k*5.5,y+2,t-.162)])
    g.face(road,[(-5.5,y,t),(5.5,y,t),(5.5,y+2,t-.162),(-5.5,y+2,t-.162)])
    for k in [-1,1]:
        for r in [-.72,.72]:
            x=1.72*k+r
            g.face(nickel,[(x-.05,y,t+.01),(x+.05,y,t+.01),(x+.05,y+2,t-.152),(x-.05,y+2,t-.152)])
g.finish(kit,'Lower Hyde • embankment')
g.box(wall,(0,522.2,18.48),(16,.39,5.14))
for i in range(-3,4):
    x=i*2.81
    g.box(wall,(x,524,19.75),(2.79,2.14,4.1))
    g.box(steel,(x,522.89,21.44),(2.68,.18,1.28))
    g.box(steel,(x,523.04,22.16),(2.76,.48,.21))
    for j in range(-2,3):
        g.box(caution,(x+.48*j,522.767,21.14),(.26,.065,.25))
    g.box(signal,(x,522.737,21.9),(1.75,.081,.062))
    if i in (-2,2):
        g.box(steel,(x,523.07,23.72),(.34,.52,3.41))
        g.box(signal,(x,523.07,25.51),(.21,.27,.38))
    if i in (-3,0,3):
        light('Closure / amber',(x,529.2,22.11),(1,.22,.028),80,.48)
g.box(coal,(0,523,23.87),(12.64,.47,2.23))
for i in range(-3,4):
    x=1.72*i
    for k in [-1,1]:
        g.face(signal,[(x-.68,522.74,23.87+.79*k),(x+.04,522.74,23.87+.79*k),(x+.76,522.74,23.87),(x+.04,522.74,23.87)])
for side in [-1,1]:
    for i in range(4):
        x=side*(10.01+2.41*i)
        g.box(wall,(x,524,19.3),(2.45,1.68,4.86))
        g.box(steel,(x,523.07,21.73),(2.43,.3,.24))
        g.rod(steel,(x,524,21.7),(x,524,23.3),.055)
        for z in [22.1,23.25]:
            g.rod(steel,(x-1.28,524,z),(x+1.28,524,z),.044)
g.finish(kit,'North Point   /   sealed lower ramp').location=(0,6.8,-.55)
for s in (142,395):
    slope=atan2(loc(s+3).z-loc(s-3).z,6)
    place(kit,items['tram'],loc(s,-1.72,.017),heading(s),pitch=slope)
    light('Cable car headlight',loc(s-4.1,-1.72,1.14),(1,.47,.19),133,.17)
for s in (75,241,441,615,1035,1320,1620,2088,2479,2955,3440,3680,3845):
    place(kit,items['gate'],loc(s),heading(s),(width(s)/5.6,1,1))
    if s<460 or s>3600:
        light('Gantry • iris',loc(s,0,5.85),(.07,.56,1),288,3,loc(s))
for s,d,z in [(139,3.80,4.99),(167,1.4,7.85),(214,-4,6.3),(450,2,6),(718,3.1,6.3),(1214,-1,4.5),(1442,2.4,6),(1546,5,5.5),(1854,-6,5.2),(2447,2,6),(3024,3,8),(3610,1,6),(3744,-4.5,6.5),(3754,1.8,7)]:
    place(kit,items['drone'],loc(s,d,z),heading(s)+3.48,1.15,.08)
    light('Scanner',loc(s,d,z-.1),(1,.115,.022),125,.65,loc(s-3,d-2))
    for f in [-1,1]:
        p=loc(s-2.7,d+f*.64,.04)
        g.rod(signal,loc(s,d,z),p,.008)
        g.box(signal,p,(.1,.115,.03))
        light('Probe reflection',p+Vector((0,0,.15)),(1,.17,.02),15,.068)
for side in [-1,1]:
    for s in range(12 if side==1 else 22,3928,23):
        if cross(s)<9 or side==-1 and 3690<s<3742 or side==1 and abs(s-42)<15:continue
        w=width(s);x=side*(w+.7)
        place(kit,items['light'],loc(s,x,.15),heading(s)+(pi if side==-1 else 0))
        if s<210 or s>3590:
            light('Sodium lamp',loc(s,x-2*side,7.05),(1,.48,.19),200,1.5,loc(s,x-2*side))
    for s in range(6 if side==1 else 17,3928,14 if side==-1 else 17):
        if cross(s)<10 or 125<s<142 or side==-1 and (3694<s<3730 or 1622<s<1648) or side==1 and 23<s<54 or 480<s<542 or rng.random()<.26:continue
        if min(abs(s-f) for f in [1461,1256,527])<18:continue
        x=side*(width(s)+rng.uniform(1.14,1.66))
        place(kit,tr['palm' if s>1450 else 'tree'],loc(s,x,.118),rng.random()*tau,rng.uniform(.73,1.12))
    for a in range(-11,470,32):
        b=a+32
        x=side*7.72
        if side==1 and (a==21 or a==53): x=side*7.51
        g.rod(steel,loc(a,x,.06),loc(a,x,9.14),.088)
        g.rod(steel,loc(a,x-.84,8.31),loc(a,x+.84,8.31),.052)
        for j in (-.64,0,.64):
            v0=loc(a,x+j,8.36);v1=loc(b,x+j,8.36)
            for k in range(10):
                def c(q):return v0.lerp(v1,q)-Vector((0,0,(.42+j*.24)*4*q*(1-q)))
                g.rod(coal,c(k*.1),c((k+1)*.1),.017)
        if side==1 and a%192==21:g.rod(coal,loc(a,x,8.2),loc(a,-x,8.2),.018)
g.finish(kit,'Old wires / machine lidar')
import pier
warehouse=pier.make_pier()
ports=[1651,1823,2004,2320,2534,2848,3060,3265,3485]
for s in ports:
    place(bay,warehouse,loc(s,-width(s)-5,.16),heading(s)+pi/2)
landmarks=bay_props.make_bay()
place(bay,landmarks['island'],(*route['alcatraz'],0),-.14)
place(bay,landmarks['ferry'],(*route['ferry'],2.35),-1.116)
place(sky,ark.make_ark(),(-32,2450,0))
print('Streets dressed',flush=True)

# Shore-side roofs of charging shelters and rescue staging areas.
for s in range(805,3870,19):
    if cross(s)<17 or 1430<s<1520 or 1210<s<1300:continue
    side=-1 if s<1210 else 1
    x=side*(width(s)+3.73)
    a=heading(s)
    for t in [-3.4,3.4]:
        g.box(steel,loc(s+t,x,1.94),(.29,.32,3.57),a)
        g.box(aqua,loc(s+t,x-side*.15,2.4),(.034,.21,.86),a)
        g.box(steel,loc(s+t,x+side*1.93,3.6),(6.1,.2,.22),a)
    g.box(steel,loc(s,x+side*1.93,3.74),(6,9,.18),a)
    g.box(coal,loc(s,x+side*1.93,3.85),(5.88,8.85,.085),a)
    for t in range(-2,3):g.box(glass,loc(s+t*1.75,x+side*1.93,3.917),(5.8,1.67,.072),a)
    g.box(signal if s%3==1 else aqua,loc(s,x-1.12*side,3.587),(.1,8.5,.09),a)
    g.box(wall,loc(s,x+side*.37,.65),(1.17,6,1.06),a)
    for t in [-2.8,2.8]:
        g.box(steel,loc(s+t,x,.82),(.97,.48,1.5),a)
        g.box(salt,loc(s+t,x,.87),(1,.49,.23),a)
g.finish(kit,'Rapid charging / bay shelters')
# Broken trees, maintenance furniture and chips on the hard shoulder.
import pole, rupture
place(kit,pole.make_pole(),loc(133,-6.57,.15))
light('Signal silk',loc(131,-5.4,3.75),(1,.59,.28),168,1.3,loc(133,-6.31,2.53))
place(hood,rupture.make_rupture((loc(140).z-loc(136).z)/4),loc(138,7.11,.15))
place(hood,rupture.make_rupture(.17),loc(236,-7.17,.15),pi)
for s in [39,68,128,154,171,186,224,253,341,453,607,1352,1617,2036,2225,2979,3033,3525,3691,3763]:
    if s in [39,128,171] or rng.random()<.5:side=-1
    else:side=1
    w=width(s);x=side*(w+.58);r=heading(s)
    for i in (-1,1):
        g.box(steel,loc(s+i*.22,x,.61),(.38,.09,.94),r)
    g.box(dwell[2],loc(s,x,.76),(.55,.73,1.09),r)
    g.box(steel,loc(s,x,1.325),(.58,.76,.081),r)
    for j in range(8):g.box(coal,loc(s,x-side*.277,.44+j*.034),(.03,.39,.018),r)
    g.box(signal,loc(s,x-side*.281,1.13),(.031,.41,.052),r)
    for y in (-1,1):
        g.rod(steel,loc(s+y*.75,x,.06),loc(s+y*.75,x,.92),.074,10)
        g.rod(caution,loc(s+y*.75,x,.72),loc(s+y*.75,x,.82),.079,10)
        g.box(coal,loc(s+y*.75,x,.925),(.143,.143,.033),r)
    if s<350:
        for k in range(14):
            g.box(coal,loc(s+k*.06,side*(w-.23),.018),(.43,.041,.016),r)
for s in [117,120,128,138,149,151,155,163,174,181,186,221,233,244]:
    i=rng.choice([-1,1]);k=width(s)-rng.random()*1.9
    for j in range(rng.randint(4,11)):
        # Uneven black repairs follow the actual running surface.
        d=rng.uniform(.18,.72);u=s+d;v=k+rng.uniform(-.3,.28)
        if v>5.55:break
        o=loc(s,k*i,.012);p=loc(u,v*i,.012)
        g.rod(coal,o,p,rng.uniform(.002,.012),4)
        s=u;k=v
leaves=[mat('Autumn',(.21,.069,.011)),mat('Bay leaves',(.32,.154,.031)),mat('Fall',(.12,.082,.019))]
for i in range(3000):
    s=rng.uniform(108,198) if i<1800 else rng.uniform(0,490)
    side=rng.choice([-1,1]);w=width(s)
    x=w-min(1.24 if side>0 else 4,rng.expovariate(1.7))
    p=loc(s,x*side,.019)
    r=rng.random()*tau
    a=Vector((cos(r),sin(r),0))*rng.uniform(.018,.085)
    b=Vector((-a.y,a.x,.019))*.51
    c=Vector((0,0,rng.uniform(.003,.023)))
    m=rng.choice(leaves if i%3 else [coal,wall,steel])
    for j in [-1,1]:
        g.face(m,[p+a,p+c,p+b*j]);g.face(m,[p-a,p+c,p+b*j])
g.finish(kit,'Street repairs and windblown leaves')
# Low silhouettes across the bay and evacuation marker buoys.
for i in range(3):
    haze=mat('Marin fog',(.16,.207,.275),.7,0,.94+.41*i)
    for j in range(650):
        x=(j-325)*23
        def ridge(x):
            return 83+46*i+50*sin(x/840+i)+37*sin(x/312+i*3)+19*cos(x/127)+9*sin(x/62)+4*sin(x/13)
        g.face(haze,[(x,5800+800*i,0),(x+23,5800+800*i,0),(x+23,5800+800*i,ridge(x+23)),(x,5800+800*i,ridge(x))])
for i in range(-8,9):
    p=Vector((i*86,1150+rng.uniform(-70,70),.4))
    g.box(steel,p,(4,5,1.6))
    g.rod(steel,p,p+Vector((0,0,8)),.44)
    g.box(signal,p+Vector((0,0,8)),(1.1,1.1,1.1))
# A stepped platform under the Ferry Building, with a run of solar canopies.
fc=Vector((*route['ferry'],0));fr=Matrix.Rotation(-1.116,3,'Z')
def plaza(x,y,h):return fc+fr@Vector((x,y,h))
g.box(wall,plaza(0,-10,.475),(277,94,3.75),-1.116)
for j in range(-6,7):
    if j==0:continue
    u=j*19.5
    for k in [-1,1]:
        g.rod(steel,plaza(u,-48,2.35),plaza(u+4*k,-48,6.57),.15)
        g.rod(steel,plaza(u,-48,3.7),plaza(u+2*k,-51,6.57),.084)
        g.box(coal,plaza(u+4*k,-48,6.58),(8.2,6,.36),-1.116)
        for n in range(4):g.box(glass,plaza(u+4*k,-50.25+n*1.5,6.81),(7.94,1.39,.14),-1.116)
        g.box(aqua,plaza(u+4*k,-51.04,6.5),(7.86,.14,.1),-1.116)
    g.box(steel,plaza(u,-48,3.3),(1.2,1.4,1.92),-1.116)
for j in [-1,1]:
    u=j*13
    g.box(steel,plaza(u,-32,9.4),(.56,.67,14.6),-1.116)
    for k in range(5):
        g.box(signal,plaza(u,-32,11+k*1),(.73,.73,.38),-1.116)
g.finish(bay,'Tiburon horizon • port evacuation plaza')


# Discard massing that intersects replacement hero sets or a drivable corridor.
a=radians(route['rotation']);R=np.array([[cos(a),-sin(a)],[sin(a),cos(a)]])
count=0
for row in json.loads((folder/'footprints.json').read_text()):
    foot=(np.array(row['ring'])-route['origin'])*route['scale']@R
    mid=foot.mean(axis=0)
    x,y=mid
    dist=(P[:,0]-x)**2+(P[:,1]-y)**2
    idx=dist.argmin()
    s=S[idx];d=sqrt(dist[idx])
    radius=np.max(np.linalg.norm(foot-mid,axis=1))
    if d<radius+width(s)+4:continue
    if abs(x)<20+radius*.48 and -24<y<530:continue
    if -5<x<50 and 21<y<61:continue
    if abs(y-524)<23+radius and 0<x<731 and (x<254 or y<524):continue
    if np.linalg.norm(mid-route['ferry'])<140+radius:continue
    if s>1480 and min(abs(s-q) for q in ports)<30+radius and d<80+radius and np.dot(mid-P[idx,:2],[V[idx,1],-V[idx,0]])<0:continue
    z=row['z'];top=z+max(row['h'],3.2);k=int(len(foot))
    if top<1:continue
    t=rng.choice(dwell)
    g.face(wall,[(u,v,top) for u,v in foot])
    for i,(u,v) in enumerate(foot):
        l,j=foot[(i+1)%k]
        g.face(t,[(u,v,z-11),(l,j,z-11),(l,j,top),(u,v,top)])
        if d>165+radius:continue
        length=hypot(u-l,v-j)
        if length<2.6:continue
        A=Vector((u,v,0));B=Vector((l,j,0));e=(B-A).normalized()
        N=Vector((e.y,-e.x,0))
        levels=min(24,max(1,int((top-z)/3.3)))
        for f in range(levels):
            base=top-(f+1)*3.31+.72
            if length>30 or d>78:
                p=A+.06*N+e*.47+Vector((0,0,base));q=p+e*(length-.94)
                g.face(glass,[p,q,q+Vector((0,0,1.78)),p+Vector((0,0,1.78))])
                continue
            for col in range(int(length/2.6)):
                p=A+.06*N+e*(.5+col*2.6)+Vector((0,0,base));q=p+e*1.38
                g.face(glass if rng.random()>.055 else bulb,[p,q,q+Vector((0,0,1.78)),p+Vector((0,0,1.78))])
    count+=1
    if count%400==0:g.finish(bay,'DataSF   /   '+str(count))
g.finish(bay,'DataSF   /   final')
scene['Historical footprints retained']=count
scene['Source']='DataSF 3psu-pn9h, ynuv-fyni, txuc-3kzm / EPQS / Mapzen / Poly Haven • see README'
print('Historical massing',count,flush=True)
world=scene.world=bpy.data.worlds.new('Late rain   /   western light')
world.use_nodes=True;wn=world.node_tree.nodes;link=world.node_tree.links.new
hdr=wn.new('ShaderNodeTexEnvironment');hdr.image=bpy.data.images.load(str(folder/'tex/sky.hdr'))
hdr.location=(-500,30)
uv=wn.new('ShaderNodeTexCoord');uv.location=(-1040,30)
mapn=wn.new('ShaderNodeMapping');mapn.location=(-800,30)
mapn.inputs['Rotation'].default_value[2]=-2.84
mapn.inputs['Scale'].default_value[2]=2.1
link(uv.outputs['Generated'],mapn.inputs[0]);link(mapn.outputs['Vector'],hdr.inputs[0])
link(hdr.outputs['Color'],wn['Background'].inputs[0]);wn['Background'].inputs[1].default_value=.255
sun=bpy.data.lights.new('West   /   over Pacific Heights','SUN')
sun.energy=5.1;sun.color=(1,.57,.284);sun.angle=radians(3.2)
a=add(sky,sun.name,sun)
a.rotation_euler=Vector((.62,-.86,-.44)).to_track_quat('-Z','Y').to_euler()
scene.view_layers[0].use_pass_mist=True
world.mist_settings.start=22;world.mist_settings.depth=4600
world.mist_settings.falloff='INVERSE_QUADRATIC'
nt=bpy.data.node_groups.new("Sea air   /   silver halide","CompositorNodeTree")
scene.compositing_node_group=nt
nt.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
new=nt.nodes.new;join=nt.links.new
rl=new('CompositorNodeRLayers');rl.location=(-970,60)
amt=new('ShaderNodeMath');amt.operation='MULTIPLY';amt.inputs[1].default_value=.39;amt.location=(-740,-170)
join(rl.outputs['Mist'],amt.inputs[0])
mix=new('ShaderNodeMix');mix.data_type='RGBA';mix.inputs[7].default_value=(.36,.42,.52,1);mix.location=(-480,20)
join(amt.outputs[0],mix.inputs[0]);join(rl.outputs[0],mix.inputs[6])
gl=new('CompositorNodeGlare');gl.inputs['Type'].default_value='Fog Glow';gl.inputs['Quality'].default_value='High';gl.location=(-220,20)
if gl.inputs.get('Threshold'):gl.inputs['Threshold'].default_value=1.6
if gl.inputs.get('Strength'):gl.inputs['Strength'].default_value=.38
join(mix.outputs[2],gl.inputs[0])
out=new('NodeGroupOutput');out.location=(100,20);join(gl.outputs[0],out.inputs[0])
cams={}
def camera(name,at,target,lens):
    c=bpy.data.cameras.new(name);c.lens=lens;c.clip_end=16500;c.clip_start=.06
    x=add(shots,name,c)
    x.location=at;x.rotation_euler=(Vector(target)-Vector(at)).to_track_quat('-Z','Y').to_euler()
    cams[name]=x
camera('Hyde',loc(119,.86,1.78),loc(154,.18,5.34),31)
camera('Garage',anchor+Vector((32.5,-5.37,1.59)),anchor+Vector((20,-3.05,1.81)),24)
camera('Quay',loc(3689,2.75,2.28),Vector((*route['ferry'],34)).lerp(loc(3860,0,0),.24),27)
camera('Aerial',(-30,16,137),(12,54,84),35)
camera('Slope',loc(177,1.14,2.35),loc(221,-.4,7.96),34)
camera('Pier',loc(1623,1.3,2.51),loc(1665,-8,5.58),26)
camera('District',(-342,-423,530),(320,370,23),39)
motion=ride.make_ride(folder);motion.name='RIDE   /   04m 10s   •   30 fps'
scene.frame_start=1;scene.frame_end=motion['frames']
scene.camera=motion
import chase
chase.target(folder,items['drone'],kit,place,loc,heading,light,g,red,steel)
scene.frame_set(1)
for a in bpy.context.screen.areas if bpy.context.screen else []:
    if a.type=='VIEW_3D':
        view=a.spaces.active
        view.clip_end=16500;view.clip_start=.08
        view.region_3d.view_perspective='CAMERA'
        view.overlay.show_overlays=False
        view.shading.color_type='MATERIAL'
        view.shading.light='STUDIO'
        view.shading.show_cavity=True
scene.render.filepath='//frames/SF-'
scene.render.use_persistent_data=True
if not draft:
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'SF2046.blend'),compress=True)
if mode!='save':
    for key in (args[2:] or ['Hyde','Garage','Quay','Aerial','Slope','Pier']):
        scene.camera=cams[key]
        scene.view_settings.exposure=.56 if key=='Garage' else 0
        scene.render.filepath=str(folder/(('test-' if draft else '')+key+'.png'))
        print(scene.render.filepath,flush=True)
        bpy.ops.render.render(write_still=True)
