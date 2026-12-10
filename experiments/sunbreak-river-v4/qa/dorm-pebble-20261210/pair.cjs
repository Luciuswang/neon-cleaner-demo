// qa/public-pair-fire-smoke.cjs — headless public two-client hold-fire smoke for Riverfall dorm rooms.
// Run: PLAYWRIGHT_CORE=<path to playwright-core> CHROME_BIN=<chrome> node qa/public-pair-fire-smoke.cjs
// Exit: 0 pass, 1 fail, 2 inconclusive (real player/round change during the probe).
// Optional env:
//   RF_BLOCK_PEBBLE=1        abort only the mobile guest's GETs for the riverbed texture (permanent-failure stress).
//                            Only the exact riverbed albedo path is blocked. Fails if it wasn't requested.
//   RF_CANDIDATE_STAGE=<dir> LOCAL PREFLIGHT ONLY: serve GET /sunbreak/** from <dir> ("/sunbreak/" stripped); API stays production.
//   RF_TERRAIN_OVERRIDE=<js> LOCAL PREFLIGHT ONLY: serve this one file for GET .../mobile-terrain.js (assumed target name).
// Count actual human seats only from host snapshot flags; never infer bot/human from occupied client slots.
const fs=require('fs'),path=require('path');
const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const ORIGIN='https://youkongwa.com',BASE='/sunbreak/river/',PAGE=ORIGIN+BASE+'dorm.html';
const E=process.env,BLOCK=E.RF_BLOCK_PEBBLE==='1',PEBBLE=/\/assets\/afterrain-detail\/ganges_river_pebbles\/color\.jpg$/;
const STAGE=E.RF_CANDIDATE_STAGE?path.resolve(E.RF_CANDIDATE_STAGE):null,TERRAIN=E.RF_TERRAIN_OVERRIDE?path.resolve(E.RF_TERRAIN_OVERRIDE):null;
const HOLD_MS=1450,MIN_SHOTS=6,FAIL_CAP=12,T0=Date.now();
const MIME={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.svg':'image/svg+xml','.wasm':'application/wasm','.glb':'model/gltf-binary','.mp3':'audio/mpeg','.ogg':'audio/ogg','.woff2':'font/woff2','.ktx2':'image/ktx2'};
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const clean=s=>String(s).replace(/https?:\/\/\S+/g,'<url>').replace(/rf4-(?:h2|v1)-[a-z0-9]+/gi,'<room>').replace(/#room=\S+/g,'#room=<redacted>').slice(0,160);
const log=m=>console.log(`[${((Date.now()-T0)/1000).toFixed(1)}s] ${m}`);
const browsers=[],fails=[],errs=[],auth={},reqFails=new Map(),deliberate=new WeakSet();
let reqFailOverflow=0,blocked=0,staged=0,terrainServed=0,tick=0,lastSeq=-Infinity,snap=null,watch=null,changed='',host,guest;

function noteFail(role,req,why){ // sanitized origin+path only, never query/hash
 let k;try{const u=new URL(req.url());k=`${role} ${req.method()} ${u.origin}${clean(u.pathname)} ${why}`}catch{k=`${role} ${req.method()} <unparsed> ${why}`}
 if(reqFails.has(k))reqFails.set(k,reqFails.get(k)+1);else if(reqFails.size<FAIL_CAP)reqFails.set(k,1);else reqFailOverflow++;
}
const humansOf=ps=>{const k=['human','isHuman','bot','isBot','ai'].find(k=>ps.some(p=>typeof p[k]==='boolean'));return k?{by:k,n:ps.filter(p=>/human/i.test(k)?p[k]===true:p[k]!==true).length}:null};

async function intercept(route,role){
 const q=route.request();let u;try{u=new URL(q.url())}catch{return route.continue()}
 if(q.method()!=='GET'||u.origin!==ORIGIN)return route.continue();
 if(BLOCK&&role==='guest'&&PEBBLE.test(u.pathname)){blocked++;deliberate.add(q);return route.abort('failed')}
 if(TERRAIN&&u.pathname.startsWith(BASE)&&u.pathname.endsWith('/mobile-terrain.js')){terrainServed++;return route.fulfill({status:200,contentType:MIME['.js'],headers:{'cache-control':'no-store'},body:await fs.promises.readFile(TERRAIN)})}
 if(STAGE&&u.pathname.startsWith('/sunbreak/')&&!u.pathname.includes('/api/')){
  let rel;try{rel=decodeURIComponent(u.pathname.slice('/sunbreak/'.length))}catch{rel='\0'}
  let file=path.resolve(STAGE,rel);
  if(rel.includes('\0')||(file!==STAGE&&!file.startsWith(STAGE+path.sep)))return route.fulfill({status:403,body:'forbidden'});
  try{if(u.pathname.endsWith('/')||(await fs.promises.stat(file)).isDirectory())file=path.join(file,'index.html');
   const body=await fs.promises.readFile(file);staged++;
   return route.fulfill({status:200,contentType:MIME[path.extname(file).toLowerCase()]||'application/octet-stream',headers:{'cache-control':'no-store'},body});
  }catch{return route.fulfill({status:404,body:'not in candidate stage'})} // never silently fall back to production statics
 }
 return route.continue();
}

async function client(phone,role){
 const b=await chromium.launch({headless:true,executablePath:E.CHROME_BIN||undefined,args:['--disable-background-timer-throttling','--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding']});browsers.push(b);
 const hook=BLOCK||STAGE||TERRAIN;
 const ctx=await b.newContext({...(phone?{viewport:{width:844,height:390},hasTouch:true,isMobile:true,userAgent:'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'}:{viewport:{width:1100,height:720}}),...(hook?{serviceWorkers:'block'}:{})});
 if(hook)await ctx.route('**/*',r=>intercept(r,role).catch(()=>r.continue().catch(()=>{})));
 const p=await ctx.newPage();
 p.on('pageerror',e=>{if(errs.length<20)errs.push(role+': '+clean(e.message))});
 p.on('requestfailed',q=>{if(!deliberate.has(q))noteFail(role,q,clean(q.failure()?.errorText||'failed').slice(0,40))});
 p.on('response',r=>{if(r.status()>=400)noteFail(role,r.request(),'HTTP '+r.status())});
 if(role==='host')p.on('response',res=>{const q=res.request();if(q.method()!=='POST'||!res.url().endsWith('/api/room'))return;
  try{const body=q.postDataJSON(),s=body.snapshot; // real host-posted snapshot = authoritative; nothing is spoofed or rewritten
   if(body.op!=='sync'||!res.ok()||!Array.isArray(s?.players)||(Number.isFinite(s.seq)&&s.seq<=lastSeq))return;
   if(Number.isFinite(s.seq))lastSeq=s.seq;tick++;
   for(const x of s.players)auth[x.slot]={shots:x.shots|0,hp:+x.hp||0};
   snap={phase:s.phase,total:s.players.length,slots:s.players.map(x=>x.slot),humans:humansOf(s.players)};
   if(watch&&!changed){
    if(s.phase!=='live')changed='phase became '+clean(s.phase);
    else if(snap.total!==watch.total)changed='player count changed to '+snap.total;
    else if(watch.slots.some(i=>!(auth[i]?.hp>0)))changed='a tested player died';
   }
  }catch{}});
 return{p,role};
}
const frame=c=>c.p.frames().find(f=>f.parentFrame()===c.p.mainFrame()&&f.url().includes('dormBridge='));
const data=c=>frame(c)?.evaluate(()=>({...document.querySelector('.sq-root')?.dataset})).catch(()=>null);
async function poll(label,fn,ms,state){ // logs progress every 20s
 const t=Date.now();let next=t+20000;
 for(;;){const v=await fn();if(v)return v;
  if(Date.now()-t>ms)throw Error(label+' timeout');
  if(Date.now()>=next){next+=20000;log(`waiting: ${label} ${Math.round((Date.now()-t)/1000)}s ${state?clean(await state()):''}`)}
  await delay(250)}
}
const brief=async()=>JSON.stringify(await Promise.all([host,guest].map(async c=>{const d=await data(c)||{};const boot=await frame(c)?.evaluate(()=>document.querySelector('#bootStatus')?.textContent?.slice(0,60)).catch(()=>null);return{r:c.role,connected:d.connected,phase:d.phase,round:d.round,boot:d.connected?undefined:boot}})));
const phase=(c,cond,ms=260000)=>poll(c.role+' state',async()=>{const d=await data(c);return d&&cond(d)?d:null},ms,brief);
const fresh=async(k,ms=3000)=>{const n=tick,u=Date.now()+ms;while(tick<n+k&&Date.now()<u)await delay(40);return tick-n};

async function run(){
 const R={};
 [host,guest]=await Promise.all([client(false,'host'),client(true,'guest')]);
 await host.p.goto(PAGE,{waitUntil:'domcontentloaded',timeout:60000});log('host page open');
 await host.p.locator('#make').click();
 const linkReady=()=>host.p.evaluate(()=>!!document.querySelector('#link')?.value.includes('#room=')).catch(()=>false);
 await poll('room link',linkReady,60000);
 await host.p.locator('#share1').click(); // opponent invitation
 await poll('opponent invite link',linkReady,15000);
 const link=await host.p.locator('#link').inputValue(),u=new URL(link),room=(u.hash.split('room=')[1]||'').split('&')[0];
 if(u.origin!==ORIGIN||!u.pathname.startsWith(BASE))throw Error('invite is not same-origin under '+BASE+' (guest not opened)');
 if(room.length<6)throw Error('room id missing/too short to be unique');
 R.invite={sameOrigin:true,path:u.pathname,roomIdLength:room.length};log('room created; invite is same-origin (secret not logged)');
 if(E.RF_HOST_FIRST==='1'){await phase(host,d=>d.connected==='1');log('host ready before opening guest invite')}
 await guest.p.goto(link,{waitUntil:'domcontentloaded',timeout:60000});log('guest page open');
 await Promise.all([host,guest].map(c=>phase(c,d=>d.connected==='1')));log('both connected/ready');
 await host.p.locator('#go').click();log('host clicked start');
 const [hd,gd]=await Promise.all([host,guest].map(c=>phase(c,d=>d.phase==='live')));log('first live on both clients');
 const hs=+hd.slot,gs=+gd.slot,round0=[hd.round,gd.round];
 const gf=frame(guest),box=await gf.locator('#rf-fire').boundingBox().catch(()=>null);
 await poll('live host snapshot',async()=>snap&&snap.phase==='live'&&auth[hs]&&auth[gs],8000);
 if(!snap.humans||hd.round!==gd.round||!Number(hd.round))throw Error('Cannot verify both live round and actual human seats');
 const humans=snap.humans;
 R.snapshot={total:snap.total,humans:humans.n,humansBy:humans.by,slotsDistinct:hs!==gs};
 if(snap.total!==8)fails.push('host snapshot total players '+snap.total+' != 8');
 if(humans.n!==2||hs===gs)fails.push('host snapshot humans '+humans.n+' != 2 (by '+humans.by+')');
 if(!box)throw Error('#rf-fire not visible on guest');

 // immediate 1.45s touch hold on the guest fire button, before enemies/round can change
 const cdp=await guest.p.context().newCDPSession(guest.p),touch=(type,touchPoints)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints});
 const read=()=>gf.evaluate(()=>window.riverMobileStats().squadFeedback).then(v=>Number.isFinite(v)?v:null,()=>null);
 const pt={id:1,x:box.x+box.width/2,y:box.y+box.height/2},shots=()=>auth[gs].shots;
 watch={total:snap.total,slots:[hs,gs]};
 const fx0=await read(),a0=shots(),tDown=Date.now();
 let fxEnd,aEnd,held;
 try{await touch('touchStart',[pt]);await delay(HOLD_MS)}finally{await touch('touchEnd',[]).catch(()=>fails.push('touch release failed'));held=Date.now()-tDown;aEnd=shots();fxEnd=await read()}
 log('fire released after '+held+'ms');
 // drainage: host snapshots already queued/in flight may still raise the count; wait for 1.2s of quiet across >=3 fresh snapshots
 const tRel=Date.now();let last=aEnd,lastChange=tRel,tk=tick,settled=false;
 while(Date.now()-tRel<7000){if(shots()!==last){last=shots();lastChange=Date.now();tk=tick}
  if(Date.now()-lastChange>=1200&&tick>=tk+3){settled=true;break}await delay(50)}
 const queued=last-aEnd,drainMs=lastChange-tRel,fxDrain=await read();
 // stability window after drainage: any further rise is continued fire, not queued snapshots
 await delay(1500);const freshTicks=await fresh(3),continued=shots()-last,fxAfter=await read();
 const rounds=await Promise.all([host,guest].map(async c=>(await data(c))?.round));watch=null;
 if(!changed&&(rounds[0]!==round0[0]||rounds[1]!==round0[1]))changed='round changed';

 const probeOk=[fx0,fxEnd,fxDrain,fxAfter].every(v=>v!==null);
 const B=R.burst={heldMs:held,cosmetic:probeOk?fxEnd-fx0:null,authoritativeAtRelease:aEnd-a0,authoritative:last-a0,queuedSnapshotShots:queued,drainMs,settled,
  cosmeticAfterRelease:probeOk?fxAfter-fxEnd:null,authoritativeAfterDrain:continued,freshHostSnapshotsAfterDrain:freshTicks};
 const burstF=[],afterF=[];
 if(!probeOk)burstF.push('guest cosmetic probe (riverMobileStats) unavailable — cosmetic counts unverified');
 else if(B.cosmetic<MIN_SHOTS)burstF.push('guest cosmetic shots '+B.cosmetic+' < '+MIN_SHOTS);
 if(B.authoritative<MIN_SHOTS)burstF.push('authoritative shots '+B.authoritative+' < '+MIN_SHOTS);
 if(!settled)afterF.push('authoritative shots never settled within 7s of release (continued fire)');
 else if(drainMs>2500)afterF.push('authoritative shots still rising '+drainMs+'ms after release (too late for queued snapshots)');
 if(continued!==0)afterF.push('authoritative shots changed by '+continued+' after drainage (continued fire)');
 if(probeOk&&B.cosmeticAfterRelease!==0)afterF.push('guest cosmetic shots changed by '+B.cosmeticAfterRelease+' after release (continued fire)');
 if(!probeOk)afterF.push('cosmetic after-release unverified (probe unavailable)');
 if(freshTicks<1)afterF.push('no fresh host snapshots after drainage — stability unverified');
 R.flags={burstOk:!burstF.length,afterReleaseOk:!afterF.length,cosmeticProbeOk:probeOk};
 R.burstFailures=burstF;R.afterReleaseFailures=afterF;
 if(changed)R.inconclusive=changed;else fails.push(...burstF,...afterF);
 return R;
}

