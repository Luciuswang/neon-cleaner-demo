const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const A=process.argv,phoneHost=A.includes('phone'),online=A.includes('public'),soloOnly=A.includes('solo');
const root=online?'https://luciuswang.github.io/neon-cleaner-demo/sunbreak/river/':'http://127.0.0.1:5190/river/';
const FS='#fsp,#fs,#bFull';
const delay=ms=>new Promise(r=>setTimeout(r,ms)),wrap=a=>Math.atan2(Math.sin(a),Math.cos(a));
const clean=s=>String(s).replace(/rf4-(?:h2|v1)-[a-z0-9]+/gi,'<room>').replace(/https?:\/\/\S+/g,'<url>').slice(0,160);
const browsers=[],errs=[],fails=[],auth={},relay={seen:false};
let tick=0,lastSeq=-Infinity,watch=null,broke=false,trail=null,host,guest;

async function client(phone,role){
 const b=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--disable-background-timer-throttling','--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding']});browsers.push(b);
 const ctx=await b.newContext(phone?{viewport:{width:844,height:390},hasTouch:true,isMobile:true,userAgent:'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'}:{viewport:{width:1100,height:720}});
 if(!online&&process.env.ISOLATED_QA_RELAY==='1')await ctx.addInitScript(()=>{const fetchOld=window.fetch.bind(window);window.fetch=(u,opt)=>fetchOld(u==='http://127.0.0.1:5197/api/room'?'http://127.0.0.1:5198/api/room':u,opt)});
 const p=await ctx.newPage();
 p.on('pageerror',e=>errs.push(role+': '+clean(e.message)));
 if(role==='host')p.on('response',async res=>{const q=res.request();if(q.method()!=='POST'||!res.url().endsWith('/api/room'))return;
  try{const body=q.postDataJSON(),s=body.snapshot;
   if(body.op==='sync'&&res.ok()&&s?.players&&!(Number.isFinite(s.seq)&&s.seq<=lastSeq)){ // host-posted snapshot = authoritative
    if(Number.isFinite(s.seq))lastSeq=s.seq;tick++;
    for(const x of s.players)auth[x.slot]={yaw:+x.yaw||0,shots:x.shots|0,hp:+x.hp||0,x:+x.x||0,y:+x.y||0,z:+x.z||0};
    if(watch&&(s.phase!=='live'||watch.some(i=>!(auth[i]?.hp>0))))broke=true;
    if(trail&&auth[trail.slot])trail.pts.push({x:auth[trail.slot].x,y:auth[trail.slot].y,z:auth[trail.slot].z});
   }
   if(!relay.seen&&(await res.text()).includes('"jumpSeq"'))relay.seen=true; // relay forwards guest jump presses to the host
  }catch{}});
 return{p,phone,role};
}
const frame=c=>c.p.frames().find(f=>f.parentFrame()===c.p.mainFrame()&&f.url().includes('dormBridge='));
async function phase(c,cond,ms=90000){const until=Date.now()+ms;while(Date.now()<until){const d=await frame(c)?.evaluate(()=>({...document.querySelector('.sq-root')?.dataset})).catch(()=>null);if(d&&cond(d))return d;await delay(250)}throw Error(c.role+' phase timeout')}
const fresh=async(k=2,ms=3000)=>{const n=tick,u=Date.now()+ms;while(tick<n+k&&Date.now()<u)await delay(40)};
const quiet=async(slot,ms)=>{const s=auth[slot].shots;await delay(ms);await fresh();return auth[slot].shots===s};
async function fsBtn(c){for(const s of [c.p,frame(c)].filter(Boolean)){const l=s.locator(FS).filter({visible:true}).first();if(await l.count().catch(()=>0))return l}return null}

async function fullscreen(c,F,tag=''){
 const b=await fsBtn(c);if(!b){F.push(tag+'fullscreen button not found (set FS_SEL)');return null}
 await b.click();
 const el=await c.p.waitForFunction(()=>{const e=document.fullscreenElement;return e?{tag:e.id||e.tagName,outer:e===document.documentElement||e===document.body||e.tagName==='IFRAME'||!!e.querySelector('iframe')||!document.querySelector('iframe')}:null},null,{timeout:3000}).then(h=>h.jsonValue(),()=>null);
 if(!el){F.push(tag+'outer document did not enter fullscreen');return null}
 if(!el.outer)F.push(tag+'fullscreen element does not contain the game');
 const b2=await fsBtn(c);if(b2)await b2.click().catch(()=>{});
 const out=await c.p.waitForFunction(()=>!document.fullscreenElement,null,{timeout:3000}).then(()=>true,()=>false);
 if(!out){F.push(tag+'fullscreen did not exit via its button');await c.p.evaluate(()=>document.exitFullscreen?.()).catch(()=>{})}
 return{...el,exited:out};
}

