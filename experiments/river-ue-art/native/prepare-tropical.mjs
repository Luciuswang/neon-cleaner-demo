// node prepare-tropical.mjs <outputdir> | --check
import assert from 'node:assert/strict';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { Vector3, Color, BufferGeometry, Float32BufferAttribute } from '../../sunbreak-storm-v3/vendor/three/build/three.module.js';

const V = (x=0,y=0,z=0) => new Vector3(x,y,z);
const pi = Math.PI, tau = 2*pi, golden = pi*(3-Math.sqrt(5));
const clamp = x => Math.max(0,Math.min(1,x));
const mix = (a,b,t) => a+(b-a)*t;
const dir = a => V(Math.cos(a),0,Math.sin(a));
const radial = (p,d,r) => p.clone().addScaledVector(d,r);
const lift = (p,h) => (p.y+=h,p);
const shade = (v,r=1,g=1,b=1) => [v*r,v*g,v*b].map(clamp);
function random(seed) {
  return (lo,hi) => {
    seed = (Math.imul(1664525,seed)+1013904223)>>>0;
    return mix(lo,hi,seed/4294967296);
  };
}
function batch(name,hex,roughness,doubleSided=false) {
  const material = {name,doubleSided,pbrMetallicRoughness:{
    baseColorFactor:[...new Color(hex).toArray(),1],metallicFactor:0,roughnessFactor:roughness,
  }};
  return {material,pos:[],uv:[],col:[],ix:[],seams:[]};
}
function vertex(b,p,u,v,c) {
  const i=b.pos.length/3;
  b.pos.push(p.x,p.y,p.z); b.uv.push(u,v); b.col.push(...c);
  return i;
}
function quad(b,a,c,d,e) { b.ix.push(a,c,d,a,d,e); }

// Parallel-transported sections keep narrow ribs from twisting on their arch.
function tube(b,path,rows,sides,radii,color) {
  let axis;
  const rings=[], centers=[], ts=Array.isArray(rows)?rows:Array.from({length:rows+1},(_,j)=>j/rows);
  for (const t of ts) {
    const p=path(t), n=path(clamp(t+.0002)).sub(path(clamp(t-.0002))).normalize();
    if (!axis) axis=Math.abs(n.x)<.8?V(1,0,0):V(0,0,1);
    axis=axis.clone().addScaledVector(n,-axis.dot(n)).normalize();
    const ortho=n.clone().cross(axis), ring=[];
    for (let i=0;i<=sides;i++) {
      const a=tau*(i%sides)/sides, [r,s]=radii(t,a);
      const q=radial(radial(p,axis,r*Math.cos(a)),ortho,s*Math.sin(a));
      ring.push(vertex(b,q,i/sides,t,color(t,a)));
    }
    b.seams.push([ring[0],ring[sides]]);
    const prev=rings.at(-1);
    if (prev) for (let i=0;i<sides;i++) quad(b,prev[i],prev[i+1],ring[i+1],ring[i]);
    rings.push(ring); centers.push(p);
  }
  for (const top of [false,true]) {
    const k=top?rings.length-1:0, t=ts[k], cap=[];
    const c=vertex(b,centers[k],.5,.5,color(t,0));
    for (let i=0;i<sides;i++) {
      const a=tau*i/sides;
      cap.push(vertex(b,V().fromArray(b.pos,3*rings[k][i]),.5+.49*Math.cos(a),.5+.49*Math.sin(a),color(t,a)));
    }
    for (let i=0;i<sides;i++) {
      const j=(i+1)%sides;
      b.ix.push(c,cap[top?i:j],cap[top?j:i]);
    }
  }
}
const circular = r => [r,r];

function pinna(b,base,forward,side,length,width,fall,roll,tint) {
  const aim=forward.clone().add(side).normalize(), across=V(-aim.z,0,aim.x);
  const rows=[];
  for (const t of [0,.17,.40,.65,.84]) {
    const path=radial(radial(base,side,length*t),forward,length*t*(.43+.57*t));
    path.y+=length*(.17*Math.sin(pi*t)-fall*t*t);
    const w=width*(.28+.8*Math.sin(pi*t)**.65)*(1-.30*t);
    const row=[];
    for (const k of [-1,0,1]) {
      const p=radial(path,across,k*w);
      p.y+=w*((1-Math.abs(k))*.50+k*roll*(.35+t));
      row.push(vertex(b,p,(k+1)/2,t,shade(tint*(.81+.15*t)*(k===0?1.08:k<0?.92:1),1,1,.94)));
    }
    const last=rows.at(-1);
    if (last) for(let j=0;j<2;j++) quad(b,last[j],last[j+1],row[j+1],row[j]);
    rows.push(row);
  }
  const tip=lift(radial(radial(base,side,length),forward,length),-length*fall);
  const apex=vertex(b,tip,.5,1,shade(tint,.95,1,.88)), last=rows.at(-1);
  b.ix.push(last[0],last[1],apex,last[1],last[2],apex);
}

