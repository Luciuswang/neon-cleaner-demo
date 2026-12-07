#!/usr/bin/env node
// tools/package-tencent.mjs
// Usage (from repo root): node tools/package-tencent.mjs <publicCommit40hex> <expectedSourceCommit40hex>
//
// Builds a portable .tar.gz holding ONLY the Riverfall release recorded in
// <publicCommit>:sunbreak/river/public-release.json. Bytes come exclusively from
// `git show <publicCommit>:<path>`; the working tree is never read.
// Scope: the archive root is `sunbreak/`, intended for an Nginx mount of /sunbreak/ only
// on the existing Tencent hostname. /riverfall/api/room is untouched. Other playable
// demos linked from the index are out of scope and never packaged.
// This tool does no deploy, uses no credentials and makes no network or cloud calls.

import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const RIVER = 'sunbreak/river';
const SHARED = 'sunbreak';
const MANIFEST = `${RIVER}/public-release.json`;
const HEX40 = /^[0-9a-f]{40}$/;
const HEX64 = /^[0-9a-f]{64}$/;
const MAX_PATH = 200;
const MAX_FILES = 5000;
const MAX_BUFFER = 1024 * 1024 * 1024;
const WIN_RESERVED = /^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?$/i;
const LFS_MAGIC = 'version https://git-lfs.github.com/spec/v1';

let tmpDir = null;

function fail(msg) {
  if (tmpDir) process.stderr.write(`Partial staging preserved for inspection: ${tmpDir}\n`);
  process.stderr.write(`package-tencent: FAIL: ${msg}\n`);
  process.exit(1);
}

function run(cmd, args, opts = {}) {
  try {
    return execFileSync(cmd, args, {
      maxBuffer: MAX_BUFFER,
      stdio: ['ignore', 'pipe', 'pipe'],
      windowsHide: true,
      shell: false,
      ...opts,
    });
  } catch (e) {
    const err = e.stderr ? String(e.stderr).trim().split('\n')[0] : e.message;
    fail(`${cmd} ${args.slice(0, 3).join(' ')} failed: ${err}`);
  }
}

const sha256 = (buf) => createHash('sha256').update(buf).digest('hex');
const gitShow = (commit, p) => run('git', ['--no-pager', 'show', '--no-textconv', `${commit}:${p}`]);

function isLfsPointer(buf) {
  return buf.length < 2048 && buf.subarray(0, LFS_MAGIC.length).toString('latin1') === LFS_MAGIC;
}

