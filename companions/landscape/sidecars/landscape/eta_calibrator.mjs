/**
 * Deterministic zero-token online ETA self-calibrator (EWMA on >25% misses).
 * Stores numeric-only statistics; never records prompts, PII, titles, or text.
 */
import { randomBytes } from 'node:crypto';
import { lstatSync, mkdirSync, readFileSync, renameSync, unlinkSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { MAX_ETA_MIN, formatEtaLabel } from './eta.mjs';

const MAX_BYTES = 32 * 1024, MAX_PENDING = 200, MAX_MISSES = 50, MAX_BUCKETS = 32, PENDING_TTL_MS = 12 * 3600_000;
const EWMA_ALPHA = 0.25, MISS_THRESHOLD = 0.25, MULT_MIN = 0.55, MULT_MAX = 2.2;
const ID_RE = /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}$/;
const BUCKET_RE = /^[a-z_]{1,16}:[a-z_]{1,16}$/;
const ACTIVE_STATUSES = new Set(['ACTIVE', 'WAITING_CHILDREN']);

const clamp = (val, lo, hi) => Math.min(hi, Math.max(lo, val));
const round2 = (n) => Math.round(n * 100) / 100;
const round4 = (n) => Math.round(n * 10000) / 10000;
const isValidId = (id) => ID_RE.test(id), isValidBucket = (k) => BUCKET_RE.test(String(k || ''));
const isSafeFile = (p, allowMissing = false) => {
  try { const st = lstatSync(p); return !st.isSymbolicLink() && st.isFile() && (allowMissing || st.size <= MAX_BYTES); }
  catch (err) { return allowMissing && err?.code === 'ENOENT'; }
};

export function etaBucketKey(engine, basis) {
  const safeEngine = ['main', 'subagent', 'teamwork', 'swarm'].includes(engine) ? engine : 'main';
  const b = String(basis || '').toLowerCase();
  const kind = b.includes('tasks') ? 'tasks' : (b.includes('workers') ? 'workers' : (b.includes('heuristic') ? 'heuristic' : 'other'));
  return `${safeEngine}:${kind}`;
}

const emptyState = () => ({ version: 1, buckets: Object.create(null), pending: Object.create(null), misses: [] });
function sanitizeBucket(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const mult = Number.isFinite(raw.mult) ? clamp(raw.mult, MULT_MIN, MULT_MAX) : 1.0;
  const samples = Number.isInteger(raw.samples) && raw.samples >= 0 ? raw.samples : 0;
  const hits = Number.isInteger(raw.hits) && raw.hits >= 0 ? raw.hits : 0;
  const misses = Number.isInteger(raw.misses) && raw.misses >= 0 ? raw.misses : 0;
  const mape = Number.isFinite(raw.mape) && raw.mape >= 0 ? raw.mape : 0;
  return { mult: round4(mult), samples, hits, misses, mape: round4(mape) };
}
function loadState(filePath) {
  if (!filePath || !isSafeFile(filePath, false)) return emptyState();
  try {
    const text = readFileSync(filePath, 'utf-8');
    const raw = Buffer.byteLength(text, 'utf-8') <= MAX_BYTES ? JSON.parse(text) : null;
    if (!raw || raw.version !== 1) return emptyState();
    const state = emptyState();
    for (const [k, v] of Object.entries(raw.buckets && typeof raw.buckets === 'object' ? raw.buckets : {}).slice(0, MAX_BUCKETS)) {
      const b = isValidBucket(k) ? sanitizeBucket(v) : null;
      if (b) state.buckets[k] = b;
    }
    for (const [id, p] of Object.entries(raw.pending && typeof raw.pending === 'object' ? raw.pending : {}).slice(-MAX_PENDING)) {
      if (!isValidId(id) || !p || !isValidBucket(p.bucket) || !Number.isFinite(p.predictedAt) || !Number.isFinite(p.predMid) || p.predMid <= 0) continue;
      state.pending[id] = { waveKey: String(p.waveKey || 'w-cur').slice(0, 32), predictedAt: p.predictedAt, predMid: round2(p.predMid), bucket: p.bucket };
    }
    if (Array.isArray(raw.misses)) state.misses = raw.misses.slice(-MAX_MISSES)
      .filter((m) => m && isValidBucket(m.bucket) && Number.isFinite(m.predMid) && Number.isFinite(m.actualMin) && Number.isFinite(m.ratio) && Number.isFinite(m.ts))
      .map((m) => ({ bucket: m.bucket, predMid: round2(m.predMid), actualMin: round2(m.actualMin), ratio: round4(m.ratio), ts: Math.round(m.ts) }));
    return state;
  } catch { return emptyState(); }
}

function trimToCaps(state) {
  const keys = Object.keys(state.pending);
  if (keys.length > MAX_PENDING) {
    keys.sort((a, b) => state.pending[a].predictedAt - state.pending[b].predictedAt);
    for (const k of keys.slice(0, keys.length - MAX_PENDING)) delete state.pending[k];
  }
  if (state.misses.length > MAX_MISSES) state.misses = state.misses.slice(-MAX_MISSES);
  let json = JSON.stringify(state);
  while (Buffer.byteLength(json, 'utf-8') > MAX_BYTES && state.misses.length > 0) { state.misses.shift(); json = JSON.stringify(state); }
  while (Buffer.byteLength(json, 'utf-8') > MAX_BYTES) {
    const oldest = Object.keys(state.pending).sort((a, b) => state.pending[a].predictedAt - state.pending[b].predictedAt)[0];
    if (!oldest) break;
    delete state.pending[oldest];
    json = JSON.stringify(state);
  }
  return json;
}

