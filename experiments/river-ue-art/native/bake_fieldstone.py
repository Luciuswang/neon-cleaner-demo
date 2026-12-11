"""Bake fitted cladding to ordinary native static meshes, not serialized procedural buffers."""
import json, struct, math, os
from pathlib import Path

def glb(path,name,shape):
    verts,tri,uv,groups,tones=shape
    # z-up centimetres -> glTF y-up metres, proper rotation (no winding reversal).
    pos=[(x*.01,z*.01,-y*.01) for x,y,z in verts]
    uv=[(p[0]+3.2*t,p[1]+5.4*t) for p,t in zip(uv,tones)]
    ids=[j for face in tri for j in face]
    normal=[[0.,0.,0.] for p in pos]
    for a,b,c in tri:
        ab=[i-j for i,j in zip(pos[b],pos[a])];ac=[i-j for i,j in zip(pos[c],pos[a])]
        n=[ab[1]*ac[2]-ab[2]*ac[1],ab[2]*ac[0]-ab[0]*ac[2],ab[0]*ac[1]-ab[1]*ac[0]]
        ln=math.sqrt(sum(v*v for v in n))
        if ln<1e-12:continue
        for j in (a,b,c):
            for k in range(3):normal[j][k]+=n[k]/ln
    for n in normal:
        s=math.sqrt(sum(k*k for k in n)) or 1.
        n[:]=[k/s for k in n]
    binary=bytearray();views=[];acc=[]
    def chunk(rows,fmt,n,kind,typ,bounds=False):
        start=len(binary)
        for v in rows:binary.extend(struct.pack('<'+fmt*n,*v))
        views.append({'buffer':0,'byteOffset':start,'byteLength':len(binary)-start})
        binary.extend(b'\0'*(-len(binary)%4))
        item={'bufferView':len(views)-1,'count':len(rows),'componentType':kind,'type':typ}
        if bounds:item.update(min=list(map(min,zip(*rows))),max=list(map(max,zip(*rows))))
        acc.append(item);return len(acc)-1
    at={'POSITION':chunk(pos,'f',3,5126,'VEC3',True),'NORMAL':chunk(normal,'f',3,5126,'VEC3'),
        'TEXCOORD_0':chunk(uv,'f',2,5126,'VEC2'),'COLOR_0':chunk([(t,.65,.57,1.) for t in tones],'f',4,5126,'VEC4')}
    ii=chunk([(j,) for j in ids],'I',1,5125,'SCALAR')
    pack={'asset':{'version':'2.0'},'buffers':[{'byteLength':len(binary)}],'bufferViews':views,'accessors':acc,
          'meshes':[{'name':name,'primitives':[{'attributes':at,'indices':ii}]}],
          'nodes':[{'name':name,'mesh':0}],'scenes':[{'nodes':[0]}],'scene':0}
    js=json.dumps(pack,separators=(',',':')).encode();js+=b' '*(-len(js)%4)
    path.write_bytes(b'glTF'+struct.pack('<IIII',2,28+len(js)+len(binary),len(js),0x4e4f534a)+js+
                     struct.pack('<II',len(binary),0x004e4942)+binary)

def get(index,shape,length,revision='C'):
    import unreal as u
    assert revision in ('C','Split01')
    e=u.EditorAssetLibrary;name='FittedStone%s%02d'%(revision,index);d='/Game/RiverNative/BankMasonry/'+name
    def meshes():
        return [m for p in e.list_assets(d,True,False) if isinstance((m:=e.load_asset(p)),u.StaticMesh)] if e.does_directory_exist(d) else []
    items=meshes()
    if not items:
        root=Path(os.environ.get('NATIVE_RIVER_QA') or u.Paths.project_saved_dir())/'bank-bakes';root.mkdir(exist_ok=True)
        src=root/(name+'.glb');glb(src,name,shape)
        t=u.AssetImportTask()
        for k,v in dict(filename=str(src),destination_path=d,automated=True,replace_existing=False,save=True).items():t.set_editor_property(k,v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);items=meshes()
    assert len(items)==1,(d,items)
    m=items[0];bb=m.get_bounding_box();sx=bb.max.x-bb.min.x;sy=bb.max.y-bb.min.y
    assert abs(max(sx,sy)-length)<10,(length,sx,sy)
    return m,0 if sx>sy else 90
