import sys,os,json,struct,math,copy
# usage: python web_patch.py baseline.glb workdir output.glb   (workdir holds raw.glb, slots.json, T_RF_Deck_*.png)
# Rebinds every raw UE material from native slot readback: baseline PBR materials by NAME, deck boards get embedded textures. Geometry untouched.
def rd(p):
 b=open(p,'rb').read();assert b[:4]==b'glTF',p;n,=struct.unpack_from('<I',b,12);g=json.loads(b[20:20+n]);o=20+n;bn=bytearray()
 if o<len(b):m,=struct.unpack_from('<I',b,o);bn=bytearray(b[o+8:o+8+m])
 assert len(g.get('buffers',[]))<=1 and not any('uri' in x for x in g.get('buffers',[])),'need self-contained glb: '+p;return g,bn
assert len(sys.argv)==4,'usage: baseline.glb workdir output.glb'
base,wd,out=map(os.path.abspath,sys.argv[1:4]);raw=os.path.join(wd,'raw.glb')
assert os.path.isfile(base) and os.path.isfile(raw) and out not in(base,raw) and not os.path.exists(out),'bad paths or output exists (no in-place overwrite)'
S=json.load(open(os.path.join(wd,'slots.json')));A=S['actors'];bg,bb=rd(base);g,bn=rd(raw)
if g.get('buffers'):del bn[g['buffers'][0]['byteLength']:]
key={v['name']:k for k,v in A.items()};key.update({k:k for k in A})
def owners(G):
 par={c:i for i,n in enumerate(G['nodes']) for c in n.get('children',[])};r={}
 for i,n in enumerate(G['nodes']):
  if 'mesh' in n:
   j,sc=i,[1,1,1]
   while 1:
    N=G['nodes'][j];sc=[a*b for a,b in zip(sc,N.get('scale',[1,1,1]))]
    if N.get('name') in key or j not in par:break
    j=par[j]
   r.setdefault(key.get(G['nodes'][j].get('name')),[]).append((i,sc))
 return r
