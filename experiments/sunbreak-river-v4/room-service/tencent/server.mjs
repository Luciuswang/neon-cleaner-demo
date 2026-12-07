// Riverfall room service host (Tencent VM). Game logic lives only in ../room-api.mjs.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { roomApi } from '../room-api.mjs';

process.umask(0o077);
const HOST = '127.0.0.1';
const MAX_BODY = 16 * 1024;
const PROD_ORIGINS = new Set(['https://luciuswang.github.io', 'https://youkongwa.com']); // exact match only
const LOCAL_QA = process.env.RIVER_LOCAL_QA === '1';
const MIGRATION = '0000_aberrant_red_wolf.sql';

function fatal(msg) { console.error('riverfall-rooms: ' + msg); process.exit(1); }

const portRaw = process.env.RIVER_PORT ?? '8786';
if (!/^[0-9]{1,5}$/.test(portRaw)) fatal('invalid RIVER_PORT');
const PORT = Number(portRaw);
if (PORT < 1024 || PORT > 65535) fatal('RIVER_PORT out of range 1024-65535');

const dataDir = process.env.RIVER_DATA_DIR || process.env.STATE_DIRECTORY || '';
if (!dataDir || dataDir.includes(':/') || !path.isAbsolute(dataDir)) fatal('RIVER_DATA_DIR or STATE_DIRECTORY must be one absolute path');
fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 });
const dbPath = path.join(dataDir, 'rooms.sqlite');
fs.closeSync(fs.openSync(dbPath, 'a', 0o600)); // create privately, never truncate
try { fs.chmodSync(dbPath, 0o600); } catch {}

const db = new DatabaseSync(dbPath);
db.exec('PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA synchronous=NORMAL; PRAGMA max_page_count=16384; PRAGMA foreign_keys=ON;');

// Idempotent migration: applied once, recorded, never re-run over existing data.
db.exec('CREATE TABLE IF NOT EXISTS _river_migrations (name TEXT PRIMARY KEY, applied_at INTEGER NOT NULL)');
if (!db.prepare('SELECT name FROM _river_migrations WHERE name = ?').get(MIGRATION)) {
  const sql = fs.readFileSync(new URL('../' + MIGRATION, import.meta.url), 'utf8');
  db.exec('BEGIN IMMEDIATE');
  try {
    db.exec(sql);
    db.prepare('INSERT INTO _river_migrations (name, applied_at) VALUES (?, ?)').run(MIGRATION, Date.now());
    db.exec('COMMIT');
  } catch (e) { db.exec('ROLLBACK'); fatal('migration failed: ' + (e && e.code ? e.code : 'error')); }
}

// Minimal D1-style adapter over node:sqlite.
const norm = (v) => (v === undefined ? null : typeof v === 'boolean' ? Number(v) : v);
const d1 = {
  prepare(sql) {
    const mk = (args) => ({
      bind: (...a) => mk(a.map(norm)),
      runSync() {
        const i = db.prepare(sql).run(...args);
        return { success: true, meta: { changes: Number(i.changes), last_row_id: Number(i.lastInsertRowid) } };
      },
      async first(col) {
        const row = db.prepare(sql).get(...args);
        if (row === undefined) return null;
        return col === undefined ? row : (row[col] ?? null);
      },
      async run() { return this.runSync(); },
      async all() { return { success: true, results: db.prepare(sql).all(...args) }; },
    });
    return mk([]);
  },
  async batch(list) {
    db.exec('BEGIN IMMEDIATE');
    try { const out = list.map((s) => s.runSync()); db.exec('COMMIT'); return out; } catch (e) { db.exec('ROLLBACK'); throw e; }
  },
};

function originAllowed(o) {
  if (PROD_ORIGINS.has(o)) return true;
  if (!LOCAL_QA) return false;
  try {
    const u = new URL(o);
    return (o === 'http://localhost:5190' || o === 'http://127.0.0.1:5190') && u.origin === o;
  } catch { return false; }
}

