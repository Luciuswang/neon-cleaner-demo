// Save as: experiments/sunbreak-river-v4/qa/dorm-pebble-20261210/detail.test.mjs
// Run:     node experiments/sunbreak-river-v4/qa/dorm-pebble-20261210/detail.test.mjs
//
// Deterministic QA for the optional riverbed pebble detail in mobile-terrain.js.
// Scope: real module + real THREE geometry/materials, fake TextureLoader, captured fake timer.
// NOT covered: no WebGL context, no GLSL compilation, no rendering. onBeforeCompile is executed
// against shader source strings only. This test performs no fs writes and no network access
// (the only fs use is a read-only existsSync check of the two import targets).
// The two import paths were not checked when this file was written; that existsSync check
// verifies them at run time and fails with a clear message if either is wrong.
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const THREE_URL=new URL('../../../sunbreak-storm-v3/vendor/three/build/three.module.js',import.meta.url);
const TERRAIN_URL=new URL('../../mobile-terrain.js',import.meta.url);
for(const u of [THREE_URL,TERRAIN_URL])
 assert.ok(existsSync(fileURLToPath(u)),'import target missing (path not verified): '+fileURLToPath(u));

const THREE=await import(THREE_URL.href);
const {buildMobileTerrain}=await import(TERRAIN_URL.href);
assert.equal(typeof buildMobileTerrain,'function','buildMobileTerrain export');

const PEBBLE_MARK='ganges_river_pebbles';
const REQUIRED_COUNT=8*3+2*3;            // 8 baked surfaces + roof/bark, 3 maps each
const MAX_ANISO=16;                      // module clamps to 4

// ---- fake loader, driven by the active scenario controller ----
let ctl=null;
class FakeTextureLoader{
 loadAsync(path){return ctl.load(path)}
 load(){throw new Error('FakeTextureLoader.load must not be used')}
}
const T={...THREE,TextureLoader:FakeTextureLoader};

function makeCtl(pebblePlan,requiredFail){
 const c={log:[],textures:new Map(),pebbleCalls:0,pebbleTextures:[],pebbleErrors:[],deferreds:[],unexpected:[],requiredError:null};
 const make=path=>{const t=new THREE.Texture();t.name=path;return t};
 c.load=path=>{
  c.log.push(path);
  if(path.includes(PEBBLE_MARK)){
   const step=pebblePlan[c.pebbleCalls++];
   if(step==='ok'){const t=make(path);c.pebbleTextures.push(t);return Promise.resolve(t)}
   if(step==='fail'){const e=new Error('fake pebble failure #'+c.pebbleCalls);c.pebbleErrors.push(e);return Promise.reject(e)}
   if(step==='hang')return new Promise((resolve,reject)=>{c.deferreds.push({resolve:()=>{const t=make(path);c.pebbleTextures.push(t);resolve(t);return t},reject})});
   c.unexpected.push(path);return Promise.reject(new Error('unexpected extra pebble request #'+c.pebbleCalls));
  }
  if(path===requiredFail){c.requiredError=new Error('fake required failure');return Promise.reject(c.requiredError)}
  const t=make(path);c.textures.set(path,t);return Promise.resolve(t);
 };
 c.pebbleRequests=()=>c.log.filter(p=>p.includes(PEBBLE_MARK)).length;
 c.requiredRequests=()=>c.log.filter(p=>!p.includes(PEBBLE_MARK));
 return c;
}

// ---- deterministic captured timer / warn / unhandled-rejection capture ----
const realSetTimeout=globalThis.setTimeout,realWarn=console.warn,realSetImmediate=globalThis.setImmediate;
const timers=[],warns=[],unhandled=[];
const onUnhandled=reason=>{unhandled.push(reason)};
const flush=async()=>{for(let i=0;i<3;i++)await new Promise(r=>realSetImmediate(r))};
const fireTimer=i=>{const t=timers[i];assert.ok(t&&!t.fired,'timer '+i+' available');t.fired=true;t.fn(...t.args)};

