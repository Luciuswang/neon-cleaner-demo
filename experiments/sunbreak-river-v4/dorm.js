// dorm.js — 宿舍大厅外壳（房间创建/加入、邀请、选边、对局 iframe 桥接）
import { connectCloud } from './squads-cloud.js';

const PROD = 'https://youkongwa.com/riverfall/api/room';
const QA = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname) && new URLSearchParams(location.search).get('cloudqa') === '1';
const API = QA ? 'http://127.0.0.1:5197/api/room' : PROD;
const HASH_RE = /^#room=(rf4-h2-[0-9a-f]{32})(?:&t=([01]))?$/; // 不带 t 的旧链接仍可用
const KEY = 'rf4-cloud:', SIZE = 4, T = ['蓝队', '橙队'];
// ?perf=1：帧时间诊断开关，只把这个开关转给对局 iframe；邀请/分享链接（inviteUrl）不携带它，也不携带任何私有数据。
const PERF = new URLSearchParams(location.search).get('perf') === '1';
// ?art=ue1：可选的 UE5 美术试验（纯装饰）。只有这个白名单值会随邀请链接和对局 iframe 传递；默认原版地图不变。
let art = new URLSearchParams(location.search).get('art') === 'ue1' ? 'ue1' : '';
function perfState(s, sl) { // 父页与 iframe 同线程：把帧间的联机状态处理耗时（含 paint/feed）上报给子页的帧诊断
  const t = performance.now(); onState(s, sl);
  try { const f = el.arena.contentWindow.riverFramePerf; if (typeof f === 'function') f('net', performance.now() - t); } catch (e) {}
}
if (PERF) window.riverFramePerf = (c) => { try { const f = el.arena.contentWindow.riverFramePerf; return typeof f === 'function' && c !== 'net' ? f(c) : null; } catch (e) { return null; } };

const $ = (id) => document.getElementById(id);
const el = {};
for (const id of ['gate', 'hall', 'code', 'status', 'share0', 'share1', 'qr', 'copy', 'share', 'link', 'seats0', 'seats1', 'pick0', 'pick1', 'go', 'exit', 'mapstate', 'arena', 'lobby', 'alt', 'count', 'countn', 'countl', 'boot', 'fs', 'fsp', 'fsnote']) el[id] = $(id);
const artSel = $('art'), artLab = $('artlabel'); // 缓存错位时旧 HTML 可能没有这两个节点，全部按可空处理
const make = el.gate.querySelector('button'); el.countn.removeAttribute('aria-hidden'); el.count.setAttribute('role', 'status'); el.count.setAttribute('aria-live', 'polite'); el.count.setAttribute('aria-atomic', 'true');
const safe = (fn, ...a) => { try { return typeof fn === 'function' ? fn(...a) : undefined; } catch (e) { return undefined; } };
const hex = (n) => { const b = new Uint8Array(n); crypto.getRandomValues(b); return Array.from(b, (x) => x.toString(16).padStart(2, '0')).join(''); };
const ident = (room) => { try { const v = JSON.parse(sessionStorage.getItem(KEY + room) || 'null'); return v && /^[0-9a-f]{64}$/.test(v.token) && (v.role === 'host' || v.role === 'guest') ? v : null; } catch (e) { return null; } };
const humans = (s) => (s && Array.isArray(s.players) ? s.players : []).filter((p) => p && !p.ai && !p.bot && Number.isInteger(p.slot) && (p.team === 0 || p.team === 1));
const isLive = (s) => typeof s.phase === 'string' && s.phase !== 'lobby'; // lobby → warmup/live/result/finished

let session = null, room = '', wanted = null, snap = null, slot = -1, lastLobby = null, live = false;
let tab = 0, net = '', endMsg = '', ended = false, busy = false, gen = 0, dup = false;
let child = null, nonce = '', sentLobby = false, revealed = false, mapT = 0, slowT = 0, mapMsg = '', mapSlow = false;
let countKey = '', bootT = 0, bootAt = 0, bootSec = -1, bootText = '';
let unlock = null, key = '', qrKey = '', saidText = null, tip = '', starting = false, settled = false, roster = '', alt = null, unloading = false;