function palm() {
  const rand=random(614711);
  const bark=batch('Palm | ring-scarred bark','#998673',.94);
  const rib=batch('Palm | petioles and rachises','#a3a45f',.76);
  const green=batch('Palm | mature pinnae','#548842',.67,true);
  const lime=batch('Palm | emerging pinnae','#95ad4d',.66,true);
  const fruit=batch('Palm | olive coconut husks','#9c9952',.87);
  const trunk=t=>V(.91*t*t+.26*Math.sin(pi*t)**2,6.15*t,-.42*t*t+.11*Math.sin(pi*t)**2);
  // Scar spacing drifts up the trunk; each scar has a shadow lip and a sunlit rim.
  const rings=[{t:0,r:0,v:.79}];
  for(let t=.025;t<.964;) {
    const gap=rand(.027,.046);
    for(const [offset,r,v] of [[0,-.006,.65],[.12,.009,.96],[.32,.003,.86],[.67,0,.90]])
      rings.push({t:t+offset*gap,r,v});
    t+=gap;
  }
  rings.push({t:1,r:0,v:.74});
  const scars=new Map(rings.map(s=>[s.t,s]));
  tube(bark,trunk,rings.map(s=>s.t),20,(t,a)=>{
    const r=.124+.089*(1-t)+.135*Math.exp(-22*t)+scars.get(t).r;
    return circular(r*(1+.032*Math.sin(5*a+3*t)+.016*Math.sin(3*a-2*t)));
  },(t,a)=>shade(scars.get(t).v*(.93+.048*Math.sin(3*a+t)+.021*Math.cos(7*a-17*t))));

  const crown=trunk(1);
  for (let i=0;i<14;i++) {
    const age=i/13, az=.28+i*golden+rand(-.15,.15), d=dir(az), s=dir(az+pi/2);
    const span=mix(3.35,1.28,age)*rand(.90,1.09), rise=mix(1.08,2.16,age)*rand(.89,1.10);
    const end=mix(-1.64,1.57,age)+rand(-.22,.22), bend=rand(-.46,.46);
    const origin=lift(radial(crown,d,.055),mix(-.19,.10,age));
    const arch=t=>{
      const p=radial(radial(origin,d,span*(.77*t+.23*t*t)),s,bend*t*t);
      return lift(p,rise*Math.sin(.96*pi*t)+end*t);
    };
    tube(rib,arch,20,7,t=>[.008+.066*(1-t)**1.55,.006+.052*(1-t)**1.55],
      (t,a)=>shade(.71+.20*t+.045*Math.sin(a),1,1,.91));
    const count=Math.round(mix(27,17,age)), blade=i>=11?lime:green, frondTint=rand(.81,1.02);
    for (const hand of [-1,1]) for(let j=0;j<count;j++) {
      const t=.095+.865*(j+(hand===1?.42:0)+rand(-.17,.17))/count;
      const reach=(.20+.65*Math.sin(pi*t)**.77)*(1-.19*age)*rand(.89,1.08);
      const tangent=arch(t+.002).sub(arch(t-.002)); tangent.y=0; tangent.normalize();
      const side=V(-tangent.z,0,tangent.x).multiplyScalar(hand*mix(.99,.54,t));
      const fwd=tangent.multiplyScalar(mix(.19,.77,t)+rand(-.10,.12));
      const root=arch(t);
      pinna(blade,root,fwd,side,reach,rand(.037,.055)*(1-.32*t),rand(.30,.62)+.17*(1-age),
        hand*rand(.04,.49),frondTint*rand(.89,1.06));
    }
  }
  for(let i=0;i<5;i++) {
    const d=dir(.7+i*golden), reach=rand(.18,.32);
    const start=lift(radial(crown,d,reach),rand(-.31,-.10)), len=rand(.21,.29);
    const shape=t=>lift(radial(start,d,.08*t),len*t);
    tube(fruit,shape,12,11,(t,a)=>{
      const r=.007+.125*Math.sin(pi*t)**.7*(1.13-.30*t)*(1+.047*Math.cos(3*a));
      return [r,.96*r];
    },(t,a)=>shade(.80+.14*t+.036*Math.cos(3*a),1,.99,.85));
  }
  return [bark,rib,green,lime,fruit];
}

