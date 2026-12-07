import test from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SERVER = fileURLToPath(new URL('./server.mjs', import.meta.url));
const PROD = 'https://luciuswang.github.io';
const CN = 'https://youkongwa.com';
const children = new Set();
const dirs = [];
const tok = () => randomBytes(32).toString('hex');

function freePort() {
  return new Promise((res, rej) => {
    const s = net.createServer();
    s.on('error', rej);
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)); });
  });
}
function tmp() { const d = fs.mkdtempSync(path.join(os.tmpdir(), 'riverfall-test-')); dirs.push(d); return d; }
async function start(dir, port, extra = {}) {
  const child = spawn(process.execPath, [SERVER], { env: { ...process.env, RIVER_PORT: String(port), RIVER_DATA_DIR: dir, RIVER_LOCAL_QA: '', ...extra }, stdio: 'ignore' });
  children.add(child);
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch('http://127.0.0.1:' + port + '/healthz')).ok) return child; } catch {}
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('service did not become healthy');
}
function stop(child) {
  return new Promise((res) => {
    if (child.exitCode !== null || child.signalCode) { children.delete(child); return res(); }
    const t = setTimeout(() => child.kill('SIGKILL'), 7000);
    child.once('exit', () => { clearTimeout(t); children.delete(child); res(); });
    child.kill('SIGTERM');
  });
}
async function call(port, body, origin = PROD, method = 'POST') {
  const headers = { 'Content-Type': 'application/json' };
  if (origin) headers.Origin = origin;
  const r = await fetch('http://127.0.0.1:' + port + '/api/room', { method, headers, body: method === 'POST' ? JSON.stringify(body) : undefined });
  const text = await r.text();
  let json = null; try { json = JSON.parse(text); } catch {}
  return { status: r.status, json, acao: r.headers.get('access-control-allow-origin') };
}
function chunked(port, size) {
  return new Promise((res) => {
    const req = http.request({ host: '127.0.0.1', port, path: '/api/room', method: 'POST', headers: { Origin: PROD, 'Content-Type': 'application/json', 'Transfer-Encoding': 'chunked' } }, (r) => { r.resume(); res(r.statusCode); });
    req.on('error', () => res('reset'));
    req.write('x'.repeat(size / 2)); req.end('x'.repeat(size / 2));
  });
}

test.after(async () => {
  for (const c of [...children]) await stop(c);
  const root = fs.realpathSync(os.tmpdir());
  for (const d of dirs) {
    try {
      if (!fs.lstatSync(d).isDirectory()) continue; // symlink or non-dir: leave it
      const real = fs.realpathSync(d);
      if (path.dirname(real) !== root || !/^riverfall-test-[A-Za-z0-9_-]{6}$/.test(path.basename(real))) continue;
      for (const n of ['rooms.sqlite', 'rooms.sqlite-wal', 'rooms.sqlite-shm']) {
        const f = path.join(real, n);
        try { if (fs.lstatSync(f).isFile()) fs.unlinkSync(f); } catch {}
      }
      fs.rmdirSync(real); // non-recursive; a non-empty dir is left behind
    } catch {}
  }
});