function say(t) { t = String(t || ''); if (t !== saidText) { saidText = t; el.status.textContent = t; } }
function stage(on) { document.body.classList.toggle('playing', on); el.arena.inert = !on; fsSync(); } // 尺寸由 CSS 固定；隐藏时 visibility:hidden 且 inert
function keep() { if (room) history.replaceState(null, '', location.pathname + location.search + '#room=' + room + (wanted == null ? '' : '&t=' + wanted)); }
function reveal() { if (revealed) return; revealed = true; el.hall.hidden = true; stage(true); safe(() => el.arena.focus()); }
function conceal() { revealed = false; stage(false); }

// ---------- 全屏（顶层外壳；只在用户手势内请求，如实反馈结果，不承诺去掉浏览器不支持隐藏的原生界面） ----------
const fsRoot = document.documentElement;
const fsReq = fsRoot.requestFullscreen || fsRoot.webkitRequestFullscreen || null;
const fsExit = document.exitFullscreen || document.webkitExitFullscreen || null;
const FS_EV = ['fullscreenchange', 'webkitfullscreenchange', 'fullscreenerror', 'webkitfullscreenerror'];
const fsOn = () => !!(document.fullscreenElement || document.webkitFullscreenElement);
const fsApp = () => navigator.standalone === true || safe(() => matchMedia('(display-mode: standalone), (display-mode: fullscreen)').matches) === true;
const fsIOS = /iPhone|iPod|iPad/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
let fsInner = false, fsT = 0, fsBusy = false;
function fsNote(t) { clearTimeout(fsT); el.fsnote.textContent = t || ''; if (t) fsT = setTimeout(() => { el.fsnote.textContent = ''; }, 9000); }
function fsSync() { // 按钮状态只反映真实全屏状态；子页自带按钮（claim 或 [data-rf-fullscreen]）时隐藏对局中的父页按钮，避免重复
  const on = fsOn(), none = !fsReq && fsApp(), playing = document.body.classList.contains('playing');
  const inner = fsInner || (playing && !!safe(() => el.arena.contentDocument.querySelector('[data-rf-fullscreen]')));
  const lab = on ? '退出全屏' : '全屏';
  el.fs.textContent = lab; el.fs.setAttribute('aria-pressed', String(on)); el.fs.hidden = none;
  el.fsp.setAttribute('aria-label', lab); el.fsp.title = lab; el.fsp.setAttribute('aria-pressed', String(on)); el.fsp.hidden = !playing || inner || none;
}
async function fsGo(want) { // 首个 await 之前同步发起原生请求，保证处在点击手势内
  const on = fsOn(); want = want == null ? !on : !!want;
  if (want === on) { fsSync(); return { ok: true, active: on }; }
  if (fsBusy) return { ok: false, active: on, reason: 'busy' };
  if (want && !fsReq) {
    const app = fsApp();
    fsNote(app ? '已在主屏幕 Web App 中运行，无需再全屏。' : fsIOS ? 'iPhone 浏览器不支持网页全屏。请在 Safari 点“分享”→“添加到主屏幕”，再从主屏幕以 Web App 打开（建议入房前添加）。' : '此浏览器不支持网页全屏。');
    return { ok: false, active: false, reason: app ? 'standalone' : 'unsupported' };
  }
  if (!want && !fsExit) { fsNote('请按 Esc 或使用浏览器手势退出全屏。'); return { ok: false, active: on, reason: 'unsupported' }; }
  const ua = navigator.userActivation;
  if (want && ua && !ua.isActive) { fsNote('请直接点击全屏按钮来进入全屏。'); return { ok: false, active: false, reason: 'gesture' }; }
  fsBusy = true;
  try {
    await (want ? fsReq.call(fsRoot, { navigationUI: 'hide' }) : fsExit.call(document));
    if (fsOn() !== want) await new Promise((res) => { // 旧 WebKit 不返回 Promise：等状态/错误事件，最多 1.2 秒
      const done = () => { clearTimeout(t); for (const ev of FS_EV) document.removeEventListener(ev, done); res(); };
      const t = setTimeout(done, 1200);
      for (const ev of FS_EV) document.addEventListener(ev, done);
    });
    const now = fsOn();
    if (now !== want) { fsNote(want ? '浏览器没有进入全屏，请再点一次重试。' : '未能退出全屏，请按 Esc 或再点一次。'); return { ok: false, active: now, reason: 'no-change' }; }
    return { ok: true, active: now };
  } catch (e) {
    const why = (e && (e.name || e.message)) || '未知错误';
    fsNote((want ? '全屏请求被浏览器拒绝' : '退出全屏失败') + '（' + why + '），请再点一次重试。');
    return { ok: false, active: fsOn(), reason: String(why) };
  } finally { fsBusy = false; fsSync(); }
}
for (const ev of ['fullscreenchange', 'webkitfullscreenchange']) document.addEventListener(ev, () => {
  const on = fsOn(); fsSync();
  fsNote(on ? (safe(() => matchMedia('(pointer: coarse)').matches) ? '已进入全屏，再点一次按钮可退出。' : '已进入全屏，按 Esc 或再点一次按钮可退出。') : '已退出全屏。');
});
for (const ev of ['fullscreenerror', 'webkitfullscreenerror']) document.addEventListener(ev, () => { fsSync(); fsNote('全屏请求未被浏览器允许，请再点一次重试。'); });
safe(() => matchMedia('(display-mode: standalone)').addEventListener('change', fsSync));
el.fs.addEventListener('click', () => { fsGo(); });
el.fsp.addEventListener('click', () => { fsGo().then(() => { if (document.body.classList.contains('playing')) safe(() => el.arena.focus()); }); });
// 同源子页可在自己的按钮 click 处理函数里同步调用 parent.rfDormFullscreen()（true 进入 / false 退出 / 省略为切换），
// 返回 Promise<{ ok, active, reason? }>；不走 postMessage，也不涉及房间身份/凭据。子页自带按钮时调用 .claim() 或给按钮加 data-rf-fullscreen。
window.rfDormFullscreen = Object.assign((want) => fsGo(want === true || want === false ? want : undefined), {
  state: () => ({ supported: !!fsReq, active: fsOn(), standalone: fsApp() }),
  claim: () => { fsInner = true; fsSync(); },
});

