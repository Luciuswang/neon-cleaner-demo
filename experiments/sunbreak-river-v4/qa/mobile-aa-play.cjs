// Standalone, offscreen, production path (no QA game hooks, no screenshots).
const assert=require('node:assert/strict'),pw=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const kind=process.argv[2]||'android',url=process.argv[3]||'http://127.0.0.1:5190/river/?public=1';
(async()=>{const ios=kind==='iphone',b=await (ios?pw.webkit:pw.chromium).launch(ios?{}:{executablePath:process.env.CHROME_BIN});
try{const c=await b.newContext({...pw.devices[ios?'iPhone 13 landscape':'Pixel 7 landscape'],hasTouch:true,isMobile:true});
const p=await c.newPage(),errors=[];p.on('pageerror',e=>errors.push(e.message));p.on('console',m=>{if(m.type()==='error'&&/shader error/i.test(m.text()))errors.push(m.text().slice(0,400))});
await p.goto(url,{waitUntil:'domcontentloaded'});await p.waitForFunction(()=>window.riverMobileStats?.().frames>=3,null,{timeout:150000});
const before=await p.evaluate(()=>window.riverMobileStats());
await p.locator('#bStart').tap({timeout:15000});const fire=p.locator('#rf-fire');
await fire.waitFor({state:'visible'});await fire.dispatchEvent('pointerdown',{pointerId:9,pointerType:'touch',buttons:1,bubbles:true});
const active=await p.evaluate(async()=>{const t=performance.now(),a=[];let last=t;await new Promise(ok=>{function f(now){a.push(now-last);last=now;if(now-t>=1450)ok();else requestAnimationFrame(f)}requestAnimationFrame(f)});a.sort((x,y)=>x-y);return {...window.riverMobileStats(),span:Math.round(last-t),frameP50:a[Math.floor(a.length*.5)],frameP95:a[Math.floor(a.length*.95)]}});
await fire.dispatchEvent('pointerup',{pointerId:9,pointerType:'touch',bubbles:true});const release=await p.evaluate(()=>window.riverMobileStats().shots);
await p.waitForTimeout(450);const after=await p.evaluate(()=>window.riverMobileStats());
assert.equal(after.shots,release);assert.ok(active.shots>=2);assert.ok(before.buffer[0]>0);assert.deepEqual(errors,[]);
console.log(JSON.stringify({kind,before,active,releasedShots:release,errors}));
}finally{await b.close()}})().catch(e=>{console.error(e.message);process.exitCode=1});
