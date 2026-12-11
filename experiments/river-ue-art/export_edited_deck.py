import unreal,os,json
# Unreal editor Python, READ-ONLY: re-exports the existing 127 hand-edited RiverArt actors to raw.glb and writes slots.json from native readback.
# Creates, imports, spawns, sets, recompiles and saves nothing; only writes the two new files in RIVER_SURFACE_WORK.
# SUPPORTED edits (carried through): actor transforms and folders; baseline (Bridge/Bank/Porch) mesh and slot changes via raw.glb + native 'mats';
#  deck slot reassignment among M_RF_Deck_0..3; tint constant; which texture set a deck material samples; uniform +1/-1 UV flip.
# REJECTED (assert, no default written): added/removed/renamed/duplicate labels; deck mesh not /Engine/BasicShapes/Cube; deck slots != one M_RF_Deck_0..3;
#  BaseColor/Normal not Multiply(TextureSample,Constant3Vector); parameters or any other node; mixed texture sets in one material; tiling other than
#  u==v==+-1 or UV index != 0; normal constant != (f,-f,1); Roughness not the ORM 'G' output; Metallic/Specular/Emissive/Opacity/AO/WPO connected;
#  != 2 texture sets or a missing source PNG; existing raw.glb/slots.json; map not already open (not loaded here, to avoid discarding unsaved edits).
W=os.environ.get('RIVER_SURFACE_WORK','');assert os.path.isdir(W),'RIVER_SURFACE_WORK must exist'
raw=os.path.join(W,'raw.glb');sj=os.path.join(W,'slots.json')
for f in(raw,sj):assert not os.path.lexists(f),'refusing to overwrite '+f
MAP='/Game/RiverArt/L_BridgeBankPorch';D='/Game/RiverArt/Deck';CUBE='/Engine/BasicShapes/Cube.Cube'
EAL=unreal.EditorAssetLibrary;MEL=unreal.MaterialEditingLibrary;MP=unreal.MaterialProperty
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
if os.environ.get('RIVER_UNATTENDED_REOPEN')=='1' and '-run=pythonscript' in unreal.SystemLibrary.get_command_line().lower():
 world=unreal.EditorLoadingAndSavingUtils.load_map(MAP)
assert world and world.get_path_name().split('.')[0]==MAP,'open %s in the editor first (script will not load levels)'%MAP
sm=[a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a,unreal.StaticMeshActor)]
old=[a for a in sm if a.get_actor_label().startswith(('RF_Bridge_','RF_Bank_','RF_Porch_'))]
assert len(old)==87 and len({a.get_actor_label() for a in old})==87,'expected 87 unique baseline actors, got %d'%len(old)
da=[a for a in sm if a.get_actor_label().startswith('RF_Deck_')]
assert len(da)==40 and len({a.get_actor_label() for a in da})==40,'expected 40 unique RF_Deck_ actors, got %d'%len(da)
TS=unreal.MaterialExpressionTextureSample;C3=unreal.MaterialExpressionConstant3Vector;MUL=unreal.MaterialExpressionMultiply;TC=unreal.MaterialExpressionTextureCoordinate
ins=lambda m,e:[x for x in MEL.get_inputs_for_material_expression(m,e) if x]
def rd(i):
 n='M_RF_Deck_%d'%i;m=EAL.load_asset(D+'/'+n);assert type(m) is unreal.Material,'missing/unsupported '+n
 for p in(MP.MP_METALLIC,MP.MP_SPECULAR,MP.MP_EMISSIVE_COLOR,MP.MP_OPACITY,MP.MP_OPACITY_MASK,MP.MP_AMBIENT_OCCLUSION,MP.MP_WORLD_POSITION_OFFSET):
  assert MEL.get_material_property_input_node(m,p) is None,'%s: unsupported connected input %s'%(n,p)
 def tinted(prop):
  x=MEL.get_material_property_input_node(m,prop);assert type(x) is MUL,'%s: %s must be fed by a Multiply'%(n,prop)
  q=ins(m,x);s=[e for e in q if type(e) is TS];c=[e for e in q if type(e) is C3]
  assert len(q)==2 and len(s)==1 and len(c)==1,'%s: %s Multiply must be TextureSample x Constant3Vector'%(n,prop)
  k=c[0].get_editor_property('constant');return s[0],[k.r,k.g,k.b]
 def tex(s,suf):
  t=s.get_editor_property('texture');assert t and t.get_name().endswith(suf),'%s: expected %s texture, got %s'%(n,suf,t.get_name() if t else None)
  return t.get_name()[:-len(suf)]
 def sign(s):
  q=ins(m,s);assert len(q)==1 and type(q[0]) is TC,'%s: sample must be fed only by a TextureCoordinate'%n
  u,v,ci=(q[0].get_editor_property(k) for k in('u_tiling','v_tiling','coordinate_index'))
  assert ci==0 and u==v and u in(1.,-1.),'%s: unsupported UV index/tiling %s %s %s'%(n,ci,u,v);return u
 bs,tint=tinted(MP.MP_BASE_COLOR);ns,nc=tinted(MP.MP_NORMAL);rs=MEL.get_material_property_input_node(m,MP.MP_ROUGHNESS)
 assert type(rs) is TS and MEL.get_material_property_input_node_output_name(m,MP.MP_ROUGHNESS)=='G','%s: Roughness must be ORM sample G'%n
 base={tex(bs,'_BC'),tex(ns,'_N'),tex(rs,'_ORM')};assert len(base)==1,'%s: mixed texture sets %s'%(n,sorted(base))
 f={sign(bs),sign(ns),sign(rs)};assert len(f)==1,'%s: samples disagree on UV sign'%n
 f=f.pop();assert nc==[f,-f,1.],'%s: normal constant %s does not match UV sign %s'%(n,nc,f)
 return m,{'tex':base.pop(),'flip':int(f<0),'tint':[round(v,6) for v in tint]}