function send(res, status, obj, extra = {}) {
  const b = JSON.stringify(obj);
  res.writeHead(status, { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(b), 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', Vary: 'Origin', ...(status >= 400 ? { Connection: 'close' } : {}), ...extra });
  res.end(b);
}

const TOO_BIG = Symbol('too-big');
function readBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = []; let n = 0;
    req.on('data', (c) => {
      n += c.length;
      if (n > MAX_BODY) { req.pause(); reject(TOO_BIG); } else chunks.push(c);
    });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
    req.on('aborted', () => reject(new Error('aborted')));
  });
}

async function handle(req, res) {
  if (req.url === '/healthz') {
    if (req.method !== 'GET') return send(res, 405, { error: 'method', code: 'method' }, { Allow: 'GET' });
    db.prepare('SELECT 1 AS ok').get();
    return send(res, 200, { ok: true });
  }
  if (req.url !== '/api/room') return send(res, 404, { error: 'not_found', code: 'not_found' });
  const origin = req.headers.origin;
  if (typeof origin !== 'string' || !originAllowed(origin)) return send(res, 403, { error: 'origin', code: 'origin' });
  const method = req.method;
  if (method !== 'POST' && method !== 'OPTIONS') return send(res, 405, { error: 'method', code: 'method' }, { Allow: 'POST, OPTIONS' });
  let body;
  if (method === 'POST') {
    const tooBig = () => { req.resume(); res.on('finish', () => setTimeout(() => req.destroy(), 1000).unref()); // drain briefly so the client can read the 413 instead of a reset
      send(res, 413, { error: 'too_large', code: 'too_large' }); };
    if (Number(req.headers['content-length'] || 0) > MAX_BODY) return tooBig();
    try { body = await readBody(req); } catch (e) { if (e === TOO_BIG) return tooBig(); throw e; }
  }
  const h = new Headers();
  for (const k of ['origin', 'content-type', 'access-control-request-method', 'access-control-request-headers']) {
    if (typeof req.headers[k] === 'string') h.set(k, req.headers[k]);
  }
  const r = await roomApi(new Request('http://127.0.0.1/api/room', { method, headers: h, body }), d1);
  const out = {};
  for (const [k, v] of r.headers) if (!['access-control-allow-origin', 'content-length', 'connection', 'vary'].includes(k)) out[k] = v;
  const buf = Buffer.from(await r.arrayBuffer());
  res.writeHead(r.status, { ...out, 'Access-Control-Allow-Origin': origin, Vary: 'Origin', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'Content-Length': buf.length });
  res.end(buf);
}

// No request, body, token or header logging anywhere.
const server = http.createServer({ maxHeaderSize: 8192, requestTimeout: 10000, headersTimeout: 5000, keepAliveTimeout: 5000, connectionsCheckingInterval: 2000 }, (req, res) => {
  handle(req, res).catch(() => {
    if (!res.headersSent) send(res, 500, { error: 'server', code: 'server' }); else res.destroy();
  });
});
server.maxConnections = 64;
server.maxHeadersCount = 40;
server.maxRequestsPerSocket = 100;
server.timeout = 15000;
server.on('clientError', (_e, socket) => { socket.destroy(); });
server.on('error', (e) => fatal('listen failed: ' + (e.code || 'error')));
server.listen({ host: HOST, port: PORT, exclusive: true }, () => console.log('riverfall-rooms listening on ' + HOST + ':' + PORT + (LOCAL_QA ? ' (LOCAL QA ORIGINS ENABLED)' : '')));

let stopping = false;
function shutdown() {
  if (stopping) return; stopping = true;
  const done = () => { try { db.close(); } catch {} process.exit(0); };
  server.close(done);
  server.closeIdleConnections();
  setTimeout(() => { server.closeAllConnections(); done(); }, 5000).unref();
}
process.on('SIGTERM', shutdown);
process.on('SIGINT', shutdown);
