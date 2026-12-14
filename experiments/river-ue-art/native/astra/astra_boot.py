"""Isolated copy author, collision checks and sequential render targets. UE 5.8."""
import os, sys, time, traceback, json, importlib, types, math
from pathlib import Path
import unreal as u

D=Path(__file__).resolve().parent
N=D.parent
S=Path(os.environ["NATIVE_RIVER_QA"]).resolve()
assert Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()==S/'session'
sys.path[:0]=[str(D),str(N/'concept'),str(N)]
SRC='/Game/RiverConcept/L_RiverVillage_Concept'
DST='/Game/RiverAstra/L_RiverVillage_Astra'
mode=os.environ['ASTRA_PASS']
level=SRC if mode=='Compare' else DST
V=u.Vector
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
world=lambda:u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
st=dict(start=time.monotonic(),phase='wait',n=0)
views={
    'bend':((-231,3890,536),(-482,-320,-47),85),
    'bend2':((-148,3700,480),(-629,-320,31),91),
    'village':((-414,3950,553),(-254,-140,-78),81),
    'eye':((-585,1240,170),(-94,-1820,24),82),
    'reverse':((610,-1630,190),(-156,1430,148),83),
    'elevated':((-735,3490,585),(-170,-2200,85),83),
    'veranda':((-920,1530,168),(-2450,925,216),78),
    'ford':((218,1270,108),(-212,-250,33),74),
    'passage':((1850,760,168),(865,-686,147),80),
    'bank':((-690,1640,390),(-45,-1450,34),75)}
def write(name,obj):
    with (S/name).open('x',encoding='utf8') as f:json.dump(obj,f,indent=1,default=str)
def quit_(err=None):
    if err:
        u.log_error(err)
        (S/'boot_error.log').write_text(err,encoding='utf8')
    u.unregister_slate_post_tick_callback(st['h'])
    u.SystemLibrary.quit_editor()
def location(xyz,aim):
    loc=V(*xyz)
    return loc,u.MathLibrary.find_look_at_rotation(loc,V(*aim))
def cameras():
    # The standalone -game entry spawns the stock free-flight pawn above
    # the river bend. It lives only in this UE art project.
    assert not any(isinstance(a,u.PlayerStart) for a in actors.get_all_level_actors())
    pos,rot=location(*views['bend'][:2])
    start=actors.spawn_actor_from_class(u.PlayerStart,pos,rot)
    assert start
    start.set_actor_label('Astra_ExploreStart')
    start.set_folder_path('Astra/Camera marks')
    for key in ['bend','village','eye','reverse','veranda','ford']:
        xyz,aim,fov=views[key]
        loc,rot=location(xyz,aim)
        a=actors.spawn_actor_from_class(u.CameraActor,loc,rot)
        a.set_actor_label('Astra_'+key);a.set_folder_path('Astra/Camera marks')
        a.camera_component.set_field_of_view(fov)
        a.camera_component.set_editor_property('constrain_aspect_ratio',False)
    u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(*location(*views['bend'][:2]))
    return views
def run_pass(name):
    def execute():
        u.log('ASTRA_BEGIN '+name)
        t=time.monotonic()
        ret=importlib.import_module('astra_'+name).apply() if name!='cameras' else cameras()
        u.log('ASTRA_FINISHED %s %.2fs'%(name,time.monotonic()-t))
        if name!='cameras':write(name+'.json',ret)
        return ret
    execute.__module__=name
    return execute