function bananaBlade(b,rib,stem,az,length,width,rise,fall,bend,rand) {
  const d=dir(az), s=dir(az+pi/2), phase=rand(0,tau), roll=rand(-.37,.37), tint=rand(.84,1.02);
  const spine=t=>lift(radial(radial(stem,d,length*(.64*t+.36*t*t)),s,bend*t*t),
    rise*Math.sin(.84*pi*t)+fall*t);
  tube(rib,spine,24,8,t=>[.005+.052*(1-t)**1.40,.004+.040*(1-t)**1.30],
    (t,a)=>shade(.75+.16*t+.05*Math.sin(a),1,1,.86));
  const widths=[0,.10,.30,.52,.72,.88,1], n=46;
  for (const hand of [-1,1]) {
    const cuts=new Map();
    for(let j=Math.floor(rand(7,14));j<n-4;j+=Math.floor(rand(8,15))) cuts.set(j,Math.floor(rand(1,5)));
    const asym=rand(.87,1.07), edgePhase=rand(0,tau);
    const rows=[];
    for(let j=0;j<=n;j++) {
      const t=j/n, q=.22+.777*t, w=width*asym*(.017+Math.sin(pi*t)**.69)*(1+.17*(.5-t));
      const row=[];
      for(let k=0;k<widths.length;k++) {
        const u=widths[k], edge=u**2.7, groove=Math.cos(tau*(10*t+.22*u)+phase);
        const flex=Math.sin(tau*2.1*t+edgePhase);
        const p=spine(q);
        p.addScaledVector(s,hand*w*u*(1+.058*edge*flex));
        p.addScaledVector(d,w*(.42*u+.07*u*u*flex));
        p.y+=w*(.26*Math.sin(pi*u)-.31*u*u+hand*roll*u+.18*edge*flex+.038*u*groove);
        // Lift one torn lip, let the opposing lip hang; the mesh gap stays open.
        if (cuts.has(j)||cuts.has(j-1)) p.y+=w*edge*(cuts.has(j)?.16:-.13);
        const v=tint*(.84+.067*groove*u+.055*Math.sin(pi*t)+.045*flex*edge);
        row.push(vertex(b,p,(1+hand*u)/2,q,shade(v,1+.05*edge,1,.94-.11*edge)));
      }
      const last=rows.at(-1);
      if (last) for(let k=0;k<widths.length-1;k++) {
        const split=cuts.get(j-1);
        if(split!==undefined && k>=split) continue;
        const a=last[k], c=last[k+1], e=row[k], h=row[k+1];
        // A triangular root to each tear avoids square-ended gaps.
        if (split!==undefined && k===split-1) b.ix.push(...(hand>0?[a,h,e]:[a,e,h]));
        else if (hand>0) quad(b,a,c,h,e); else quad(b,a,e,h,c);
      }
      rows.push(row);
    }
  }
}

