// Run with Node. All dimensions are metres, with glTF +Y up.
import { mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { resolve, sep } from 'node:path';

const output = process.argv[2] ? pathToFileURL(resolve(process.argv[2])+sep) : new URL('../../../.local/river-native-village-1211/view01/landforms/', import.meta.url);
const dot = (a, b) => a.reduce((sum, x, i) => sum + x * b[i], 0);
const sub = (a, b) => a.map((x, i) => x - b[i]);
const cross = ([a, b, c], [x, y, z]) => [b*z-c*y, c*x-a*z, a*y-b*x];
const unit = v => v.map(x => x / Math.hypot(...v));
const smooth = x => (x = Math.max(0, Math.min(1, x)), x*x*(3-2*x));
const mix = (a, b, t) => a + (b-a)*t;
const bell = (x, w) => Math.exp(-(x*x)/(w*w));

function noise(x, y, z) {
  const hash = (i, j, k) => {
    let h = Math.imul(i, 374761393) ^ Math.imul(j, 668265263) ^ Math.imul(k, 1597334677);
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    return ((h ^ (h >>> 16)) >>> 0) / 2147483648 - 1;
  };
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z);
  const u = smooth(x-i), v = smooth(y-j), w = smooth(z-k);
  const row = (b, c) => mix(hash(i, b, c), hash(i+1, b, c), u);
  return mix(mix(row(j,k), row(j+1,k), v), mix(row(j,k+1), row(j+1,k+1), v), w);
}

// Each normal and offset describes one bedding face, joint or corner spall.
const planes = [
  [ .11, 1, -.15, .83], [-.07,-1, .09, .88],
  [ 1, .14, .12, .91], [-.89,-.11, .36, .91],
  [-.14, .03, 1, .93], [ .21,-.14,-1, .90],
  [ .68,-.04, .76, 1.05], [-.71, .09,-.72, 1.01],
  [ .81, .30,-.56, 1.02], [-.74,-.23, .59, 1.07],
  [ .46, .84, .31, 1.05], [-.63, .75,-.24, 1.03],
  [ .22,-.85, .48, 1.04], [ .51,-.72,-.42, 1.01],
].map(([x,y,z,d]) => unit([x,y,z]).map(k => k/d));

function stone(direction) {
  // Smooth the intersections, preserving broad near-planar fracture faces.
  const weights = planes.map(p => dot(p, direction));
  const hi = Math.max(...weights);
  const radius = 1 / (hi + Math.log(weights.reduce((s, w) => s+Math.exp(19*(w-hi)), 0))/19);
  const [x,y,z] = direction.map(k => k*radius);
  const bed = y + .10*x - .075*z + .036*noise(2*x, 0, 2*z);
  const side = 1-smooth((Math.abs(direction[1])-.43)/.36);
  const seams = .037*bell(bed+.35,.075) + .021*bell(bed-.05,.053) + .032*bell(bed-.41,.066);
  const spall = (cx,cy,cz,rx,ry,rz) =>
    bell(x-cx,rx)*bell(y-cy,ry)*bell(z-cz,rz);
  const chips = .078*spall(.42,.72,.77,.27,.14,.18)
              + .065*spall(-.77,.28,-.50,.23,.19,.23)
              + .059*spall(.68,-.46,-.61,.19,.17,.22);
  const relief = .044*noise(1.8*x+4,1.8*y,1.8*z) + .016*noise(4*x,4*y-3,4*z)
               + .006*noise(8*x,8*y,8*z) - side*seams*(.80+.40*noise(x,0,z)) - chips;
  return [x + direction[0]*relief + .055*y, y + direction[1]*relief, z + direction[2]*relief];
}

function ridge([x,y,z]) {
  // The buried belly keeps the instance footprint. Three offset limestone
  // crowns rise from a connected shoulder; their unequal gaps form saddles.
  const cap = smooth((y-.03)/.67);
  const crown = (cx,cz,wx,wz,lean) => bell(x-cx-lean*(z-cz),wx)*bell(z-cz,wz);
  const peaks = .37*crown(-.62,-.19,.195,.37,.16)
              + .32*crown( .04, .12,.230,.29,-.30)
              + .29*crown( .65,-.08,.150,.34,.22);
  const notches = .16*crown(-.29,-.02,.15,.65,.12) + .10*crown(.40,.04,.14,.52,-.10);
  const warp = noise(2.3*x+.7, 1.9*y, 2.1*z);
  const bed = 7.1*y + .80*x - .45*z + .50*warp;
  const strata = .012*noise(3*x+1,bed,3*z) + .006*noise(6*x,2*bed+4,6*z)
               + .003*noise(12*x,4*bed,12*z);
  const weather = .046*warp + .024*noise(4.8*x,4*y-2,4.5*z) + strata;
  return [x*(1+cap*weather*.38), y + cap*(peaks-notches+weather), z*(1+cap*weather*.52)];
}