function findParts(world){
 let terrain=null,pebbles=null,n=0;
 world.traverse(o=>{
  if(o.isInstancedMesh)pebbles=o;
  else if(o.isMesh&&o.geometry?.getAttribute?.('aZone')){terrain=o;n++}
 });
 assert.equal(n,1,'exactly one terrain mesh (aZone attribute) in scene');
 assert.ok(pebbles,'instanced pebble mesh in scene');
 assert.ok(terrain.material?.isMeshStandardMaterial,'terrain uses a real MeshStandardMaterial');
 return {terrain,ground:terrain.material,stoneMap:pebbles.material.map};
}

function compile(ground){
 const lib=THREE.ShaderLib?.standard;
 const sh={
  uniforms:{},
  vertexShader:lib?.vertexShader??'#include <common>\n#include <begin_vertex>\n',
  fragmentShader:lib?.fragmentShader??'#include <common>\n#include <map_fragment>\n#include <roughnessmap_fragment>\n#include <normal_fragment_maps>\n',
 };
 assert.equal(typeof sh.vertexShader,'string');assert.equal(typeof sh.fragmentShader,'string');
 assert.equal(typeof ground.onBeforeCompile,'function','ground.onBeforeCompile');
 ground.onBeforeCompile(sh,null);
 assert.ok(sh.fragmentShader.includes('uniform sampler2D uMud,uForest,uPebble;'),'sampler declarations injected');
 assert.ok(sh.fragmentShader.includes('texture2D(uPebble,'),'pebble sampler is sampled');
 assert.ok(!sh.fragmentShader.includes('#include <map_fragment>'),'map_fragment replaced');
 assert.ok(sh.vertexShader.includes('attribute vec4 aZone;'),'vertex zone attribute injected');
 for(const k of ['uMud','uForest','uPebble'])assert.ok(sh.uniforms[k]&&'value' in sh.uniforms[k],'uniform '+k);
 return sh;
}

async function boot(pebblePlan){
 timers.length=0;warns.length=0;
 ctl=makeCtl(pebblePlan);
 const world=new THREE.Group(),solids=[];
 const rnd={capabilities:{getMaxAnisotropy:()=>MAX_ANISO}};
 const api=await buildMobileTerrain({T,rnd,world,solids});   // must resolve without any pebble response
 const parts=findParts(world);
 assert.ok(solids.includes(parts.terrain),'terrain registered as solid');
 assert.equal(typeof api.update,'function','update()');

 // Boot contract: required maps only, optional detail not even requested.
 const req=ctl.requiredRequests();
 assert.equal(req.length,REQUIRED_COUNT,'required texture request count');
 assert.equal(new Set(req).size,REQUIRED_COUNT,'each required texture requested once');
 assert.equal(ctl.pebbleRequests(),0,'pebble detail not requested during boot');
 assert.equal(parts.ground.userData.pebbleDetail,'fallback','initial state');
 assert.equal(timers.length,0,'no timers during boot');

 // Fallback uniform is the stone map (cross-checked against what the fake loader served).
 const stonePath=[...ctl.textures.keys()].find(p=>/stone-color\.jpg$/.test(p));
 assert.ok(stonePath,'stone colour map was requested');
 assert.equal(parts.stoneMap,ctl.textures.get(stonePath),'pebble mesh uses served stone map');
 const sh1=compile(parts.ground);
 assert.equal(sh1.uniforms.uPebble.value,parts.stoneMap,'uPebble falls back to stone map');

 // No start before the third update.
 api.update(0);
 assert.equal(ctl.pebbleRequests(),0,'no request after update 1');
 api.update(1/60);
 assert.equal(ctl.pebbleRequests(),0,'no request after update 2');
 assert.equal(parts.ground.userData.pebbleDetail,'fallback','still fallback before update 3');
 await flush();
 assert.equal(ctl.pebbleRequests(),0,'no deferred request before update 3');
 api.update(2/60);
 assert.equal(ctl.pebbleRequests(),1,'exactly one request on update 3');
 assert.equal(parts.ground.userData.pebbleDetail,'loading','loading after update 3');
 assert.equal(sh1.uniforms.uPebble.value,parts.stoneMap,'fallback kept while loading');

 // Recompile reuses the very same uniform objects.
 const sh2=compile(parts.ground);
 assert.notEqual(sh1,sh2);
 for(const k of ['uMud','uForest','uPebble'])assert.equal(sh2.uniforms[k],sh1.uniforms[k],'same '+k+' uniform object on recompile');
 assert.equal(parts.ground.customProgramCacheKey(),parts.ground.customProgramCacheKey(),'stable program cache key');
 return {api,world,solids,sh1,sh2,...parts};
}

