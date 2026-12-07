// qa/public-4v4-verify.cjs — headless public 4v4 verification (test only; UI actions + read-only signals)
const {chromium}=require(process.env.PLAYWRIGHT_CORE);
const URL0='https://youkongwa.com/sunbreak/river/dorm.html',COLD=220000,EVERY=20000;
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const clean=s=>String(s||'').replace(/rf4-[\w-]+/gi,'<room>').replace(/https?:\/\/\S+/g,'<url>').replace(/[#?&][\w-]+=[^\s&]*/g,'<q>').replace(/\b[0-9a-f]{6,}\b/gi,'<hex>').replace(/\s+/g,' ').trim().slice(0,140);
const api={},pageErrs=[],fails=[];let snap=null,stage='init',browser,host,guest;
const R={admitted:false,seats:false,goEnabled:false,clicked:false,live:false,sameRound:false,slots8:null,humans2:null,closed:false};
const log=o=>console.log(JSON.stringify(o));

async function client(role,phone){
 const ctx=await browser.newContext(phone?{viewport:{width:844,height:390},hasTouch:true,isMobile:true,userAgent:'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'}:{viewport:{width:1100,height:720}});
 const p=await ctx.newPage();
 p.on('pageerror',e=>pageErrs.push(role+': '+clean(e.message)));
 p.on('response',res=>{let path='';try{path=new URL(res.url()).pathname}catch{}
  if(!path.endsWith('/api/room'))return;
  if(res.status()>=400)api[res.status()]=(api[res.status()]||0)+1; // status codes only, never bodies or headers
  if(role!=='host'||!res.ok())return;
  try{const b=res.request().postDataJSON(),s=b&&b.op==='sync'&&b.snapshot; // host-posted snapshot: keep counts only
   if(s&&Array.isArray(s.players))snap={phase:String(s.phase),slots:s.players.length,humans:s.players.filter(x=>x&&!x.ai&&!x.bot).length}}catch{}});
 return{p,role};
}
const frame=c=>c.p.frames().find(f=>f.parentFrame()===c.p.mainFrame()&&f.url().includes('dormBridge='));
const data=c=>{const f=frame(c);return f?f.evaluate(()=>{const d=document.querySelector('.sq-root')?.dataset;return d?{phase:d.phase||'',connected:d.connected||'',round:d.round||''}:null}).catch(()=>null):null};
async function diag(c){
 const o=await c.p.evaluate(()=>{const t=id=>document.getElementById(id)?.textContent||'',g=document.getElementById('go');
  return{status:t('status'),mapstate:t('mapstate'),seats0:t('seats0').includes(' 1/4'),seats1:t('seats1').includes(' 1/4'),goHidden:!g||g.hidden,goDisabled:!!g&&g.disabled,playing:document.body.classList.contains('playing')}}).catch(()=>null);
 const f=frame(c),i=f?await f.evaluate(()=>{const t=id=>document.getElementById(id)?.textContent||'';return{boot:t('bootStatus'),err:t('err')}}).catch(()=>null):null,d=await data(c);
 return{outer:o?{...o,status:clean(o.status),mapstate:clean(o.mapstate)}:null,iframe:!!f,bootStatus:i?clean(i.boot):null,err:i?clean(i.err):null,phase:d?d.phase:null,connected:d?d.connected:null,roundNonzero:d?+d.round>0:null};
}
const report=async(tag,ms)=>log({phase:tag,sec:Math.round(ms/1000),host:host?await diag(host):null,guest:guest?await diag(guest):null,apiErrorCodes:api,snapshot:snap,pageErrors:pageErrs.length});
async function until(tag,ms,fn){stage=tag;const t0=Date.now();let next=EVERY;
 for(;;){const v=await Promise.resolve().then(fn).catch(()=>null);if(v)return v;
  const e=Date.now()-t0;if(e>ms){await report(tag+':timeout',e);throw Error('timeout:'+tag)}
  if(e>=next){next+=EVERY;await report(tag,e)}await delay(500)}
}
const has=(c,fn)=>c.p.evaluate(fn).catch(()=>false);

async function run(){
 browser=await chromium.launch({executablePath:process.env.CHROME_BIN,headless:true,args:['--disable-background-timer-throttling','--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding']});
 host=await client('host',true);guest=await client('guest',false); // phone host, desktop guest, isolated contexts
 stage='create';await host.p.goto(URL0,{waitUntil:'domcontentloaded',timeout:60000});
 await host.p.locator('#make').click();
 await until('host-lobby',60000,()=>has(host,()=>!document.getElementById('lobby').hidden&&document.getElementById('link').value.includes('#room=')));
 await host.p.locator('#share1').click(); // opponent invite tab
 await until('opponent-share',15000,()=>has(host,()=>document.getElementById('share1').getAttribute('aria-selected')==='true'&&/#room=.+&t=[01]$/.test(document.getElementById('link').value)));
 const invite=await host.p.locator('#link').inputValue(); // read from the DOM field; never logged, no clipboard
 if(new URL(invite).origin!==new URL(URL0).origin)throw Error('off-origin invite');stage='guest-open';await guest.p.goto(invite,{waitUntil:'domcontentloaded',timeout:60000});
 const seated=()=>['seats0','seats1'].every(id=>(document.getElementById(id)?.textContent||'').includes(' 1/4'));
 await until('lobby-admission',90000,async()=>(await has(host,seated))&&(await has(guest,seated)));
 R.admitted=R.seats=true;log({phase:'lobby-admission',admitted:true,bothTeams1of4:true});
 // actual user flow: click as soon as the host's own button is enabled; do not wait for the guest map
 await until('host-go-enabled',COLD,()=>has(host,()=>{const g=document.getElementById('go');return!!g&&!g.hidden&&!g.disabled}));
 R.goEnabled=true;await host.p.locator('#go').click();R.clicked=true;
 log({phase:'host-clicked-go',guestMapAttached:await has(guest,()=>(document.getElementById('mapstate')?.textContent||'')==='战场已就绪')});
 await until('live',COLD,async()=>{const ds=await Promise.all([host,guest].map(data));return ds.every(d=>d&&d.phase==='live'&&+d.round>0)&&ds[0].round===ds[1].round});
 R.live=R.sameRound=true;log({phase:'live',sameNonzeroRound:true});
 await until('snapshot',10000,()=>snap&&snap.phase!=='lobby').catch(()=>{});stage='done';
 if(snap&&snap.phase!=='lobby'){R.slots8=snap.slots===8;R.humans2=snap.humans===2;if(!R.slots8)fails.push('host snapshot slots='+snap.slots);if(!R.humans2)fails.push('host snapshot humans='+snap.humans)}
 else log({phase:'snapshot',available:false});
}

const dog=setTimeout(()=>{console.error('FAIL watchdog at '+stage);Promise.resolve(browser&&browser.close()).catch(()=>{}).then(()=>process.exit(1))},600000);
(async()=>{
 try{await run()}catch(e){fails.push(clean(e&&e.message||e))}
 finally{
  if(host){await host.p.evaluate(()=>document.getElementById('exit')?.click()).catch(()=>{});await delay(1500); // cleanup: host leaves via the page's own exit handler, which closes the test room
   R.closed=await has(host,()=>!document.getElementById('gate').hidden&&document.getElementById('hall').hidden&&!location.hash)}
  if(!R.closed)fails.push('test room not confirmed closed');
  if(browser)await browser.close().catch(()=>{});clearTimeout(dog);
 }
 const timedOut=fails.some(m=>m.startsWith('timeout:')),ok=!fails.length&&!pageErrs.length&&R.live;
 const outcome=R.live?'live':timedOut?(R.admitted?'timeout-after-lobby-admission':'timeout-before-lobby-admission'):R.admitted?'error-after-lobby-admission':'error-before-lobby-admission';
 log({ok,outcome,lastPhase:stage,...R,apiErrorCodes:api,pageErrors:pageErrs.length});
 for(const m of fails)console.error('FAIL '+m);for(const m of pageErrs)console.error('PAGEERROR '+m);
 process.exitCode=ok?0:1;
})();
