# UE 5.8 editor Python: authors and saves the isolated /Game/RiverNative/L_RiverVillage.
# RIVER_LAYOUT is exported by layout.mjs from the actual JS layout; source dimensions are in metres.
# RIVER_ASSETS = os.pathsep-separated dirs containing <set>/color.jpg normal.jpg roughness.jpg. RIVER_FLIP_GREEN=1 flips normal green.
import unreal, os, json, math, random, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import native_review_queue
native_review_queue.arm()
P='/Game/RiverNative'; LV=P+'/L_RiverVillage'; MP=P+'/Materials'; random.seed(1211)
EAL=unreal.EditorAssetLibrary; MEL=unreal.MaterialEditingLibrary; AT=unreal.AssetToolsHelpers.get_asset_tools()
SUB=unreal.get_editor_subsystem; LES=SUB(unreal.LevelEditorSubsystem); EAS=SUB(unreal.EditorActorSubsystem)
if EAL.does_asset_exist(LV): raise RuntimeError('Refusing to overwrite '+LV)
L=json.load(open(os.environ['RIVER_LAYOUT'],encoding='utf-8')); AD=os.environ['RIVER_ASSETS'].split(os.pathsep)
FLIP=os.environ.get('RIVER_FLIP_GREEN','0')=='1'
SP=lambda o,**k:([o.set_editor_property(a,b) for a,b in k.items()],o)[1]
def src(n,f):
    for d in AD:
        for r,_,fs in os.walk(d):
            if os.path.basename(r)==n and f in fs: return os.path.join(r,f)
    raise RuntimeError('missing %s/%s in RIVER_ASSETS'%(n,f))
def tex(n,k):
    nm='T_%s_%s'%(n,k); p=P+'/Textures/'+nm; C=unreal.TextureCompressionSettings
    if not EAL.does_asset_exist(p):
        AT.import_asset_tasks([SP(unreal.AssetImportTask(),filename=src(n,k+'.jpg'),destination_path=P+'/Textures',destination_name=nm,automated=True,save=True,replace_existing=False)])
    t=EAL.load_asset(p)
    if not t: raise RuntimeError('texture import failed '+p)
    SP(t,srgb=(k=='color'),compression_settings={'color':C.TC_DEFAULT,'normal':C.TC_NORMALMAP,'roughness':C.TC_MASKS}[k]); EAL.save_asset(p); return t
def mat(name,n=None,cm=200.,vert=False,rs=1.,tint=(1,1,1),rough=.05):
    p=MP+'/'+name
    if EAL.does_asset_exist(p): return EAL.load_asset(p)
    m=AT.create_asset(name,MP,unreal.Material,unreal.MaterialFactoryNew()); Y=[-200]
    def E(c,**k): Y[0]+=170; return SP(MEL.create_material_expression(m,getattr(unreal,'MaterialExpression'+c),-700,Y[0]),**k)
    C=MEL.connect_material_expressions; O=lambda e,o,pr:MEL.connect_material_property(e,o,getattr(unreal.MaterialProperty,'MP_'+pr))
    V3=lambda v:E('Constant3Vector',constant=unreal.LinearColor(v[0],v[1],v[2],1))
    if not n: O(V3(tint),'','BASE_COLOR'); O(E('Constant',r=rough),'','ROUGHNESS')
    else:
        wp=E('WorldPosition'); mk=E('ComponentMask',r=not vert,g=not vert,b=vert,a=False); C(wp,'',mk,''); uv=mk; dv=E('Divide',const_b=cm)
        if vert:  # sturdy wall mapping: U=x+y runs along axis-aligned walls, V=world height, both in real cm
            dt=E('DotProduct'); C(wp,'',dt,'A'); C(V3((1,1,0)),'',dt,'B'); uv=E('AppendVector'); C(dt,'',uv,'A'); C(mk,'',uv,'B')
        C(uv,'',dv,'A'); ST=unreal.MaterialSamplerType
        S=lambda k,st:(lambda t:(C(dv,'',t,'UVs'),t)[1])(E('TextureSample',texture=tex(n,k),sampler_type=st))
        mu=E('Multiply'); C(S('color',ST.SAMPLERTYPE_COLOR),'RGB',mu,'A'); C(V3(tint),'',mu,'B'); O(mu,'','BASE_COLOR')
        nr=E('Multiply'); C(S('normal',ST.SAMPLERTYPE_NORMAL),'RGB',nr,'A'); C(V3((1,-1 if FLIP else 1,1)),'',nr,'B'); O(nr,'','NORMAL')
        rm=E('Multiply',const_b=rs); C(S('roughness',ST.SAMPLERTYPE_MASKS),'R',rm,'A'); O(rm,'','ROUGHNESS')
    MEL.recompile_material(m); EAL.save_asset(p); return m