// Spaces inside names are legitimate. Forbidden: traversal, absolute paths, colon/drive,
// backslash, control chars, Windows-illegal or shell-hostile chars, reserved device names.
function checkRelPath(p, label) {
  if (typeof p !== 'string' || p.length === 0) fail(`${label}: path must be a non-empty string`);
  if (p !== p.normalize('NFC')) fail(`${label}: path is not NFC-normalized: ${JSON.stringify(p)}`);
  if (p.length > MAX_PATH) fail(`${label}: path too long (${p.length} > ${MAX_PATH})`);
  if (/[\u0000-\u001f\u007f]/.test(p)) fail(`${label}: control character in path`);
  if (/[\\:<>"|?*`$;&!'%^]/.test(p)) fail(`${label}: forbidden character in path ${JSON.stringify(p)}`);
  if (p.startsWith('/')) fail(`${label}: absolute path ${JSON.stringify(p)}`);
  for (const seg of p.split('/')) {
    if (seg === '' || seg === '.' || seg === '..') fail(`${label}: empty/dot/traversal segment in ${JSON.stringify(p)}`);
    if (seg.startsWith('-')) fail(`${label}: segment starts with '-' in ${JSON.stringify(p)}`);
    if (/^\s|[\s.]$/.test(seg)) fail(`${label}: segment has leading space or trailing space/dot in ${JSON.stringify(p)}`);
    if (WIN_RESERVED.test(seg)) fail(`${label}: Windows reserved name in ${JSON.stringify(p)}`);
  }
}

function checkEntries(list, label, prefix, seen) {
  if (!Array.isArray(list)) fail(`manifest.${label} must be an explicit array`);
  if (list.length > MAX_FILES) fail(`manifest.${label} has too many entries`);
  return list.map((e, i) => {
    const where = `${label}[${i}]`;
    if (e === null || typeof e !== 'object' || Array.isArray(e)) fail(`${where}: must be an object`);
    const keys = Object.keys(e).sort().join(',');
    if (keys !== 'bytes,path,sha256') fail(`${where}: keys must be exactly {path,bytes,sha256}, got {${keys}}`);
    checkRelPath(e.path, where);
    if (!Number.isSafeInteger(e.bytes) || e.bytes < 0) fail(`${where}: bytes must be a non-negative integer`);
    if (typeof e.sha256 !== 'string' || !HEX64.test(e.sha256)) fail(`${where}: sha256 must be 64 lowercase hex`);
    const repoPath = `${prefix}/${e.path}`;
    if (prefix === SHARED && (e.path === 'river' || e.path.startsWith('river/'))) {
      fail(`${where}: sharedFiles must not address ${RIVER}/`);
    }
    const key = repoPath.toLowerCase();
    if (seen.has(key)) fail(`${where}: duplicate (case-insensitive) staged path ${repoPath}`);
    seen.add(key);
    return { repoPath, bytes: e.bytes, sha256: e.sha256 };
  });
}

function samePath(a, b) {
  const ra = fs.realpathSync.native(a);
  const rb = fs.realpathSync.native(b);
  return process.platform === 'win32' ? ra.toLowerCase() === rb.toLowerCase() : ra === rb;
}

// ---- args -------------------------------------------------------------------
const argv = process.argv.slice(2);
if (argv.length !== 2) fail('usage: node tools/package-tencent.mjs <publicCommit40hex> <expectedSourceCommit40hex>');
const [publicCommit, expectedSource] = argv;
if (!HEX40.test(publicCommit)) fail('publicCommit must be a full 40-char lowercase hex SHA');
if (!HEX40.test(expectedSource)) fail('expected sourceCommit must be a full 40-char lowercase hex SHA');

// ---- repo -------------------------------------------------------------------
const repoRoot = process.cwd();
const top = run('git', ['rev-parse', '--show-toplevel']).toString().trim();
if (!samePath(top, repoRoot)) fail(`must be run from the repo root (${top})`);
const resolved = run('git', ['rev-parse', '--verify', '--quiet', `${publicCommit}^{commit}`]).toString().trim();
if (resolved !== publicCommit) fail(`publicCommit does not resolve to exactly that commit (got ${resolved || 'nothing'})`);

// ---- manifest ---------------------------------------------------------------
const manifestBytes = gitShow(publicCommit, MANIFEST);
if (isLfsPointer(manifestBytes)) fail(`${MANIFEST} is a Git LFS pointer`);
let manifest;
try {
  manifest = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(manifestBytes));
} catch (e) {
  fail(`${MANIFEST} is not valid UTF-8 JSON: ${e.message}`);
}
if (manifest === null || typeof manifest !== 'object' || Array.isArray(manifest)) fail('manifest must be a JSON object');
if (manifest.schema !== 'sunbreak-river-overlay-v1' || manifest.publicPath !== 'sunbreak/river/') fail('unexpected overlay schema or mount');
if (typeof manifest.sourceCommit !== 'string' || !HEX40.test(manifest.sourceCommit)) {
  fail('manifest.sourceCommit must be a full 40-char lowercase hex SHA');
}
if (manifest.sourceCommit !== expectedSource) {
  fail(`sourceCommit mismatch: manifest ${manifest.sourceCommit} != expected ${expectedSource}`);
}

const seen = new Set([MANIFEST.toLowerCase()]);
const files = checkEntries(manifest.files, 'files', RIVER, seen);
const sharedFiles = checkEntries(manifest.sharedFiles, 'sharedFiles', SHARED, seen);
if (files.length === 0) fail('manifest.files is empty');

// ---- fetch + verify (git show from exactly publicCommit) -----------------------
const staged = [{ repoPath: MANIFEST, data: manifestBytes }];
let payloadBytes = manifestBytes.length;
for (const e of [...files, ...sharedFiles]) {
  const data = gitShow(publicCommit, e.repoPath);
  if (isLfsPointer(data)) fail(`${e.repoPath}: Git LFS pointer content, refusing`);
  if (data.length !== e.bytes) fail(`${e.repoPath}: bytes ${data.length} != manifest ${e.bytes}`);
  const h = sha256(data);
  if (h !== e.sha256) fail(`${e.repoPath}: sha256 ${h} != manifest ${e.sha256}`);
  staged.push({ repoPath: e.repoPath, data });
  payloadBytes += data.length;
}

// ---- stage ------------------------------------------------------------------
const localDir = path.join(repoRoot, '.local');
fs.mkdirSync(localDir, { recursive: true });
tmpDir = fs.mkdtempSync(path.join(localDir, 'cn-river-'));
const stageDir = path.join(tmpDir, 'stage');
fs.mkdirSync(stageDir);
for (const f of staged) {
  const dest = path.join(stageDir, ...f.repoPath.split('/'));
  const rel = path.relative(stageDir, dest);
  if (rel.startsWith('..') || path.isAbsolute(rel)) fail(`${f.repoPath}: escapes staging directory`);
  try {
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, f.data, { flag: 'wx' });
  } catch (e) {
    fail(`${f.repoPath}: cannot stage (${e.code || e.message})`);
  }
  if (fs.statSync(dest).size !== f.data.length) fail(`${f.repoPath}: staged size mismatch`);
}

