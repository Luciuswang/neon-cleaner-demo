import {installRoofPatina} from './roof-patina.js';
import {wallTopAt} from './map-layout.js';
import {cloneSurfaceMaterial,createMasonryMaterial,MASONRY_PALETTE} from './masonry-materials.js';
import {buildStoneCover,isStoneCover} from './stone-cover.js';
export function buildVillage({ T, world, materials, layout, solids }) {
  const G = new T.Group(); G.name = 'village'; world.add(G);
  let seed = 1337;
  const R = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  // Intact-hut timber pass, geometry/UV only; ?look=previous restores the old boards exactly (no location in Node => new look).
  // New look: hut wall/gable boards all go through the woodA batch with per-vertex linear colour (0xb5a58e base, x.90..1.10
  // per board); other woodA shapes get white. Legacy builds no colour attribute. Mud boot prints are ground-shader work, not in this file.
  // Corners per layout: end walls stop on the side-wall centre line, so side-wall boards run .18 past z=Z+-3.5 and bury the
  // end-board ends; their caps sit >=10mm proud of the end-board faces. No R() calls, boxes, solids, batches or draws are added.
  const hutLook = new URLSearchParams(globalThis.location?.search || '').get('look') !== 'previous';
  const ph = (a, b) => { const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return s - Math.floor(s); };
  const tint = (k, c) => cloneSurfaceMaterial(T,materials[k]||materials.plaster,c);
  const M = {
    ochre:createMasonryMaterial(T,materials.plaster,{color:0xbab5a5}),ivory:createMasonryMaterial(T,materials.plaster,{color:0xc1c2b9}),plaster:createMasonryMaterial(T,materials.plaster),
    brick:createMasonryMaterial(T,materials.brick,{role:'course',color:MASONRY_PALETTE.course}),stone:createMasonryMaterial(T,materials.stone,{role:'stone',color:0x9b9e92}),metal:tint('metal',materials.metal.color),
    wood: tint('wood', 0x5b3e27), woodA: tint('wood', 0x8d8473), woodB: tint('wood', 0x6f6352),
    shutter: tint('wood', 0x3f5f52), roof: tint('roof', 0x4b3b36), tile: tint('roof', 0x3a2c29)
  };
  if(hutLook){installRoofPatina(M.tile);installRoofPatina(M.roof);}
  // Intact-hut interior daylight shade: analytic per-surface mask shared by the hut timber/roof-underside materials and one
  // multiply ground decal, so the footprint is identical on mobile and PC (no shadow-map dependence). Mask edges sit on the
  // wall centre lines and the roof slab centre plane: exterior faces, veranda, roof tops and the view through the doors stay
  // unshaded. Reference: ?hutshade=off or setHutShade(false) gives the unshaded image; info().hutShade lists the footprints.
  const huts=(layout.houses||[]).filter(h=>!(h.ruin|0)),hutShadeOn={value:new URLSearchParams(globalThis.location?.search||'').get('hutshade')==='off'?0:1};
  // Half-collapsed (ruin===1) buildings keep a roof over z<h.z only: same analytic shade, faded out towards the missing roof.
  // Roofless ruin===2 is never listed. Mask edges sit on wall centre lines / roof slab centre plane, back door stays lifted.
  const ruinHalf=(layout.houses||[]).filter(h=>(h.ruin|0)===1),HL='#include <lights_physical_fragment>';
  const hutU={uHutOn:hutShadeOn,uHut:{value:huts.map(h=>new T.Vector3(h.x,h.z,h.side))},uRuin:{value:ruinHalf.length?ruinHalf.map(h=>new T.Vector2(h.x,h.z)):[new T.Vector2(0,-9999)]}};
  const HUT_GLSL=`uniform float uHutOn;uniform vec3 uHut[${Math.max(1,huts.length)}];uniform vec2 uRuin[${Math.max(1,ruinHalf.length)}];
vec3 hutMul(vec3 w){vec3 k=vec3(1.);
for(int i=0;i<${huts.length};i++){vec3 h=uHut[i];float dx=w.x-h.x,u=dx*h.z-.375,ax=abs(u),az=abs(w.z-h.y);
float m=(1.-smoothstep(3.045,3.205,ax))*(1.-smoothstep(3.42,3.58,az))*(1.-smoothstep(-.03,.03,w.y-(2.65+1.7*(1.-abs(dx)/4.7))));
float door=(1.-smoothstep(.55,1.3,abs(dx)))*(1.-smoothstep(0.,2.4,3.5-az));
float bay=smoothstep(1.15,1.5,az)*(1.-smoothstep(2.7,3.05,az))*(1.-smoothstep(0.,2.,u+3.125));
float e=max(door,bay*.8)*(1.-.65*smoothstep(.1,2.3,w.y))*.7;
vec3 q=w-vec3(h.x+h.z*.375,1.9,h.y);float p=1./(1.+dot(q,q)/2.56);
k*=mix(vec3(1.),vec3(.38+.62*e)+vec3(1.,.74,.46)*(.55*p*p),m*uHutOn);}
for(int i=0;i<${ruinHalf.length};i++){vec2 h=uRuin[i];float dx=w.x-h.x,dz=w.z-h.y,ax=abs(dx);
float m=(1.-smoothstep(3.42,3.58,ax))*smoothstep(-3.58,-3.42,dz)*(1.-smoothstep(-1.7,.35,dz))*(1.-smoothstep(-.03,.03,w.y-(3.3+1.7*(1.-ax/3.8))));
float e=(1.-smoothstep(.55,1.3,ax))*(1.-smoothstep(0.,2.4,dz+3.5))*(1.-.65*smoothstep(.1,2.3,w.y))*.7;
k*=mix(vec3(1.),vec3(.38+.62*e),m*uHutOn);}
return k;}
`;
  const hutShadeInfo={get enabled(){return !!hutShadeOn.value},shade:.38,groundY:.015,groundDraws:huts.length||ruinHalf.length?1:0,ruinHalf:ruinHalf.map(h=>({id:h.id,minX:h.x-3.5,maxX:h.x+3.5,minZ:h.z-3.5,maxZ:h.z,fadeEndZ:h.z+.35})),toggle:'?hutshade=off | setHutShade(false)',
    footprints:huts.map(h=>({id:h.id,minX:Math.min(h.x-h.side*2.75,h.x+h.side*3.5),maxX:Math.max(h.x-h.side*2.75,h.x+h.side*3.5),minZ:h.z-3.5,maxZ:h.z+3.5,lampPool:[h.x+h.side*.375,1.9,h.z]}))};
  if(huts.length||ruinHalf.length){
    for(const mk of ['wood','woodA','woodB','roof',...(ruinHalf.length?['ochre','ivory','plaster','brick']:[])]){const m=M[mk],prev=m.onBeforeCompile,key=m.customProgramCacheKey.call(m);
      m.onBeforeCompile=function(s,r){prev?.call(this,s,r);Object.assign(s.uniforms,hutU);
        s.vertexShader=`varying vec3 vHutW;
`+s.vertexShader.replace('void main() {',`void main() {
vHutW=(modelMatrix*vec4(position,1.)).xyz;`);
        s.fragmentShader=`varying vec3 vHutW;
`+HUT_GLSL+s.fragmentShader.replace(s.fragmentShader.includes(HL)?HL:'#include <color_fragment>',a=>a===HL?`diffuseColor.rgb*=hutMul(vHutW);\n`+HL:`#include <color_fragment>
diffuseColor.rgb*=hutMul(vHutW);`);};
      m.customProgramCacheKey=()=>key+'|hutShade'+huts.length+'r'+ruinHalf.length;m.needsUpdate=true;}
    // Ground under the huts is terrain owned elsewhere: one depth-tested, non-writing multiply quad per hut, lifted 15mm with
    // polygon offset (no z-fight); it is not added to solids and uses the same mask function as the timber.
    const gp=[],gi=[];
    huts.forEach((h,n)=>{const cx=h.x+h.side*.375,x0=cx-3.3,x1=cx+3.3,z0=h.z-3.7,z1=h.z+3.7,o=n*4;gp.push(x0,.015,z0,x0,.015,z1,x1,.015,z1,x1,.015,z0);gi.push(o,o+1,o+2,o,o+2,o+3);});
    ruinHalf.forEach((h,n)=>{const x0=h.x-3.7,x1=h.x+3.7,z0=h.z-3.7,z1=h.z+.5,o=(huts.length+n)*4;gp.push(x0,.015,z0,x0,.015,z1,x1,.015,z1,x1,.015,z0);gi.push(o,o+1,o+2,o,o+2,o+3);});
    const gg=new T.BufferGeometry();gg.setAttribute('position',new T.Float32BufferAttribute(gp,3));gg.setIndex(gi);gg.computeBoundingSphere();gg.computeBoundingBox();
    const gm=new T.ShaderMaterial({uniforms:hutU,
      vertexShader:`varying vec3 vHutW;void main(){vec4 w=modelMatrix*vec4(position,1.);vHutW=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`,
      fragmentShader:`varying vec3 vHutW;
`+HUT_GLSL+`void main(){gl_FragColor=vec4(hutMul(vHutW),1.);}`,
      transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.CustomBlending,blendSrc:T.ZeroFactor,blendDst:T.SrcColorFactor,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2});
    const hutGround=new T.Mesh(gg,gm);hutGround.name='village_hut_ground_shade';hutGround.renderOrder=1;G.add(hutGround);
  }
  const B = {};
  const lift=new T.Color(0xb5a58e);lift.r/=M.woodA.color.r;lift.g/=M.woodA.color.g;lift.b/=M.woodA.color.b;
  const board=(a,b)=>{const m=.9+.2*ph(a,b);return [lift.r*m,lift.g*m,lift.b*m];};
  let boxes = 0, solidCount = 0;
  // batched visual box, UVs in meters
  function wallGeometry(w,h,d,profile){
    const g=new T.BoxGeometry(w,h,d,profile&&w>=d?8:1,1,profile&&d>w?8:1);
    if(profile){const p=g.attributes.position;for(let i=0;i<p.count;i++)if(p.getY(i)>0)p.setY(i,wallTopAt(profile,profile.x+p.getX(i),profile.z+p.getZ(i))-profile.y);g.computeVertexNormals()}
    return g;
  }
  const add = (k, w, h, d, x, y, z, rz = 0, ry = 0, profile=null, uo = 0, vo = 0, col=null) => {
    if (!M[k]) k = 'plaster';
    const g = wallGeometry(w,h,d,profile), uv = g.attributes.uv,p=g.attributes.position,n=g.attributes.normal;
    const breakDistance=[];
    for (let i = 0; i < uv.count; i++) {
      uv.setXY(i,uo+(Math.abs(n.getX(i))>.7?p.getZ(i)+d/2:p.getX(i)+w/2),vo+(Math.abs(n.getY(i))>.7?p.getZ(i)+d/2:p.getY(i)+h/2));
      // Distance from the exact unchanged fracture profile, not a horizontal
      // painted stripe. Interpolates across the existing side subdivisions.
      breakDistance.push(profile?Math.max(0,wallTopAt(profile,profile.x+p.getX(i),profile.z+p.getZ(i))-profile.y-p.getY(i)):10);
    }
    if (ry) g.rotateY(ry);
    if (rz) g.rotateZ(rz);
    g.translate(x, y, z);
    const P = g.attributes.position.array, N = g.attributes.normal.array, U = uv.array, I = g.index.array;
    const append=(key,indices,core=0)=>{const b=B[key]||(B[key]={p:[],n:[],u:[],i:[],core:[],break:[],c:0});
      if(hutLook&&key==='woodA'){const q=b.col||(b.col=[]);for(let i=0;i<p.count;i++)q.push(col?col[0]:1,col?col[1]:1,col?col[2]:1);}
      for(let i=0;i<P.length;i++){b.p.push(P[i]);b.n.push(N[i])}
      for(let i=0;i<U.length;i++)b.u.push(U[i]);
      for(let i=0;i<p.count;i++){
        b.core.push(core);
        // Audit guard for standalone small plaster boxes: keep their original
        // batch/indices, but shade the body as exposed core, never six white faces.
        b.break.push(!profile&&Math.max(w,h,d)<.65?1:0,breakDistance[i]);
      }
      for(const index of indices)b.i.push(index+b.c);b.c+=p.count;
    };
    if(profile){
      // A fractured top exposes the masonry core instead of carrying intact
      // wall plaster over the freshly broken thickness.
      const top=g.groups.find(part=>part.materialIndex===2),rest=[];
      for(let i=0;i<I.length;i++)if(i<top.start||i>=top.start+top.count)rest.push(I[i]);
      append(k,rest);append('brick',I.slice(top.start,top.start+top.count),1);
    }else append(k,I,k==='brick'&&Math.max(w,h,d)<.65?1:0);
    boxes++;g.dispose();
  };
  // invisible per-box collider (no draw call) for shot occlusion
  const inv = new T.MeshBasicMaterial({ visible: false });
  const solid = (w, h, d, x, y, z, rz = 0, ud = {},profile=null,ry=0) => {
    const m = new T.Mesh(wallGeometry(w,h,d,profile), inv);
    m.position.set(x, y, z); m.rotation.z = rz;m.rotation.y=ry; m.userData = ud;
    G.add(m); m.updateMatrixWorld(true); solids.push(m); solidCount++;
  };
  const both = (k, w, h, d, x, y, z, rz = 0, ud,ry=0) => { add(k, w, h, d, x, y, z, rz,ry); solid(w, h, d, x, y, z, rz, ud,null,ry); };

  const houses = layout.houses || [], walls = layout.walls || [];
  const hById = {};
  houses.forEach(h => { hById[h.id] = h; });
  const wallTint = h => (h && Math.round((h.z + 23) / 20) % 2 ? 'ivory' : 'ochre');

  // collision walls: exact boxes
  for (const w of walls) {
    const k = w.material === 'plaster' || !M[w.material] ? wallTint(hById[w.houseId]) : w.material;
    if(isStoneCover(w))boxes++; // replacement visuals below; exact shot shell retained
    else add(k,w.w,w.h,w.d,w.x,w.y,w.z,0,0,w.profile?w:null);
    solid(w.w,w.h,w.d,w.x,w.y,w.z,0,{wall:w.id,houseId:w.houseId,...(w.material==='wood'?{impactKind:'wood'}:null)},w.profile?w:null);
  }

  const stoneCover=buildStoneCover({T,world:G,materials,walls});

  const A = Math.atan2(1.7, 3.8), SL = Math.hypot(3.8, 1.7), nx = Math.sin(A), ny = Math.cos(A), tiles=[];
  for (const h of houses) {
    seed=7331+Math.round((h.z+30)*71); // paired structural/dressing decisions
    const X = h.x, Z = h.z, ruin = h.ruin | 0, ud = { houseId: h.id, roof: true };
    // door height from lintel wall
    let dh = 2.3;
    for (const w of walls) {
      if (w.houseId === h.id && Math.abs(w.x - X) < .5 && Math.abs(Math.abs(w.z - Z) - 3.5) < .4 && w.y - w.h / 2 > 1) dh = w.y - w.h / 2;
    }
    if(ruin===0){
      const A2=Math.atan2(1.7,4.7),S2=Math.hypot(4.7,1.7),tn=['wood','woodA','woodB'],tc=[0x8a6352,0x7d5a4c,0x967060,0x74584e,0x8c6a58,0x857468];
      for(const s of [-1,1]){
        both('roof',S2,.12,8.4,X+s*2.35,3.5,Z,-s*A2,ud);
        for(let i=0;i<15;i++)for(let j=0;j<40;j++){const t=(i+.5)/15;
          tiles.push({x:X+s*4.7*(1-t)+s*Math.sin(A2)*.09,y:2.65+1.7*t+Math.cos(A2)*.09+(i%2)*.012,z:Z-4.2+(j+.5)*.21,rz:-s*A2,sx:4/3,tint:tc[(R()*6)|0]});}
      }
      for(let j=0;j<30;j++)tiles.push({x:X,y:4.45+(j%2)*.014,z:Z-4.2+(j+.5)*.28,rz:0,ry:Math.PI/2,sc:1.35,tint:tc[(R()*6)|0]});
      add('wood',.16,.16,8.2,X-h.side*4.1,2.7,Z);
      for(const w of walls)if(w.houseId===h.id&&w.material==='wood'){
        if(/bench/.test(w.id)){
          add('woodA',w.w+.08,.05,w.d+.08,w.x,w.y+w.h/2+.025,w.z);
          for(const sz of [-1,1])add('woodB',w.w+.03,w.h,.08,w.x,w.y,w.z+sz*(w.d/2-.06));
        }else if(/post/.test(w.id))add('woodB',.7,.07,.07,w.x+h.side*.25,2.37,w.z,h.side*Math.PI/4);
        else{const n=Math.max(1,Math.round(w.h/.22)),bh=w.h/n,zr=w.w<w.d;
          for(let i=0;i<n;i++){const pk=tn[(R()*3)|0];
            if(!hutLook){add(pk,w.w+(zr?.04:0),bh-.02,w.d+(zr?0:.04),w.x,w.y-w.h/2+(i+.5)*bh,w.z);continue;}
            // Lapped boards: no see-through 2cm slits, alternating proud/recessed thickness, and a length
            // extension always smaller than the thickness offset so end faces never sit on a neighbour's face.
            const pt=.04+ph(w.x*3.1+w.z*1.7,w.y+i)*.008+(i%2)*.012,pl=.006+ph(w.z,w.x+w.y)*.01;
            const sd=zr&&Math.abs(w.w-.28)<.01,e0=sd&&Math.abs(w.z-w.d/2-Z+3.5)<.01?.18:0,e1=sd&&Math.abs(w.z+w.d/2-Z-3.5)<.01?.18:0;
            add('woodA',w.w+(zr?pt:pl),bh+.004,w.d+(zr?pl+e0+e1:pt),w.x,w.y-w.h/2+(i+.5)*bh,w.z+(e1-e0)/2,0,0,null,ph(i,w.x+w.z)*3,ph(w.z-i,w.x)*2,board(w.x+i*7.3,w.z+w.y));}}
      }
      for(const e of [-1,1])for(let i=0;i<8;i++){const y=2.65+i*.2125,gw=Math.min(7.2,9.4*(4.1375-y)/1.7-.1);
        if(gw>.1){const gk=tn[(R()*3)|0];
          // Visual only: old gable boards overlapped 7.5mm with coplanar fronts. Shot solid below is unchanged.
          if(hutLook)add('woodA',gw+.012+(i%2)*.01,.22,.106+(i%2)*.016+(e>0?.003:0),X,y+.106,Z+e*3.5,0,0,null,ph(i,X+Z+e)*3,ph(e-i,Z)*2,board(X+i*5.1,Z+e));
          else add(gk,gw,.22,.12,X,y+.106,Z+e*3.5,0,0);
          solid(gw,.22,.12,X,y+.106,Z+e*3.5,0,{...ud,impactKind:'wood'},null,0);}}
      for(const e of [-1,1])for(const s of [-1,1])add('woodB',S2,.2,hutLook?.15+s*.004:.1,X+s*2.35,3.38,Z+e*3.5,-s*A2);
      for(const sz of [-1,1]){
        for(const s of [-1,1])add('wood',.1,dh,.5,X+s*1.16,dh/2,Z+sz*3.5);
        add('wood',2.6,.14,.52,X,dh+.07-(hutLook?.006:0),Z+sz*3.5);
      }
      continue;
    }
    // roof slabs, tile courses, ridge cap
    const len = ruin === 0 ? 7.6 : 3.8, cz = ruin === 0 ? Z : Z - 1.9;
    if (ruin < 2) {
      for (const s of [-1, 1]) {
        both('roof', SL, .12, len, X + s * 1.9, 4.15, cz, -s * A, ud);
        // Visual-only timber wall plate under the surviving half roof: closes the wedge of daylight between the side-wall top
        // and the slab underside. Top face is buried 30mm inside the slab (no coplanar face); stops 20mm short of the broken edge.
        if(ruin===1){add('wood',.36,.2,3.7,X+s*(3.5-nx*.13),3.3+1.7*.3/3.8-ny*.13,Z-1.87,-s*A);
          // Visual-only sloping timber verge at the exposed gable cut z=Z: seals the 20-32mm daylight slit between slab top (+.06)
          // and the tile lips (+.08/+.092). Spans slab-normal -.03..+.105 (buried in slab/rafter below, inside the tile arch above),
          // z from Z-.03 to Z+.02: 20mm proud of the slab end face and ridge cap end, 40mm behind the rafter face, and the two
          // slopes' fronts differ by 4mm where they cross at the ridge (no coplanar faces). No solid, no new batch, no R() call.
          add('wood',SL,.135,.05+s*.004,X+s*1.9+s*nx*.0375,4.15+ny*.0375,Z-.005+s*.002,-s*A);}
        for (let i = 0; i < 13; i++) for(let j=0;j<Math.ceil(len/.24);j++){
          const t = (i + .5) / 13;
          tiles.push({x:X+s*3.8*(1-t)+s*nx*(.08+(i%2)*.012),y:3.3+1.7*t+ny*(.08+(i%2)*.012),z:cz-len/2+(j+.5)*len/Math.ceil(len/.24),rz:-s*A,sz:1.07});
        }
      }
      add('tile', .42, .14, len, X, 5.14, cz);
    }
    if(ruin===2){
      for(const sx of [-1,1]){const height=sx*h.side>0?2.05:1.42;both('wood',.18,height,.18,X+sx*3.35,height/2,Z-3.4,0,ud);add('wood',.06,.24,.12,X+sx*3.35-.04,height+.08,Z-3.4,sx*.12)}
      for(const sx of [-1,1])for(const end of [-1,1])for(let i=0;i<5;i++){
        const height=.10+.16*((i*7+3)%5)/5,px=X+sx*(1.2+i*.5),pz=Z+end*3.5;
        const wall=walls.find(w=>w.id===h.id+`-end-${end}-${sx}`),top=wallTopAt(wall,px,pz);
        both('brick',.46,height,.27,px,top+height/2-.035,pz);
      }
      for(const sx of [-1,1])for(let i=0;i<5;i++){
        add('brick',.44,.16,.30,X+sx*(1.6+i*.27),.08,Z+1.9+(i%2)*.3,0,(i%3)*.41);
        if(i<2)both('wood',1.6,.12,.18,X+sx*2.3,.10,Z-1.4+i*.8,sx*.04,{},sx*(i?.63:-.28));
      }
    }
    // trusses, ridge beam, purlins
    for (const tz of [-3.5, 0, 3.5]) {
      if(ruin===2)continue;
      if(ruin===1&&tz===3.5){
        // Short broken ends remain supported by surviving corner piers. The
        // front truss has fallen; no complete triangle floats over missing wall.
        for(const sx of [-1,1])both('wood',1.12,.16,.16,X+sx*3.05,3.26,Z+tz,sx*.08,ud);
        continue;
      }
      both('wood', 7.2, .16, .16, X, 3.38, Z + tz, 0, ud);
      if (ruin === 2 && tz > 0) continue;
      both('wood', .14, 1.5, .14, X, 4.13, Z + tz, 0, ud);
      for (const s of [-1, 1]) {
        if (ruin === 2 && tz === 0 && s === h.side) continue;
        both('wood', SL, .14, .12, X + s * 1.9, 4.09, Z + tz, -s * A, ud);
      }
    }
    const rl = ruin === 1 ? 4.35 : 7.6;
    if(ruin<2){add('wood', .16, .18, rl-.02, X, 4.86, Z - 3.79 + rl / 2);solid(.16, .18, rl, X, 4.86, Z - 3.8 + rl / 2, 0, ud);}
    for (const s of [-1, 1]) for (const t of [.2, .5, .8]) {
      const pl = ruin === 1 ? 4.1+((s*h.side+1)*.2+t)*.5 : 7.6;
      if(ruin<2){add('wood', .1, .1, pl-.02, X + s * 3.8 * (1 - t), 3.24 + 1.7 * t, Z - 3.79 + pl / 2);solid(.1, .1, pl, X + s * 3.8 * (1 - t), 3.24 + 1.7 * t, Z - 3.8 + pl / 2, 0, ud);}
    }
    // window frames + slatted shutters (opening z[-.9,.9], y 1..2.46 stays clear)
    for (const sx of [-1, 1]) {
      if(ruin===2)continue;
      const wx = X + sx * 3.5;
      add('wood', .46, .08, 2.04, wx, .955, Z);
      add('wood', .46, .08, 2.04, wx, 2.505, Z);
      for (const sz of [-1, 1]) {
        add('wood', .46, 1.48, .07, wx, 1.73, Z + sz * .94);
        if (ruin && R() < .3 * ruin) continue;
        const px = X + sx * 3.74, pz = Z + sz * 1.42;
        add('shutter', .05, 1.46, .07, px, 1.73, pz - .4);
        add('shutter', .05, 1.46, .07, px, 1.73, pz + .4);
        for (let i = 0; i < 8; i++) add('shutter', .03, .13, .76, px, 1.1 + i * .18, pz, sx * .5);
      }
    }
    // door frames, kept outside |x|<1.1
    for (const sz of [-1, 1]) {
      const dz = Z + sz * 3.5;
      if(ruin===2){
        for(const s of [-1,1])add('wood',.1,.75,.5,X+s*1.16,.375,dz,s*.04);
        continue;
      }
      for (const s of [-1, 1]) add('wood', .1, dh, .5, X + s * 1.16, dh / 2, dz);
      if(!(ruin===1&&sz===1))add('wood', 2.6, .14, .52, X, dh + .064, dz);
    }
    // rubble clusters, away from passage
    const nc = 2 + ruin * 3;
    for (let c = 0; c < nc; c++) {
      const lx = (R() < .5 ? -1 : 1) * (1.8 + R() * 1.5);
      const inside = ruin && c % 2;
      const lz = inside ? (R() - .5) * 5 : (R() < .5 ? -1 : 1) * (4.1 + R() * .8);
      for (let i = 0; i < 8; i++) {
        const k = R() < .5 ? 'brick' : 'tile';
        add(k, .22, k === 'brick' ? .07 : .03, .11 + R() * .08,
          X + lx + (R() - .5) * .9, .035, Z + lz + (R() - .5) * .9, (R() - .5) * .5, R() * 3.14);
      }
    }
  }

  // footbridge: deck top y=0, joists below, low side curbs only
  const wk = ['wood', 'woodA', 'woodB'];
  for (let i = 0; i < 40; i++) {
    const k = wk[(R() * 3) | 0], l = 2.4 - R() * .12;
    add(k, .27, .12, l, -5.85 + i * .3, -.06, -4 + (R() - .5) * .06);
  }
  for (const jz of [-5, -4, -3]) add('wood', 12, .18, .14, 0, -.21, jz);
  for (const px of [-5.8, -2, 2, 5.8]) for (const pz of [-5, -3]) add('woodB', .2, 1.3, .2, px, -.95, pz);
  for (const cz2 of [-5.14, -2.86]) add('woodB', 12, .08, .1, 0, .04, cz2);
  solid(12,.12,2.4,0,-.06,-4,0,{bridge:true});
  // Out-of-play village water tank: readable orientation landmark, no cover.
  const tankMat=cloneSurfaceMaterial(T,materials.metal,0x7b8174);tankMat.roughness=.8;
  const tank=new T.Mesh(new T.CylinderGeometry(1.55,1.55,2.5,24),tankMat);tank.position.set(-5,9.1,-39);tank.castShadow=tank.receiveShadow=true;G.add(tank);
  for(const dx of [-1.1,1.1])for(const dz of [-1.1,1.1])add('woodA',.22,7.9,.22,-5+dx,3.95,-39+dz);
  for(const y of [2,4,6])for(const dz of [-1.1,1.1])add('woodB',3.0,.12,.12,-5,y,-39+dz,.65);
  add('woodA',3.5,.2,3.5,-5,7.9,-39);
  for(let i=0;i<18;i++)add('metal',.5,.045,.06,-3.8,.3+i*.42,-37.75);

  const tileGeometry=new T.CylinderGeometry(.115,.115,.34,8,1,true,0,Math.PI);tileGeometry.rotateZ(Math.PI/2);
  const tileMesh=new T.InstancedMesh(tileGeometry,M.tile,tiles.length),dummy=new T.Object3D(),color=new T.Color();
  tiles.forEach((t,i)=>{dummy.position.set(t.x,t.y,t.z);dummy.rotation.set(0,t.ry||0,t.rz);dummy.scale.setScalar(t.sc||1);if(t.sx)dummy.scale.x*=t.sx;if(t.sz)dummy.scale.z*=t.sz;dummy.updateMatrix();tileMesh.setMatrixAt(i,dummy.matrix);if(t.tint){color.set(t.tint);color.r/=M.tile.color.r;color.g/=M.tile.color.g;color.b/=M.tile.color.b}else color.setScalar(.8+(i%7)*.035);tileMesh.setColorAt(i,color)});
  tileMesh.castShadow=tileMesh.receiveShadow=true;tileMesh.computeBoundingSphere();G.add(tileMesh);

  // flush batches: one mesh per material
  let draws = 0, tris = 0;
  for (const k in B) {
    const b = B[k], g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(b.p, 3));
    g.setAttribute('normal', new T.Float32BufferAttribute(b.n, 3));
    g.setAttribute('uv', new T.Float32BufferAttribute(b.u, 2));
    if(k==='brick')g.setAttribute('masonryCore',new T.Float32BufferAttribute(b.core,1));
    if(M[k].userData.masonry?.role==='plaster')g.setAttribute('masonryBreak',new T.Float32BufferAttribute(b.break,2));
    if(b.col){g.setAttribute('color',new T.Float32BufferAttribute(b.col,3));M[k].vertexColors=true;}
    g.setIndex(b.i);
    g.computeBoundingSphere(); g.computeBoundingBox();
    const m = new T.Mesh(g, M[k]);
    m.name = 'village_' + k; m.castShadow = m.receiveShadow = true;
    G.add(m); draws++; tris += b.i.length / 3;
  }
  const counts = { houses: houses.length, walls: walls.length, boxes, solids: solidCount, tiles:tiles.length, drawCalls: draws+2+stoneCover.info().drawCalls, triangles: tris+tiles.length*16+96+stoneCover.info().triangles, stoneCover:stoneCover.info(), hutShade:hutShadeInfo, contribution:'Fable 5.2 structure, reviewed and refined by Codex' };
  let coverReplacement=null;
  return { update() {}, setHutShade(on){hutShadeOn.value=on?1:0;return hutShadeOn.value}, info() { if(!coverReplacement)return counts;const c=coverReplacement.info();return {...counts,drawCalls:counts.drawCalls-counts.stoneCover.drawCalls+c.drawCalls,triangles:counts.triangles-counts.stoneCover.triangles+c.triangles,stoneCover:{...c,fallback:counts.stoneCover.revision}}; },
   setCoverReplacement(replacement){coverReplacement?.setEnabled(false);coverReplacement=replacement;stoneCover.group.visible=!replacement;replacement?.setEnabled(true)},
   projectStoneCoverHit(event){return coverReplacement?null:stoneCover.projectHit(event)} };
}