// ---------- 同浏览器同房间的标签页互斥 ----------
function free() { if (unlock) { unlock(); unlock = null; } }
async function lock(r) {
  if (!navigator.locks || unlock) return true;
  const name = 'rf4-dorm:' + r; // 按房间命名：匿名新标签页也拿不到第二把锁
  return new Promise((res) => {
    navigator.locks.request(name, { ifAvailable: true }, (l) => {
      if (!l) { res(false); return undefined; }
      res(true);
      return new Promise((r2) => { unlock = r2; });
    }).catch(() => res(true));
  });
}

// ---------- 渲染（按 key 缓存，房主约 30fps 回调也不会重复写 DOM） ----------
function clock() { // 回合倒计时只读快照（不本地递减）；文本变化才写 DOM，不触发二维码/名单重绘
  const on = !!session && !ended && !net && live && !revealed && !!snap;
  const me = on ? humans(snap).find((p) => p.slot === slot) : null, seated = !!me && (wanted == null || me.team === wanted);
  const warm = on && snap.phase === 'warmup', n = warm ? Math.max(0, Math.ceil(+snap.seconds || 0)) : -1;
  const lab = !on || snap.phase === 'finished' ? '' : warm ? (snap.round > 0 ? '第 ' + (snap.round | 0) + ' 回合' : '回合') + '即将开始' + (seated ? ' · 正在加入' : '') : seated ? '对局已开始 · 正在加入…' : '';
  const k = n + '|' + lab;
  if (k === countKey) return;
  countKey = k;
  el.count.hidden = !lab; el.countn.hidden = n < 0; el.countn.textContent = n < 0 ? '' : String(n); el.countl.textContent = lab;
}
function stopBoot() { clearInterval(bootT); bootT = 0; bootAt = 0; bootSec = -1; if (bootText) { bootText = ''; el.boot.textContent = ''; } }
function boot() { // 战场加载进度：子页 bootLabel + 单调用时，直到 attach
  if (!session || child || !bootAt) { stopBoot(); return; }
  bootSec = Math.max(bootSec, Math.floor((performance.now() - bootAt) / 1000));
  const lab = safe(() => { const d = el.arena.contentDocument; if (!d || !nonce || new URLSearchParams(d.location.search).get('dormBridge') !== nonce) return ''; const n = d.getElementById('bootLabel'), v = n ? n.textContent : ''; return typeof v === 'string' ? v.trim().slice(0, 60) : ''; }) || '';
  const t = (lab ? lab + ' · ' : '') + '已用时 ' + bootSec + ' 秒';
  if (t !== bootText) { bootText = t; el.boot.textContent = t; }
}
function inviteUrl(team) { const q = [QA ? 'cloudqa=1' : '', art ? 'art=ue1' : ''].filter(Boolean).join('&'); return location.origin + location.pathname + (q ? '?' + q : '') + '#room=' + room + '&t=' + team; }
function paint() {
  if (!room) return;
  clock();
  const hs = humans(snap), me = hs.find((p) => p.slot === slot), mt = me ? me.team : null;
  const wrong = wanted != null && !!me && mt !== wanted;
  const k = [hs.map((p) => p.slot + ':' + p.team), slot, wanted, live, tab, net, endMsg, ended, child ? 1 : 0, mapMsg, tip, session ? 1 : 0, starting, snap && snap.phase === 'warmup' ? 1 : 0].join('|');
  if (k === key) return;
  key = k;
  el.lobby.hidden = !session; // 未通过入场验证或已结束时不展示邀请/二维码
  if (!session) { qrKey = ''; el.qr.textContent = ''; el.link.value = ''; }
  const cnt = [0, 1].map((t) => hs.filter((p) => p.team === t));
  for (const t of [0, 1]) {
    const n = cnt[t].length;
    el['seats' + t].textContent = T[t] + ' ' + n + '/' + SIZE + '：' + (cnt[t].map((p) => '玩家 ' + (p.slot + 1) + (p.slot === slot ? '（你）' : '')).join('、') || '暂无玩家') + (live ? '' : ' · 预计 AI ' + Math.max(0, SIZE - n));
    const b = el['pick' + t], mine = mt === t, full = n >= SIZE && !mine;
    b.hidden = !session || (live && !(wrong && mine));
    b.disabled = live ? false : (mine && !wrong) || full;
    b.textContent = live ? '确认以' + T[t] + '参战' : mine ? '已在' + T[t] : full ? T[t] + '已满' : '加入' + T[t];
  }
  const host = !!session && session.role === 'host';
  el.go.hidden = !host || live;
  el.go.disabled = starting || !child || hs.length < 2;
  el.go.textContent = starting ? '正在开始…' : !child ? '战场加载中，稍候可开始' : hs.length < 2 ? '至少 2 名玩家才能开始' : hs.length >= SIZE * 2 ? '开始对局（8 人已满）' : '现在开始（' + hs.length + ' 人 + ' + (SIZE * 2 - hs.length) + ' AI）';
  const base = mt == null ? (wanted == null ? 0 : wanted) : mt;
  el.share0.textContent = '喊室友当队友 · ' + T[base]; el.share1.textContent = '约隔壁来对战 · ' + T[1 - base];
  el.share0.style.borderBottomColor = base ? 'var(--orange)' : 'var(--blue)'; el.share1.style.borderBottomColor = base ? 'var(--blue)' : 'var(--orange)';
  el.share0.setAttribute('aria-selected', String(tab === 0)); el.share1.setAttribute('aria-selected', String(tab === 1));
  const url = inviteUrl(tab ? 1 - base : base);
  if (session && url !== qrKey) {
    qrKey = url; el.link.value = url;
    try { const q = window.qrcode(0, 'M'); q.addData(url); q.make(); el.qr.innerHTML = q.createSvgTag({ cellSize: 4, margin: 16, scalable: true }); } catch (e) { el.qr.textContent = '二维码生成失败，请使用下方链接'; }
  }
  el.mapstate.textContent = mapMsg;
  let side = ''; const begun = snap && snap.phase === 'warmup' ? '回合即将开始' : '对局已开始';
  if (wrong) side = live ? begun + '，但你被分在' + T[mt] + '，而不是所选的' + T[wanted] + '。请点击“确认以' + T[mt] + '参战”，或离开房间。' : cnt[wanted].length >= SIZE ? T[wanted] + '已满，你目前在' + T[mt] + '。不会自动换边，请自行选择队伍或离开。' : '正在加入' + T[wanted] + '…';
  else if (!live) side = host ? '把二维码或链接发给好友；人到齐后点击开始，空位由 AI 补齐。' : me ? '已加入' + T[mt] + '，等待房主开始。' : '已进入房间，正在分配座位…';
  else if (!child) side = begun + '，正在加入：战场加载完成后自动进入。';
  say(endMsg || net || tip || side);
  if (session && !mapT && !el.hall.hidden) mapT = setTimeout(startMap, 400); // 邀请可见后才加载地图，且只排一次
}