// ---- archive (outside staging; relative args so no drive colons reach tar) ----
const archiveName = `cn-river-${publicCommit.slice(0, 12)}.tar.gz`;
run('tar', ['-czf', archiveName, '-C', 'stage', SHARED], { cwd: tmpDir });

const listed = run('tar', ['-tzf', archiveName], { cwd: tmpDir })
  .toString('utf8')
  .split('\n')
  .map((l) => l.replace(/\r$/, '').replace(/^\.\//, ''))
  .filter((l) => l !== '' && !l.endsWith('/'))
  .sort();
const expected = staged.map((f) => f.repoPath).sort();
if (listed.length !== expected.length || listed.some((p, i) => p !== expected[i])) {
  const exp = new Set(expected);
  const got = new Set(listed);
  const extra = listed.filter((p) => !exp.has(p)).slice(0, 5);
  const missing = expected.filter((p) => !got.has(p)).slice(0, 5);
  fail(`archive inventory mismatch: extra=${JSON.stringify(extra)} missing=${JSON.stringify(missing)}`);
}

const archivePath = path.join(tmpDir, archiveName);
const archiveBytes = fs.readFileSync(archivePath);
const posixRel = (p) => path.relative(repoRoot, p).split(path.sep).join('/');

process.stdout.write(`${JSON.stringify({
  ok: true,
  archive: posixRel(archivePath),
  root: SHARED,
  bytes: archiveBytes.length,
  files: expected.length,
  sha256: sha256(archiveBytes),
  publicCommit,
  sourceCommit: manifest.sourceCommit,
  manifest: MANIFEST,
  manifestSha256: sha256(manifestBytes),
  riverFiles: files.length,
  sharedFiles: sharedFiles.length,
  payloadBytes,
  staging: posixRel(stageDir),
  mount: '/sunbreak/ only, on the existing Tencent hostname; /riverfall/api/room untouched',
  outOfScope: 'Other playable demos linked from the index are not in this artifact and must be preserved separately.',
  deployed: false,
}, null, 2)}\n`);