sig=lambda G,ns:sorted((G['accessors'][p['attributes']['POSITION']]['count'],G['accessors'][p['indices']]['count'] if 'indices' in p else 0) for i,_ in ns for p in G['meshes'][G['nodes'][i]['mesh']]['primitives'])
ro,bo=owners(g),owners(bg);miss=[k for k in A if k not in ro]
assert len(A)==127 and not miss and None not in ro,'raw glb nodes do not match slots.json: missing %s unowned %d'%(miss[:5],len(ro.get(None,[])))
old=[k for k in A if not k.startswith('RF_Deck_')];assert len(old)==87,'expected 87 baseline actors'
bad=[k for k in old if k not in bo or sig(bg,bo[k])!=sig(g,ro[k])];assert not bad,'geometry differs from baseline: %s'%bad[:5]
bm={m.get('name'):m for m in bg.get('materials',[])};REP={'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}
for k in('materials','textures','images','samplers'):g[k]=[]
g.setdefault('bufferViews',[])
def img(d,mime='image/png'):
 bn.extend(bytes(-len(bn)%4));g['bufferViews'].append({'buffer':0,'byteOffset':len(bn),'byteLength':len(d)});bn.extend(d)
 g['images'].append({'bufferView':len(g['bufferViews'])-1,'mimeType':mime});return len(g['images'])-1
def tex(i,s):
 if s not in g['samplers']:g['samplers'].append(s)
 g['textures'].append({'source':i,'sampler':g['samplers'].index(s)});return len(g['textures'])-1
tc={};dt={};added=[0]
def bt(t):
 if t not in tc:
  T=bg['textures'][t];I=bg['images'][T['source']];assert 'bufferView' in I,'baseline image must be embedded';V=bg['bufferViews'][I['bufferView']];o=V.get('byteOffset',0)
  tc[t]=tex(img(bytes(bb[o:o+V['byteLength']]),I.get('mimeType','image/png')),bg['samplers'][T['sampler']] if 'sampler' in T else REP)
 return tc[t]
def rm(o):
 if isinstance(o,dict):
  for k,v in o.items():
   if k.endswith('Texture') and isinstance(v,dict) and 'index' in v:v['index']=bt(v['index'])
   rm(v)
 elif isinstance(o,list):[rm(v) for v in o]
 return o
def dtex(n):
 if n not in dt:d=open(os.path.join(wd,n+'.png'),'rb').read();added[0]+=len(d);dt[n]=tex(img(d),REP)
 return dt[n]
def deckmat(n,k):
 d=S['deck'][n];k=(2*d['flip']+k)%4
 def ti(sfx,**e):
  r=dict(index=dtex(d['tex']+sfx),**e)
  if k:r['extensions']={'KHR_texture_transform':{'rotation':k*math.pi/2,'offset':[[0,0],[1,0],[1,1],[0,1]][k]}}
  return r
 return {'name':n,'pbrMetallicRoughness':{'baseColorFactor':list(d['tint'])+[1],'baseColorTexture':ti('_BC'),'metallicRoughnessTexture':ti('_ORM'),'metallicFactor':1,'roughnessFactor':1},'normalTexture':ti('_N',scale=1.0)}
def acc(a):
 a=g['accessors'][a];assert a['componentType']==5126;V=g['bufferViews'][a['bufferView']];n=int(a['type'][3]);o=V.get('byteOffset',0)+a.get('byteOffset',0);s=V.get('byteStride',4*n)
 return [struct.unpack_from('<%df'%n,bn,o+i*s) for i in range(a['count'])]
def swap(i,sc):
 # 1 when texture V does not run along the board long axis in the actual exported UVs -> rotate 90 deg
 p=g['meshes'][g['nodes'][i]['mesh']]['primitives'][0]['attributes'];P,U=acc(p['POSITION']),acc(p['TEXCOORD_0']);L=0 if sc[0]>sc[2] else 2
 my=max(q[1] for q in P);t=[j for j,q in enumerate(P) if q[1]>my-1e-4];mp=sum(P[j][L] for j in t)/len(t)
 c=lambda ch:abs(sum((P[j][L]-mp)*U[j][ch] for j in t));return int(c(0)>c(1))
mi={};meshes=[]
def mat(n,k):
 if (n,k) not in mi:
  assert n in S['deck'] or n in bm,'no web material for native material %s'%n
  g['materials'].append(deckmat(n,k) if n in S['deck'] else rm(copy.deepcopy(bm[n])));mi[(n,k)]=len(g['materials'])-1
 return mi[(n,k)]
src=g['meshes'];shared_meshes={}
for L,ns in ro.items():
 mats=A[L]['mats'];j=0;dk=L.startswith('RF_Deck_')
 for i,sc in ns:
  m=copy.deepcopy(src[g['nodes'][i]['mesh']])
  for p in m['primitives']:
   assert j<len(mats) and mats[j],'slot readback missing for %s'%L;p['material']=mat(mats[j],swap(i,sc) if dk else 0);j+=1
  sigmesh=json.dumps({k:v for k,v in m.items() if k!='name'},sort_keys=True)
  if sigmesh not in shared_meshes:shared_meshes[sigmesh]=len(meshes);meshes.append(m)
  g['nodes'][i]['mesh']=shared_meshes[sigmesh]
g['meshes']=meshes
for n in bm:mat(n,0)
assert 0<added[0]<800000,'deck texture budget: %d'%added[0]
def ex(o,s):
 if isinstance(o,dict):
  s.update(o.get('extensions',{}) if isinstance(o.get('extensions'),dict) else {});[ex(v,s) for v in o.values()]
 elif isinstance(o,list):[ex(v,s) for v in o]
 return s
used=sorted(ex(g,set()));req=[e for e in g.get('extensionsRequired',[]) if e in used]
for k,v in(('extensionsUsed',used),('extensionsRequired',req),('textures',g['textures']),('images',g['images']),('samplers',g['samplers'])):
 if v:g[k]=v
 else:g.pop(k,None)
bn.extend(bytes(-len(bn)%4));g['buffers']=[{'byteLength':len(bn)}]
j=json.dumps(g,separators=(',',':')).encode();j+=b' '*(-len(j)%4)
open(out,'wb').write(struct.pack('<4sIIII',b'glTF',2,28+len(j)+len(bn),len(j),0x4E4F534A)+j+struct.pack('<II',len(bn),0x004E4942)+bytes(bn))
print(json.dumps({'output':out,'bytes':os.path.getsize(out),'nodes':len(A),'materials':[m['name'] for m in g['materials']],'deck_texture_bytes':added[0],'deck_uv_rot90':sorted({k for (n,k) in mi if n in S['deck']})}))