// ---------- 对局 iframe 与父页桥 ----------
function startMap() {
  if (!session || child) return;
  fsInner = false; nonce = hex(16); mapSlow = false; mapMsg = '正在加载战场…';
  stopBoot(); bootAt = performance.now(); bootT = setInterval(boot, 500); boot();
  el.arena.src = './?mode=squads&dormBridge=' + nonce + (QA ? '&cloudqa=1' : '') + (PERF ? '&perf=1' : '') + (art ? '&art=ue1' : '');
  clearTimeout(slowT);
  slowT = setTimeout(() => { if (session && !child) { mapSlow = true; mapMsg = '战场加载较慢（设备性能或网络受限）。可继续在此等待，或点击这里重新加载。'; paint(); } }, 20000);
  paint();
}
el.arena.addEventListener('error', () => { if (session && !child) { mapSlow = true; mapMsg = '战场加载失败，点击这里重试；房间仍然保留。'; paint(); } });
el.arena.addEventListener('load', () => { // 子页自行重载：回到大厅并重新桥接，不让父页停在隐藏状态
  if (!child || safe(() => el.arena.contentDocument) === child.doc) return;
  child = null; sentLobby = false; conceal(); el.hall.hidden = false; key = '';
  if (session) startMap(); else paint();
});
el.mapstate.addEventListener('click', () => { if (mapSlow && session && !child) startMap(); });

