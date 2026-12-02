const { chromium } = require(process.env.PLAYWRIGHT_CORE);
const Q = require(process.env.JSQR), jsQR = Q.default || Q;
// DOM: #share0/#share1 are buttons that fill #link.value and the single active "#qr svg"; the iframe always exists (no src until joined);
// 3D = three.module/.glb/.gltf/world.js/?mode=squads; room lock = counts unchanged + iframe src unset; bridge re-attach = rfDormAttach returns null.
const argv = process.argv.slice(2), url0 = argv.find(a => !a.startsWith('--'));
const flags = argv.filter(a => a.startsWith('--'));
if (!url0 || flags.some(f => !['--mobile-host', '--edge-cases'].includes(f))) { console.log(JSON.stringify({ pass: false, failures: ['usage'] })); process.exit(2); }
const mobileHost = flags.includes('--mobile-host'), edge = flags.includes('--edge-cases');
const local = /\/\/(localhost|127\.0\.0\.1)/.test(url0), T3D = 155e3;
const url = local && !/[?&]cloudqa=1/.test(url0) ? url0 + (url0.includes('?') ? '&' : '?') + 'cloudqa=1' : url0;
const red = s => String(s).replace(/https?:\/\/\S+/g, '<url>').replace(/#\S+/g, '<room>').replace(/[\w-]{12,}/g, '<id>').slice(0, 200);
const PC = { viewport: { width: 1100, height: 720 } };
const MOB = { viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true, userAgent: 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36' };
const steps = [], failures = [], timing = {}, status = { at: 'launch' };
const log = m => console.error(new Date().toISOString() + ' ' + m);
const ok = (n, c) => { steps.push(n); status.at = n; if (!c) failures.push(n); log((c ? 'ok ' : 'FAIL ') + n); };
const perr = { host: [], guest: [] }, watch = (k, p) => p.on('pageerror', e => { if (perr[k].length < 3) perr[k].push(red((e && e.message) || e)); });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const seat = (p, t) => p.evaluate(t => ((document.getElementById('seats' + t) || {}).textContent || '').trim(), t);
const hasT = (ms, p, t, ...ss) => p.waitForFunction(([t, ss]) => { const x = (document.getElementById('seats' + t) || {}).textContent || ''; return ss.every(s => x.includes(s)); }, [t, ss], { timeout: ms }).then(() => true, () => false);
const has = (p, t, ...ss) => hasT(6e4, p, t, ...ss);
const fr = p => p.frames().find(f => f.parentFrame() === p.mainFrame() && f.url().includes('dormBridge='));
const rd = (p, ms = 3e3) => { const f = fr(p); if (!f) return Promise.resolve(null); return Promise.race([f.evaluate(() => { const e = document.querySelector('.sq-root'); return e ? { phase: e.dataset.phase || null, connected: e.dataset.connected || null, slot: e.dataset.slot == null ? null : e.dataset.slot } : null; }), sleep(ms).then(() => null)]).catch(() => null); };
const waitRoot = async (p, ms, pred) => { const until = Date.now() + ms; while (Date.now() < until) { const d = await rd(p, 1e4); if (d && (!pred || pred(d))) return d; await sleep(250); } return null; };
// Countdown probe: installed in each connected iframe before start; records only phase + parsed numerals + ms offsets (no text, ids or urls).
const cdInstall = p => { const f = fr(p); if (!f) return Promise.resolve(false); return Promise.race([f.evaluate(() => {
  if (window.__rfCd) return true;
  const S = window.__rfCd = { log: [], t0: Date.now(), drop: 0, goneE: 0, goneT: 0 };
  const one = s => { const m = [...new Set(String(s || '').match(/\d+/g) || [])]; return m.length === 1 && m[0].length < 3 ? +m[0] : null; };
  const vis = e => { if (!e || !e.getClientRects().length) return false; const c = getComputedStyle(e); return c.visibility !== 'hidden' && c.opacity !== '0'; };
  const pick = b => {
    const all = [...b.querySelectorAll('*')].filter(vis).map(e => ({ e, strong: /^(B|STRONG)$/.test(e.tagName), txt: (e.textContent || '').trim() }));
    let c = all.filter(x => /^\d{1,2}$/.test(x.txt)).map(x => ({ ...x, v: +x.txt }));
    if (!c.length) c = all.filter(x => x.strong).map(x => ({ ...x, v: one(x.txt) })).filter(x => x.v != null);
    if (c.some(x => x.strong)) c = c.filter(x => x.strong);
    const uq = a => [...new Set(a.map(x => x.v))]; let u = uq(c);
    if (u.length > 1) { const fs = c.map(x => parseFloat(getComputedStyle(x.e).fontSize) || 0), mx = Math.max(...fs); u = uq(c.filter((x, i) => fs[i] === mx)); }
    return u.length === 1 ? u[0] : null;
  };
  const samp = () => { try {
    const r = document.querySelector('.sq-root'), b = document.querySelector('.sq-count'), v = vis(b);
    const x = { p: r ? String(r.dataset.phase || '').slice(0, 12) : null, e: v ? pick(b) : null, t: v ? one(b.textContent) : null };
    if (x.p === 'live') { if (x.e == null) S.goneE = 1; if (x.t == null) S.goneT = 1; }
    const l = S.last; if (l && l.p === x.p && l.e === x.e && l.t === x.t) return;
    S.last = x; x.ms = Date.now() - S.t0; if (S.log.length < 120) S.log.push(x); else S.drop++;
  } catch (e) {} };
  new MutationObserver(samp).observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true });
  setInterval(samp, 250); samp(); return true;
}), sleep(5e3).then(() => false)]).catch(() => false); };
const cdRead = p => { const f = fr(p); if (!f) return Promise.resolve(null); return Promise.race([f.evaluate(() => { const S = window.__rfCd; return S ? { log: S.log, goneE: !!S.goneE, goneT: !!S.goneT, drop: S.drop } : null; }), sleep(3e3).then(() => null)]).catch(() => null); };
const cdEval = r => {
  if (!r) return { ok: false, observer: 'lost' };
  const i = r.log.findIndex(x => x.p === 'live'), w = (i < 0 ? r.log : r.log.slice(0, i)).filter(x => x.p === 'warmup');
  const k = w.some(x => x.e != null) ? 'e' : 't';
  const values = w.map(x => x[k]).filter(v => v != null).filter((v, j, a) => !j || v !== a[j - 1]);
  const decreasing = values.length >= 2 && values.every((v, j) => !j || v < values[j - 1]);
  const goneInLive = k === 'e' ? r.goneE : r.goneT;
  return { ok: decreasing && goneInLive, source: k === 'e' ? 'element' : 'text', values, decreasing, sawWarmup: w.length > 0, sawLive: i >= 0, goneInLive, phases: r.log.map(x => x.p).filter((v, j, a) => !j || v !== a[j - 1]), dropped: r.drop, samples: r.log.slice(0, 40) };
};
const diag = async p => ({ ...(await p.evaluate(() => ({ playing: document.body.classList.contains('playing'), seats: [0, 1].map(i => (((document.querySelector('#seats' + i) || {}).textContent || '').match(/\d\/4/) || [null])[0]), frame: [...document.querySelectorAll('iframe')].some(f => { const s = f.getAttribute('src'); return !!s && s !== 'about:blank'; }), go: (g => !g ? 'none' : g.disabled ? 'disabled' : g.offsetParent ? 'enabled' : 'hidden')(document.querySelector('#go')) })).catch(() => ({ dead: true }))), ...((await rd(p, 1500)) || { phase: null, connected: null, slot: null, root: 'unavailable' }), bridgeFrame: !!fr(p) });
const qr = (p, t) => p.evaluate(async t => {
  const e = document.querySelector('#qr svg').cloneNode(true);
  e.setAttribute('xmlns', 'http://www.w3.org/2000/svg'); e.setAttribute('width', '350px'); e.setAttribute('height', '350px');
  const im = new Image();
  await new Promise((r, j) => { im.onload = r; im.onerror = j; im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(e.outerHTML); });
  const c = document.createElement('canvas'); c.width = c.height = 350;
  const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 350, 350); x.drawImage(im, 0, 0, 350, 350);
  return Array.from(x.getImageData(0, 0, 350, 350).data);
}, t);
(async () => {
  let browser, host, guest;
  try {
    browser = await chromium.launch({ executablePath: process.env.CHROME_BIN, headless: true, args: ['--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding'] });
    const hctx = await browser.newContext(mobileHost ? MOB : PC), gctx = await browser.newContext(mobileHost ? PC : MOB);
    host = await hctx.newPage(); watch('host', host);
    let n3d = 0, snap = null;
    host.on('request', r => {
      if (/three\.module|\.glb|\.gltf|world\.js|[?&]mode=squads(&|#|$)/i.test(r.url())) n3d++;
      if (r.method() !== 'POST') return;
      try { const s = r.postDataJSON().snapshot; if (s && s.players) snap = { phase: s.phase, humans: s.players.filter(p => !p.bot).length, bots: s.players.filter(p => p.bot).length }; } catch (e) {}
    });
    await host.goto(url, { waitUntil: 'load' });
    await host.locator('#make').waitFor();
    ok('no3dBeforeCreate', n3d === 0);
    const t0 = Date.now(); status.at = 'waitLink';
    await host.locator('#make').click();
    await host.waitForFunction(() => { const e = document.querySelector('#link'); return e && (e.value || e.href || e.textContent || '').includes('#'); }, null, { timeout: 2e4 });
    timing.createMs = Date.now() - t0;
    status.at = 'waitHostSeats';
    ok('hostAlone', await has(host, 0, '1/4') && await has(host, 1, '0/4'));
    const links = [], rooms = [];
    for (const t of [0, 1]) {
      status.at = 'clickShare' + t;
      await host.locator('#share' + t).click();
      await host.waitForFunction(t => new RegExp('[?&#]t=' + t + '(&|$)').test(document.querySelector('#link').value), t, { timeout: 5e3 }).catch(() => {});
      const l = await host.locator('#link').inputValue(), u = new URL(l);
      links.push(l); rooms.push(u.hash.replace(/[&?]?t=\d/, ''));
      const keys = [...u.searchParams.keys()].filter(k => k !== 't');
      ok('share' + t, new RegExp('[?&#]t=' + t + '(&|$)').test(u.search + u.hash) && (local ? keys.join() === 'cloudqa' && u.searchParams.get('cloudqa') === '1' : !keys.length));
      let d = null;
      for (let i = 0; i < 8 && !(d && d.data === l); i++) { if (i) await sleep(250); const px = await qr(host, t).catch(() => null); d = px && jsQR(new Uint8ClampedArray(px), 350, 350); }
      ok('qr' + t, !!d && d.data === l && await host.locator('#qr svg').count() === 1);
    }
    ok('sameRoom', rooms[0].length > 1 && rooms[0] === rooms[1]);
    const t = mobileHost ? 1 : 0, o = 1 - t; guest = await gctx.newPage(); watch('guest', guest); status.at = 'guestGoto';
    await guest.goto(links[t], { waitUntil: 'load' });
    ok('guestJoin', await has(guest, t, '你', t ? '1/4' : '2/4'));
    status.at = 'prepareFrames'; const tp = Date.now(), prep = [];
    for (const p of [host, guest]) prep.push(!!(await waitRoot(p, 6e4)) && await Promise.race([p.evaluate(() => new Promise(r => setTimeout(r, 0))).then(() => true, () => false), sleep(6e4).then(() => false)]));
    timing.prepareMs = Date.now() - tp; status.prepared = prep; log('prepareFrames host=' + prep[0] + ' guest=' + prep[1] + ' ' + timing.prepareMs + 'ms');
    status.at = 'clickSwitch'; let clicks = 0;
    while (clicks < 3) { await guest.locator('#pick' + o).click(); clicks++; if (await hasT(clicks < 3 ? 1e4 : 1e3, guest, o, '你')) break; log('switch not on team ' + o + ' after click ' + clicks); }
    timing.switchClicks = clicks;
    const want = o ? '1/4' : '2/4';
    ok('guestSwitch', await has(guest, o, '你', want) && await has(host, o, want));
    const cnt = async p => [0, 1].map(async i => ((await seat(p, i)).match(/\d\/4/) || [])[0]);
    const hc = await Promise.all(await cnt(host)), gc = await Promise.all(await cnt(guest));
    ok('countsMatch', !!hc[0] && hc.join() === gc.join());
    if (edge) {
      const x = await gctx.newPage();
      await x.goto(links[t], { waitUntil: 'load' }); await sleep(3000);
      ok('roomLock', (await Promise.all(await cnt(host))).join() === hc.join() && (await Promise.all(await cnt(guest))).join() === gc.join() && !(await x.evaluate(() => [...document.querySelectorAll('iframe')].some(f => { const s = f.getAttribute('src'); return !!s && s !== 'about:blank'; }))));
      await x.close();
    }
    const end = Date.now() + T3D, left = () => Math.max(1, end - Date.now()); status.at = 'waitConnected';
    for (const p of [host, guest]) if (!(await waitRoot(p, left(), d => d.connected === '1'))) throw new Error('waitConnected timeout ' + (p === host ? 'host' : 'guest'));
    steps.push('connected'); status.at = 'connected'; log('ok connected');
    const playing = p => p.evaluate(() => document.body.classList.contains('playing'));
    ok('notPlayingYet', !(await playing(host)) && !(await playing(guest)));
    ok('goState', await host.locator('#go').isEnabled() && await guest.locator('#go').isHidden());
    status.at = 'installCountdown'; const cdIn = [await cdInstall(host), await cdInstall(guest)]; log('countdown observers host=' + cdIn[0] + ' guest=' + cdIn[1]);
    await host.locator('#go').click(); status.at = 'waitPlaying';
    const st = [];
    for (const p of [host, guest]) {
      let d = {};
      while (Date.now() < end) { { const r = await rd(p); d = r ? { p: r.phase, s: r.slot } : {}; } if (['warmup', 'live', 'result'].includes(d.p) && await playing(p)) break; await sleep(500); }
      st.push(d);
    }
    timing.startMs = T3D - left();
    ok('bothPlaying', await playing(host) && await playing(guest) && st.every(d => ['warmup', 'live', 'result'].includes(d.p)));
    ok('slotsDiffer', st[0].s != null && st[1].s != null && st[0].s !== st[1].s);
    status.at = 'waitSnapshot';
    while (Date.now() < end && !(snap && snap.phase !== 'lobby')) await sleep(300);
    ok('snapshot', !!snap && snap.phase !== 'lobby' && snap.humans === 2 && snap.bots === 6);
    timing.snapshot = snap && { phase: snap.phase, humans: snap.humans, bots: snap.bots };
    status.at = 'waitCountdown'; let cd = []; const cdEnd = Math.max(end, Date.now() + 2e4);
    while (true) { cd = [cdEval(await cdRead(host)), cdEval(await cdRead(guest))]; if (cd.every(c => c.ok) || cd.every(c => c.observer === 'lost') || Date.now() >= cdEnd) break; await sleep(500); }
    timing.countdown = { installed: cdIn, host: cd[0], guest: cd[1] };
    ok('countdown', cdIn.every(Boolean) && cd.every(c => c.ok));
    if (edge) {
      status.at = 'bridgeReattach';
      status.bridge = await host.evaluate(async () => { const f = document.querySelector('iframe'), w = f.contentWindow, g = s => { try { const u = new URL(s, location.href); return u.searchParams.get('dormBridge') || new URLSearchParams(u.hash.slice(1)).get('dormBridge'); } catch (e) { return null; } }, k = g(f.getAttribute('src')) || g(w.location.href); if (!k || typeof window.rfDormAttach !== 'function') return 'unavailable'; try { return (await window.rfDormAttach(w, k, {})) === null ? 'null' : 'attached'; } catch (e) { return 'threw'; } }).catch(() => 'evalError');
      await sleep(500);
      const inPlay = async p => ['warmup', 'live', 'result'].includes(((await rd(p)) || {}).phase);
      ok('bridgeOnce', status.bridge === 'null' && await host.locator('iframe').count() === 1 && await guest.locator('iframe').count() === 1 && await playing(host) && await playing(guest) && await inPlay(host) && await inPlay(guest));
    }
  } catch (e) { failures.push('error:' + red(e.message.split('\n')[0])); log('FAIL error at ' + status.at + ': ' + red(e.message.split('\n')[0])); }
  finally {
    for (const [k, p] of [['host', host], ['guest', guest]]) if (p) status[k] = await diag(p);
    status.pageErrors = perr;
    if (host) await host.evaluate(() => document.querySelector('#exit').click()).catch(() => {});
    await sleep(600);
    if (browser) await browser.close().catch(() => {});
  }
  const REQUIRED = ['no3dBeforeCreate', 'hostAlone', 'share0', 'qr0', 'share1', 'qr1', 'sameRoom', 'guestJoin', 'guestSwitch', 'countsMatch', 'connected', 'notPlayingYet', 'goState', 'bothPlaying', 'slotsDiffer', 'snapshot', 'countdown'].concat(edge ? ['roomLock', 'bridgeOnce'] : []);
  const missing = REQUIRED.filter(n => !steps.includes(n)), pass = !failures.length && !missing.length && steps.length === REQUIRED.length;
  console.log(JSON.stringify({ pass, dir: mobileHost ? 'mobile-host' : 'pc-host', edge, local, timing, failures, missing, status, steps }));
  process.exit(pass ? 0 : 1);
})();