async function desk(c,slot,F,retry){
 const f=frame(c),go=f.locator('.sq-go');
 const st=()=>f.evaluate(()=>({lock:!!document.pointerLockElement,box:!document.querySelector('.sq-engage')?.hidden,alt:!!document.querySelector('.sq-engage .sq-alt:not([hidden])')}));
 if(retry){await c.p.keyboard.press('Escape');await delay(1300)}
 const capture=async tag=>{const s0=auth[slot].shots;await go.click({timeout:4000});let mode='';const u=Date.now()+3500;
  while(!mode&&Date.now()<u){const s=await st();if(!s.box)mode=s.lock?'lock':'hover';else if(s.alt)await f.locator('.sq-engage .sq-alt').click().catch(()=>{});else await delay(80)}
  await fresh();if(auth[slot].shots!==s0)F.push(tag+': capture click fired');if(!mode)F.push(tag+': capture did not engage');return mode};
 const hold=async tag=>{const s=auth[slot].shots;await c.p.mouse.down();const u=Date.now()+3000;while(auth[slot].shots<=s&&Date.now()<u)await delay(50);await c.p.mouse.up();const n=auth[slot].shots-s;await fresh();if(n<=0)F.push(tag+': intentional hold produced no authoritative shots');return n};
 const mode=await capture('engage');
 const cv=await f.locator('canvas').first().boundingBox(),cx=cv.x+cv.width/2,cy=cv.y+cv.height/2;
 await c.p.mouse.move(cx-200,cy);await delay(60);await fresh(1);
 const y0=auth[slot].yaw,s0=auth[slot].shots;
 for(let i=1;i<=10;i++){await c.p.mouse.move(cx-200+i*40,cy+(i%2)*4);await delay(40)}
 await fresh(3);const yaw=Math.abs(wrap(auth[slot].yaw-y0));
 if(yaw<.03)F.push('unheld mouse movement produced no authoritative yaw');
 if(auth[slot].shots!==s0)F.push('unheld mouse movement fired');
 const shots=await hold('first hold');
 await c.p.keyboard.press('Escape');await delay(300);const r=await st();
 if(r.lock||!r.box)F.push('Esc did not release capture');
 if(!await quiet(slot,900))F.push('shots while released');
 const remode=await capture('reengage'),reShots=await hold('reengage hold');
 return{capture:mode,yaw:+yaw.toFixed(3),shots,recapture:remode,reShots};
}

async function mob(c,slot,F){
 const f=frame(c),vp=c.p.viewportSize(),j=await f.locator('#rf-move').boundingBox(),b=await f.locator('#rf-jump').boundingBox();
 if(!j||!b||b.x<0||b.y<0||b.x+b.width>vp.width||b.y+b.height>vp.height){F.push('jump button / joystick not visible inside viewport');return null}
 const cdp=await c.p.context().newCDPSession(c.p),send=(type,touchPoints)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints});
 const p1={x:j.x+j.width/2,y:j.y+j.height*.15,id:1},p2={x:b.x+b.width/2,y:b.y+b.height/2,id:2};
 trail={slot,pts:[]};await fresh(2);const s0=auth[slot].shots;let both=false;
 for(let i=0;i<3;i++){await send('touchStart',[p1]);await delay(400);await send('touchStart',[p1,p2]);await delay(120);
  both=await f.evaluate(()=>document.querySelector('#rf-jump').classList.contains('rf-on')&&!!document.querySelector('#rf-move>i').style.transform).catch(()=>false)||both;
  await delay(700);await send('touchEnd',[]);await delay(250)}
 await delay(700);await fresh(2);const pts=trail.pts;trail=null;
 if(!pts.length){F.push('no authoritative samples for phone slot');return null}
 const g=await f.evaluate(async pts=>{const e=performance.getEntriesByType('resource').find(e=>/squads-sim\.js/.test(e.name));const {predictMove}=await import(e?e.name:new URL('squads-sim.js',location.href).href);return pts.map(p=>{const q={x:p.x,y:0,z:p.z};predictMove(q,0,0,0,0);return q.y})},pts);
 const rel=pts.map((p,i)=>p.y-g[i]),apex=Math.max(...rel),end=rel[rel.length-1],range=Math.max(...pts.map(p=>Math.hypot(p.x-pts[0].x,p.z-pts[0].z)));
 const disabled=await f.locator('#rf-jump').isDisabled();
 if(!both&&!disabled)F.push('joystick and jump were not held simultaneously');
 if(range<.2)F.push('joystick produced no authoritative movement');
 if(auth[slot].shots!==s0)F.push('touch move/jump fired');
 let burst=null;
 if(A.includes('burst')){
  const btn=await f.locator('#rf-fire').boundingBox(),pt={id:3,x:btn.x+btn.width/2,y:btn.y+btn.height/2};
  const read=()=>f.evaluate(()=>window.riverMobileStats().squadFeedback),initial=await read(),base=auth[slot].shots;
  await send('touchStart',[pt]);await delay(1450);await send('touchEnd',[]);
  const endFx=await read();await fresh(4);const after=await read();
  burst={feedback:endFx-initial,authority:auth[slot].shots-base,afterRelease:after-endFx};
  if(burst.feedback<6||burst.authority<6||(c.role==='guest'&&burst.afterRelease!==0))F.push('unexpected phone burst: '+JSON.stringify(burst));
  console.log('phone burst',JSON.stringify(burst));
 }
 const gated=c.role==='guest'&&!relay.seen&&disabled&&apex<.15;
 if(!gated){if(Math.abs(rel[0])>.08)F.push('phone not grounded before jump');if(apex<.15)F.push('no authoritative jump apex above ground');if(Math.abs(end)>.08)F.push('phone did not land back on ground')}
 return{simultaneous:both,range:+range.toFixed(2),start:+rel[0].toFixed(3),apex:+apex.toFixed(3),end:+end.toFixed(3),samples:pts.length,jump:gated?'unsupported-old-relay-expected':'authoritative'};
}

