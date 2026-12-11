import unreal,os,json
# Unreal editor Python: adds 40 decorative no-collision deck skins RF_Deck_00..39 + M_RF_Deck_0..3 to the existing RiverArt level, exports all 127 actors to raw.glb and writes slots.json from native readback.
# Assumes the glTF exporter convention web x=UE X/100, web z=UE Y/100, web y=UE Z/100.
W=os.environ.get('RIVER_SURFACE_WORK','');assert os.path.isdir(W),'RIVER_SURFACE_WORK must exist'
MAP='/Game/RiverArt/L_BridgeBankPorch';D='/Game/RiverArt/Deck';EAL=unreal.EditorAssetLibrary;MEL=unreal.MaterialEditingLibrary
at=unreal.AssetToolsHelpers.get_asset_tools();les=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
wpath=lambda:(lambda w:w.get_path_name().split('.')[0] if w else '')(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world())
assert EAL.does_asset_exist(MAP),'level missing: '+MAP
if wpath()!=MAP:les.load_level(MAP)
assert wpath()==MAP,'expected world not loaded: '+wpath()
sm=[a for a in eas.get_all_level_actors() if isinstance(a,unreal.StaticMeshActor)]
old=[a for a in sm if a.get_actor_label().startswith(('RF_Bridge_','RF_Bank_','RF_Porch_'))]
assert len(old)==87 and len({a.get_actor_label() for a in old})==87,'expected 87 unique baseline actors, got %d'%len(old)
dl=[a for a in sm if a.get_actor_label().startswith('RF_Deck_')];deck={a.get_actor_label():a for a in dl}
assert len(deck)==len(dl),'duplicate RF_Deck_ labels present; resolve manually'
assert not dl and not EAL.does_directory_exist(D),'initial authoring only: existing editable deck must not be regenerated'
def imp(n):
 f=os.path.join(W,n+'.png');assert os.path.isfile(f),'missing '+f
 t=unreal.AssetImportTask()
 for k,v in dict(filename=f,destination_path=D,destination_name=n,automated=True,replace_existing=True,save=False).items():t.set_editor_property(k,v)
 at.import_asset_tasks([t]);x=EAL.load_asset(D+'/'+n);assert isinstance(x,unreal.Texture2D),n
 if not n.endswith('_BC'):
  x.set_editor_property('srgb',False);x.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP if n.endswith('_N') else unreal.TextureCompressionSettings.TC_MASKS)
 EAL.save_loaded_asset(x);return x
T={k:imp('T_RF_Deck_'+k) for k in('A_BC','A_N','A_ORM','B_BC','B_N','B_ORM')}
TINT=[[1,1,1],[1,1,1],[.93,.92,.9],[.95,.93,.92]]
def ex(m,c,x,y,**p):
 e=MEL.create_material_expression(m,c,x,y)
 for k,v in p.items():e.set_editor_property(k,v)
 return e
def mk(i):
 n='M_RF_Deck_%d'%i;p=D+'/'+n;f=-1. if i>1 else 1.;S=unreal.MaterialSamplerType;MP=unreal.MaterialProperty
 m=EAL.load_asset(p) if EAL.does_asset_exist(p) else at.create_asset(n,D,unreal.Material,unreal.MaterialFactoryNew())
 assert isinstance(m,unreal.Material),p;MEL.delete_all_material_expressions(m)
 uv=ex(m,unreal.MaterialExpressionTextureCoordinate,-900,0,u_tiling=f,v_tiling=f)
 def ts(k,y,st):
  e=ex(m,unreal.MaterialExpressionTextureSample,-600,y,texture=T['AB'[i%2]+k],sampler_type=st);MEL.connect_material_expressions(uv,'',e,'UVs');return e
 def mul(e,col,y,prop):
  c=ex(m,unreal.MaterialExpressionConstant3Vector,-300,y+120,constant=unreal.LinearColor(col[0],col[1],col[2],1));x=ex(m,unreal.MaterialExpressionMultiply,-150,y)
  MEL.connect_material_expressions(e,'RGB',x,'A');MEL.connect_material_expressions(c,'',x,'B');MEL.connect_material_property(x,'',prop)
 mul(ts('_BC',0,S.SAMPLERTYPE_COLOR),TINT[i],0,MP.MP_BASE_COLOR)
 # source normal is glTF/OpenGL: flip green for UE; flipped-UV variants also negate XY
 mul(ts('_N',300,S.SAMPLERTYPE_NORMAL),(f,-f,1),300,MP.MP_NORMAL)
 MEL.connect_material_property(ts('_ORM',600,S.SAMPLERTYPE_MASKS),'G',MP.MP_ROUGHNESS)
 MEL.recompile_material(m);EAL.save_loaded_asset(m);return m