// Six UV islands share geometric samples and normals at every chart border.
// Integer cube coordinates weld corners exactly before projection.
function mesh(res, surface) {
  const points = [], weld = new Map(), ids = [], uv = [], indices = [];
  const faces = [
    (u,v) => [res,v,-u], (u,v) => [-res,v,u],
    (u,v) => [u,res,-v], (u,v) => [u,-res,v],
    (u,v) => [u,v,res], (u,v) => [-u,v,-res],
  ];
  for (const [face, cube] of faces.entries()) {
    const start = ids.length, stride = res+1;
    for (let j=0; j<=res; j++) for (let i=0; i<=res; i++) {
      const coord = cube(2*i-res,2*j-res), key = coord.join(',');
      if (!weld.has(key)) {
        weld.set(key,points.length);
        points.push(surface(unit(coord)));
      }
      ids.push(weld.get(key));
      uv.push((face%3+.015+.97*i/res)/3, (Math.floor(face/3)+.015+.97*(1-j/res))/2);
    }
    for (let j=0; j<res; j++) for (let i=0; i<res; i++) {
      const a = start+j*stride+i, b = a+1, d = a+stride, c = d+1;
      if ((i+j)%2) indices.push(a,b,c, a,c,d);
      else indices.push(a,b,d, b,c,d);
    }
  }

  for (let k=0; k<3; k++) {
    const vals = points.map(p => p[k]), lo = Math.min(...vals), hi = Math.max(...vals);
    for (const p of points) p[k] = Math.fround((p[k]-lo)/(hi-lo)-.5);
  }
  const normals = points.map(() => [0,0,0]);
  for (let i=0; i<indices.length; i+=3) {
    const tri = indices.slice(i,i+3).map(v => ids[v]);
    const [a,b,c] = tri.map(v => points[v]);
    const n = cross(sub(b,a),sub(c,a));
    for (const v of tri) for (let k=0; k<3; k++) normals[v][k] += n[k];
  }
  const smoothNormals = normals.map(unit);
  return {
    pos: new Float32Array(ids.flatMap(v => points[v])),
    normal: new Float32Array(ids.flatMap(v => smoothNormals[v])),
    uv: new Float32Array(uv), index: new Uint16Array(indices),
  };
}

function glb(name, {pos, normal, uv, index}) {
  const views = [], chunks = [], accessors = [];
  let size = 0;
  function add(array, width, type, target, bounds = {}) {
    const data = Buffer.from(array.buffer,array.byteOffset,array.byteLength);
    const view = views.push({buffer:0,byteOffset:size,byteLength:data.length,target})-1;
    chunks.push(data,Buffer.alloc((-data.length)&3));
    size += data.length + ((-data.length)&3);
    return accessors.push({bufferView:view,componentType:width===1?5123:5126,
      count:array.length/width,type,...bounds})-1;
  }
  const attributes = {
    POSITION:add(pos,3,'VEC3',34962,{min:[-.5,-.5,-.5],max:[.5,.5,.5]}),
    NORMAL:add(normal,3,'VEC3',34962), TEXCOORD_0:add(uv,2,'VEC2',34962),
  };
  const primitive = {attributes,indices:add(index,1,'SCALAR',34963),material:0,mode:4};
  const json = Buffer.from(JSON.stringify({
    asset:{version:'2.0',generator:'Neon Cleaner landforms'},scene:0,scenes:[{nodes:[0]}],
    nodes:[{name,mesh:0}],meshes:[{name,primitives:[primitive]}],
    materials:[{name:`${name}_Surface`,pbrMetallicRoughness:{metallicFactor:0,roughnessFactor:.9}}],
    buffers:[{byteLength:size}],bufferViews:views,accessors,
  }));
  const text = Buffer.concat([json,Buffer.alloc((-json.length)&3,32)]);
  const header = Buffer.alloc(20), bin = Buffer.alloc(8);
  header.write('glTF'); header.writeUInt32LE(2,4); header.writeUInt32LE(28+text.length+size,8);
  header.writeUInt32LE(text.length,12); header.write('JSON',16);
  bin.writeUInt32LE(size); bin.write('BIN\0',4);
  return Buffer.concat([header,text,bin,...chunks]);
}

mkdirSync(output,{recursive:true});
for (const [name, resolution, surface] of [['WeatheredStone',32,stone],['KarstRidge',40,ridge]]) {
  const file = fileURLToPath(new URL(`${name}.glb`,output));
  const geometry = mesh(resolution,surface);
  writeFileSync(file,glb(name,geometry));
  console.log(`${file}: ${geometry.index.length/3} triangles`);
}
