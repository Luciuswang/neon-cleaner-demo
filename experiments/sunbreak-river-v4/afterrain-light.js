// Original in-memory sky relighting. Source CC0 HDR remains byte-identical.
// Warp elevation about the horizon, not a sphere rotation that tilts the horizon.
export function lowerSkySun(image,sunPixel,degrees=AFTERRAIN_LIGHT.elevation,tint=AFTERRAIN_LIGHT.tint){
 const {width,height,data}=image,oldElevation=(.5-(Math.floor(sunPixel/width)+.5)/height)*Math.PI;
 const scale=Math.tan(degrees*Math.PI/180)/Math.tan(oldElevation);
 if(!(scale>0&&Number.isFinite(scale)))throw Error('Sky sun must be above the horizon');
 const output=new Float32Array(data.length);
 let peak=-1,newSun=0;
 for(let y=0;y<height;y++){
  const elevation=(.5-(y+.5)/height)*Math.PI;
  const sourceElevation=Math.atan(Math.tan(elevation)/scale);
  const sy=Math.max(0,Math.min(height-1,(.5-sourceElevation/Math.PI)*height-.5)),a=Math.floor(sy),b=Math.min(height-1,a+1),t=sy-a;
  for(let x=0;x<width;x++){
   const dst=(y*width+x)*4,aa=(a*width+x)*4,bb=(b*width+x)*4;
   for(let c=0;c<3;c++)output[dst+c]=(data[aa+c]*(1-t)+data[bb+c]*t)*tint[c];
   output[dst+3]=1;
   const l=output[dst]*.2126+output[dst+1]*.7152+output[dst+2]*.0722;
   if(l>peak){peak=l;newSun=y*width+x}
  }
 }
 return{data:output,sunPixel:newSun,scale};
}