function assertDetailTexture(s,t){
 assert.ok(t,'a pebble texture was served');
 assert.equal(s.ground.userData.pebbleDetail,'ready','state ready');
 assert.equal(s.sh1.uniforms.uPebble.value,t,'first program sees detail texture');
 assert.equal(s.sh2.uniforms.uPebble.value,t,'second program sees detail texture');
 const sh3=compile(s.ground);
 assert.equal(sh3.uniforms.uPebble,s.sh1.uniforms.uPebble,'uniform object reused after success');
 assert.equal(sh3.uniforms.uPebble.value,t,'recompile after success keeps detail texture');
 assert.notEqual(t,s.stoneMap,'detail texture differs from fallback');
 assert.equal(t.colorSpace,THREE.SRGBColorSpace,'detail colorSpace');
 assert.equal(t.wrapS,THREE.RepeatWrapping,'detail wrapS');
 assert.equal(t.wrapT,THREE.RepeatWrapping,'detail wrapT');
 assert.equal(t.anisotropy,Math.min(4,MAX_ANISO),'detail anisotropy clamped');
 assert.equal(t.flipY,true,'detail keeps default flipY');
}

async function settleIdle(s,expectedRequests,expectedTimers){
 for(let i=0;i<20;i++)s.api.update(1+i/60);
 await flush();
 assert.equal(ctl.pebbleRequests(),expectedRequests,'no further pebble requests from later updates');
 assert.equal(timers.length,expectedTimers,'no further timers');
 assert.deepEqual(ctl.unexpected,[],'no unexpected pebble requests');
}

const results=[];
const scenario=async(name,fn)=>{await fn();results.push(name);console.log('ok - '+name)};

