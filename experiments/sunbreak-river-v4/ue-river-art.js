// ue-river-art.js — optional decorative UE scenic accent (allowlisted by ?art=ue1). Pure visuals only:
// nothing here is added to solids/colliders/game logic, and no existing world object is modified.
// ASSUMPTION TO VERIFY ON APPLY: the two specifiers below must match how world.js imports the vendored
// three and GLTFLoader (same three instance). A wrong specifier fails gracefully (status 'failed', original art kept).
const THREE_SPEC = 'three';
const LOADER_SPEC = 'three/addons/loaders/GLTFLoader.js';
const FILE = './assets/ue-art/bridge-bank-porch.glb';
const ROOT_NAME = 'UEArt:bridge-bank-porch:ue1';
const TIMEOUT_MS = 10000;
let pending = null;

function report(world, status, detail, extra) {
  const info = Object.assign({ id: 'ue1', root: ROOT_NAME, status, detail }, extra || {});
  try { world.userData.ueArt = info; } catch (e) {}
  try { const d = document.documentElement.dataset; d.ueArt = status; d.ueArtDetail = detail; } catch (e) {}
  return info;
}

function dispose(obj) {
  try {
    obj.traverse((o) => {
      if (o.geometry && o.geometry.dispose) o.geometry.dispose();
      for (const m of Array.isArray(o.material) ? o.material : o.material ? [o.material] : []) {
        for (const k in m) { const v = m[k]; if (v && v.isTexture && v.dispose) v.dispose(); }
        if (m.dispose) m.dispose();
      }
    });
  } catch (e) {}
}

function build(THREE, src) {
  src.updateMatrixWorld(true);
  const batches = new Map(), singles = [];
  const flip = new THREE.Matrix4().makeScale(-1, 1, 1), tmp = new THREE.Matrix4();
  let meshes = 0;
  const push = (o, m4) => {
    for (const v of m4.elements) if (!Number.isFinite(v)) throw new Error('non-finite transform on ' + (o.name || 'mesh'));
    if (Array.isArray(o.material)) { singles.push({ o, matrix: m4.clone() }); return; } // multi-material: keep as a plain mesh
    const mirrored = m4.determinant() < 0; // mirrored placements get their own batch so winding stays correct
    const k = o.geometry.uuid + '|' + o.material.uuid + '|' + (mirrored ? 1 : 0);
    let b = batches.get(k);
    if (!b) batches.set(k, b = { geometry: o.geometry, material: o.material, mirrored, name: o.name || '', list: [] });
    b.list.push(mirrored ? new THREE.Matrix4().multiplyMatrices(flip, m4) : m4.clone());
  };
  src.traverse((o) => {
    if (o.isLine || o.isPoints || o.isSkinnedMesh) throw new Error('unsupported object in glb: ' + (o.name || o.type));
    if (!o.isMesh) return;
    if (!o.geometry || !o.material) throw new Error('mesh without geometry/material: ' + (o.name || ''));
    meshes++;
    if (o.isInstancedMesh) {
      for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, tmp); push(o, new THREE.Matrix4().multiplyMatrices(o.matrixWorld, tmp)); }
    } else push(o, o.matrixWorld);
  });
  if (!meshes) throw new Error('glb contains no meshes');
  const root = new THREE.Group();
  root.name = ROOT_NAME;
  root.userData = { decorative: true, ueArt: 'ue1' };
  const tris = (g) => Math.floor((g.index ? g.index.count : g.attributes && g.attributes.position ? g.attributes.position.count : 0) / 3);
  const noRaycast = () => {};
  const finish = (o, name) => { o.name = ROOT_NAME + '/' + name; o.castShadow = false; o.receiveShadow = true; o.raycast = noRaycast; root.add(o); };
  let instances = 0, triangles = 0, n = 0;
  for (const b of batches.values()) {
    const im = new THREE.InstancedMesh(b.geometry, b.material, b.list.length);
    for (let i = 0; i < b.list.length; i++) im.setMatrixAt(i, b.list[i]);
    im.instanceMatrix.needsUpdate = true;
    if (b.mirrored) im.scale.x = -1; // cancels the pre-multiplied flip; negative determinant flips front faces
    if (typeof im.computeBoundingSphere === 'function') { im.computeBoundingSphere(); if (typeof im.computeBoundingBox === 'function') im.computeBoundingBox(); }
    else im.frustumCulled = false; // older three culls instanced meshes by the base geometry only
    finish(im, 'batch' + (n++) + (b.name ? ':' + b.name : ''));
    instances += b.list.length; triangles += tris(b.geometry) * b.list.length;
  }
  for (const s of singles) {
    const mesh = new THREE.Mesh(s.o.geometry, s.o.material);
    mesh.matrixAutoUpdate = false; mesh.matrix.copy(s.matrix);
    finish(mesh, 'multi' + (n++) + (s.o.name ? ':' + s.o.name : ''));
    instances++; triangles += tris(s.o.geometry);
  }
  return { root, stats: { sourceMeshes: meshes, instances, batches: batches.size, multiMaterial: singles.length, objects: n, triangles } };
}

async function load(world) {
  const t0 = performance.now();
  if (!world || !world.isObject3D) throw new Error('no world group');
  const url = new URL(FILE, import.meta.url);
  const [THREE, L] = await Promise.all([import(THREE_SPEC), import(LOADER_SPEC)]);
  if (!L || typeof L.GLTFLoader !== 'function') throw new Error('GLTFLoader unavailable');
  const ac = new AbortController();
  const timer = setTimeout(() => ac.abort(), TIMEOUT_MS);
  let buf;
  try {
    const res = await fetch(url, { signal: ac.signal });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    buf = await res.arrayBuffer();
  } catch (e) {
    throw new Error(ac.signal.aborted ? 'timeout after ' + TIMEOUT_MS / 1000 + 's' : 'fetch failed: ' + ((e && e.message) || e));
  } finally { clearTimeout(timer); }
  const loader = new L.GLTFLoader();
  const base = new URL('./', url).href;
  const gltf = typeof loader.parseAsync === 'function' ? await loader.parseAsync(buf, base) : await new Promise((res, rej) => loader.parse(buf, base, res, rej));
  const src = gltf && (gltf.scene || (gltf.scenes && gltf.scenes[0]));
  if (!src) throw new Error('glb has no scene');
  let built;
  try { built = build(THREE, src); } catch (e) { dispose(src); throw e; }
  world.add(built.root); // attached only once the whole accent is built; never partial
  const s = built.stats, ms = Math.round(performance.now() - t0);
  const detail = 'UE accent mounted: ' + s.sourceMeshes + ' source meshes -> ' + s.objects + ' draw objects (' + s.batches + ' instanced batches, ' + s.multiMaterial + ' multi-material), ' + s.instances + ' instances, ' + s.triangles + ' triangles, ' + ms + ' ms; shadows: receive only; decorative, no collision';
  return report(world, 'mounted', detail, Object.assign({ ms }, s));
}

// Resolves (never rejects) with the status object; on any failure nothing is attached and the original art is kept.
export async function mountUEArt(world) {
  if (!pending) {
    report(world, 'loading', 'loading bridge-bank-porch.glb');
    pending = load(world).catch((e) => report(world, 'failed', 'UE accent not attached (' + ((e && e.message) || e) + '); original art retained'));
  }
  return pending;
}
