// field-gear.js - Riverfall: view-only renderer for temporary dropped soft vest pouches.
// Game visual only. No inventory, storage, timers or networking live here.
// One shared geometry + one shared material + one InstancedMesh = a single draw call
// for every drop, in solo and squads alike.

const MAX_DROPS = 32;
const EPS = 0.01; // metres; smaller position changes are ignored
const LIFT = 0.05; // just enough to clear short grass and read near the legs
const SCALE = 1.15;

// [w, h, d, x, y, z, rotX, colorHex] - local space, y up, base resting at y = 0
const PARTS = [
  [0.40, 0.10, 0.32, 0.0, 0.05, 0.0, 0.0, 0x5a5234], // folded lower panel (brown)
  [0.36, 0.05, 0.26, 0.0, 0.125, 0.0, 0.0, 0x636b3a], // folded upper panel (olive)
  [0.09, 0.035, 0.15, -0.11, 0.115, -0.2, 0.22, 0x4c4a2c], // left shoulder tab
  [0.09, 0.035, 0.15, 0.11, 0.115, -0.2, 0.22, 0x4c4a2c], // right shoulder tab
  [0.37, 0.012, 0.035, 0.0, 0.156, 0.085, 0.0, 0x2e2b1c], // front strap
  [0.37, 0.012, 0.035, 0.0, 0.156, -0.085, 0.0, 0x2e2b1c], // rear strap
  [0.012, 0.008, 0.262, 0.0, 0.154, 0.0, 0.0, 0x3a3622], // centre seam
  [0.405, 0.012, 0.325, 0.0, 0.1, 0.0, 0.0, 0x3f3a24], // fold seam line around the edge
  [0.05, 0.02, 0.05, -0.15, 0.16, 0.085, 0.0, 0x1f1d14], // strap buckle
  [0.11, 0.012, 0.075, 0.1, 0.158, 0.0, 0.0, 0x2f8f86] // muted teal cloth patch
];

function buildVestGeometry(T) {
  const chunks = [];
  let total = 0;
  for (let i = 0; i < PARTS.length; i++) {
    const p = PARTS[i];
    const box = new T.BoxGeometry(p[0], p[1], p[2]);
    if (p[6]) box.rotateX(p[6]);
    box.translate(p[3], p[4], p[5]);
    const flat = box.toNonIndexed();
    box.dispose();
    chunks.push(flat);
    total += flat.attributes.position.count;
  }
  const pos = new Float32Array(total * 3);
  const nor = new Float32Array(total * 3);
  const col = new Float32Array(total * 3);
  const c = new T.Color();
  let o = 0;
  for (let i = 0; i < chunks.length; i++) {
    const g = chunks[i];
    const count = g.attributes.position.count;
    pos.set(g.attributes.position.array, o * 3);
    nor.set(g.attributes.normal.array, o * 3);
    c.setHex(PARTS[i][7]);
    for (let v = 0; v < count; v++) {
      const k = (o + v) * 3;
      col[k] = c.r;
      col[k + 1] = c.g;
      col[k + 2] = c.b;
    }
    o += count;
    g.dispose();
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.BufferAttribute(pos, 3));
  geo.setAttribute('normal', new T.BufferAttribute(nor, 3));
  geo.setAttribute('color', new T.BufferAttribute(col, 3));
  geo.computeBoundingSphere();
  return geo;
}