function banana() {
  const rand=random(711901);
  const skin=batch('Banana | layered pseudostems','#8d9d5a',.85);
  const rib=batch('Banana | pale midribs','#b9c579',.74);
  const blade=batch('Banana | mature blades','#558a47',.65,true);
  const young=batch('Banana | new growth','#8eb253',.62,true);
  const dry=batch('Banana | dry sheath ribbons','#ae8655',.94,true);
  for(const [plant,x,z,h,count] of [[0,0,0,1.96,5],[1,-.54,.32,1.25,3],[2,.33,.36,.56,0]]) {
    const lean=dir(1+plant*golden), stem=t=>lift(radial(V(x,0,z),lean,.10*h*t*t),h*t);
    const radius=.095*h;
    tube(skin,stem,16,15,(t,a)=>circular(radius*(1-.55*t+.16*Math.exp(-9*t))*
      (1+.05*Math.sin(3*a+.6*t))), (t,a)=>shade(.79+.10*Math.sin(5*a+2*t)+.05*Math.cos(2*a-7*t),1,1,.88));
    // Partly detached overlapping sheaths: broad at their foot, papery free tip.
    for(let i=0;i<(plant===2?2:5);i++) {
      const az=i*golden+plant, r=dir(az), s=dir(az+pi/2), high=rand(.48,.85), rows=[];
      for(let j=0;j<=9;j++) {
        const t=j/9, along=.04+high*t, p=radial(stem(along),r,radius*(1-.55*along)+.011+.063*t**5);
        const w=radius*(.60+.37*Math.sin(pi*t))*(1-.94*t**4);
        const row=[-1,0,1].map(k=>vertex(dry,lift(radial(radial(p,s,k*w),r,-.028*Math.abs(k)),.025*k*t),
          (k+1)/2,t,shade(.72+.17*t+.05*k,1,.94,.89)));
        const prev=rows.at(-1);
        if(prev) for(let k=0;k<2;k++) quad(dry,prev[k],row[k],row[k+1],prev[k+1]);
        rows.push(row);
      }
    }
    for(let j=0;j<count;j++) {
      const age=count===1?0:j/(count-1), origin=stem(.78+.20*age);
      bananaBlade(j===count-1?young:blade,rib,origin,.38+plant*2.4+j*golden+rand(-.23,.23),
        h*rand(.83,1.02)*(1-.20*age),h*rand(.165,.209),h*mix(.36,.60,age),
        h*mix(-.41,.45,age),rand(-.28,.28),rand);
    }
    const d=dir(plant*2+.35), side=dir(plant*2+.35+pi/2), origin=stem(.94);
    const height=h*(plant===2?1.2:.86), rows=[];
    for(let j=0;j<=14;j++) {
      const t=j/14, p=lift(radial(origin,d,.24*height*t*t),height*t);
      const w=height*(.004+.044*Math.sin(pi*t)**.70), row=[];
      for(let k=0;k<=7;k++) {
        const u=k/7, a=tau*(.83*u+.43*t);
        const q=radial(radial(p,side,w*Math.cos(a)),d,w*Math.sin(a));
        row.push(vertex(young,lift(q,.12*w*u),u,t,shade(.81+.13*u+.05*t)));
      }
      const prev=rows.at(-1);
      if(prev) for(let k=0;k<7;k++) quad(young,prev[k],prev[k+1],row[k+1],row[k]);
      rows.push(row);
    }
  }
  return [skin,rib,blade,young,dry];
}

function glb(name,batches,targetHeight) {
  const bounds=new (BufferGeometry)();
  const extent=axis=>batches.reduce(([lo,hi],b)=>{
    for(let i=axis;i<b.pos.length;i+=3) {lo=Math.min(lo,b.pos[i]);hi=Math.max(hi,b.pos[i]);}
    return [lo,hi];
  },[Infinity,-Infinity]);
  const [ground,top]=extent(1), scale=targetHeight?targetHeight/(top-ground):1;
  const chunks=[], bufferViews=[], accessors=[];
  let offset=0;
  function attr(array,type,width,range={}) {
    const index=type==='SCALAR', bytes=Buffer.from(array.buffer,array.byteOffset,array.byteLength);
    const view=bufferViews.push({buffer:0,byteOffset:offset,byteLength:bytes.length,target:index?34963:34962})-1;
    const pad=(-bytes.length)&3; chunks.push(bytes,Buffer.alloc(pad)); offset+=bytes.length+pad;
    return accessors.push({bufferView:view,count:array.length/width,componentType:index?5125:5126,type,...range})-1;
  }
  const primitives=batches.map((b,i)=>{
    for(let j=0;j<b.pos.length;j++) b.pos[j]=(b.pos[j]-(j%3===1?ground:0))*scale;
    const pos=new Float32BufferAttribute(b.pos,3);
    bounds.setAttribute('position',pos); bounds.setIndex(b.ix); bounds.deleteAttribute('normal');
    bounds.computeBoundingBox(); bounds.computeVertexNormals();
    const normals=bounds.getAttribute('normal').array;
    for(const [a,c] of b.seams) {
      const n=V().fromArray(normals,3*a).add(V().fromArray(normals,3*c)).normalize();
      n.toArray(normals,3*a); n.toArray(normals,3*c);
    }
    const range={min:bounds.boundingBox.min.toArray(),max:bounds.boundingBox.max.toArray()};
    return {attributes:{POSITION:attr(pos.array,'VEC3',3,range),NORMAL:attr(normals,'VEC3',3),
      TEXCOORD_0:attr(Float32Array.from(b.uv),'VEC2',2),COLOR_0:attr(Float32Array.from(b.col),'VEC3',3)},
      material:i,mode:4,indices:attr(Uint32Array.from(b.ix),'SCALAR',1)};
  });
  const doc={asset:{version:'2.0',generator:'Neon Cleaner tropical sidecar'},scene:0,scenes:[{nodes:[0]}],
    nodes:[{name,mesh:0}],meshes:[{name,primitives}],materials:batches.map(b=>b.material),
    buffers:[{byteLength:offset}],bufferViews,accessors};
  const json=Buffer.from(JSON.stringify(doc)), text=Buffer.concat([json,Buffer.alloc((-json.length)&3,32)]);
  const h=Buffer.alloc(20), bin=Buffer.alloc(8);
  h.write('glTF'); h.writeUInt32LE(2,4); h.writeUInt32LE(28+text.length+offset,8);
  h.writeUInt32LE(text.length,12); h.write('JSON',16); bin.writeUInt32LE(offset); bin.write('BIN\0',4);
  return Buffer.concat([h,text,bin,...chunks]);
}

