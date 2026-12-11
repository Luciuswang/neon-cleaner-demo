// Local, static-mesh derivative of the team house. Run: node prepare-house.mjs
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { Matrix3, Matrix4, Quaternion, Vector3 } from '../../sunbreak-storm-v3/vendor/three/build/three.module.js';

const source = new URL('../../sunbreak-storm-v3/assets/house/timber-house-edited.glb', import.meta.url);
const output = process.argv[2] ? pathToFileURL(resolve(process.argv[2],'TimberHut.glb')) : new URL('../../../.local/river-native-village-1211/view01/house/TimberHut.glb', import.meta.url);
const widths = { SCALAR: 1, VEC2: 2, VEC3: 3 };
const formats = { 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const digest = bytes => createHash('sha256').update(bytes).digest('hex');

function unpack(bytes) {
  assert.equal(bytes.toString('ascii', 0, 4), 'glTF');
  assert.equal(bytes.readUInt32LE(4), 2);
  assert.equal(bytes.readUInt32LE(8), bytes.length);
  assert.equal(bytes.toString('ascii', 16, 20), 'JSON');
  const end = 20 + bytes.readUInt32LE(12);
  const doc = JSON.parse(bytes.toString('utf8', 20, end));
  const bin = bytes.subarray(end + 8);
  assert.equal(bytes.toString('ascii', end + 4, end + 8), 'BIN\0');
  assert.equal(bytes.readUInt32LE(end), bin.length);
  assert.equal(doc.buffers.length, 1);
  assert.equal(doc.buffers[0].uri, undefined);
  assert(bin.length - doc.buffers[0].byteLength >= 0 && bin.length - doc.buffers[0].byteLength < 4);
  function view(id) {
    const { buffer, byteOffset = 0, byteLength, byteStride, extensions } = doc.bufferViews[id];
    assert(buffer === 0 && !extensions && !byteStride, 'Expected an uncompressed, tightly packed view');
    assert(byteOffset >= 0 && byteLength > 0 && byteOffset + byteLength <= doc.buffers[0].byteLength);
    return bin.subarray(byteOffset, byteOffset + byteLength);
  }
  function accessor(id, type, allowedTypes) {
    const a = doc.accessors[id];
    assert(a.type === type && allowedTypes.includes(a.componentType) && !a.sparse && !a.normalized);
    const bytes = view(a.bufferView), ArrayType = formats[a.componentType];
    const offset = a.byteOffset ?? 0, length = a.count * widths[type];
    assert(a.count > 0 && offset + length * ArrayType.BYTES_PER_ELEMENT <= bytes.length);
    return new ArrayType(bytes.buffer, bytes.byteOffset + offset, length);
  }
  return { doc, view, accessor };
}

function pack(doc, bin) {
  const json = Buffer.from(JSON.stringify(doc)), padding = Buffer.alloc(-json.length & 3, 32);
  const header = Buffer.alloc(20), chunk = Buffer.alloc(8);
  header.write('glTF'); header.writeUInt32LE(2, 4);
  header.writeUInt32LE(28 + json.length + padding.length + bin.length, 8);
  header.writeUInt32LE(json.length + padding.length, 12); header.write('JSON', 16);
  chunk.writeUInt32LE(bin.length); chunk.write('BIN\0', 4);
  return Buffer.concat([header, json, padding, chunk, bin]);
}

const original = unpack(readFileSync(source)), g = original.doc;
assert.equal(g.scenes.length, 1);
assert(!g.animations && !g.skins && !g.cameras);
assert((g.extensionsUsed ?? []).every(name => name === 'KHR_materials_emissive_strength'));
const batches = g.materials.map(() => ({ pos: [], norm: [], uv: [], color: [], idx: [] }));
const visited = new Set(), v = new Vector3();
function visit(id, parent) {
  assert(!visited.has(id), 'Non-tree node hierarchy');
  visited.add(id);
  const n = g.nodes[id], local = n.matrix ? new Matrix4().fromArray(n.matrix) : new Matrix4().compose(
    new Vector3(...(n.translation ?? [0, 0, 0])), new Quaternion(...(n.rotation ?? [0, 0, 0, 1])),
    new Vector3(...(n.scale ?? [1, 1, 1])));
  const world = new Matrix4().multiplyMatrices(parent, local), det = world.determinant();
  assert(Number.isFinite(det) && det !== 0, `Singular transform: ${n.name}`);
  const normal = new Matrix3().getNormalMatrix(world);
  for (const p of n.mesh === undefined ? [] : g.meshes[n.mesh].primitives) {
    const a = p.attributes, b = batches[p.material];
    assert((p.mode ?? 4) === 4 && !p.targets && !p.extensions && b);
    assert(Object.keys(a).every(k => ['POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0'].includes(k)));
    const pos = original.accessor(a.POSITION, 'VEC3', [5126]);
    const norm = original.accessor(a.NORMAL, 'VEC3', [5126]);
    const uv = original.accessor(a.TEXCOORD_0, 'VEC2', [5126]);
    const color = a.COLOR_0 === undefined ? null : original.accessor(a.COLOR_0, 'VEC3', [5126]);
    const idx = original.accessor(p.indices, 'SCALAR', [5123, 5125]);
    const count = pos.length / 3, base = b.pos.length / 3;
    assert(norm.length === pos.length && uv.length === count * 2 && (!color || color.length === pos.length));
    if (b.hasColor === undefined) b.hasColor = !!color;
    assert.equal(b.hasColor, !!color, 'Source color layout changed within a material');
    for (let i = 0; i < count; i++) {
      v.fromArray(pos, i * 3).applyMatrix4(world);
      b.pos.push(v.x, v.y, v.z);
      v.fromArray(norm, i * 3).applyNormalMatrix(normal);
      assert(Math.abs(v.length() - 1) < 1e-6, `Invalid normal: ${n.name}`);
      b.norm.push(v.x, v.y, v.z);
      b.uv.push(uv[i * 2], uv[i * 2 + 1]);
      if (color) b.color.push(color[i * 3], color[i * 3 + 1], color[i * 3 + 2]);
    }
    assert(idx.length % 3 === 0 && idx.every(i => i < count));
    for (let i = 0; i < idx.length; i += 3) {
      // Removing a mirrored node transform also removes the renderer's winding flip.
      b.idx.push(base + idx[i], base + idx[i + (det < 0 ? 2 : 1)], base + idx[i + (det < 0 ? 1 : 2)]);
    }
  }
  for (const child of n.children ?? []) visit(child, world);
}
for (const id of g.scenes[g.scene ?? 0].nodes) visit(id, new Matrix4());
assert.equal(visited.size, g.nodes.length);

const primitives = [], doc = {
  asset: { version: '2.0', generator: 'Neon Cleaner / prepare-house' },
  extensionsUsed: g.extensionsUsed, extensionsRequired: g.extensionsRequired,
  scene: 0, scenes: [{ nodes: [0] }], nodes: [{ name: 'TimberHut', mesh: 0 }],
  meshes: [{ name: 'TimberHut', primitives }], materials: g.materials, samplers: g.samplers,
  images: [], textures: [], accessors: [], bufferViews: [],
};
const chunks = [];
let length = 0;
function appendView(data, target) {
  const byteOffset = length, pad = Buffer.alloc(-data.length & 3);
  chunks.push(data, pad); length += data.length + pad.length;
  return doc.bufferViews.push({ buffer: 0, byteOffset, byteLength: data.length, target }) - 1;
}
function appendAccessor(values, type, componentType, position = false) {
  const arr = formats[componentType].from(values);
  assert(arr.every(Number.isFinite));
  const indices = type === 'SCALAR';
  const bufferView = appendView(Buffer.from(arr.buffer), indices ? 34963 : 34962);
  const a = { bufferView, componentType, type, count: arr.length / widths[type] };
  if (position) {
    a.min = [Infinity, Infinity, Infinity]; a.max = a.min.map(x => -x);
    arr.forEach((x, i) => {
      const k = i % 3;
      a.min[k] = Math.min(a.min[k], x); a.max[k] = Math.max(a.max[k], x);
    });
  }
  return doc.accessors.push(a) - 1;
}
for (const [material, b] of batches.entries()) {
  assert(b.idx.length, `Empty material slot ${material}`);
  const attributes = { POSITION: appendAccessor(b.pos, 'VEC3', 5126, true),
    NORMAL: appendAccessor(b.norm, 'VEC3', 5126), TEXCOORD_0: appendAccessor(b.uv, 'VEC2', 5126) };
  if (b.hasColor) attributes.COLOR_0 = appendAccessor(b.color, 'VEC3', 5126);
  primitives.push({ material, attributes, indices: appendAccessor(b.idx, 'SCALAR', b.pos.length / 3 < 65536 ? 5123 : 5125) });
}

// The source includes duplicate bytes and a name collision between two DIFFERENT PNGs.
// Keep texture indices/samplers stable while assigning distinct UE-safe image names.
const images = new Map();
doc.textures = g.textures.map(t => {
  const im = g.images[t.source], data = original.view(im.bufferView), key = digest(data);
  assert(!im.uri && im.mimeType === 'image/png' && data.subarray(0, 8).equals(Buffer.from('89504e470d0a1a0a', 'hex')));
  if (!images.has(key)) {
    images.set(key, doc.images.length);
    doc.images.push({ name: `TimberHut_${im.name}_${t.source}`, mimeType: im.mimeType, bufferView: appendView(data) });
  }
  return { ...t, source: images.get(key) };
});
doc.buffers = [{ byteLength: length }];
const result = pack(doc, Buffer.concat(chunks, length));
const check = unpack(result);
assert.deepEqual(check.doc.materials, g.materials);
assert.deepEqual(check.doc.samplers, g.samplers);
for (const [i, t] of check.doc.textures.entries()) {
  const before = g.textures[i];
  assert.equal(t.sampler, before.sampler);
  assert(check.view(check.doc.images[t.source].bufferView).equals(original.view(g.images[before.source].bufferView)));
}
const bounds = { min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] };
let vertices = 0, triangles = 0;
for (const [i, p] of check.doc.meshes[0].primitives.entries()) {
  assert.equal(p.material, i);
  const pos = check.accessor(p.attributes.POSITION, 'VEC3', [5126]);
  const idx = check.accessor(p.indices, 'SCALAR', [5123, 5125]);
  assert.equal(idx.length, batches[i].idx.length);
  assert(idx.every(n => n < pos.length / 3));
  for (let j = 0; j < pos.length; j++) {
    const k = j % 3;
    assert.equal(pos[j], Math.fround(batches[i].pos[j]));
    bounds.min[k] = Math.min(bounds.min[k], pos[j]); bounds.max[k] = Math.max(bounds.max[k], pos[j]);
  }
  vertices += pos.length / 3; triangles += idx.length / 3;
}
assert.equal(check.doc.meshes[0].primitives.length, g.materials.length);
mkdirSync(new URL('.', output), { recursive: true });
try { writeFileSync(output, result, { flag: 'wx' }); }
catch (e) { if (e.code !== 'EEXIST') throw e; }
assert(readFileSync(output).equals(result), 'Destination differs from the validated build; not overwriting it');
console.log(JSON.stringify({ meshes: 1, slots: g.materials.map(m => m.name), vertices, triangles,
  textures: doc.textures.length, embeddedPNGs: images.size, bounds, bytes: result.length, sha256: digest(result) }, null, 2));