def run():
    import creek_probes,concept_build
    rec=dict(mode=mode,source=SRC,level=level)
    if mode=='Build':
        concept_build.DST=DST
        passes=os.getenv('ASTRA_MODULES','light,ground,stone,village,forest,water,understory,joinery,scarp,cameras').split(',')
        assert all(x in ['light','ground','stone','village','forest','water','understory','joinery','scarp','cameras'] for x in passes)
        rec['build']=concept_build.build(SRC,DST,[run_pass(x) for x in passes])
        # Persist Nanite / instance usage flags set on first binding.
        assert u.EditorAssetLibrary.save_directory('/Game/RiverAstra',only_if_is_dirty=True,recursive=True)
    else:
        assert u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(level)
    snap=creek_probes.snapshot(level)
    assert snap["protectedActorCount"]==615 and snap["transformCollisionDigest"]=="6b0b1e0ae23ac9ac8cd9f9df8f07ac1727edc687417aaf61bc3784bd25b6ee21",snap
    rec["layout"]={k:snap[k] for k in ("protectedActorCount","transformCollisionDigest")}
    acts=actors.get_all_level_actors()
    rb=next(a for a in acts if a.get_actor_label()=="RB_IncisedValley")
    rec["fords"]=creek_probes.trace_fords(rb.get_components_by_class(u.ProceduralMeshComponent))
    wall=[a for a in acts if a.get_actor_label().startswith("Fieldstone_")]
    rec["wallHits"]=[]
    for x in (-750,750):
        for y in (-900,2020):
            for off in (-90,0,90):
                ok=any(a.static_mesh_component.line_trace_component(V(x-135,y+off,96),V(x+135,y+off,96),kind,False,False)
                       for a in wall if abs(a.get_actor_location().x-x)<50 and abs(a.get_actor_location().y-y-off)<110 for kind in (False,True))
                rec["wallHits"].append([x,y+off,ok])
    assert all(p[-1] for p in rec["wallHits"])
    if mode=='Verify':
        from meander_creek import CROSS
        deck=[a.static_mesh_component for a in acts if a.get_actor_label().startswith('Deck_')]
        bed=rb.get_components_by_class(u.ProceduralMeshComponent)
        rec['deckHits']=[]
        for c in deck:
            p=c.get_owner().get_actor_location()
            hit=c.line_trace_component(p+V(0,0,100),p-V(0,0,100),True,False,False)
            rec['deckHits'].append([p.x,p.y,round(hit[0].z,2) if hit else None])
        assert len(deck)==40
        rec['traverses']={}
        for y in CROSS:
            rows=[]
            for x in range(-1200,1201,25):
                top=[]
                for c in list(bed)+(deck if y==-400 else []):
                    hit=c.line_trace_component(V(x,y,205),V(x,y,-110),True,False,False)
                    if hit:top.append(round(hit[0].z,2))
                rows.append([x,max(top) if top else None])
            rec['traverses'][str(y)]=rows
        starts=[a for a in acts if isinstance(a,u.PlayerStart)]
        assert len(starts)==1
        start=starts[0].get_actor_location()
        rec['exploreStart']=[start.x,start.y,start.z]
        rec['decorativeBlockers']=[a.get_actor_label() for a in acts
                if a.get_actor_label().startswith(('AV_','AT_','AF_','AS_','AW_','Astra_RootMats')) and a.get_actor_enable_collision()
                for c in a.get_components_by_class(u.MeshComponent) if c.is_visible() and
                c.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION and
                (not isinstance(c,u.StaticMeshComponent) or c.static_mesh)]
        assert not rec['decorativeBlockers'],rec['decorativeBlockers']
        assert all(row[-1] is not None for row in rec['deckHits'])
        assert all(len(rows)==97 and all(z is not None for x,z in rows) for rows in rec['traverses'].values())
        ridges=[c for a in acts if a.get_actor_label() in ('RVDeco_RidgeMid','RVDeco_RidgeFar')
                for c in a.get_components_by_class(u.InstancedStaticMeshComponent) if c.static_mesh]
        rec['ridgeBindings']=[[c.get_instance_count(),c.get_material(0).get_path_name()] for c in ridges]
        assert sum(r[0] for r in rec['ridgeBindings'])==16
        assert all(r[1].startswith('/Game/RiverAstra/AF_Forest/AF_M_Range_') for r in rec['ridgeBindings'])
        rec['schistWalls']=[a.get_actor_label() for a in acts if a.get_actor_label().startswith('AS_Wall_')
                             and a.static_mesh_component.is_visible() and a.static_mesh_component.static_mesh]
        assert len(rec['schistWalls'])==10
        # A single ray can pass between deck planks. Sweep a standing capsule
        # across the full world, recording floor continuity and side obstruction.
        rec['capsule']={}
        for y in CROSS:
            tests=[]
            def sweep(start,end):
                h=u.SystemLibrary.capsule_trace_single(world(),start,end,32.,88.,
                    u.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[],u.DrawDebugTrace.NONE,True)
                if h is None:return None
                row=h.to_tuple()
                if len(row)<10 or not hasattr(row[4],'z'):
                    raise RuntimeError('Unexpected UE hit data '+str(row))
                if not row[0]:return None
                return [round(row[4].z,2),row[9].get_actor_label() if row[9] else '',bool(row[1])]
            prev=None
            for x in range(-1200,1201,25):
                ground=sweep(V(x,y,172),V(x,y,-40))
                current=V(x,y,ground[0]+6) if ground else None
                contact=sweep(prev,current) if prev is not None and current is not None else None
                tests.append([x,ground,contact])
                prev=current
            rec['capsule'][str(y)]=tests
    rec['actors']=len(acts)
    rec['meshes']=sorted({c.static_mesh.get_path_name().split('.')[0] for a in acts
                     for c in a.get_components_by_class(u.StaticMeshComponent)
                     if c.static_mesh and c.static_mesh.get_path_name().startswith('/Game/RiverAstra/')})
    rec['newMaterials']=sorted({m.get_path_name() for a in acts for c in a.get_components_by_class(u.MeshComponent)
                         for m in c.get_materials() if m and m.get_path_name().startswith('/Game/RiverAstra/')})
    write("record.json",rec)
    def info(a):
        p=a.get_actor_location()
        return [a.get_actor_label(),*[round(n,2) for n in (p.x,p.y,p.z)],
            [[c.get_name(),c.is_visible(),c.get_instance_count() if isinstance(c,u.InstancedStaticMeshComponent) else None,
              [m.get_name() if m else '-' for m in c.get_materials()]] for c in a.get_components_by_class(u.MeshComponent)]]
    write('inventory.json',[info(a) for a in acts])
    # Use the project's Lumen SceneCapture settings and retain only one camera at a time.
    m=types.ModuleType('astra_capture');m.__file__=str(N/'capture_village.py')
    sys.modules[m.__name__]=m
    m.DETAIL_VIEWS=views
    exec(compile(Path(m.__file__).read_bytes(),m.__file__,'exec'),m.__dict__)
    u.unregister_slate_post_tick_callback(m.S['handle']);m.S['handle']=None
    high=mode=='Verify'
    m.MAP=level
    keys=os.getenv('ASTRA_VIEWS','bend,eye,reverse,veranda,ford,passage,elevated,bank' if high else 'bend,eye,reverse').split(',')
    if mode=='Motion':keys=['bend']
    st.update(cap=m,keys=keys,frames={},timings=[],warm=time.monotonic())
    write('cameras.json',views)
    for cmd in ('r.Streaming.PoolSize 2300','r.MaxAnisotropy 16','r.ScreenPercentage 100','r.DynamicRes.OperationMode 0',
                'r.TemporalAA.Quality 2','r.Shadow.Virtual.SMRT.RayCountDirectional 8','r.Lumen.Reflections.Quality 2',
                'r.VolumetricFog.GridPixelSize 8','r.VolumetricFog.GridSizeZ 128','t.IdleWhenNotForeground 0'):
        u.SystemLibrary.execute_console_command(world(),cmd)