// Validate the serialized bytes, including per-material index storage and actual
// face areas. --check exercises the same export path without writing assets.
function verify(bytes,name) {
  const end=20+bytes.readUInt32LE(12), g=JSON.parse(bytes.subarray(20,end)), start=end+8;
  assert.equal(bytes.readUInt32LE(8),bytes.length);
  assert.equal(bytes.readUInt32LE(end),bytes.length-start);
  assert.deepEqual(g.buffers,[{byteLength:bytes.length-start}]);
  assert.equal(g.meshes.length,1); assert.deepEqual(g.nodes,[{name,mesh:0}]);
  function read(id,width) {
    const a=g.accessors[id],v=g.bufferViews[a.bufferView],n=a.count*width;
    assert.equal(v.byteLength,4*n); assert.ok(v.byteOffset%4===0 && v.byteOffset+v.byteLength<=g.buffers[0].byteLength);
    const Type=a.componentType===5125?Uint32Array:Float32Array;
    return new Type(bytes.buffer,bytes.byteOffset+start+v.byteOffset,n);
  }
  let triangles=0, low=Infinity, high=-Infinity;
  for (const prim of g.meshes[0].primitives) {
    const a=prim.attributes, p=read(a.POSITION,3), n=read(a.NORMAL,3), uv=read(a.TEXCOORD_0,2);
    const c=read(a.COLOR_0,3), ix=read(prim.indices,1), mat=g.materials[prim.material];
    assert.ok(mat.name && mat.pbrMetallicRoughness.baseColorFactor.slice(0,3).every(v=>v>0 && v<1));
    assert.ok(new Set(c).size>12 && c.every(v=>v>=0 && v<=1));
    assert.ok(p.every(Number.isFinite) && n.length===p.length && c.length===p.length);
    assert.ok(uv.length*3===p.length*2 && uv.every(v=>v>=0 && v<=1));
    for(let i=0;i<p.length;i+=3) {
      assert.ok(Math.abs(Math.hypot(n[i],n[i+1],n[i+2])-1)<2e-5,`${mat.name}: normal ${i/3}`);
      low=Math.min(low,p[i+1]); high=Math.max(high,p[i+1]);
    }
    assert.equal(ix.length%3,0); assert.ok(ix.every(v=>v<p.length/3));
    const pa=V(),ab=V(),ac=V(),vn=V();
    for(let i=0;i<ix.length;i+=3) {
      const [a,b,c]=ix.subarray(i,i+3);
      pa.fromArray(p,3*a); ab.fromArray(p,3*b).sub(pa); ac.fromArray(p,3*c).sub(pa);
      ab.cross(ac); assert.ok(ab.lengthSq()>1e-19,`${mat.name}: zero-area face ${i/3}`);
      vn.fromArray(n,3*a).add(pa.fromArray(n,3*b)).add(pa.fromArray(n,3*c));
      assert.ok(ab.dot(vn)>0,`${mat.name}: inconsistent face ${i/3}`);
    }
    triangles+=ix.length/3;
  }
  assert.equal(low,0); if(name==='VillagePalm') assert.equal(high,8);
  return `${name}.glb: ${high.toFixed(3)} m, ${triangles} triangles, ${g.materials.length} materials`;
}

const dest=process.argv[2];
if(!dest || process.argv.length!==3) throw Error('Usage: node prepare-tropical.mjs <outputdir> | --check');
const results=[['VillagePalm',palm(),8],['VillageBanana',banana(),0]].map(([name,batches,height])=>{
  const bytes=glb(name,batches,height);
  return {name,bytes,report:verify(bytes,name)};
});
if(dest!=='--check') {
  mkdirSync(dest,{recursive:true});
  for(const {name,bytes} of results) writeFileSync(join(dest,`${name}.glb`),bytes);
}
for(const {report} of results) console.log(report);