MUD=mat('M_Mud','brown_mud_02',300.); MUDW=mat('M_MudWet','brown_mud_02',300.,rs=.3,tint=(.5,.45,.4))
STONE=mat('M_Stone','brick_moss_001',180.,True); STONEW=mat('M_StoneWet','brick_moss_001',180.,True,.45,(.58,.6,.57))
GRAV=mat('M_Gravel','rocky_gravel',220.); FOR=mat('M_Forest','forest_ground_04',350.)
ROOF=mat('M_Roof','brick_moss_001',90.,rs=.9,tint=(.5,.2,.13)); WATER=mat('M_Water',tint=(.02,.035,.03),rough=.04)
WOOD=EAL.load_asset('/Game/RiverArt/Deck/M_RF_Deck_1')  # read-only dependency, never modified
if not WOOD: raise RuntimeError('missing /Game/RiverArt/Deck/M_RF_Deck_1')
if not LES.new_level(LV): raise RuntimeError('new_level failed for '+LV)
CUBE,SPH,CYL=[EAL.load_asset('/Engine/BasicShapes/'+s) for s in ('Cube','Sphere','Cylinder')]; CE=unreal.CollisionEnabled
def box(nm,c,s,m,roll=0,pitch=0,yaw=0,col=False,mesh=None):
    a=EAS.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(c[0],c[1],c[2]),unreal.Rotator(roll=roll,pitch=pitch,yaw=yaw))
    a.set_actor_label(nm); a.set_folder_path(nm.split('_')[0]); a.set_actor_scale3d(unreal.Vector(s[0]/100.,s[1]/100.,s[2]/100.))
    k=a.static_mesh_component; k.set_static_mesh(mesh or CUBE); k.set_material(0,m)
    k.set_collision_enabled(CE.QUERY_AND_PHYSICS if col else CE.NO_COLLISION); return a
F=lambda r,d,*k:next((float(r[i]) for i in k if isinstance(r.get(i),(int,float))),d)
def R(r):  # web m x,y(height),z -> UE cm x,z,y ; returns centre, size, yaw(deg)
    w,h,d=F(r,1,'w','width','sx'),F(r,3,'h','height','sy'),F(r,1,'d','depth','sz')
    return [F(r,0,'x','cx')*100,F(r,0,'z','cz')*100,F(r,h/2,'y','cy')*100],[w*100,d*100,h*100],-math.degrees(F(r,0,'rot','ry','rotY','rotation'))
def LW(c,yaw,dx,dy,z): a=math.radians(yaw); return [c[0]+dx*math.cos(a)-dy*math.sin(a),c[1]+dx*math.sin(a)+dy*math.cos(a),z]
M=L['MAP']; assert L['crossings']==[-23,-4,15], 'revalidate crossing design'
CR=[([0,-400,0],[1200,240,10],0)]; HX=9500.; HY=14000.; RW=540.
BW,DROP=165.,75.; ang=math.degrees(math.atan2(DROP,BW))
box('Water_River',[0,0,M['waterY']*100-5],[RW*2-10,HY*2,10],WATER)
for s,n in((-1,'W'),(1,'E')):
    box('Ground_Terrain'+n,[s*(RW+HX)/2,0,-25],[HX-RW,HY*2,50],MUD,col=True)
    box('Ground_Verge'+n,[s*(HX-(HX-RW)*.335),0,-23],[(HX-RW)*.67,HY*2,51],FOR)
    box('Ground_Bank'+n,[s*(RW-BW/2),0,-DROP/2-10],[math.hypot(BW,DROP),HY*2,20],GRAV,pitch=s*ang,col=True)
    box('Ground_WetMud'+n,[s*(RW-BW+60),0,-DROP+2],[200,HY*2,8],MUDW)
    box('Road_Bank'+n,[s*(RW+350),-400,.5],[240,5800,1.6],GRAV)
    for i in range(70):
        t=random.random(); r=random.uniform(12,55)
        box('Pebble_%s%02d'%(n,i),[s*(RW-BW*t),random.uniform(-HY,HY),-DROP*t+r*.15],[r*1.4,r,r*.6],STONEW if t>.6 else GRAV,yaw=random.uniform(0,360),mesh=SPH)
    for i in range(6):
        r=random.uniform(60,160)
        box('Puddle_%s%d'%(n,i),[s*(RW+350+random.uniform(-110,110)),random.uniform(-HY,HY)*.9,2.4],[r*1.5,r,1],WATER,yaw=random.uniform(0,180),mesh=CYL)