R=[rd(i) for i in range(4)];DM={m.get_path_name():m.get_name() for m,_ in R}
sets=sorted({d['tex'] for _,d in R});assert len(sets)==2,'expected 2 texture sets, got %s'%sets
for s in sets:
 for k in('_BC','_N','_ORM'):assert os.path.isfile(os.path.join(W,s+k+'.png')),'missing source PNG '+os.path.join(W,s+k+'.png')
cube=EAL.load_asset('/Engine/BasicShapes/Cube');assert cube
for a in da:
 c=a.static_mesh_component;ms=c.get_materials();L=a.get_actor_label()
 assert c.static_mesh and c.static_mesh.get_path_name()==CUBE,L+': deck mesh is not the engine cube'
 assert len(ms)==1 and ms[0] and ms[0].get_path_name() in DM,L+': deck slot must be exactly one M_RF_Deck_0..3'
ax,how='y','assumed'  # same probe as author_deck.py; fallback is recorded in uv_probe, not hidden
try:
 vs,_t,_n,uvs,_g=unreal.ProceduralMeshLibrary.get_section_from_static_mesh(cube,0,0);mz=max(q.z for q in vs);top=[i for i,q in enumerate(vs) if q.z>mz-.01]
 cov=lambda g:abs(sum((g(vs[i])-sum(g(vs[j]) for j in top)/len(top))*uvs[i].y for i in top))
 ax,how=('y' if cov(lambda q:q.y)>=cov(lambda q:q.x) else 'x'),'measured'
except Exception as e:unreal.log_warning('cube uv probe failed, web tool will correct orientation: %s'%e)
allA=old+da
slots={'uv_long_axis':ax,'uv_probe':how,'deck':{m.get_name():d for m,d in R},'actors':{a.get_actor_label():{'name':a.get_name(),'mats':[m.get_name() if m else None for m in a.static_mesh_component.get_materials()]} for a in allA}}
assert len(slots['actors'])==127,'expected 127 actors, got %d'%len(slots['actors'])
o=unreal.GLTFExportOptions();o.set_editor_property('bake_material_inputs',unreal.GLTFMaterialBakeMode.DISABLED)
assert o.get_editor_property('bake_material_inputs')==unreal.GLTFMaterialBakeMode.DISABLED,'material bake not disabled'
assert unreal.GLTFExporter.export_to_gltf(world,raw,o,set(allA)) and os.path.isfile(raw) and os.path.getsize(raw)>1000,'glTF export failed (delete any partial raw.glb before retrying)'
with open(sj,'x') as fh:json.dump(slots,fh,indent=1)
unreal.log('RiverArt re-export: 127 actors, sets %s, uv %s (%s), raw.glb %d bytes'%(sets,ax,how,os.path.getsize(raw)))
