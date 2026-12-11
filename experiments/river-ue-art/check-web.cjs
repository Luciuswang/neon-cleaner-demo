'use strict';
// River UE-art QA gate. Env: PLAYWRIGHT_CORE, CHROME_BIN, QA_OUT (existing dir), SCENARIO=room|control|failure|solo
// Optional: SOLO_PATH (game page relative to /river/, default index), ACCENT_RE, START_SEL, MOUNT_MS, CONTROL_MS, TOTAL_MS, REQUIRE_MOUNT=0
// Never prints full URLs, room ids or tokens. Exit 0 only on PASS.
const fs = require('fs'), path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const BASE = 'http://127.0.0.1:5190/river/', SC = process.env.SCENARIO || 'room', OUT = process.env.QA_OUT || '';
const MOUNT_MS = +process.env.MOUNT_MS || 90000, CONTROL_MS = +process.env.CONTROL_MS || 12000, TOTAL_MS = +process.env.TOTAL_MS || 240000;
const ACCENT = new RegExp(process.env.ACCENT_RE || 'ue-river-art\\.js$|/ue-art/bridge-bank-porch\\.glb$', 'i'), GLB = /\/ue-art\/bridge-bank-porch\.glb$/i;
const REQUIRE_MOUNT = process.env.REQUIRE_MOUNT !== '0';
const t0 = Date.now(), errors = [], external = new Set(), res = { scenario: SC, status: 'FAIL' };
let browser, done = false;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const red = (s) => String(s).replace(/https?:\/\/[^\s"')]+/g, (u) => { try { const x = new URL(u); return x.origin + x.pathname; } catch (e) { return '[url]'; } }).replace(/(room|t|token|dormBridge)=[^&\s"']+/gi, '$1=[redacted]').slice(0, 200);
const err = (tag, m) => { if (errors.length < 30) errors.push(tag + ': ' + red(m)); };
const local = (u) => { try { const h = new URL(u).hostname; return h === '127.0.0.1' || h === 'localhost'; } catch (e) { return true; } };
const pn = (u) => { try { return new URL(u).pathname; } catch (e) { return ''; } };
const DS = () => { const o = {}; for (const d of [document.documentElement.dataset, (document.body || {}).dataset || {}]) for (const k in d) if (/^ueArt/.test(k)) o[k] = String(d[k]).slice(0, 160); return o; };

async function finish(status, why) {
  if (done) return; done = true;
  res.status = status; if (why) res.reason = red(why);
  res.durationMs = Date.now() - t0; res.errors = errors; res.externalHosts = [...external];
  if (browser) await Promise.race([browser.close().catch(() => {}), sleep(5000)]);
  console.log(JSON.stringify(res));
  process.exit(status === 'PASS' ? 0 : 1);
}

async function ctx(tag, mobile, st) {
  const c = await browser.newContext(mobile
    ? { viewport: { width: 412, height: 915 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36' }
    : { viewport: { width: 1280, height: 720 } });
  c.setDefaultTimeout(30000);
  await c.route('**/*', (r) => {
    const q = r.request(), u = q.url(), p = pn(u);
    if (st && ACCENT.test(p)) st.accent++;
    if (!local(u) && /^https?:/.test(u)) { // inherited static GETs only; no production APIs
      external.add(new URL(u).hostname);
      if (q.method() !== 'GET' || /xhr|fetch|websocket|eventsource/.test(q.resourceType())) { err(tag, 'blocked external ' + q.resourceType()); return r.abort(); }
    }
    if (st && st.force404 && GLB.test(p)) { st.forced++; return r.fulfill({ status: 404, contentType: 'text/plain', body: 'qa forced 404' }); }
    return r.continue();
  });
  const p = await c.newPage();
  p.on('pageerror', (e) => err(tag + ' pageerror', e.message));
  p.on('console', (m) => { if (m.type() === 'error') err(tag + ' console', m.text()); });
  p.on('websocket', (w) => { if (!local(w.url().replace(/^ws/, 'http'))) { err(tag, 'external websocket'); res.externalSocket = true; } });
  return p;
}

async function settle(target, ms, wantMounted) { // returns ueArt* dataset once it leaves a loading-like state
  const end = Date.now() + ms; let d = {};
  while (Date.now() < end) {
    d = await target.evaluate(DS).catch(() => ({}));
    const s = d.ueArt;
    if (s === 'mounted' || (s && !wantMounted && !/load|pend|init|fetch|wait/i.test(s))) break;
    if (s && wantMounted && /fail|fallback|error|off/i.test(s)) break;
    await sleep(500);
  }
  return d;
}

async function solo() {
  const selected = SC !== 'control', st = { accent: 0, forced: 0, force404: SC === 'failure' };
  const p = await ctx(SC, false, st);
  await p.goto(BASE + (process.env.SOLO_PATH || '') + (selected ? '?art=ue1' : ''), { waitUntil: 'domcontentloaded', timeout: 45000 });
  const cv = p.locator('canvas').first();
  await cv.waitFor({ state: 'visible', timeout: 60000 });
  const d = await settle(p, selected ? MOUNT_MS : CONTROL_MS, SC === 'solo');
  if (!selected) await p.waitForLoadState('networkidle', { timeout: CONTROL_MS }).catch(() => {});
  await p.waitForFunction(() => typeof window.arenaQA?.view === 'function' &&
    /就绪/.test(document.getElementById('bootLabel')?.textContent || ''), null, { timeout: 90000 });
  res.ueArt = d.ueArt || null; res.dataset = Object.fromEntries(Object.entries(d).map(([k, v]) => [k, red(v)]));
  res.accentRequests = st.accent; res.forced404 = st.forced;
  res.bootLabel = await p.evaluate(() => { const n = document.getElementById('bootLabel'); return n ? String(n.textContent).trim().slice(0, 60) : null; }).catch(() => null);
  // Camera: web (-4.5,1.5,-7) looking at bridge centre (0,0,-4); assumes three.js yaw/pitch (forward = -sin(yaw), -cos(yaw)).
  const yaw = Math.atan2(-4.5, -3), pitch = Math.atan2(-1.5, Math.hypot(4.5, 3));
  res.view = await p.evaluate(([y, pt]) => {
    const name = window.__riverQA && window.__riverQA.view ? '__riverQA' : window.arenaQA && window.arenaQA.view ? 'arenaQA' : '';
    if (!name) return { hook: null };
    try { window[name].view(-4.5, 1.5, -7, y, pt); return { hook: name, aligned: true }; } catch (e) { return { hook: name, aligned: false, error: String(e.message).slice(0, 80) }; }
  }, [yaw, pitch]).catch((e) => ({ hook: null, error: red(e.message) }));
  if (!res.view.aligned && process.env.START_SEL) res.view.menuClick = await p.locator(process.env.START_SEL).first().click({ timeout: 8000 }).then(() => true, () => false);
  res.sceneEvidence = res.view.aligned ? 'qa-hook-view' : res.view.menuClick ? 'menu-start' : 'not obtained (no QA hook / START_SEL; capture may include menu overlay)';
  await sleep(1500);
  const file = path.join(OUT, 'river-ue-' + SC + '-' + Date.now() + '.png');
  const image = await p.evaluate(() => document.querySelector('#app canvas').toDataURL('image/png'));
  fs.writeFileSync(file, Buffer.from(image.slice(image.indexOf(',') + 1), 'base64'));
  res.screenshot = path.basename(file); res.screenshotBytes = fs.statSync(file).size;
  const shot = res.screenshotBytes > 2000, fail = [];
  if (!shot) fail.push('screenshot empty');
  if (!res.view.aligned) fail.push('matched camera not obtained');
  if (SC === 'solo') { if (d.ueArt !== 'mounted') fail.push('ueArt not mounted'); if (!st.accent) fail.push('no accent request observed'); res.mountedDetail = res.dataset; }
  if (SC === 'control') { if (st.accent) fail.push('accent requested while unselected'); if (d.ueArt === 'mounted') fail.push('mounted while unselected'); res.note = 'zero-request pattern is validated by the solo/failure scenarios'; }
  if (SC === 'failure') {
    res.fallbackReason = red(d.ueArtReason || d.ueArtError || d.ueArtFallback || (d.ueArt && d.ueArt !== 'mounted' ? d.ueArt : '')) || null;
    if (!st.forced) fail.push('no GLB request intercepted (404 not exercised)');
    if (d.ueArt === 'mounted') fail.push('mounted despite forced 404');
    if (!res.fallbackReason) fail.push('fallback reason not obtained');
  }
  res.failures = fail;
  return fail.length ? finish('FAIL', fail.join('; ')) : finish('PASS');
}

async function frameCheck(p) { // iframe src carries art=ue1, then its document reports mounted
  const o = { iframeArt: false, mounted: false, ueArt: null }, end = Date.now() + 45000;
  let f = null;
  while (Date.now() < end && !f) {
    const srcs = await p.$$eval('iframe', (l) => l.map((x) => x.src)).catch(() => []);
    o.iframes = srcs.length;
    if (srcs.some((s) => { try { return new URL(s).searchParams.get('art') === 'ue1'; } catch (e) { return false; } }))
      f = p.frames().find((x) => x !== p.mainFrame() && /[?&]art=ue1(&|$)/.test(x.url()));
    if (!f) await sleep(500);
  }
  if (!f) return o;
  o.iframeArt = true; o.iframeLocal = local(f.url());
  const d = await settle(f, MOUNT_MS, true);
  o.ueArt = d.ueArt || null; o.mounted = d.ueArt === 'mounted';
  return o;
}

async function room() {
  const g = res.gates = { inviteArt: false, inviteRoom: false, inviteLocal: false, guestSameRoom: false, seats: false, hostIframeArt: false, guestIframeArt: false, hostMounted: false, guestMounted: false };
  const host = await ctx('host', false);
  await host.goto(BASE + 'dorm.html?cloudqa=1', { waitUntil: 'domcontentloaded', timeout: 45000 });
  await host.selectOption('#art', 'ue1');
  await host.click('#make');
  const read = () => host.$eval('#link', (n) => n.value || n.href || n.textContent || '').catch(() => '');
  let inv = null, roomId = '';
  for (const end = Date.now() + 30000; Date.now() < end; await sleep(300)) {
    try { const u = new URL(await read()); roomId = new URLSearchParams(u.hash.slice(1)).get('room') || ''; if (roomId) { inv = u; break; } } catch (e) {}
  }
  if (!inv) return finish('FAIL', 'invite link with #room not produced');
  g.inviteRoom = true; g.inviteArt = inv.searchParams.get('art') === 'ue1'; g.inviteLocal = inv.origin === new URL(BASE).origin;
  res.invite = { path: inv.pathname, queryKeys: [...inv.searchParams.keys()], hashKeys: [...new URLSearchParams(inv.hash.slice(1)).keys()] };
  if (!g.inviteArt || !g.inviteLocal) return finish('FAIL', 'invite missing art=ue1 or not local');
  const guest = await ctx('guest', true);
  await guest.goto(inv.href, { waitUntil: 'domcontentloaded', timeout: 45000 });
  g.guestSameRoom = await guest.evaluate(() => new URLSearchParams(location.hash.slice(1)).get('room')).catch(() => '') === roomId;
  const seats = (p) => p.evaluate(() => [0, 1].map((i) => (document.getElementById('seats' + i) || {}).textContent || '').join('|').replace(/（你）/g, '')).catch(() => '');
  const count = (s) => (s.match(/(\d+)\/\d+/g) || []).reduce((a, x) => a + parseInt(x, 10), 0);
  const seatWait = (async () => {
    for (const end = Date.now() + 45000; Date.now() < end; await sleep(500)) {
      const a = await seats(host), b = await seats(guest);
      res.seatCounts = { host: count(a), guest: count(b) };
      if (a && a === b && count(a) === 2) return true;
    }
    return false;
  })();
  const [sOk, h, q] = await Promise.all([seatWait, frameCheck(host), frameCheck(guest)]);
  g.seats = sOk; g.hostIframeArt = h.iframeArt; g.guestIframeArt = q.iframeArt; g.hostMounted = h.mounted; g.guestMounted = q.mounted;
  res.frames = { host: h, guest: q };
  const hard = ['inviteArt', 'inviteRoom', 'inviteLocal', 'guestSameRoom', 'seats', 'hostIframeArt', 'guestIframeArt'].filter((k) => !g[k]);
  const mount = ['hostMounted', 'guestMounted'].filter((k) => !g[k]);
  res.failures = hard.concat(REQUIRE_MOUNT ? mount : []); res.mountUnverified = mount;
  if (res.externalSocket) res.failures.push('externalSocket');
  if (res.failures.length) return finish('FAIL', 'failed: ' + res.failures.join(','));
  return finish(mount.length ? 'PASS_MOUNT_UNVERIFIED' : 'PASS'); // unverified mount exits nonzero: not a PASS
}

(async () => {
  setTimeout(() => finish('TIMEOUT', 'global timeout ' + TOTAL_MS + 'ms'), TOTAL_MS);
  if (!['room', 'control', 'failure', 'solo'].includes(SC)) return finish('FAIL', 'unknown SCENARIO');
  if (SC !== 'room' && !(OUT && fs.existsSync(OUT) && fs.statSync(OUT).isDirectory())) return finish('FAIL', 'QA_OUT must be an existing directory');
  if (!process.env.CHROME_BIN) return finish('FAIL', 'CHROME_BIN not set');
  browser = await chromium.launch({ executablePath: process.env.CHROME_BIN, headless: true, args: ['--use-gl=angle', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--mute-audio', '--disable-background-timer-throttling', '--disable-renderer-backgrounding'] });
  await (SC === 'room' ? room() : solo());
})().catch((e) => finish('FAIL', e && e.message || String(e)));
process.on('unhandledRejection', (e) => finish('FAIL', e && e.message || String(e)));