for j,(c,s,yaw) in enumerate(CR):
    span,wd=max(s[0],s[1],RW*2),min(s[0],s[1])
    for i in range(40):  # 40 individual planks, centre z=-4
        box('Deck_%d_Plank%02d'%(j,i),LW(c,yaw,(i+.5)*span/40-span/2,0,-4),[span/40-1.5,wd+random.uniform(-8,8),6],WOOD,yaw=yaw+random.uniform(-.8,.8),col=True)
    for sx in(-1,1): box('Road_Cross%d%s'%(j,'WE'[sx>0]),[sx*(RW+500),c[1],.8],[1000,wd,2],GRAV)
for key in('walls','bankScreens'):  # blockout records reproduced 1:1 (holes/ruined profiles are whatever the records encode)
    for i,w in enumerate(L.get(key,[])):
        c,s,yaw=R(w); mt=WOOD if w.get('material')=='wood' else STONE
        if 'profile' in w:
            long=0 if s[0]>=s[1] else 1
            heights=w['profile']; steps=len(heights)-1
            for j in range(steps):
                sz=s.copy(); pos=c.copy(); sz[long]=s[long]/steps; sz[2]=s[2]*(heights[j]+heights[j+1])*.5
                pos[long]+=s[long]*((j+.5)/steps-.5); pos[2]+= .5*(sz[2]-s[2])
                box('Broken_%03d_%02d'%(i,j),pos,sz,mt,col=True)
        elif key=='bankScreens' or not w.get('houseId'):
            # Shifted stone courses conform to the existing barrier footprint.
            long=0 if s[0]>=s[1] else 1; courses=max(2,round(s[2]/35))
            for course in range(courses):
                start=-s[long]/2; end=s[long]/2
                while start<end-1:
                    ln=min(end-start,random.uniform(48,86)); sz=s.copy(); pos=c.copy()
                    pos[long]+=start+ln/2; sz[long]=ln-0.5
                    sz[2]=s[2]/courses*1.03; pos[2]+=s[2]*((course+.5)/courses-.5)
                    box('Fieldstone_%03d_%d'%(i,course),pos,sz,STONEW if course==0 else STONE,pitch=random.uniform(-2,2),roll=random.uniform(-2,2),col=True)
                    start+=ln
        else: box('%s_%03d'%(key.capitalize(),i),c,s,mt,yaw=yaw,col=True)
for i,b in enumerate(L.get('bufferPlacements',[])):
    # Two bank huts in the signed buffer locations, dark open door, 8 m footprint.
    c,s,yaw=R(b); cx,cy=c[:2]; sy=1 if i==0 else -1
    for k in (-1,1):
        box('Cabin_side',[cx+k*390,cy,146],[17,780,292],WOOD,col=True)
        box('Cabin_doorjamb',[cx+k*250,cy+sy*390,146],[280,16,292],WOOD,col=True)
        box('Cabin_pitch',[cx+k*215,cy,356],[477,918,16],ROOF,pitch=-k*23)
    box('Cabin_back',[cx,cy-sy*390,146],[795,18,292],WOOD,col=True)
