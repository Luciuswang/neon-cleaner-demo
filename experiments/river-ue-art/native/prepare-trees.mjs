// Expand the team's CC0 web LODs without changing vertices, UVs or embedded images.
import fs from 'node:fs';import path from 'node:path';
import {MeshoptDecoder} from '../../sunbreak-storm-v3/vendor/three/examples/jsm/libs/meshopt_decoder.module.js';
await MeshoptDecoder.ready;
const [src,dst]=process.argv.slice(2);fs.mkdirSync(dst,{recursive:true});
for(const name of ['island_tree_01','tree_small_02']){
 const f=fs.readFileSync(path.join(src,'foliage-revision',name+'-far.glb')),jlen=f.readUInt32LE(12),g=JSON.parse(f.subarray(20,20+jlen)),bin=f.subarray(28+jlen),chunks=[];let off=0;
 for(const v of g.bufferViews){
  const e=v.extensions?.EXT_meshopt_compression;let data;
  if(e){data=Buffer.alloc(e.count*e.byteStride);MeshoptDecoder.decodeGltfBuffer(data,e.count,e.byteStride,bin.subarray(e.byteOffset||0,(e.byteOffset||0)+e.byteLength),e.mode,e.filter);if(data.length!==v.byteLength)throw Error('mismatched stride');delete v.extensions.EXT_meshopt_compression;if(!Object.keys(v.extensions).length)delete v.extensions;}
  else{if(v.buffer!==0)throw Error('uncompressed external buffer');data=bin.subarray(v.byteOffset||0,(v.byteOffset||0)+v.byteLength);}
  v.buffer=0;v.byteOffset=off;chunks.push(data);off+=data.length;const pad=(-off)&3;if(pad){chunks.push(Buffer.alloc(pad));off+=pad;}
 }
 for(const key of ['extensionsRequired','extensionsUsed'])if(g[key]){g[key]=g[key].filter(s=>s!=='EXT_meshopt_compression');if(!g[key].length)delete g[key];}
 g.buffers=[{byteLength:off}];const text=Buffer.from(JSON.stringify(g)),js=Buffer.concat([text,Buffer.alloc((-text.length)&3,32)]),h=Buffer.alloc(20),b=Buffer.alloc(8);
 h.write('glTF');h.writeUInt32LE(2,4);h.writeUInt32LE(28+js.length+off,8);h.writeUInt32LE(js.length,12);h.write('JSON',16);b.writeUInt32LE(off);b.write('BIN\0',4);
 fs.writeFileSync(path.join(dst,name+'.glb'),Buffer.concat([h,js,b,...chunks]),{flag:'wx'});
}