M=[mk(i) for i in range(4)]
cube=EAL.load_asset('/Engine/BasicShapes/Cube');assert cube;ax,how='y','assumed'
try:
 vs,_t,_n,uvs,_g=unreal.ProceduralMeshLibrary.get_section_from_static_mesh(cube,0,0);mz=max(q.z for q in vs);top=[i for i,q in enumerate(vs) if q.z>mz-.01]
 cov=lambda g:abs(sum((g(vs[i])-sum(g(vs[j]) for j in top)/len(top))*uvs[i].y for i in top))
 ax,how=('y' if cov(lambda q:q.y)>=cov(lambda q:q.x) else 'x'),'measured'
except Exception as e:unreal.log_warning('cube uv probe failed, web tool will correct orientation: %s'%e)
da=[]
for i in range(40):
 L='RF_Deck_%02d'%i;loc=unreal.Vector(-585+30*i,-400,.3);rot=unreal.Rotator(roll=0,pitch=0,yaw=0 if ax=='y' else 90)
 a=deck.get(L) or eas.spawn_actor_from_class(unreal.StaticMeshActor,loc,rot)
 a.set_actor_label(L);a.set_actor_location_and_rotation(loc,rot,False,False)
 # .27m wide x 2.27m long, 4mm thick, top at +5mm over deck; grain V axis aligned to the long web Z dimension
 a.set_actor_scale3d(unreal.Vector(.27,2.27,.004) if ax=='y' else unreal.Vector(2.27,.27,.004))
 c=a.static_mesh_component;c.set_static_mesh(cube);c.set_material(0,M[(3*i+2*(i//4))%4])
 c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION);a.set_actor_enable_collision(False)
 for k,v in(('cast_shadow',False),('can_ever_affect_navigation',False),('generate_overlap_events',False)):c.set_editor_property(k,v)
 a.set_folder_path('RiverArt/Deck');da.append(a)
assert les.save_current_level(),'level save failed'
allA=old+da
slots={'uv_long_axis':ax,'uv_probe':how,'deck':{'M_RF_Deck_%d'%i:{'tex':'T_RF_Deck_'+'AB'[i%2],'flip':int(i>1),'tint':TINT[i]} for i in range(4)},'actors':{a.get_actor_label():{'name':a.get_name(),'mats':[m.get_name() if m else None for m in a.static_mesh_component.get_materials()]} for a in allA}}
assert len(slots['actors'])==127,'expected 127 actors, got %d'%len(slots['actors'])
raw=os.path.join(W,'raw.glb')
if os.path.exists(raw):os.replace(raw,os.path.join(W,'raw.prev.glb'))
o=unreal.GLTFExportOptions()
try:o.set_editor_property('bake_material_inputs',unreal.GLTFMaterialBakeMode.DISABLED)
except Exception as e:unreal.log_warning('bake option: %s'%e)
unreal.GLTFExporter.export_to_gltf(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(),raw,o,set(allA))
assert os.path.isfile(raw) and os.path.getsize(raw)>1000,'glTF export failed'
json.dump(slots,open(os.path.join(W,'slots.json'),'w'),indent=1)
unreal.log('RiverArt deck: 40 skins, uv %s (%s), raw.glb %d bytes'%(ax,how,os.path.getsize(raw)))