RU=[]
for i,h in enumerate(L.get('houses',[])):
    c,s,yaw=R(h); W,D,H=s
    if h.get('ruined') or h.get('ruin') or h.get('intact') is False or 'ruin' in str(h.get('state',h.get('type',''))).lower(): RU.append(c); continue
    rise=D*.32; hr=D/2+45; ta=rise/(D/2); ra=math.degrees(math.atan(ta)); e=-1 if c[0]>0 else 1; bz=H*.55
    for sd in(-1,1):
        box('Roof_%d_Slab%d'%(i,sd),LW(c,yaw,0,sd*hr/2,H+rise-ta*hr/2+6),[W+70,hr*math.hypot(1,ta),12],ROOF,roll=sd*ra,yaw=yaw)
        box('Roof_%d_Eave%d'%(i,sd),LW(c,yaw,0,sd*hr,H+rise-ta*hr),[W+76,9,16],WOOD,roll=sd*ra,yaw=yaw)
        box('Balcony_%d_Post%d'%(i,sd),LW(c,yaw,e*(W/2+104),sd*D*.33,(bz+90)/2),[9,9,bz+90],WOOD,yaw=yaw)
        for g in range(3): box('Roof_%d_Gable%d_%d'%(i,sd,g),LW(c,yaw,sd*(W/2-12),0,H+rise*(g+.5)/3),[24,D*(1-(g+.5)/3),rise/3],STONE,yaw=yaw)
    box('Roof_%d_Ridge'%i,LW(c,yaw,0,0,H+rise+12),[W+74,22,14],ROOF,yaw=yaw)
    box('Balcony_%d_Floor'%i,LW(c,yaw,e*(W/2+55),0,bz),[110,D*.7,8],WOOD,yaw=yaw)
    box('Balcony_%d_Rail'%i,LW(c,yaw,e*(W/2+107),0,bz+90),[6,D*.7,8],WOOD,yaw=yaw)
def act(cls,nm,loc=(0,0,500),rot=(0,0,0)):
    a=EAS.spawn_actor_from_class(cls,unreal.Vector(*loc),unreal.Rotator(roll=rot[0],pitch=rot[1],yaw=rot[2])); a.set_actor_label(nm); a.set_folder_path('Lighting'); return a
MOV=unreal.ComponentMobility.MOVABLE; sun=act(unreal.DirectionalLight,'RF_Sun',rot=(0,-42,-125))
SP(sun.light_component,mobility=MOV,intensity=75000.,light_color=unreal.Color(r=255,g=244,b=226,a=255),atmosphere_sun_light=True,cast_shadows=True)
sky=act(unreal.SkyLight,'RF_SkyLight')
SP(sky.light_component,mobility=MOV,real_time_capture=True,intensity=1.,light_color=unreal.Color(r=215,g=232,b=255,a=255),cast_shadows=True)
act(unreal.SkyAtmosphere,'RF_SkyAtmosphere'); fog=act(unreal.ExponentialHeightFog,'RF_Fog',(0,0,-DROP))
SP(fog.get_component_by_class(unreal.ExponentialHeightFogComponent),fog_density=.012,fog_height_falloff=.12,fog_max_opacity=.55,start_distance=1500.)
pp=act(unreal.PostProcessVolume,'RF_FixedExposure'); pp.set_editor_property('unbound',True); st=pp.get_editor_property('settings')
SP(st,override_auto_exposure_min_brightness=True,auto_exposure_min_brightness=14.,override_auto_exposure_max_brightness=True,auto_exposure_max_brightness=14.,override_auto_exposure_bias=True,auto_exposure_bias=0.)
pp.set_editor_property('settings',st)  # fixed EV100 14 for 75 klux sun
RE=[c for c in RU if c[0]>0]; T=[sum(c[0] for c in RE)/len(RE),sum(c[1] for c in RE)/len(RE)] if RE else [RW+1500,0]
cl=unreal.Vector(-735,-725,168)  # bridgehead, west bank, eye height
cr=unreal.Rotator(roll=0,pitch=-4,yaw=math.degrees(math.atan2(T[1]-cl.y,T[0]-cl.x)))
cam=EAS.spawn_actor_from_class(unreal.CameraActor,cl,cr); cam.set_actor_label('RF_HeroCamera'); cam.set_editor_property('tags',[unreal.Name('RF_HeroCamera')])
SUB(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(cl,cr)
if not LES.save_current_level(): raise RuntimeError('pre-dress save failed')
exec(open(os.environ["RIVER_DRESS_SCRIPT"], encoding="utf-8").read(),globals())
if not LES.save_current_level(): raise RuntimeError('final save failed for '+LV)