function hashId(id) {
  const s = String(id);
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function noRaycast() {}

export function createGearView(T, scene) {
  const geometry = buildVestGeometry(T);
  const material = new T.MeshLambertMaterial({ vertexColors: true });
  const mesh = new T.InstancedMesh(geometry, material, MAX_DROPS);
  mesh.name = 'riverfall-field-gear';
  mesh.count = 0;
  mesh.visible = false;
  mesh.frustumCulled = false; // instances are spread over the map; one cheap draw
  mesh.castShadow = false;
  mesh.receiveShadow = false;
  mesh.matrixAutoUpdate = false;
  mesh.raycast = noRaycast; // never intercepts movement probes or weapon VFX rays
  mesh.userData.noCollide = true;
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
  scene.add(mesh);

  // Current state and scratch buffers, allocated once.
  const curId = new Array(MAX_DROPS);
  const curPos = new Float32Array(MAX_DROPS * 3);
  const newId = new Array(MAX_DROPS);
  const newPos = new Float32Array(MAX_DROPS * 3);
  let curCount = 0;
  let disposed = false;

  const m = new T.Matrix4();
  const q = new T.Quaternion();
  const e = new T.Euler();
  const p = new T.Vector3();
  const s = new T.Vector3(SCALE, SCALE, SCALE);

  function clear() {
    if (disposed) return;
    for (let i = 0; i < curCount; i++) curId[i] = undefined;
    curCount = 0;
    mesh.count = 0;
    mesh.visible = false;
  }

  // drops: [{ id, x, y, z, team }] where y is ground height. team is accepted but
  // unused: the pouch looks the same for everyone.
  function set(drops) {
    if (disposed) return;
    const len = drops && drops.length ? drops.length : 0;
    let n = 0;
    for (let i = 0; i < len && n < MAX_DROPS; i++) {
      const d = drops[i];
      if (!d) continue;
      const id = d.id;
      const idType = typeof id;
      if (idType !== 'number' && idType !== 'string') continue;
      const x = +d.x;
      const y = +d.y;
      const z = +d.z;
      if (!isFinite(x) || !isFinite(y) || !isFinite(z)) continue;
      let dup = false;
      for (let j = 0; j < n; j++) {
        if (newId[j] === id) {
          dup = true;
          break;
        }
      }
      if (dup) continue;
      newId[n] = id;
      newPos[n * 3] = x;
      newPos[n * 3 + 1] = y;
      newPos[n * 3 + 2] = z;
      n++;
    }

    // Skip all GPU work unless something meaningfully changed.
    let changed = n !== curCount;
    if (!changed) {
      for (let i = 0; i < n; i++) {
        const k = i * 3;
        if (
          newId[i] !== curId[i] ||
          Math.abs(newPos[k] - curPos[k]) > EPS ||
          Math.abs(newPos[k + 1] - curPos[k + 1]) > EPS ||
          Math.abs(newPos[k + 2] - curPos[k + 2]) > EPS
        ) {
          changed = true;
          break;
        }
      }
    }
    if (!changed) return;

    for (let i = 0; i < n; i++) {
      const k = i * 3;
      const id = newId[i];
      curId[i] = id;
      curPos[k] = newPos[k];
      curPos[k + 1] = newPos[k + 1];
      curPos[k + 2] = newPos[k + 2];
      // Stable per-id resting pose so pouches do not all look stamped.
      const h = hashId(id);
      const yaw = ((h % 6283) / 1000);
      const tiltX = (((h >>> 8) % 100) / 100 - 0.5) * 0.14;
      const tiltZ = (((h >>> 16) % 100) / 100 - 0.5) * 0.14;
      e.set(tiltX, yaw, tiltZ, 'YXZ');
      q.setFromEuler(e);
      p.set(curPos[k], curPos[k + 1] + LIFT, curPos[k + 2]);
      m.compose(p, q, s);
      mesh.setMatrixAt(i, m);
    }
    for (let i = n; i < curCount; i++) curId[i] = undefined; // consumed drops
    curCount = n;
    mesh.count = n;
    mesh.visible = n > 0;
    mesh.instanceMatrix.needsUpdate = true;
  }

  function dispose() {
    if (disposed) return;
    clear();
    disposed = true;
    if (mesh.parent) mesh.parent.remove(mesh);
    mesh.dispose();
    geometry.dispose();
    material.dispose();
  }

  return { set, clear, dispose };
}