function feed() {
  if (!child || !snap) return;
  if (!live) { sentLobby = true; safe(child.onState, snap, slot); return; }
  const me = humans(snap).find((p) => p.slot === slot);
  if (!me || (wanted != null && me.team !== wanted)) return; // 座位未知或站错边时不进入对局
  if (!sentLobby) { sentLobby = true; if (lastLobby) safe(child.onState, lastLobby, slot); } // 先给一帧大厅快照触发 HUD
  safe(child.onState, snap, slot);
  reveal();
}
function choose(t) {
  if (!session || (t !== 0 && t !== 1)) return -1;
  tip = '';
  const me = humans(snap).find((p) => p.slot === slot);
  if (live) {
    if (!me || me.team !== t) { tip = '对局已开始，无法换队。'; paint(); return -1; }
    wanted = t; paint(); feed(); return slot;
  }
  const prev = wanted; wanted = t;
  const r = session.chooseTeam(t);
  if (session.role === 'host' && r < 0) { wanted = prev; tip = T[t] + '已满，请选择另一队。'; }
  keep();
  paint();
  return r;
}
async function start() {
  if (!session || typeof session.start !== 'function' || starting || live || !child || humans(snap).length < 2) return false;
  const s = session; let ok; starting = true; tip = ''; paint();
  try { ok = await s.start(); } catch (e) { ok = false; }
  if (session === s && ok === false) { starting = false; tip = '开始失败，请重试。'; paint(); } // 已受理则保持禁用，直到快照离开 lobby
  return ok !== false;
}
window.rfDormAttach = (w, n, cb) => {
  let ok = false;
  try { ok = !!session && !child && !!nonce && typeof n === 'string' && n === nonce && w === el.arena.contentWindow && w.location.origin === location.origin && new URLSearchParams(w.location.search).get('dormBridge') === nonce; } catch (e) { ok = false; }
  if (!ok) return null;
  nonce = ''; clearTimeout(slowT); stopBoot(); mapMsg = '战场已就绪'; mapSlow = false; sentLobby = false;
  const c = child = { doc: w.document, onState: cb && cb.onState, onStatus: cb && cb.onStatus, onEnd: cb && cb.onEnd };
  setTimeout(() => { if (child !== c) return; if (net) safe(c.onStatus, net); feed(); paint(); }, 0); // 最新状态在 attach 之后的首个任务送达
  const s = session, mine = () => session === s;
  return { // 不含任何凭据
    room: s.room, role: s.role,
    get jumpSupported() { return s.role === 'host' || s.jumpSupported === true; },
    get id() { return mine() ? s.id : -1; },
    chooseTeam: (t) => (mine() ? choose(t) : -1),
    send: (i) => { if (mine() && revealed) s.send(i); },
    ...(s.role === 'host' ? { start: () => (mine() ? start() : Promise.resolve(false)) } : {}),
    close: () => { if (mine() && child === c && !unloading && !/unload|pagehide/.test(safe(() => w.event && w.event.type) || '')) leave('已离开对局'); }, // 刷新/卸载触发的 close 不算离开
  };
};