async function pair(){
 [host,guest]=await Promise.all([client(phoneHost,'host'),client(!phoneHost,'guest')]);
 await host.p.goto(root+'dorm.html'+(online?'':'?cloudqa=1'));await host.p.locator('#make').click();
 await host.p.waitForFunction(()=>document.querySelector('#link')?.value.includes('#room='));await host.p.locator('#share1').click();
 await guest.p.goto(await host.p.locator('#link').inputValue());
 await Promise.all([host,guest].map(c=>phase(c,d=>d.connected==='1')));await host.p.locator('#go').click();
 const D=phoneHost?guest:host,M=phoneHost?host:guest;let prev=null,out=null,fs=null,fsPhone=null;
 for(let a=0;a<2&&!out;a++){
  const [d]=await Promise.all([host,guest].map(c=>phase(c,x=>x.phase==='live'&&x.round!==prev)));prev=d.round;
  if(!a){fs=await fullscreen(D,fails,'desktop: ');fsPhone=!!(await fsBtn(M));if(!fsPhone)fails.push('phone: fullscreen button not visible (set FS_SEL)')}
  await delay(800);await fresh(2);
  const slot=async c=>+(await frame(c).evaluate(()=>document.querySelector('.sq-root').dataset.slot)),ds=await slot(D),ms=await slot(M),F=[];
  if(!auth[ds]||!auth[ms]||ds===ms)throw Error('slots not resolved from dataset');
  broke=false;watch=[ds,ms];
  const r=await Promise.allSettled([desk(D,ds,F,a>0),mob(M,ms,F)]);watch=null;trail=null;
  await D.p.mouse.up().catch(()=>{});await M.p.context().newCDPSession(M.p).then(s=>s.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})).catch(()=>{});
  if(broke)continue; // a tested player died or the round ended mid-check: retry once on the next round
  for(const x of r)if(x.status==='rejected')F.push(clean(x.reason?.message||x.reason));
  fails.push(...F);out={desktop:r[0].value||null,mobile:r[1].value||null};
 }
 if(!out)fails.push('no uninterrupted live round (tested player died or round ended)');
 return{fullscreen:fs,phoneFullscreenButton:fsPhone,...out,relayJump:relay.seen};
}

async function solo(){ // smoke only: page loads clean, desktop fullscreen toggles, phone jump control mounted
 const res={};
 for(const phone of [false,true]){const c=await client(phone,phone?'solo-phone':'solo-desktop');await c.p.goto(root+'index.html',{waitUntil:'load'});await delay(2500);
  if(phone){res.jumpMounted=!!(await c.p.locator('#rf-jump').count());if(!res.jumpMounted)fails.push('solo phone: #rf-jump not mounted')}
  else res.fullscreen=await fullscreen(c,fails,'solo desktop: ')}
 return res;
}

const dog=setTimeout(()=>{console.error('watchdog timeout');Promise.allSettled(browsers.map(b=>b.close())).then(()=>process.exit(1))},240000);
(async()=>{let result=null;
 try{result=soloOnly?{solo:await solo()}:await pair()}catch(e){fails.push(clean(e.message||e))}
 finally{if(host)await host.p.evaluate(()=>document.querySelector('#exit')?.click()).catch(()=>{});await delay(300);await Promise.allSettled(browsers.map(b=>b.close()));clearTimeout(dog)}
 const ok=!fails.length&&!errs.length;
 console.log(JSON.stringify({ok,phoneHost,online,...result},null,2));
 for(const m of fails)console.error('FAIL '+m);for(const m of errs)console.error('PAGEERROR '+m);
 process.exitCode=ok?0:1;
})();