function saveState(filePath, state) {
  const json = trimToCaps(state);
  if (!filePath || !isSafeFile(filePath, true)) return;
  const tmpPath = `${filePath}.${process.pid}.${randomBytes(4).toString('hex')}.tmp`;
  let wrote = false;
  try {
    mkdirSync(dirname(filePath), { recursive: true });
    writeFileSync(tmpPath, json, { encoding: 'utf-8', mode: 0o600, flag: 'wx' });
    wrote = true;
    renameSync(tmpPath, filePath);
  } catch { if (wrote) { try { unlinkSync(tmpPath); } catch {} } }
}

function recordOutcome(state, entry, actualMin, nowMs) {
  if (!Number.isFinite(actualMin) || actualMin < 0.5 || actualMin > MAX_ETA_MIN) return;
  const denom = Math.max(entry.predMid, 1);
  const relErr = Math.abs(actualMin - entry.predMid) / denom;
  const ratio = clamp(actualMin / denom, 0.5, 2.5);
  if (!Object.hasOwn(state.buckets, entry.bucket) && Object.keys(state.buckets).length >= MAX_BUCKETS) return;
  const b = (state.buckets[entry.bucket] ||= { mult: 1.0, samples: 0, hits: 0, misses: 0, mape: 0 });
  b.mape = round4((b.mape * b.samples + relErr) / (b.samples + 1));
  b.samples += 1;
  if (relErr <= MISS_THRESHOLD) { b.hits += 1; return; }
  b.misses += 1;
  b.mult = round4(clamp((1 - EWMA_ALPHA) * b.mult + EWMA_ALPHA * ratio, MULT_MIN, MULT_MAX));
  state.misses.push({ bucket: entry.bucket, predMid: round2(entry.predMid), actualMin: round2(actualMin), ratio: round4(ratio), ts: Math.round(nowMs) });
}

/** Load or initialize a calibrator backed by calibrationPath (in-memory if omitted). */
export function createCalibrator(calibrationPath = '') {
  const state = loadState(calibrationPath);
  const observeFlows = (flows, { nowMs = Date.now() } = {}) => {
    let dirty = false;
    for (const [id, p] of Object.entries(state.pending)) {
      if (nowMs - p.predictedAt > PENDING_TTL_MS) { delete state.pending[id]; dirty = true; }
    }
    for (const flow of Array.isArray(flows) ? flows : []) {
      const id = flow?.convId;
      if (!id || !ID_RE.test(id)) continue;
      const eta = flow.eta;
      const hasEntry = Object.hasOwn(state.pending, id);
      if (ACTIVE_STATUSES.has(flow.status) && eta && eta.state === 'estimate') {
        const waveKey = String(eta.waveKey || 'w-cur').slice(0, 32);
        if (hasEntry && state.pending[id].waveKey === waveKey) continue;
        state.pending[id] = { waveKey, predictedAt: nowMs, predMid: round2((eta.minMin + eta.maxMin) / 2), bucket: etaBucketKey(flow.engine || eta.engine, eta.basis) };
        dirty = true;
      } else if (hasEntry && (flow.status === 'DONE' || flow.status === 'KILLED' || flow.status === 'ERROR')) {
        const entry = state.pending[id];
        delete state.pending[id];
        dirty = true;
        if (flow.status === 'DONE') {
          const doneAt = Number.isFinite(flow.lastActivityAtMs) ? flow.lastActivityAtMs : (flow.subtreeLastActivityAt || flow.lastStepAt || 0);
          recordOutcome(state, entry, (doneAt - entry.predictedAt) / 60_000, nowMs);
        }
      }
    }
    if (dirty) saveState(calibrationPath, state);
    return state;
  };
  return { state, hasPending: (convId) => Object.hasOwn(state.pending, convId), observeFlows };
}

/** Apply learned EWMA multiplier to an estimate when bucket has >=1 sample. */
export function applyCalibration(eta, calibrator, engine = '') {
  const buckets = calibrator?.state?.buckets;
  if (!eta || eta.state !== 'estimate' || !buckets) return eta;
  const key = etaBucketKey(engine || eta.engine, eta.basis);
  const bucket = Object.hasOwn(buckets, key) ? buckets[key] : null;
  if (!bucket || bucket.samples < 1) return eta;
  const mult = clamp(bucket.mult, MULT_MIN, MULT_MAX);
  const rawMax = eta.maxMin * mult;
  const cappedOver = Boolean(eta.cappedOver) || rawMax > MAX_ETA_MIN;
  const minMin = clamp(Math.round(eta.minMin * mult), 1, MAX_ETA_MIN);
  const maxMin = clamp(Math.round(rawMax), minMin, MAX_ETA_MIN);
  return {
    ...eta, minMin, maxMin, cappedOver, label: formatEtaLabel(minMin, maxMin, cappedOver),
    cal: { mult: round2(mult), samples: bucket.samples, misses: bucket.misses, mape: round4(bucket.mape) },
  };
}