def step():
    m=st['cap'];w=world()
    assert m.world_ok()
    if st['phase']=='warm':
        if time.monotonic()-st['warm']<9 or u.AssetRegistryHelpers.get_asset_registry().is_loading_assets():return
        st['phase']='next'
    if st['phase']=='next':
        if not st['keys']:
            write('complete.json',dict(map=level,mode=mode,frames=st['frames'],time=st['timings'],kind='offscreen-cinematic-v1'))
            quit_();return
        k=st['keys'].pop(0)
        m.W,m.H=(4096,2730) if mode=='Verify' and k in ('bend','village','elevated') else (3840,2160) if mode in ('Verify','Motion') else (1536,1024)
        loc,rot=location(*views[k][:2])
        m.spawn(w,k,loc,rot,views[k][2])
        st.update(key=k,n=0,phase='expose',hold=44 if mode!='Build' else 27)
    k=st['key'];a,c,rt=m.S['caps'][k]
    motion=mode=='Motion'
    n=st['n']-st['hold']
    if motion and n>=0:
        f=n/max(1,int(os.environ['ASTRA_FRAMES'])-1)
        f=min(1.,max(0.,(f-.09)/.67))
        p=f*f*(3-2*f)
        loc,rot=location((-231+449*p,3890-2620*p,536-428*p),(-482+270*p,-320+70*p,-47+80*p))
        a.set_actor_location_and_rotation(loc,rot,False,False)
        c.set_editor_property('fov_angle',85.-11.*p)
        st['timings'].append([n,u.SystemLibrary.get_game_time_in_seconds(w),time.monotonic()-st['start'],loc.x,loc.y,loc.z])
    c.capture_scene()
    st['n']+=1
    if n<0:return
    name=('frame_%04d'%n if motion else k)+'.png'
    assert not (S/name).exists()
    u.RenderingLibrary.export_render_target(w,rt,str(S),name)
    assert (S/name).stat().st_size>5000
    st['frames'][name]=[m.W,m.H]
    if motion and n+1<int(os.environ['ASTRA_FRAMES']):return
    c.set_editor_property('texture_target',None)
    actors.destroy_actor(a);m.S['caps'].clear()
    u.log('ASTRA_EXPORTED '+name)
    st['phase']='next'
def tick(dt):
    # Import, save and shader progress dialogs pump nested Slate ticks.
    if st.get('busy'):return
    st['busy']=True
    try:
        elapsed=time.monotonic()-st['start']
        if elapsed>815:raise TimeoutError(st['phase'])
        if st['phase']=='wait':
            if elapsed<3:return
            st['phase']='authoring';run();st['phase']='warm'
        else:step()
    except Exception:quit_(traceback.format_exc())
    finally:st['busy']=False
st['h']=u.register_slate_post_tick_callback(tick)
