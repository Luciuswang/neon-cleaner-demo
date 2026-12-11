// Author real, curved double-sided blades and an undulating shore strip; glTF metre units.
import fs from 'node:fs';import path from 'node:path';import * as THREE from '../../sunbreak-storm-v3/vendor/three/build/three.module.js';
const out=process.argv[2];fs.mkdirSync(out,{recursive:true});let seed=61417;const rand=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);
function save(name,P,I,col){
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setIndex(I);g.computeVertexNormals();g.computeBoundingBox();
 const uv=P.flatMap((v,i)=>i%3===0?[v,P[i+2]]:[]);
 const arrays=[new Float32Array(P),g.attributes.normal.array,new Float32Array(uv),new Float32Array(col),new Uint32Array(I)];
 const views=[],chunks=[];let off=0;for(const a of arrays){const b=Buffer.from(a.buffer);views.push({buffer:0,byteOffset:off,byteLength:b.length});chunks.push(b);off+=b.length;}
 const acc=arrays.map((a,i)=>({bufferView:i,componentType:i===4?5125:5126,count:i===4?a.length:a.length/(i===2?2:3),type:['VEC3','VEC3','VEC2','VEC3','SCALAR'][i]}));
 acc[0].min=g.boundingBox.min.toArray();acc[0].max=g.boundingBox.max.toArray();
 const obj={asset:{version:'2.0'},buffers:[{byteLength:off}],bufferViews:views,accessors:acc,materials:[{name:name+'Mat',doubleSided:true,pbrMetallicRoughness:{metallicFactor:0,roughnessFactor:.86}}],meshes:[{name,primitives:[{attributes:{POSITION:0,NORMAL:1,TEXCOORD_0:2,COLOR_0:3},material:0,indices:4}]}],nodes:[{name,mesh:0}],scenes:[{nodes:[0]}],scene:0};
 const str=Buffer.from(JSON.stringify(obj)),js=Buffer.concat([str,Buffer.alloc((-str.length)&3,32)]),head=Buffer.alloc(20),bh=Buffer.alloc(8);head.write('glTF');head.writeUInt32LE(2,4);head.writeUInt32LE(28+js.length+off,8);head.writeUInt32LE(js.length,12);head.write('JSON',16);bh.writeUInt32LE(off);bh.write('BIN\0',4);fs.writeFileSync(path.join(out,name+'.glb'),Buffer.concat([head,js,bh,...chunks]),{flag:'wx'});
}
for(let v=0;v<2;v++){
 const P=[],I=[],C=[];for(let i=0;i<(v?115:90);i++){
  const az=rand()*Math.PI*2,r=Math.sqrt(rand())*.43,theta=az+(rand()-.5)*2.4,dx=Math.cos(theta),dz=Math.sin(theta),x=r*Math.cos(az),z=r*Math.sin(az),h=(v?.58:.33)*(.5+.85*rand())*(1-r*.4),bend=h*(.28+rand()*.72),w=.009+rand()*(v?.013:.012),tint=.6+.65*rand(),gold=rand()<.14;const base=P.length/3;
  for(let j=0;j<=5;j++){const t=j/5, width=w*(1-t*.985),y=h*(Math.sin(t*1.6)-.18*t*t),bx=x+dx*bend*t*t,bz=z+dz*bend*t*t;for(const side of [-1,0,1]){P.push(bx-dz*width*side+dx*(1-Math.abs(side))*width*.24,y,bz+dx*width*side+dz*(1-Math.abs(side))*width*.24);const k=tint*(.3+.7*Math.sqrt(t))*(side===0?.87:1);C.push(k*(gold?.24:.085),k*(gold?.22:.185),k*(gold?.06:.049));}}
  for(let j=0;j<5;j++)for(let s=0;s<2;s++){const a=base+3*j+s;I.push(a,a+1,a+4,a,a+4,a+3);}
 }save(v?'RiverReeds':'MeadowBlades',P,I,C);
}
for(const side of [-1,1]){
 const P=[],I=[],C=[];const n=370,rows=8;for(let k=0;k<=n;k++)for(let j=0;j<rows;j++){const z=-92+k*.5,t=j/(rows-1),wave=.36*Math.sin(z*.54+side*2)+.45*Math.sin(z*.19+1.6)+.2*Math.sin(z*1.26),x=3.85+t*2.95+wave*(1-.28*t),y=-.48+.57*t+.074*Math.sin(z*.66+t*1.9)*Math.sin(Math.PI*t);P.push(side*x,y,z);C.push(.22+.4*t,.27+.46*t,.19+.52*t);if(k&&j){const a=k*rows+j;let tris=[a-rows-1,a-1,a,a-rows-1,a,a-rows];if(side===-1)tris=tris.reverse();I.push(...tris);}}
 save(side===-1?'ShoreWest':'ShoreEast',P,I,C)
}