for(const [k,v,dir] of [['RF_CANDIDATE_STAGE',STAGE,true],['RF_TERRAIN_OVERRIDE',TERRAIN,false]])
 if(v&&!(fs.existsSync(v)&&fs.statSync(v).isDirectory()===dir)){console.error('FAIL '+k+' is not an existing '+(dir?'directory':'file'));process.exit(1)}
const dog=setTimeout(()=>{console.error('FAIL watchdog timeout');Promise.allSettled(browsers.map(b=>b.close())).then(()=>process.exit(1))},E.RF_HOST_FIRST==='1'?570000:400000);
(async()=>{let R={},exited=false;
 try{R=await run()}catch(e){fails.push(clean(e.message||e))}
 finally{watch=null;
  if(guest)await guest.p.context().newCDPSession(guest.p).then(s=>s.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})).catch(()=>{});
  if(host){exited=await host.p.evaluate(()=>{const b=document.querySelector('#exit');b?.click();return !!b}).catch(()=>false);await delay(1200)} // close the room via host exit
  if(host&&!exited)fails.push('host #exit not clicked — room may remain open until it expires');
  await Promise.allSettled(browsers.map(b=>b.close()));clearTimeout(dog)}
 const preflight=!!(STAGE||TERRAIN);
 if(BLOCK&&!blocked)fails.push('RF_BLOCK_PEBBLE=1 but no guest request matched '+PEBBLE);
 if(TERRAIN&&!terrainServed)fails.push('RF_TERRAIN_OVERRIDE set but mobile-terrain.js was never requested');
 if(STAGE&&!staged)fails.push('RF_CANDIDATE_STAGE set but no staged file was served');
 const inconclusive=!!R.inconclusive&&!fails.length&&!errs.length,ok=!fails.length&&!errs.length&&!R.inconclusive;
 console.log(JSON.stringify({ok,inconclusive,mode:preflight?'LOCAL-PREFLIGHT (not a public production result)':'public',target:PAGE,
  options:{blockPebble:BLOCK,candidateStage:!!STAGE,terrainOverride:!!TERRAIN},intercepts:{blockedPebble:blocked,stagedFiles:staged,terrainServed},
  ...R,flags:{...R.flags,browserErrorFree:!errs.length,hostExitClicked:exited},browserErrors:errs,
  requestFailures:{distinct:reqFails.size,unloggedBeyondCap:reqFailOverflow,items:[...reqFails].map(([k,n])=>k+' x'+n)}},null,2));
 for(const m of fails)console.error('FAIL '+m);for(const m of errs)console.error('PAGEERROR '+m);
 if(R.inconclusive)console.error('INCONCLUSIVE '+R.inconclusive+' — rerun; not a pass');
 process.exitCode=ok?0:inconclusive?2:1;
})();