test('riverfall room service', async (t) => {
  const dir = tmp();
  const port = await freePort();
  let child = await start(dir, port);
  const host = tok(); const guest = tok();
  let room;

  await t.test('CORS', async () => {
    const ok = await call(port, null, PROD, 'OPTIONS');
    assert.ok(ok.status < 300); assert.equal(ok.acao, PROD);
    for (const o of ['https://evil.example', 'http://localhost:5190', 'http://127.0.0.1:5190', 'http://127.0.0.1:8080', null]) {
      const r = await call(port, { op: 'create', token: tok() }, o);
      assert.equal(r.status, 403); assert.equal(r.acao, null);
    }
  });

  await t.test('create, no host preroll, join', async () => {
    const c = await call(port, { op: 'create', token: host });
    assert.equal(c.status, 200); assert.equal(c.acao, PROD); assert.equal(c.json.member, 0);
    room = c.json.room; assert.ok(room);
    const early = await call(port, { op: 'start', room, token: host });
    assert.notEqual(early.status, 200, 'host must not start alone');
    const j = await call(port, { op: 'join', room, token: guest });
    assert.equal(j.status, 200); assert.equal(j.json.room, room); assert.equal(j.json.member, 1);
  });

  await t.test('host-only start, guest sync', async () => {
    assert.notEqual((await call(port, { op: 'start', room, token: guest })).status, 200);
    assert.equal((await call(port, { op: 'start', room, token: host })).status, 200);
    assert.equal((await call(port, { op: 'sync', room, token: guest, seq: 1 })).status, 200);
    await new Promise((r) => setTimeout(r, 150)); // clear the 80ms per-member limit
    const noSeq = await call(port, { op: 'sync', room, token: guest });
    assert.ok(noSeq.status >= 400 && noSeq.status < 500);
  });

  await t.test('field gear relay: live drop and shield reach guest, then clear', async () => {
    // Loopback only. Own room and tokens, so the suite room's per-member seq/throttle state is untouched.
    const { createMatch } = await import(new URL('../../squads-sim.js', import.meta.url).href);
    const gh = tok(); const gg = tok();
    const caps = { fieldGear: 1, jumpSeq: 1 };
    const pause = () => new Promise((r) => setTimeout(r, 150)); // clear the 80ms per-member limit
    const c = await call(port, { op: 'create', token: gh });
    assert.equal(c.status, 200); assert.equal(c.json.member, 0);
    assert.match(c.json.room, /^rf4-h2-[0-9a-f]{32}$/);
    // The handler's create() returns only {room, member}; capabilities are advertised on sync.
    // If create ever advertises them, they must agree.
    if (c.json.capabilities !== undefined) assert.deepEqual(c.json.capabilities, caps);
    const gr = c.json.room;
    let closed = false;
    try {
      const j = await call(port, { op: 'join', room: gr, token: gg });
      assert.equal(j.status, 200); assert.equal(j.json.member, 1);

      const sim = createMatch({ waiting: true });
      const hs = sim.join(); const gs = sim.join();
      assert.ok(hs >= 0 && gs >= 0 && hs !== gs);
      assert.equal(sim.start(), true);
      for (let i = 0; i < 60 && sim.snapshot().phase !== 'live'; i++) sim.step(0.25);
      const live = sim.snapshot();
      assert.equal(live.phase, 'live'); assert.equal(live.players.length, 8);
      const holder = live.players.find((p) => p.slot === gs);
      const drop = { id: 1, x: -12.5, y: 0.25, z: 20.75, team: 1 - holder.team }; // within handler bounds
      live.drops = [drop];
      holder.shield = 25;

      const h1 = await call(port, { op: 'sync', room: gr, token: gh, seq: 1, started: true, players: { 0: hs, 1: gs }, snapshot: live });
      assert.equal(h1.status, 200);
      assert.deepEqual(h1.json.capabilities, caps);
      assert.equal(h1.json.started, true); assert.equal(h1.json.member, 0); assert.equal(h1.json.slot, hs);

      const g1 = await call(port, { op: 'sync', room: gr, token: gg, seq: 1 });
      assert.equal(g1.status, 200);
      assert.deepEqual(g1.json.capabilities, caps);
      assert.equal(g1.json.member, 1); assert.equal(g1.json.slot, gs); assert.equal(g1.json.started, true);
      assert.equal(g1.json.snapshot.phase, 'live'); assert.equal(g1.json.snapshot.seq, live.seq);
      assert.equal(g1.json.snapshot.players.length, 8);
      assert.deepEqual(g1.json.snapshot.drops, [drop]);
      for (const p of g1.json.snapshot.players) assert.strictEqual(p.shield, p.slot === gs ? 25 : 0);

      await pause();
      sim.step(1 / 60);
      const cleared = sim.snapshot(); // sim never held the injected drop/shield: plain live state
      assert.equal(cleared.phase, 'live');
      assert.deepEqual(cleared.drops, []);
      assert.ok(cleared.players.every((p) => p.shield === 0));
      const h2 = await call(port, { op: 'sync', room: gr, token: gh, seq: 2, snapshot: cleared });
      assert.equal(h2.status, 200);
      assert.deepEqual(h2.json.capabilities, caps);

      const g2 = await call(port, { op: 'sync', room: gr, token: gg, seq: 2 });
      assert.equal(g2.status, 200);
      assert.equal(g2.json.snapshot.seq, cleared.seq);
      assert.deepEqual(g2.json.snapshot.drops, []);
      assert.equal(g2.json.snapshot.players.length, 8);
      for (const p of g2.json.snapshot.players) assert.strictEqual(p.shield, 0);

      const bye = await call(port, { op: 'leave', room: gr, token: gh });
      closed = true;
      assert.equal(bye.status, 200); assert.equal(bye.json.left, true);
      assert.equal((await call(port, { op: 'sync', room: gr, token: gg, seq: 3 })).status, 404);
    } finally {
      if (!closed) { try { await call(port, { op: 'leave', room: gr, token: gh }); } catch {} }
    }
  });

  await t.test('refresh identity and restart persistence', async () => {
    const again = await call(port, { op: 'join', room, token: guest });
    assert.equal(again.status, 200); assert.equal(again.json.member, 1);
    await stop(child);
    child = await start(dir, port);
    const g = await call(port, { op: 'join', room, token: guest });
    assert.equal(g.status, 200); assert.equal(g.json.member, 1);
    const h = await call(port, { op: 'join', room, token: host });
    assert.equal(h.status, 200); assert.equal(h.json.member, 0);
    await new Promise((r) => setTimeout(r, 150)); // clear the 80ms per-member limit
    assert.equal((await call(port, { op: 'sync', room, token: guest, seq: 2 })).status, 200);
  });

  await t.test('loopback limits', async () => {
    const big = await call(port, { op: 'create', token: host, pad: 'x'.repeat(17000) });
    assert.equal(big.status, 413);
    const ch = await chunked(port, 20000);
    assert.ok(ch === 413 || ch === 'reset');
    assert.equal((await call(port, null, PROD, 'GET')).status, 405);
    assert.equal((await fetch('http://127.0.0.1:' + port + '/api/room/x', { headers: { Origin: PROD } })).status, 404);
    assert.equal((await fetch('http://127.0.0.1:' + port + '/api/room?x=1', { headers: { Origin: PROD } })).status, 404);
    const hz = await fetch('http://127.0.0.1:' + port + '/healthz');
    assert.equal(hz.status, 200); assert.equal(hz.headers.get('access-control-allow-origin'), null);
    if (process.platform !== 'win32') assert.equal(fs.statSync(path.join(dir, 'rooms.sqlite')).mode & 0o077, 0);
  });

  await t.test('CN origin: preflight, create, join, host start, close; near-miss origins rejected', async () => {
    const url = 'http://127.0.0.1:' + port + '/api/room';
    const pre = await fetch(url, { method: 'OPTIONS', headers: { Origin: CN, 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type' } });
    await pre.arrayBuffer();
    assert.equal(pre.status, 204);
    assert.equal(pre.headers.get('access-control-allow-origin'), CN);
    assert.match(pre.headers.get('access-control-allow-methods') || '', /POST/);
    assert.match(pre.headers.get('access-control-allow-headers') || '', /content-type/i);
    assert.equal(pre.headers.get('vary'), 'Origin');

    const ch = tok(); const cg = tok();
    const c = await call(port, { op: 'create', token: ch }, CN);
    assert.equal(c.status, 200); assert.equal(c.acao, CN); assert.equal(c.json.member, 0);
    const cr = c.json.room;
    assert.match(cr, /^rf4-h2-[0-9a-f]{32}$/);
    let closed = false;
    try {
      const j = await call(port, { op: 'join', room: cr, token: cg }, CN);
      assert.equal(j.status, 200); assert.equal(j.acao, CN); assert.equal(j.json.room, cr); assert.equal(j.json.member, 1);
      const gs = await call(port, { op: 'start', room: cr, token: cg }, CN);
      assert.equal(gs.status, 403, 'guest must not start'); assert.equal(gs.acao, CN);
      const hs = await call(port, { op: 'start', room: cr, token: ch }, CN);
      assert.equal(hs.status, 200); assert.equal(hs.acao, CN); assert.equal(hs.json.started, true);

      // Exact match only: scheme, www, subdomain, suffix/prefix spoof, port, slash, dot and case variants are all refused.
      const rejected = [
        'http://youkongwa.com', 'https://www.youkongwa.com', 'https://a.youkongwa.com', 'http://www.youkongwa.com',
        'https://youkongwa.com.evil.example', 'https://evilyoukongwa.com', 'https://youkongwa.com:443',
        'https://youkongwa.com/', 'https://youkongwa.com.', 'https://YOUKONGWA.com',
        'http://luciuswang.github.io', 'https://luciuswang.github.io.evil.example', 'null'
      ];
      for (const o of rejected) {
        const p = await call(port, null, o, 'OPTIONS');
        assert.equal(p.status, 403, 'preflight ' + o); assert.equal(p.acao, null, 'preflight acao ' + o);
        const r = await call(port, { op: 'create', token: tok() }, o);
        assert.equal(r.status, 403, 'create ' + o); assert.equal(r.acao, null, 'create acao ' + o);
        assert.equal(r.json.code, 'origin');
      }
      const sj = await call(port, { op: 'join', room: cr, token: tok() }, 'https://www.youkongwa.com');
      assert.equal(sj.status, 403); assert.equal(sj.acao, null);

      const bye = await call(port, { op: 'leave', room: cr, token: ch }, CN);
      closed = true;
      assert.equal(bye.status, 200); assert.equal(bye.acao, CN); assert.equal(bye.json.left, true);
      assert.equal((await call(port, { op: 'join', room: cr, token: cg }, CN)).status, 404);
    } finally {
      if (!closed) { try { await call(port, { op: 'leave', room: cr, token: ch }, CN); } catch {} }
    }
  });

  await t.test('invalid port refused', async () => {
    const bad = spawn(process.execPath, [SERVER], { env: { ...process.env, RIVER_PORT: '80x', RIVER_DATA_DIR: tmp() }, stdio: 'ignore' });
    children.add(bad);
    const code = await new Promise((r) => bad.once('exit', r));
    children.delete(bad);
    assert.equal(code, 1);
  });

  await t.test('local origins only with RIVER_LOCAL_QA=1', async () => {
    const p2 = await freePort();
    const qa = await start(tmp(), p2, { RIVER_LOCAL_QA: '1' });
    const r = await call(p2, { op: 'create', token: tok() }, 'http://localhost:5190');
    assert.equal(r.status, 200); assert.equal(r.acao, 'http://localhost:5190');
    const r2 = await call(p2, { op: 'create', token: tok() }, 'http://127.0.0.1:5190');
    assert.equal(r2.status, 200); assert.equal(r2.acao, 'http://127.0.0.1:5190');
    for (const o of ['http://localhost:5191', 'http://localhost', 'https://localhost:5190', 'http://127.0.0.1:8080']) {
      assert.equal((await call(p2, { op: 'create', token: tok() }, o)).status, 403);
    }
    assert.equal((await call(p2, { op: 'create', token: tok() }, 'https://evil.example')).status, 403);
    await stop(qa);
  });

  await stop(child);
});