// ---------- 会话回调（连接完成前也可能被调用，不依赖 session） ----------
function onState(s, sl) {
  if (!s || typeof s !== 'object') return;
  snap = s; slot = sl; live = isLive(s);
  if (!live) lastLobby = s;
  const hs = humans(s), me = hs.find((p) => p.slot === sl), rk = hs.map((p) => p.slot + ':' + p.team).join();
  if (rk !== roster) { roster = rk; tip = ''; }
  if (me && wanted == null) { wanted = me.team; keep(); }
  if (me && me.team === wanted) settled = true;
  else if (me && !live && hs.filter((p) => p.team === wanted).length >= SIZE) {
    const t = wanted, r = room, v = session || ident(r);
    if (settled || (v && v.role === 'host')) { wanted = me.team; keep(); tip = T[t] + '已满，你仍在' + T[me.team] + '。'; }
    else { // 想去的队已满：绝不代为分边，立即退出并给出明确选择
      leave(T[t] + '已满。不会把你自动分到另一队，已退出该房间；如愿意可点击下方按钮改为加入' + T[1 - t] + '。');
      alt = { r, t: 1 - t }; el.alt.textContent = '改为加入' + T[1 - t]; el.alt.hidden = false;
      return;
    }
  }
  paint(); feed();
}
function onStatus(m) {
  net = String(m || ''); if (net) tip = '';
  if (child) safe(child.onStatus, net);
  if (room) paint(); else say(net);
}
function onEnd(m) {
  const was = live, c = child;
  session = null; ended = true; starting = false; tip = ''; stopBoot();
  if (c) safe(c.onEnd, m);
  endMsg = (m || '连接已结束') + (!was && ident(room) ? '。刷新页面可尝试重新进入房间，' : '。') + '点击“完成”返回大厅入口';
  conceal(); el.hall.hidden = false; el.exit.textContent = '完成';
  paint();
}

// ---------- 连接 / 离开 ----------
async function connect(action, r) {
  if (busy || session) return; // 防止重复创建/加入
  busy = true; make.disabled = true; ended = false; endMsg = ''; dup = false; alt = null; el.alt.hidden = true;
  const g = ++gen;
  if (action !== 'create') { room = r; el.gate.hidden = true; el.hall.hidden = false; el.code.textContent = r.slice(-6).toUpperCase(); }
  say(action === 'create' ? '正在创建房间…' : '正在进入房间…');
  try {
    if (action !== 'create') { // 加入/恢复前先持锁，同浏览器第二个标签页不会多占座位，也不会动到另一标签页的房间
      const ok = await lock(r);
      if (g !== gen) { free(); return; }
      if (!ok) { dup = true; throw new Error('这个房间已在本浏览器的另一个标签页中打开，请回到那个标签页继续'); }
    }
    const cb = (f) => (...a) => { if (g === gen) f(...a); }; // 旧连接的回调不得改动下一个房间
    const s = await connectCloud({ action, room: r, url: API, onState: cb(PERF ? perfState : onState), onStatus: cb(onStatus), onEnd: cb(onEnd) });
    if (g !== gen) { s.close(); return; } // 连接途中已主动离开
    if (ended) return;
    session = s; room = s.room;
    if (action === 'create' && !(await lock(room))) { session = null; s.close(); throw new Error('无法锁定新房间'); }
    if (g !== gen) return;
    keep();
    el.gate.hidden = true; el.hall.hidden = false; el.exit.textContent = '离开';
    el.code.textContent = room.slice(-6).toUpperCase();
    if (wanted != null) session.chooseTeam(wanted);
    key = ''; paint();
  } catch (e) {
    if (g !== gen) return;
    const msg = (e && e.message) || '连接失败'; tip = ''; free();
    if (action === 'create') { room = ''; say(msg + '。请检查网络后再试一次'); }
    else { ended = true; endMsg = dup ? msg : msg + '。可刷新页面重试，或点击“返回”'; el.exit.textContent = '返回'; key = ''; paint(); }
  } finally { busy = false; make.disabled = false; }
}
function leave(msg) { // 仅在用户明确离开时调用；刷新/关闭页面不会走到这里，身份得以保留
  gen++;
  const s = session; session = null;
  if (s) s.close();
  if (room) { try { sessionStorage.removeItem(KEY + room); } catch (e) {} }
  if (unlock) { unlock(); unlock = null; }
  clearTimeout(mapT); clearTimeout(slowT); mapT = 0; slowT = 0; stopBoot(); countKey = ''; el.count.hidden = true;
  if (el.arena.getAttribute('src')) el.arena.src = 'about:blank';
  room = ''; wanted = null; snap = null; slot = -1; lastLobby = null; live = false; tab = 0; net = ''; endMsg = ''; ended = false; dup = false;
  child = null; nonce = ''; sentLobby = false; mapMsg = ''; mapSlow = false; key = ''; qrKey = ''; tip = ''; starting = false; settled = false; roster = ''; alt = null; el.alt.hidden = true;
  conceal(); el.hall.hidden = true; el.gate.hidden = false; el.exit.textContent = '离开';
  el.qr.textContent = ''; el.link.value = ''; el.code.textContent = ''; el.mapstate.textContent = '';
  history.replaceState(null, '', location.pathname + location.search);
  say(typeof msg === 'string' ? msg : '已离开房间，可以创建新房间');
}

