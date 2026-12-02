// qa/dorm-delayed.cjs - hold the guest's actual world module while the host starts.
// usage: node dorm-delayed.cjs [url]   env: PLAYWRIGHT_CORE, CHROME_BIN. Reload-mid-warmup case intentionally omitted.
const { chromium } = require(process.env.PLAYWRIGHT_CORE);
const a0 = process.argv[2] || 'http://127.0.0.1:5190/river/dorm.html?cloudqa=1';
const local = /\/\/(localhost|127\.0\.0\.1)/.test(a0);
const url = local && !/[?&]cloudqa=1/.test(a0) ? a0 + (a0.includes('?') ? '&' : '?') + 'cloudqa=1' : a0;
const red = s => String(s).replace(/https?:\/\/\S+/g, '<url>').replace(/#\S+/g, '<sel>').replace(/[\w-]{12,}/g, '<id>').slice(0, 160);
const PC = { viewport: { width: 1100, height: 720 } };
const MOB = { viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true, userAgent: 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36' };
const RX = /\/(mobile-)?world\.js(\?|$)/, HOLD_MIN = 15e3, HOLD_MAX = 6e4;
const steps = [], failures = [], timing = {}, status = { at: 'launch' };
const ok = (n, c) => { steps.push(n); status.at = n; if (!c) failures.push(n); console.error(new Date().toISOString() + (c ? ' ok ' : ' FAIL ') + n); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const race = (pr, ms, d = null) => Promise.race([Promise.resolve(pr).catch(() => d), sleep(ms).then(() => d)]);
const REQUIRED = ['hostCreate', 'guestSeated', 'hostGoEnabled', 'moduleHeld', 'countdown', 'warmupEnd', 'bootAdvance', 'bootReflect', 'held15', 'released', 'entersLive', 'noRestart'];
let done = false, browser, host, guest, release = () => {};
const finish = async () => {
  if (done) return; done = true;
  try { release(); } catch (e) {}
  if (host) await race(host.evaluate(() => { const e = document.querySelector('#exit'); if (e) e.click(); }), 3e3);
  await sleep(600);
  if (browser) await race(browser.close(), 8e3);
  const missing = REQUIRED.filter(n => !steps.includes(n)), pass = !failures.length && !missing.length;
  console.log(JSON.stringify({ pass, test: 'slow-guest', local, timing, failures, missing, status, steps }));
  process.exit(pass ? 0 : 1);
};
setTimeout(() => { failures.push('watchdog at ' + status.at); finish(); }, 27e4);
const kid = p => { const fs = p.frames().filter(f => f.parentFrame() === p.mainFrame()); return fs.find(f => f.url().includes('dormBridge=')) || fs.find(f => f.url() && f.url() !== 'about:blank'); };
const kidRead = p => { const f = kid(p); if (!f) return Promise.resolve(null); return race(f.evaluate(() => {
  const vis = e => { if (!e || !e.getClientRects().length) return false; const c = getComputedStyle(e); return c.visibility !== 'hidden' && c.opacity !== '0'; };
  const b = document.querySelector('#bootStatus'), l = document.querySelector('#bootLabel'), r = document.querySelector('.sq-root'), c = document.querySelector('.sq-count b');
  const bar = b && b.querySelector('[style*=width],progress,[aria-valuenow]');
  const ct = c && vis(c) ? (c.textContent || '').trim() : '';
  return { boot: !!b, bootVis: vis(b), label: l ? (l.textContent || '').trim().slice(0, 40) : null, sig: b ? (b.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40) + '|' + (bar ? (bar.style.width || bar.value || bar.getAttribute('aria-valuenow') || '') : '') : null, phase: r ? String(r.dataset.phase || '').slice(0, 12) : null, round: r && /^\d{1,4}$/.test(String(r.dataset.round || '').trim()) ? +String(r.dataset.round).trim() : null, cnt: /^\d{1,2}$/.test(ct) ? +ct : null };
}), 3e3); };
const shellBoot = p => race(p.evaluate(() => {
  const b = document.querySelector('#boot'); if (!b) return null;
  const c = getComputedStyle(b), bar = b.querySelector('[style*=width],progress,[aria-valuenow]');
  const text = (b.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  return { vis: !!b.getClientRects().length && c.visibility !== 'hidden' && c.opacity !== '0', text, sig: text + '|' + (bar ? (bar.style.width || bar.value || bar.getAttribute('aria-valuenow') || '') : '') };
}), 3e3);
const cdInstall = p => race(p.evaluate(() => {
  if (window.__rfSlow) return true;
  const S = window.__rfSlow = { log: [], t0: Date.now(), drop: 0, last: '' };
  const vis = e => { if (!e || !e.getClientRects().length) return false; const c = getComputedStyle(e); return c.visibility !== 'hidden' && c.opacity !== '0'; };
  const samp = () => { try {
    const cn = document.querySelector('#countn'), cl = document.querySelector('#countl');
    const nt = vis(cn) ? (cn.textContent || '').trim() : '', n = /^\d{1,2}$/.test(nt) ? +nt : null;
    const l = vis(cl) ? (cl.textContent || '').trim().slice(0, 16) : '';
    const all = nt + ' ' + l + ' ' + (cn && cn.parentElement && vis(cn.parentElement) ? cn.parentElement.textContent || '' : '');
    const s = n == null && all.includes('已开始') ? 1 : 0, k = n + '|' + l + '|' + s;
    if (k === S.last) return; S.last = k;
    if (S.log.length < 200) S.log.push({ n, l, s, ms: Date.now() - S.t0 }); else S.drop++;
  } catch (e) {} };
  new MutationObserver(samp).observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true });
  setInterval(samp, 200); samp(); return true;
}), 5e3, false);
const cdRead = p => race(p.evaluate(() => { const S = window.__rfSlow; return S ? { log: S.log, drop: S.drop } : null; }), 3e3);
const cdEval = r => {
  if (!r) return { lost: true, nums: [], dec: false, label: false, started: false, clean: false };
  const nums = r.log.map(x => x.n).filter(v => v != null).filter((v, j, a) => !j || v !== a[j - 1]);
  const i = r.log.findIndex(x => x.s), lastE = r.log[r.log.length - 1] || {};
  return { nums, dec: nums.length >= 2 && nums.every((v, j) => !j || v < nums[j - 1]), label: r.log.some(x => x.n != null && !!x.l), started: i >= 0 && !!lastE.s && lastE.n == null, clean: i < 0 || !r.log.slice(i).some(x => x.n != null), startedMs: i >= 0 ? r.log[i].ms : null, labels: [...new Set(r.log.map(x => x.l).filter(Boolean))].slice(0, 6), dropped: r.drop };
};
(async () => {
  const held = [], resp = [];
  try {
    browser = await chromium.launch({ executablePath: process.env.CHROME_BIN, headless: true, args: ['--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding'] });
    const hctx = await browser.newContext(PC), gctx = await browser.newContext(MOB);
    host = await hctx.newPage(); guest = await gctx.newPage();
    const perr = status.pageErrors = { host: [], guest: [] };
    for (const [k, p] of [['host', host], ['guest', guest]]) p.on('pageerror', e => { if (perr[k].length < 3) perr[k].push(red((e && e.message) || e)); });
    let open = false; const gate = new Promise(r => { release = () => { open = true; r(); }; });
    await guest.route(RX, async route => {
      const r = route.request(); let child = false;
      try { const f = r.frame(); child = !!f && f !== guest.mainFrame(); } catch (e) {}
      if (child && !open) { held.push({ type: r.resourceType(), method: r.method(), mobile: /mobile-world/.test(r.url()), t: Date.now() }); await gate; }
      await route.continue().catch(() => {});
    });
    guest.on('response', r => { try { if (RX.test(r.url()) && r.frame() !== guest.mainFrame()) resp.push({ status: r.status(), t: Date.now() }); } catch (e) {} });
    status.at = 'hostGoto';
    await host.goto(url, { waitUntil: 'load', timeout: 45e3 });
    await host.locator('#make').click({ timeout: 2e4 });
    await host.waitForFunction(() => { const e = document.querySelector('#link'); return e && (e.value || '').includes('#'); }, null, { timeout: 2e4 });
    const link = await host.locator('#link').inputValue();
    ok('hostCreate', link.includes('#'));
    status.at = 'guestGoto';
    await guest.goto(link, { waitUntil: 'domcontentloaded', timeout: 45e3 });
    const seated = await guest.waitForFunction(() => [0, 1].some(i => ((document.getElementById('seats' + i) || {}).textContent || '').includes('你')), null, { timeout: 6e4 }).then(() => true, () => false);
    const two = await host.waitForFunction(() => [0, 1].reduce((s, i) => s + +((((document.getElementById('seats' + i) || {}).textContent || '').match(/(\d)\/4/) || [0, 0])[1]), 0) === 2, null, { timeout: 6e4 }).then(() => true, () => false);
    ok('guestSeated', seated && two);
    status.at = 'waitGo';
    const goOn = await host.waitForFunction(() => { const g = document.querySelector('#go'); return !!g && !g.disabled && !!g.offsetParent; }, null, { timeout: 12e4 }).then(() => true, () => false);
    ok('hostGoEnabled', goOn && !(await guest.evaluate(() => document.body.classList.contains('playing'))));
    status.at = 'waitHeld';
    for (const until = Date.now() + 6e4; Date.now() < until && !held.length;) await sleep(250);
    const k0 = await kidRead(guest), h0 = held[0] || {};
    status.held = { n: held.length, type: h0.type || null, method: h0.method || null, mobile: !!h0.mobile, responsesBeforeRelease: resp.length, child: k0 && { boot: k0.boot, bootVis: k0.bootVis, label: k0.label, phase: k0.phase } };
    ok('moduleHeld', held.length >= 1 && held.every(h => h.type === 'script' && h.method === 'GET') && !resp.length && !!k0 && k0.boot && k0.label != null && !['live', 'result'].includes(k0.phase));
    if (!held.length) throw new Error('no world module request intercepted on guest iframe');
    status.at = 'installCountdown';
    const inst = await cdInstall(guest);
    await host.locator('#go').click({ timeout: 1e4 });
    const tGo = Date.now(); status.at = 'holding';
    const polls = []; let cd = cdEval(null), leak = false;
    while (true) {
      const [k, s] = await Promise.all([kidRead(guest), shellBoot(guest)]);
      polls.push({ ms: Date.now() - tGo, k, s });
      if (resp.length || (k && ['live', 'result'].includes(k.phase))) leak = true;
      cd = cdEval(await cdRead(guest));
      const el = Date.now() - tGo;
      if ((el >= HOLD_MIN && cd.started) || el >= HOLD_MAX) break;
      await sleep(500);
    }
    const heldMs = Date.now() - tGo, startedBeforeRelease = cd.started;
    timing.heldMs = heldMs; timing.countdown = { installed: inst, nums: cd.nums, labels: cd.labels, startedMs: cd.startedMs, dropped: cd.dropped };
    ok('countdown', inst && cd.dec && cd.label);
    ok('warmupEnd', cd.started && cd.clean);
    const norm = x => String(x || '').replace(/[\s.…·]+/g, '');
    const sigs = [...new Set(polls.map(x => (x.s ? x.s.sig : '-') + '~' + (x.k ? x.k.sig + '~' + x.k.label : '-')))];
    const shellHas = polls.some(x => x.s), labelReal = polls.some(x => x.k && x.k.label);
    const reflected = shellHas ? polls.some(x => x.s && x.s.vis && x.k && x.k.label && norm(x.s.text).includes(norm(x.k.label))) : polls.some(x => x.k && x.k.bootVis && x.k.label);
    const span = polls.filter(x => (x.s && x.s.vis) || (x.k && x.k.bootVis));
    timing.boot = { polls: polls.length, distinct: sigs.length, mode: shellHas ? 'shell-reflects-child' : 'child-only', visibleSpanMs: span.length ? span[span.length - 1].ms - span[0].ms : 0, samples: sigs.slice(0, 6).map(x => x.slice(0, 90)) };
    ok('bootAdvance', sigs.length >= 2 && timing.boot.visibleSpanMs >= HOLD_MIN - 2e3);
    ok('bootReflect', labelReal && reflected);
    ok('held15', heldMs >= HOLD_MIN && !leak && !resp.length);
    status.at = 'release'; const tRel = Date.now(); release();
    for (const until = Date.now() + 2e4; Date.now() < until && resp.length < held.length;) await sleep(200);
    ok('released', resp.length >= held.length && resp.every(r => r.status < 400 && r.t >= tRel));
    // After release the guest may join late: real bots can finish round 1, so result -> round>=2 warmup (with its own countdown) is legitimate.
    // Only a FIRST-round (or unknown-round) countdown/warmup after release is a restart. Round comes from .sq-root.dataset.round; phases are logged as 'round:phase'.
    status.at = 'waitLive'; let last = null, childCount = false, maxRound = 0, roundBack = false; const phases = [];
    const later = k => !!k && k.round != null && k.round >= 2;
    const joined = k => !!k && (['live', 'result'].includes(k.phase) || (later(k) && k.phase === 'warmup'));
    const note = k => {
      if (!k) return; last = k;
      const tag = (k.round == null ? '?' : k.round) + ':' + k.phase;
      if (k.phase && phases[phases.length - 1] !== tag) phases.push(tag);
      if (k.round != null) { if (k.round < maxRound) roundBack = true; maxRound = Math.max(maxRound, k.round); }
      if (k.cnt != null && !later(k)) childCount = true;
    };
    for (const until = Date.now() + 12e4; Date.now() < until;) {
      const k = await kidRead(guest);
      if (k) { note(k); if (joined(k)) break; }
      await sleep(300);
    }
    timing.liveMs = Date.now() - tRel; timing.childPhases = phases;
    const live = joined(last);
    ok('entersLive', live && await guest.evaluate(() => document.body.classList.contains('playing')));
    await sleep(2500);
    const k2 = await kidRead(guest); note(k2);
    // Owner check: any round the guest reports must also be reached by the host's own world (retry only while the host sample lags).
    let hk = null;
    for (const until = Date.now() + 8e3; Date.now() < until;) { hk = await kidRead(host); if (!(hk && hk.round != null && hk.round < maxRound)) break; await sleep(400); }
    const hostRound = hk && hk.round != null ? hk.round : null;
    const hostOk = maxRound < 2 ? (hostRound == null || hostRound >= maxRound) : (hostRound != null && hostRound >= maxRound);
    const fin = cdEval(await cdRead(guest));
    timing.final = { nums: fin.nums, started: fin.started, clean: fin.clean, firstRoundCountAfterRelease: childCount, phase: k2 && k2.phase, round: k2 && k2.round, maxRound, roundBack, hostRound, hostPhase: hk && hk.phase, hostOk };
    const firstWarm = phases.some(p => /:warmup$/.test(p) && !(parseInt(p, 10) >= 2));
    const sawJoin = phases.some(p => /:(live|result)$/.test(p) || (parseInt(p, 10) >= 2 && /:warmup$/.test(p)));
    ok('noRestart', startedBeforeRelease && fin.dec && fin.clean && !fin.started && !childCount && !firstWarm && !roundBack && sawJoin && !!k2 && k2.round != null && joined(k2) && hostOk);
  } catch (e) { const m = red(String((e && e.message) || e).split('\n')[0]); failures.push('error:' + m); console.error('FAIL error at ' + status.at + ': ' + m); }
  finally { await finish(); }
})();