globalThis.setTimeout=(fn,ms,...args)=>{timers.push({fn,ms,args,fired:false});return timers.length};
console.warn=(...a)=>{warns.push(a)};
process.on('unhandledRejection',onUnhandled);
try{
 await scenario('normal successful detail',async()=>{
  const s=await boot(['ok']);
  await flush();
  assertDetailTexture(s,ctl.pebbleTextures[0]);
  assert.equal(warns.length,0,'no warnings');
  await settleIdle(s,1,0);
 });

 await scenario('hanging optional load: boot and frames proceed on fallback',async()=>{
  const s=await boot(['hang']);            // boot() resolving at all proves boot does not wait
  await flush();
  assert.equal(s.ground.userData.pebbleDetail,'loading','still loading while hung');
  assert.equal(s.sh1.uniforms.uPebble.value,s.stoneMap,'fallback kept while hung');
  assert.equal(warns.length,0,'no warnings while hung');
  await settleIdle(s,1,0);
  assert.equal(s.ground.userData.pebbleDetail,'loading','hang never times out into another state');
  assert.equal(ctl.deferreds.length,1,'one hung request');
  const t=ctl.deferreds[0].resolve();      // late arrival is still applied
  await flush();
  assertDetailTexture(s,t);
  await settleIdle(s,1,0);
 });

 await scenario('failure then recovery via single 4 s retry',async()=>{
  const s=await boot(['fail','ok']);
  await flush();
  assert.equal(s.ground.userData.pebbleDetail,'retry-wait','retry-wait after first failure');
  assert.equal(timers.length,1,'one retry timer');
  assert.equal(timers[0].ms,4000,'retry delay');
  assert.equal(ctl.pebbleRequests(),1,'retry not issued before timer fires');
  assert.equal(s.sh1.uniforms.uPebble.value,s.stoneMap,'fallback kept during retry wait');
  assert.equal(warns.length,0,'no warning on first failure');
  for(let i=0;i<5;i++)s.api.update(.5+i/60);
  assert.equal(ctl.pebbleRequests(),1,'updates do not bypass the retry timer');
  fireTimer(0);
  assert.equal(ctl.pebbleRequests(),2,'retry request issued when timer fires');
  assert.equal(s.ground.userData.pebbleDetail,'loading','loading during retry');
  await flush();
  assertDetailTexture(s,ctl.pebbleTextures[0]);
  assert.equal(warns.length,0,'no warning after recovery');
  await settleIdle(s,2,1);
 });

 await scenario('permanent failure: terminal after two attempts, fallback kept',async()=>{
  const s=await boot(['fail','fail']);
  await flush();
  assert.equal(s.ground.userData.pebbleDetail,'retry-wait');
  assert.equal(timers.length,1);assert.equal(timers[0].ms,4000);
  fireTimer(0);
  assert.equal(ctl.pebbleRequests(),2,'second attempt issued');
  await flush();
  assert.equal(s.ground.userData.pebbleDetail,'failed','terminal failed state');
  assert.equal(timers.length,1,'no retry scheduled after second failure');
  assert.equal(warns.length,1,'exactly one warning');
  assert.match(String(warns[0][0]),/optional pebble detail unavailable/);
  assert.ok(warns[0][1] instanceof Error,'warning carries the error');
  assert.match(warns[0][1].message,/texture did not load: .*ganges_river_pebbles/);
  assert.equal(warns[0][1].cause,ctl.pebbleErrors[1],'cause is the second loader error');
  assert.equal(s.sh1.uniforms.uPebble.value,s.stoneMap,'fallback kept after failure');
  const sh3=compile(s.ground);
  assert.equal(sh3.uniforms.uPebble,s.sh1.uniforms.uPebble,'uniform object reused after failure');
  assert.equal(sh3.uniforms.uPebble.value,s.stoneMap,'recompile after failure still uses fallback');
  await settleIdle(s,2,1);
  assert.equal(s.ground.userData.pebbleDetail,'failed','failed stays terminal');
  assert.equal(warns.length,1,'no repeated warnings');
 });

 await scenario('required texture failure rejects the build',async()=>{
  timers.length=0;warns.length=0;
  ctl=makeCtl([]);
  // Discover a real required path from the module itself instead of hard-coding it.
  {const probe=new THREE.Group();await buildMobileTerrain({T,rnd:{capabilities:{getMaxAnisotropy:()=>MAX_ANISO}},world:probe,solids:[]})}
  const target=ctl.requiredRequests().find(p=>/dirt-color\.jpg$/.test(p));
  assert.ok(target,'dirt colour map is a required request');
  ctl=makeCtl([],target);
  const world=new THREE.Group(),solids=[];
  let caught=null;
  try{await buildMobileTerrain({T,rnd:{capabilities:{getMaxAnisotropy:()=>MAX_ANISO}},world,solids})}catch(e){caught=e}
  assert.ok(caught instanceof Error,'build rejected');
  assert.equal(caught.message,'mobile-terrain: texture did not load: '+target,'rejection names the failed path');
  assert.equal(caught.cause,ctl.requiredError,'rejection preserves loader error as cause');
  assert.equal(world.children.length,0,'nothing added to the world on required failure');
  assert.equal(solids.length,0,'no solids registered on required failure');
  assert.equal(ctl.pebbleRequests(),0,'optional detail never requested');
  assert.equal(timers.length,0,'no timers');assert.equal(warns.length,0,'no optional-detail warning');
  await flush();
 });

 await flush();
 assert.deepEqual(unhandled,[],'no unhandled promise rejections in any scenario');
 console.log('PASS '+results.length+'/5 scenarios (logic only; no WebGL compile or rendering performed)');
}catch(error){
 process.exitCode=1;
 realWarn.call(console,'FAIL after '+results.length+' passing scenario(s)');
 realWarn.call(console,error);
}finally{
 globalThis.setTimeout=realSetTimeout;
 console.warn=realWarn;
 process.off('unhandledRejection',onUnhandled);
 ctl=null;
}
assert.equal(globalThis.setTimeout,realSetTimeout,'setTimeout restored');
assert.equal(console.warn,realWarn,'console.warn restored');