// Shared default-river daylight preset: clear 75-degree near-noon high sun. PC runtime, mobile runtime and
// tools/bake-mobile-maps.mjs all read elevation/sunU/tint/env from here; sun azimuth (sunU) is kept from the earlier morning grade.
// actorLift scales the indirect diffuse on soldier materials and drives their soft camera-side shade bounce in this clear-day mode (see actors.js).
// Clear near-noon grade: subtle warm-peach key (not sunset), moderate exposure, slightly cool blue-violet sky fill and ground bounce for shade.
export const AFTERRAIN_LIGHT=Object.freeze({elevation:75,sunU:.385,tint:Object.freeze([1,.985,.96]),env:1.05,sun:5.4,ambient:2.9,exposure:1.18,sky:.95,actorLift:.45,key:0xffe8d0,skyFill:0xc4d2fc,groundFill:0xa6a8bc});
// Actual world-space sun direction for the shared preset (equirect u -> atan2(z,x)); the one crown key for trees, billboards and palms.
export const SUN_DIRECTION=Object.freeze((()=>{const e=AFTERRAIN_LIGHT.elevation*Math.PI/180,a=(AFTERRAIN_LIGHT.sunU-.5)*Math.PI*2,c=Math.cos(e);return[c*Math.cos(a),Math.sin(e),c*Math.sin(a)]})());
export const CROWN_SUN_GLSL='vec3('+SUN_DIRECTION.map(v=>v.toFixed(4)).join(',')+')';
// One shared uniform for every soldier material; 0 means unchanged lighting. Set by the world's weather code.
export const ACTOR_SHADE_LIFT={value:0};
// Shared uniform: extra depth for shaded, non-up-facing world surfaces in the clear-day mode only. 0 means unchanged lighting.
export const SIDE_SHADE={value:0};
export const SIDE_SHADE_DEPTH=.16;
// Chains earlier hooks and cache keys. Only scales existing indirect diffuse where direct light is absent and the
// world normal is not up-facing, so sunlit faces, ground, key and exposure stay as they are.
export function installSideShade(m){
 if(!m||!m.isMeshStandardMaterial||m.userData.sideShade||m.userData.actorShadeLift||m.transparent||m.alphaTest>0||(m.name||'').startsWith('landscape-'))return;
 m.userData.sideShade=true;
 const priorCompile=m.onBeforeCompile,priorKey=m.customProgramCacheKey,priorSource=String(priorCompile);
 m.onBeforeCompile=function(s,r){
  priorCompile.call(this,s,r);
  if(!s.fragmentShader.includes('#include <lights_fragment_end>')||s.fragmentShader.includes('uSideShade'))return;
  s.uniforms.uSideShade=SIDE_SHADE;
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform float uSideShade;').replace('#include <lights_fragment_end>','#include <lights_fragment_end>\n'+
   '{vec3 sLum=vec3(.2126,.7152,.0722);vec3 sN=inverseTransformDirection(normal,viewMatrix);\n'+
   'float sD=dot(reflectedLight.directDiffuse,sLum)/max(dot(diffuseColor.rgb,sLum),.02);\n'+
   'reflectedLight.indirectDiffuse*=1.-uSideShade*(1.-smoothstep(.3,.8,abs(sN.y)))*(1.-smoothstep(.05,.45,sD));}');
 };
 m.customProgramCacheKey=function(){return priorKey.call(this)+'|'+priorSource+'|side-shade-v1'};
 m.needsUpdate=true;
}
// Background-only broken cumulus. One small tileable noise texture generated in memory and shared by both renderers;
// a camera-centred far-plane box samples it five times per sky pixel. It is drawn only for the main camera, so
// PMREM, planar reflections and the HDR sun disc are untouched. No fetch, no binary asset.
let cloudNoise=null;
function cloudNoiseTexture(T){
 if(cloudNoise)return cloudNoise;
 const N=256,data=new Uint8Array(N*N*4);
 const hash=(x,y,s)=>{let h=Math.imul(x,374761393)^Math.imul(y,668265263)^Math.imul(s,1274126177);h=Math.imul(h^(h>>>13),1274126177);return((h^(h>>>16))>>>0)/4294967296};
 const noise=(u,v,p,s)=>{const x=u*p,y=v*p,x0=Math.floor(x),y0=Math.floor(y),fx=x-x0,fy=y-y0,sx=fx*fx*(3-2*fx),sy=fy*fy*(3-2*fy),a=x0%p,b=(x0+1)%p,c=y0%p,d=(y0+1)%p;
  return(hash(a,c,s)*(1-sx)+hash(b,c,s)*sx)*(1-sy)+(hash(a,d,s)*(1-sx)+hash(b,d,s)*sx)*sy};
 const fbm=(u,v,p,s)=>{let sum=0,amp=.5,norm=0;for(let o=0;o<5;o++){sum+=noise(u,v,p<<o,s+o)*amp;norm+=amp;amp*=.5}return sum/norm};
 for(let y=0;y<N;y++)for(let x=0;x<N;x++){const u=x/N,v=y/N,i=(y*N+x)*4;data[i]=fbm(u,v,4,11)*255;data[i+1]=fbm(u,v,8,37)*255;data[i+2]=fbm(u,v,3,71)*255;data[i+3]=255}
 const t=new T.DataTexture(data,N,N,T.RGBAFormat,T.UnsignedByteType);t.name='background-cumulus-noise';
 t.wrapS=t.wrapT=T.RepeatWrapping;t.magFilter=T.LinearFilter;t.minFilter=T.LinearMipmapLinearFilter;t.generateMipmaps=true;t.needsUpdate=true;
 return cloudNoise=t;
}
export function buildBackgroundClouds(T,{sunDirection,camera,hdr=true}){
 const v3=(x,y,z)=>new T.Vector3(x,y,z);
 const uniforms={uNoise:{value:cloudNoiseTexture(T)},uSun:{value:sunDirection.clone().normalize()},uOn:{value:1},
  uLit:{value:hdr?v3(.62,.615,.60):v3(.80,.80,.78)},uShade:{value:hdr?v3(.21,.225,.26):v3(.36,.39,.45)},uHaze:{value:hdr?v3(.42,.46,.52):v3(.60,.66,.74)},
  uSkyTop:{value:hdr?v3(.055,.12,.36):v3(.11,.24,.58)},uSkyLow:{value:hdr?v3(.20,.30,.52):v3(.36,.50,.74)}};
 const material=new T.ShaderMaterial({name:'background-cumulus',uniforms,transparent:true,depthWrite:false,depthTest:true,side:T.BackSide,fog:false,toneMapped:!!hdr,
  vertexShader:'varying vec3 vDir;void main(){vDir=position;vec4 p=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);gl_Position=p.xyww;}',
  fragmentShader:'uniform sampler2D uNoise;uniform vec3 uSun;uniform vec3 uLit;uniform vec3 uShade;uniform vec3 uHaze;uniform vec3 uSkyTop;uniform vec3 uSkyLow;uniform float uOn;varying vec3 vDir;\n'+
   'float cloudDensity(vec2 p){return texture2D(uNoise,p).r*.72+texture2D(uNoise,p*3.7+.31).g*.28;}\n'+
   'void main(){vec3 d=normalize(vDir);float up=max(d.y,0.);\n'+
   'vec2 p=d.xz/(up+.16)*.42+vec2(.13,.71);\n'+
   'float open=texture2D(uNoise,p*.31+.47).b;float th=mix(.63,.50,smoothstep(.38,.62,open));\n'+
   'float base=texture2D(uNoise,p).r;float det=texture2D(uNoise,p*3.7+.31).g;float n=base*.72+det*.28;float a=smoothstep(th,th+.2,n)*(.5+.5*smoothstep(.34,.58,det));\n'+
   'vec2 toSun=uSun.xz/(max(uSun.y,0.)+.16)*.42+vec2(.13,.71)-p;toSun/=length(toSun)+.001;\n'+
   'float b2=texture2D(uNoise,p+toSun*.03).r;\n'+
   'float thick=clamp((n-th)*4.,0.,1.);float sunward=clamp(.5+(base-b2)*4.,0.,1.);float sd=max(dot(d,uSun),0.);\n'+
   'float light=clamp(sunward*(1.-.55*thick)+.34*(1.-thick)+pow(sd,8.)*(1.-thick)*.25,0.,1.);\n'+
   'vec3 c=mix(uHaze,mix(uShade,uLit,light),smoothstep(0.,.3,d.y));\n'+
   'a*=.9*uOn*smoothstep(.012,.13,d.y)*(1.-smoothstep(.93,.992,sd));float h=smoothstep(.04,.75,d.y);float b=uOn*smoothstep(0.,.1,d.y)*mix(.14,.6,h)*(1.-smoothstep(.962,.996,sd));vec3 s=mix(uSkyLow,uSkyTop,h);float A=a+b*(1.-a);\n'+
   'gl_FragColor=vec4((c*a+s*b*(1.-a))/max(A,1e-4),A);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}'});
 const mesh=new T.Mesh(new T.BoxGeometry(2,2,2),material);mesh.name='background-cumulus';mesh.frustumCulled=false;mesh.renderOrder=-1000;
 mesh.castShadow=mesh.receiveShadow=false;
 mesh.onBeforeRender=(renderer,scene,viewer)=>{uniforms.uOn.value=viewer===camera?1:0};
 return{mesh,uniforms};
}
