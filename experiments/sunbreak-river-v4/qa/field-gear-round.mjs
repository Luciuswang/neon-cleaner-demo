// qa/field-gear-round.mjs - field gear round QA (vest pouch drop -> 25 shield).
// Public sim API only: join/input/step/snapshot/start. No sim edits, no state pokes, no cheats.
// Helpers (IN, P, full, until, aim, fireAt, walk, hit) are sliced from qa/squads-rules.mjs:
// only the const/function definitions from `const DT` through hit(), so that file's main test
// body never runs here.
// Isolated node-only fixtures: none. Every check below goes through the public sim cycle.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createMatch } from '../squads-sim.js';

// Expectations mirrored from the sim header (not imported: the sim does not export them).
const SHIELD = 25, PICKUP_R = 1.6, FULL = 100, HIT = 25;
const r3 = (v) => Math.round(v * 1000) / 1000;

function loadHelpers() {
  const src = readFileSync(new URL('./squads-rules.mjs', import.meta.url), 'utf8');
  const a = src.indexOf('const DT = 1 / 60;'), b = src.indexOf('\ntry {');
  assert.ok(a >= 0 && b > a, 'helper slice markers not found in squads-rules.mjs');
  const body = src.slice(a, b);
  assert.ok(!/^\s*import\s/m.test(body) && body.includes('function hit('), 'unexpected helper slice');
  const make = new Function('assert', 'createMatch',
    `'use strict';\n${body}\nreturn { DT, IN, P, full, until, aim, fireAt, walk, hit };`);
  return make(assert, createMatch);
}

