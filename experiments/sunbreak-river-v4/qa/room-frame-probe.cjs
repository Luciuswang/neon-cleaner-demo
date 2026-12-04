const { chromium }=require(process.env.PLAYWRIGHT_CORE), {performance:clk}=require('node:perf_hooks');
const phoneHost=process.argv.includes('phone'), T=18000;
const gfx=process.env.CHROME_BIN||undefined;
const online=process.argv.includes('public'), base=online?'https://luciuswang.github.io/neon-cleaner-demo/sunbreak/river/dorm.html':'http://127.0.0.1:5190/river/dorm.html?cloudqa=1', url=base+(online?'?':'&')+'perf=1';
const dist=a=>{if(!a.length)return null;const b=a.slice().sort((x,y)=>x-y),p=f=>+b[Math.ceil(f*b.length)-1].toFixed(1);return{n:b.length,p50:p(.5),p95:p(.95),p99:p(.99),max:p(1),mean:+(b.reduce((a,x)=>a+x,0)/b.length).toFixed(2)}};
const delay=ms=>new Promise(r=>setTimeout(r,ms)), times=a=>a.slice(1).map((x,i)=>x-a[i]);
let started=Infinity, browsers=[],host,guest,shots={},errs=[],teams=[],phases={},moves={};
async function client(phone,role){
 const b=await chromium.launch({executablePath:gfx,args:['--disable-background-timer-throttling','--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding']});browsers.push(b);
 const ctx=await b.newContext(phone?{viewport:{width:844,height:390},hasTouch:true,isMobile:true,userAgent:'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'}:{viewport:{width:1100,height:720}});
 await ctx.addInitScript(()=>{const s=window.testMotion={long:[],audioCtorMs:[],active:false,latency:null};
 if(window.AudioContext){const Orig=window.AudioContext;window.AudioContext=new Proxy(Orig,{construct(C,args){const t=performance.now();try{return Reflect.construct(C,args,C)}finally{s.audioCtorMs.push(+(performance.now()-t).toFixed(1))}}})}
 const observe=()=>{if(!s.active)return;try{new PerformanceObserver(list=>{for(const e of list.getEntries()){const z=(e.scripts||[]).map(i=>({fn:(i.sourceFunctionName||'').slice(0,70),src:(i.sourceURL||'').split('?')[0].split('/').pop().slice(0,70),event:i.invokerType,ms:Math.round(i.duration)})).sort((a,b)=>b.ms-a.ms);s.long.push({ms:Math.round(e.duration),blocking:Math.round(e.blockingDuration||0),script:z.slice(0,3)});s.long.sort((a,b)=>b.ms-a.ms);s.long.length=Math.min(5,s.long.length)}}).observe({type:'long-animation-frame'})}catch{}};
 const mark=e=>{if(s.active||!window.riverMobileStats||!(e.code==='KeyW'||e.target?.closest?.('#rf-move')))return;const p=riverMobileStats(),t=performance.now();s.active=true;observe();function probe(){const q=riverMobileStats();if(Math.hypot(p.x-q.x,p.z-q.z)>.025)s.latency=Math.round(performance.now()-t);else if(performance.now()-t<2500)requestAnimationFrame(probe)}requestAnimationFrame(probe)};window.addEventListener('pointerdown',mark,true);window.addEventListener('keydown',mark,true)});
 const p=await ctx.newPage(), wire={arr:[],fresh:[],req:[],failed:0};let prior='';
 p.on('pageerror',e=>errs.push(String(e.message).slice(0,90)));
 p.on('response',async res=>{const req=res.request();if(!res.url().endsWith('/api/room')||clk.now()<started||req.method()!=='POST')return;
 try{const body=req.postDataJSON();if(body.op!=='sync')return;const r=await res.json(),t=clk.now();if(!res.ok()){wire.failed++;return;}wire.arr.push(t);const v=req.timing();if(v.responseEnd>=0)wire.req.push(v.responseEnd);const s=role==='host'?body.snapshot:r.snapshot;if(!s?.players)return;const sig=JSON.stringify(s);if(sig!==prior){prior=sig;wire.fresh.push(t)}if(role==='host'){const h=s.players.filter(x=>!x.bot);teams=[h.length,s.players.length-h.length];phases[s.phase]=(phases[s.phase]||0)+1;for(const x of h){shots[x.slot]=Math.max(shots[x.slot]||0,x.shots||0);const m=moves[x.slot]??={x:x.x,z:x.z,range:0};m.range=Math.max(m.range,Math.hypot(x.x-m.x,x.z-m.z));}}}catch{}});
 return{p,wire,phone};
}
const frame=({p})=>p.frames().find(f=>f.parentFrame()===p.mainFrame()&&f.url().includes('dormBridge='));
async function phase(c,cond){const until=Date.now()+120000;while(Date.now()<until){const d=await frame(c)?.evaluate(()=>({...document.querySelector('.sq-root')?.dataset}));if(d&&cond(d))return;await delay(300)}throw Error('phase timeout')}
async function measure(c){
 return frame(c).evaluate(async T=>{window.riverFramePerf?.('reset');const a=[],d=[],n=[],phase={};let last,start;const st=window.riverMobileStats();let wasHidden=document.hidden;
 await new Promise(resolve=>{function tick(t){if(start===undefined)start=t;if(last!==undefined)a.push(t-last);last=t;
 if(a.length%12===0){let v=window.riverMobileStats();d.push(v.draws);n.push(v.triangles);let ph=document.querySelector('.sq-root')?.dataset.phase;phase[ph]=(phase[ph]||0)+1;wasHidden ||= document.hidden;}
 if(t-start>=T)resolve();else requestAnimationFrame(tick)}requestAnimationFrame(tick)});
 const end=window.riverMobileStats();return{a,d,n,wasHidden,phase,probe:window.testMotion,diagnostics:window.riverFramePerf?.()||null,profile:end.profile,frames:end.frames-st.frames,span:last-start,renderer:JSON.parse(document.body.dataset.qa||'{}').renderer};
 },T);
}
async function control(c){
 const f=frame(c);
 if(c.phone){const js=await c.p.context().newCDPSession(c.p),j=await f.locator('#rf-move').boundingBox(),g=await f.locator('#rf-fire').boundingBox();if(!j||!g)throw Error('touch controls unavailable');
 const x=j.x+j.width/2,y=j.y+j.height/2,pt=(x,y,id)=>({x,y,id});const pts=[pt(x,y,1),pt(g.x+g.width/2,g.y+g.height/2,2)];
 await js.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:pts});pts[0]=pt(x,y-j.height*.35,1);await js.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:pts});await delay(5000);pts[0]=pt(x+j.width*.35,y,1);await js.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:pts});await delay(3500);await js.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});return;}
 const cv=await f.locator('canvas').first().boundingBox();await c.p.mouse.click(cv.x+cv.width*.5,cv.y+cv.height*.5);await delay(200);await c.p.keyboard.down('KeyW');await c.p.keyboard.down('ArrowRight');await c.p.mouse.down();await delay(4500);await c.p.keyboard.up('ArrowRight');await c.p.keyboard.up('KeyW');await c.p.keyboard.down('KeyA');await delay(4200);await c.p.keyboard.up('KeyA');await c.p.mouse.up();
}
(async()=>{try{
 [host,guest]=await Promise.all([client(phoneHost,'host'),client(!phoneHost,'guest')]);await host.p.goto(url);await host.p.locator('#make').click();await host.p.waitForFunction(()=>document.querySelector('#link')?.value.includes('#room='));
 await host.p.locator('#share1').click();const u=new URL(await host.p.locator('#link').inputValue());u.searchParams.set('perf','1');await guest.p.goto(u.href);await Promise.all([host,guest].map(c=>phase(c,d=>d.connected==='1')));await host.p.locator('#go').click();await Promise.all([host,guest].map(c=>phase(c,d=>d.phase==='live')));await delay(1600);
 started=clk.now();const [H,G]=await Promise.all([measure(host),measure(guest),control(host),control(guest)]);const fmt=(r,c)=>({profile:r.profile,renderer:r.renderer,hidden:r.wasHidden,phase:r.phase,presentedLoopFPS:+(1000*r.frames/r.span).toFixed(1),span:Math.round(r.span),frame:dist(r.a),over33:r.a.filter(t=>t>33.5).length,draws:dist(r.d),triangles:dist(r.n),syncInterval:dist(times(c.wire.arr)),changedSnapshotInterval:dist(times(c.wire.fresh)),http:dist(c.wire.req),httpErrors:c.wire.failed});
 console.log(JSON.stringify({phoneHost,online,host:{...fmt(H,host),probe:H.probe,trace:H.diagnostics},guest:{...fmt(G,guest),probe:G.probe,trace:G.diagnostics},teams,moves,shots,phases,errs},null,2));
 if(errs.length||teams[0]!==2||teams[1]!==6||!G.probe?.latency||!G.diagnostics||H.wasHidden||G.wasHidden||Object.values(moves).filter(m=>m.range>.2).length!==2||Object.values(shots).filter(n=>n>0).length!==2)process.exitCode=1;
 }catch(e){console.error(String(e.message).replace(/rf4-h2-[a-f0-9]+/g,'<room>'));process.exitCode=1}finally{if(host)await host.p.evaluate(()=>document.querySelector('#exit')?.click()).catch(()=>{});await delay(300);await Promise.allSettled(browsers.map(b=>b.close()));}})();