// ---------- 分享 ----------
async function copyLink() {
  const url = el.link.value;
  if (!url) return;
  try { await navigator.clipboard.writeText(url); tip = '邀请链接已复制'; } catch (e) {
    let ok = false;
    try { el.link.focus(); el.link.select(); ok = document.execCommand('copy'); } catch (e2) { ok = false; }
    tip = ok ? '邀请链接已复制' : '无法自动复制，请长按或选中下方链接手动复制';
  }
  paint();
}
async function shareLink() {
  const url = el.link.value;
  if (!url) return;
  if (!navigator.share) { copyLink(); return; }
  try { await navigator.share({ title: '4v4 好友房', text: '来和我打一局，点开链接直接入队', url }); } catch (e) { if (!e || e.name !== 'AbortError') copyLink(); }
}

// ---------- 事件 ----------
make.addEventListener('click', () => connect('create', ''));
function artSync() { if (artSel) artSel.value = art; if (artLab) { artLab.textContent = '美术：' + (art ? 'UE5 美术试验（桥头样段，加载失败则保留原版）' : '原版'); artLab.hidden = false; } }
if (artSel) artSel.addEventListener('change', () => {
  if (busy || session || room) { artSel.value = art; return; } // 只能在开房前选择
  art = artSel.value === 'ue1' ? 'ue1' : '';
  const q = new URLSearchParams(location.search); if (art) q.set('art', 'ue1'); else q.delete('art');
  const s = q.toString(); history.replaceState(null, '', location.pathname + (s ? '?' + s : '') + location.hash);
  artSync();
});
artSync();
el.go.addEventListener('click', start);
el.alt.addEventListener('click', () => { const a = alt; if (!a || busy || session) return; wanted = a.t; room = a.r; keep(); connect('join', a.r); });
for (const ev of ['beforeunload', 'pagehide']) window.addEventListener(ev, () => { unloading = true; });
window.addEventListener('pageshow', () => { unloading = false; });
el.exit.addEventListener('click', () => leave());
el.pick0.addEventListener('click', () => choose(0));
el.pick1.addEventListener('click', () => choose(1));
el.share0.addEventListener('click', () => { tab = 0; paint(); });
el.share1.addEventListener('click', () => { tab = 1; paint(); });
el.copy.addEventListener('click', copyLink);
el.share.addEventListener('click', shareLink);
el.link.addEventListener('focus', () => safe(() => el.link.select()));
window.addEventListener('hashchange', () => { const m = HASH_RE.exec(location.hash); if (m && m[1] !== room && !session && !busy) location.reload(); });

// ---------- 启动 ----------
stage(false);
el.hall.hidden = true; el.gate.hidden = false;
{
  const m = HASH_RE.exec(location.hash);
  if (m) { wanted = m[2] == null ? null : +m[2]; connect(ident(m[1]) ? 'restore' : 'join', m[1]); }
  else say(location.hash.length > 1 ? '邀请链接无效，请向好友索取新的链接，或创建新房间' : '创建房间后即可邀请好友加入');
}