function scenario(H, r) {
  const { DT, IN, P, full, until, aim, fireAt, walk, hit } = H;
  const dist = (p, q) => Math.hypot(p.x - q.x, p.z - q.z);
  const idle = (m, n) => { for (let i = 0; i < n; i++) m.step(DT); };
  const live = (m) => m.snapshot().phase === 'live';
  const clean = (s, label) => {
    assert.deepEqual(s.drops, [], `${label}: no drops expected`);
    assert.ok(s.players.every((p) => p.shield === 0), `${label}: no shields expected`);
  };
  const onlyShield = (s, slot, label) => {
    for (const p of s.players) assert.equal(p.shield, p.slot === slot ? SHIELD : 0, `${label}: slot ${p.slot} shield`);
  };
  // Hold the trigger with legal inputs until `done(target)` or timeout; releases the trigger.
  const fireUntil = (m, a, b, sec, done) => {
    let last = {}, ok = false;
    for (let t = 0; t < sec; t += DT) {
      const s = m.snapshot();
      if (s.phase !== 'live') break;
      last = aim(s.players[a], s.players[b]);
      m.input(a, IN({ ...last, fire: true }));
      m.step(DT);
      if (done(P(m, b))) { ok = true; break; }
    }
    m.input(a, IN(last));
    return ok;
  };
  const kill = (m, a, b) => {
    for (let i = 0; i < 15 && P(m, b).hp > 0 && live(m); i++) fireAt(m, a, b, 1);
    return P(m, b).hp === 0;
  };

  // ---- fresh match: no gear anywhere ----
  clean(createMatch().snapshot(), 'fresh match');
  r.freshClean = true;

  // ---- new game through the lobby: start() begins with no gear ----
  const w = createMatch({ waiting: true });
  assert.ok(w.join() >= 0 && w.join() >= 0);
  assert.equal(w.start(), true);
  clean(w.snapshot(), 'lobby start warmup');
  assert.ok(until(w, 'live'));
  clean(w.snapshot(), 'lobby start live');
  r.lobbyStartClean = true;

  // ---- round 1: eight humans, so nothing moves or fires unless this test sends input ----
  const { m, slots } = full();
  const A = slots[0], B = slots[1], C = slots[3];
  let s = m.snapshot();
  assert.ok(s.players.every((p) => !p.bot));
  const teamA = s.players[A].team, teamB = s.players[B].team;
  assert.notEqual(teamA, teamB);
  assert.equal(s.players[C].team, teamB, 'C must be a teammate of the victim');
  assert.notEqual(C, B);
  clean(s, 'round 1 warmup');
  assert.ok(until(m, 'live'));
  clean(m.snapshot(), 'round 1 live start');

  // Legal walk of A and B to the shared strip, one non-lethal hit: no drop for a wound.
  const how = hit(m, A, B);
  assert.ok(how, 'no legal line of fire found from A to B');
  s = m.snapshot();
  assert.equal(s.players[B].hp, FULL - HIT);
  clean(s, 'after non-lethal hit');
  r.firstHit = how;

  // Eliminate B from beyond the auto-pick radius.
  const gap = dist(s.players[A], s.players[B]);
  assert.ok(gap > PICKUP_R + 0.25, `A must stand beyond the pickup radius before the kill (gap ${r3(gap)})`);
  assert.ok(kill(m, A, B), 'B should be eliminated');
  s = m.snapshot();
  assert.equal(s.phase, 'live');
  assert.equal(s.players[A].kills, 1);
  assert.equal(s.drops.length, 1, 'exactly one drop for one elimination');
  const d = s.drops[0], dead = s.players[B];
  assert.equal(d.team, teamB, 'drop remembers the previous owner team');
  assert.deepEqual([d.x, d.y, d.z], [dead.x, dead.y, dead.z], 'drop lies on the victim');
  assert.ok(dist(s.players[A], d) > PICKUP_R, 'killer is still outside the radius');
  assert.ok(s.players.every((p) => p.shield === 0), 'nobody is shielded by a distant drop');
  r.killDist = r3(dist(s.players[A], d));

  // No distant pickup while everyone stands still.
  idle(m, 30);
  s = m.snapshot();
  assert.deepEqual(s.drops, [d], 'drop must stay put with nobody in range');
  assert.ok(s.players.every((p) => p.shield === 0));
  r.noDistantPickup = true;

  // Victim's teammate C walks onto the drop with legal inputs: same team may not collect it.
  const c0 = P(m, C);
  const lane = walk(m, C, 24, -30, 3)
    || (walk(m, C, 24, -29, 3) && walk(m, C, 24, -30, 3))
    || (walk(m, C, c0.x, -30, 3) && walk(m, C, 24, -30, 4));
  assert.ok(lane, 'C could not reach the z=-30 lane from spawn');
  assert.ok(walk(m, C, 11, -30, 20), 'C did not reach (11,-30)');
  assert.ok(walk(m, C, 11, 24, 25), 'C did not reach (11,24)');
  assert.ok(walk(m, C, d.x, d.z, 3), 'C did not reach the drop');
  assert.ok(dist(P(m, C), d) < PICKUP_R, 'C stands inside the pickup radius');
  idle(m, 30);
  s = m.snapshot();
  assert.equal(s.phase, 'live');
  assert.deepEqual(s.drops, [d], 'previous owner team must not collect the drop');
  assert.ok(s.players.every((p) => p.shield === 0));
  r.sameTeamDenied = true;
  assert.ok(walk(m, C, 11, 19, 6), 'C did not step back along the x=11 lane');
  s = m.snapshot();
  assert.deepEqual(s.drops, [d]);
  assert.ok(dist(s.players[A], d) > PICKUP_R && s.players[A].shield === 0);

  // Winner walks to the drop one legal tick at a time; pickup happens on crossing the radius.
  let pickAt = null;
  for (let i = 0; i < 900 && live(m); i++) {
    walk(m, A, d.x, d.z, DT);
    const a = P(m, A);
    if (a.shield > 0) { pickAt = dist(a, d); break; }
  }
  assert.ok(pickAt !== null, 'A never collected the drop');
  assert.ok(pickAt <= PICKUP_R + 0.01, `pickup happened outside the radius (${r3(pickAt)})`);
  assert.ok(pickAt > PICKUP_R - 0.1, `pickup should trigger on crossing the radius (${r3(pickAt)})`);
  s = m.snapshot();
  assert.equal(s.players[A].shield, SHIELD);
  assert.equal(s.players[A].hp, FULL);
  assert.deepEqual(s.drops, [], 'drop is consumed once');
  onlyShield(s, A, 'after pickup');
  r.pickupDist = r3(pickAt);

  // No duplicate: standing on the spot grants nothing more and no drop reappears.
  walk(m, A, d.x, d.z, 3);
  idle(m, 30);
  s = m.snapshot();
  assert.equal(s.phase, 'live');
  assert.deepEqual(s.drops, []);
  onlyShield(s, A, 'no duplicate');
  r.shield = SHIELD;
  r.noDuplicate = true;

  // Another opposing player (C) shoots A: first hit is absorbed by the shield, hp untouched.
  const shots0 = P(m, C).shots;
  const worn = (p) => p.shield < SHIELD || p.hp < FULL;
  let absorbed = fireUntil(m, C, A, 1, worn);
  for (const z of [21, 22.5]) {
    if (absorbed || !live(m)) break;
    walk(m, C, 11, z, 3);
    absorbed = fireUntil(m, C, A, 0.8, worn);
  }
  assert.ok(absorbed, 'C found no legal line of fire to A');
  s = m.snapshot();
  assert.ok(s.players[C].shots > shots0);
  assert.deepEqual([s.players[A].shield, s.players[A].hp], [0, FULL], 'shield absorbs the whole first hit');
  idle(m, 24);
  s = m.snapshot();
  assert.deepEqual([s.players[A].shield, s.players[A].hp], [0, FULL], 'trigger released: nothing else lands');
  assert.ok(fireAt(m, C, A, 1.5), 'second hit should reach hp');
  s = m.snapshot();
  assert.deepEqual([s.players[A].shield, s.players[A].hp], [0, FULL - HIT], 'second hit costs hp, shield is spent');
  assert.deepEqual(s.drops, []);
  r.absorb = { shield: [SHIELD, 0, 0], hp: [FULL, FULL, FULL - HIT] };

  // A eliminates C and re-arms from C's pouch, so a shield is worn when the round ends.
  assert.ok(kill(m, A, C), 'C should be eliminated');
  const cDead = P(m, C);
  for (let i = 0; i < 900 && live(m) && P(m, A).shield === 0; i++) walk(m, A, cDead.x, cDead.z, DT);
  s = m.snapshot();
  assert.equal(s.phase, 'live', 'round 1 ran out of time before the second pickup');
  assert.equal(s.players[A].kills, 2);
  assert.deepEqual(s.drops, [], 'second drop consumed once');
  onlyShield(s, A, 'second pickup');
  assert.equal(s.players[A].hp, FULL - HIT, 'shield pickup does not heal');

  // ---- result phase clears the worn shield ----
  let lastLive = null;
  for (let i = 0; i < 6000; i++) {
    s = m.snapshot();
    if (s.phase !== 'live') break;
    lastLive = s;
    m.step(DT);
  }
  assert.equal(s.phase, 'result');
  assert.equal(lastLive.players[A].shield, SHIELD, 'shield was worn until the final live tick');
  assert.equal(s.winner, teamA);
  clean(s, 'round 1 result');
  idle(m, 30);
  clean(m.snapshot(), 'round 1 result (later)');
  r.resultCleared = true;

  // ---- round 2: reset restores a gear-free round ----
  assert.ok(until(m, 'warmup'));
  s = m.snapshot();
  assert.equal(s.round, 2);
  assert.ok(s.players.every((p) => p.hp === FULL));
  clean(s, 'round 2 warmup');
  assert.ok(until(m, 'live'));
  clean(m.snapshot(), 'round 2 live start');
  r.newRoundClean = true;

  // Leave one drop uncollected for the whole round, then prove the reset removes it.
  assert.ok(hit(m, A, B), 'round 2: no hit');
  s = m.snapshot();
  assert.ok(dist(s.players[A], s.players[B]) > PICKUP_R + 0.25, 'round 2: A must stay beyond the radius');
  assert.ok(kill(m, A, B), 'round 2: B should be eliminated');
  s = m.snapshot();
  assert.equal(s.drops.length, 1, 'round 2: single drop');
  const d3 = s.drops[0];
  assert.ok(d3.id > d.id, 'drop ids are never reused');
  for (let i = 0; i < 6000; i++) {
    s = m.snapshot();
    if (s.phase !== 'live') break;
    assert.deepEqual(s.drops, [d3], 'uncollected drop persists through the live round');
    assert.ok(s.players.every((p) => p.shield === 0));
    m.step(DT);
  }
  assert.equal(s.phase, 'result');
  clean(s, 'round 2 result');
  assert.ok(until(m, 'warmup'));
  assert.equal(m.snapshot().round, 3);
  assert.ok(until(m, 'live'));
  clean(m.snapshot(), 'round 3 live start');
  idle(m, 30);
  clean(m.snapshot(), 'round 3 live (later)');
  r.unpickedDropClearedByReset = true;
  r.rounds = m.snapshot().round;
  r.isolatedFixtures = [];
  return r;
}

const out = {};
try {
  const H = loadHelpers();
  const first = scenario(H, out);
  const second = scenario(H, {});
  assert.deepEqual(second, first, 'second run diverged from the first');
  console.log(JSON.stringify({ ok: true, test: 'field-gear-round', ...first, deterministic: true }));
} catch (e) {
  console.log(JSON.stringify({ ok: false, test: 'field-gear-round', error: String(e && e.message || e), partial: out }));
  process.exitCode = 1;
}
