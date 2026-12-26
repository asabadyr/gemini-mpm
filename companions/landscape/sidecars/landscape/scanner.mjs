/**
 * Read-only multi-agent landscape scanner (pure Node.js ESM, stdlib only).
 *
 * Security invariant: never returns prompts, message bodies, command strings,
 * thinking text, tool arguments other than bare Role/TypeName/Model for
 * invoke_subagent, filesystem paths, or secrets.
 */
import { existsSync, lstatSync, readFileSync, readdirSync, realpathSync } from 'node:fs';
import { homedir } from 'node:os';
import { basename, dirname, isAbsolute, join, resolve as resolvePath, sep } from 'node:path';
import {
  cleanLabel, cleanToken, isValidConvId, lruSet, mergeChildEdge,
  parseEpochMs, readTranscriptSummary,
} from './transcript_parser.mjs';
import { buildWaveStats, computeFlowEta, summarizeLandscapeEta } from './eta.mjs';
import { applyCalibration, createCalibrator } from './eta_calibrator.mjs';

export { isValidConvId } from './transcript_parser.mjs';

export const DEFAULT_WINDOW_MS = 6 * 60 * 60 * 1000;
export const DEFAULT_ACTIVE_MS = 120_000;
export const DEFAULT_STALLED_MS = 300_000;

const SWARM_MAX_BYTES = 512 * 1024;
const DIR_CACHE_TTL_MS = 15_000;
const BG_TASK_STALE_MS = 2 * 3600_000;
const STATUS_PRIORITY = { ACTIVE: 0, WAITING_CHILDREN: 1, ERROR: 2, STALLED: 3, DONE: 4, IDLE: 5, KILLED: 6 };
const ACTIVE_SUBTREE_STATUSES = new Set(['ACTIVE', 'WAITING_CHILDREN']);
const ATTENTION_STATUSES = new Set(['ACTIVE', 'WAITING_CHILDREN', 'STALLED', 'ERROR']);
const STATUS_SUMMARY_KEY = { ACTIVE: 'active', WAITING_CHILDREN: 'waiting', STALLED: 'stalled', ERROR: 'error', DONE: 'done', KILLED: 'killed' };
const swarmCache = new Map();
const dirCache = new Map();

const safeReaddirNames = (dir) => { try { return readdirSync(dir); } catch { return []; } };
const safeLstat = (p, bigint = false) => { try { return lstatSync(p, bigint ? { bigint: true } : undefined); } catch { return null; } };
const brainPrefix = (brainReal) => (brainReal.endsWith(sep) ? brainReal : brainReal + sep);

function safeContainedPath(brainReal, convId, ...rel) {
  if (!brainReal || !isValidConvId(convId)) return null;
  const target = resolvePath(brainReal, convId, ...rel);
  return target.startsWith(brainPrefix(brainReal)) ? target : null;
}

function isRealPathInside(brainReal, targetPath) {
  try { return realpathSync(targetPath).startsWith(brainPrefix(brainReal)); } catch { return false; }
}

function safeContainedStat(brainReal, targetPath, expectDir = false) {
  if (!targetPath) return null;
  const lst = safeLstat(targetPath);
  if (!lst || lst.isSymbolicLink() || (expectDir ? !lst.isDirectory() : !lst.isFile())) return null;
  return isRealPathInside(brainReal, targetPath) ? lst : null;
}

function loadDirSnapshot(brainReal, nowMs) {
  const st = safeLstat(brainReal, true);
  if (!st || !st.isDirectory()) { dirCache.delete(brainReal); return null; }
  const hit = dirCache.get(brainReal);
  const fresh = hit && hit.ino === st.ino && hit.mtimeNs === st.mtimeNs && hit.ctimeNs === st.ctimeNs
    && nowMs >= hit.cachedAt && nowMs - hit.cachedAt < DIR_CACHE_TTL_MS;
  if (fresh) { lruSet(dirCache, brainReal, hit); return hit; }
  const snap = { ino: st.ino, mtimeNs: st.mtimeNs, ctimeNs: st.ctimeNs, cachedAt: nowMs, entries: safeReaddirNames(brainReal).filter(isValidConvId), inactive: new Map() };
  lruSet(dirCache, brainReal, snap);
  return snap;
}

function sidecarAppDataOverride(env) {
  const raw = env.ANTIGRAVITY_SIDECAR_APP_DATA_DIR;
  if (!raw) return null;
  if (raw.trim() !== raw || /[\0,;]/.test(raw) || !isAbsolute(raw)) return '';
  const rest = /^[A-Za-z]:[\\/]/.test(raw) ? raw.slice(2) : raw;
  return rest.includes(':') ? '' : resolvePath(raw);
}

/** Resolve Antigravity app data directories containing a brain/ folder. */
export function resolveAppDataDirs(env = process.env) {
  const override = sidecarAppDataOverride(env);
  if (override !== null) return override && existsSync(join(override, 'brain')) ? [override] : [];
  const dataDir = env.ANTIGRAVITY_EXECUTABLE_DATA_DIR;
  if (dataDir) {
    for (let d = dataDir; d !== dirname(d); d = dirname(d)) {
      if (basename(d) !== 'sidecar_data') continue;
      const appData = dirname(d);
      return existsSync(join(appData, 'brain')) ? [appData] : [];
    }
    return [];
  }
  const root = join(homedir(), '.gemini');
  return safeReaddirNames(root).sort().map((n) => join(root, n)).filter((d) => existsSync(join(d, 'brain')));
}

function readJsonCapped(brainReal, filePath) {
  const st = safeContainedStat(brainReal, filePath, false);
  if (!st || st.size > SWARM_MAX_BYTES) return null;
  try { return JSON.parse(readFileSync(filePath, 'utf-8')); } catch { return null; }
}

function swarmSignature(brainReal, convId, sigCache) {
  const key = `${brainReal}\0${convId}`;
  if (sigCache?.has(key)) return sigCache.get(key);
  let res = { sig: '', maxMtime: 0 };
  if (safeContainedStat(brainReal, safeContainedPath(brainReal, convId, '.system_generated', 'swarm'), true)) {
    const parts = [];
    let maxMtime = 0;
    for (const name of ['swarm.json', 'members.json', 'plan.json']) {
      const st = safeContainedStat(brainReal, safeContainedPath(brainReal, convId, '.system_generated', 'swarm', name), false);
      if (st) { parts.push(`${name}:${st.mtimeMs}:${st.size}:${st.ino}`); if (st.mtimeMs > maxMtime) maxMtime = st.mtimeMs; }
    }
    res = { sig: parts.join('|'), maxMtime };
  }
  if (sigCache) sigCache.set(key, res);
  return res;
}

function normalizeSwarmMembers(raw) {
  const list = raw?.members ?? raw;
  if (Array.isArray(list)) return list.filter((x) => x && typeof x === 'object').map((x) => [x.name || x.role || '', x]);
  if (list && typeof list === 'object') return Object.entries(list).filter(([, x]) => x && typeof x === 'object');
  return [];
}

function extractPlanTasks(tasks) {
  const isArr = Array.isArray(tasks);
  const items = isArr ? tasks : (tasks && typeof tasks === 'object' ? Object.values(tasks) : null);
  if (!items || items.length === 0) return null;
  let total = 0, done = 0;
  for (const t of items) {
    if (!t || typeof t !== 'object' || Array.isArray(t)) continue;
    total += 1;
    const st = cleanToken(t.status || t.state || '').toLowerCase();
    if (t.done === true || st === 'done' || st === 'completed' || st === 'complete') done += 1;
  }
  return total > 0 ? { done, total } : null;
}

function readSwarmSummary(brainReal, convId, sigCache) {
  const dirKey = safeContainedPath(brainReal, convId, '.system_generated', 'swarm');
  const { sig, maxMtime } = swarmSignature(brainReal, convId, sigCache);
  if (!dirKey || !sig) { if (dirKey) swarmCache.delete(dirKey); return null; }
  const hit = swarmCache.get(dirKey);
  if (hit && hit.sig === sig) { lruSet(swarmCache, dirKey, hit); return hit.parsed; }
  const swarmDoc = readJsonCapped(brainReal, safeContainedPath(brainReal, convId, '.system_generated', 'swarm', 'swarm.json'));
  const membersDoc = readJsonCapped(brainReal, safeContainedPath(brainReal, convId, '.system_generated', 'swarm', 'members.json'));
  const planDoc = readJsonCapped(brainReal, safeContainedPath(brainReal, convId, '.system_generated', 'swarm', 'plan.json'));
  const members = [];
  for (const [name, info] of normalizeSwarmMembers(membersDoc)) {
    const memberConvId = info.conversation_id ?? info.conversationId;
    if (!isValidConvId(memberConvId)) continue;
    const state = cleanToken(info.state || info.status || info.phase || info.desired_state || '').toLowerCase();
    members.push({
      convId: memberConvId, role: cleanLabel(info.role && info.role !== 'worker' ? info.role : name), name: cleanLabel(name),
      model: cleanToken(info.applied_model || info.model || info.desired_model || ''),
      killed: Boolean(info.killed) || state === 'killed',
      wakeMode: cleanToken(info.wake_mode || info.wakeMode || '').toLowerCase(),
      state, waitSince: parseEpochMs(info.wait_since ?? info.waitSince),
    });
  }
  const swarmCreatedAt = parseEpochMs(swarmDoc?.created_at ?? swarmDoc?.createdAt);
  const parsed = { title: cleanLabel(planDoc?.goal?.title || membersDoc?.title || ''), maxMtime, swarmCreatedAt, members, planTasks: extractPlanTasks(planDoc?.tasks) };
  lruSet(swarmCache, dirKey, { sig, parsed });
  return parsed;
}

function ensureRecord(records, convId) {
  let rec = records.get(convId);
  if (!rec) records.set(convId, (rec = {
    convId, role: '', title: '', typeName: '', model: '', engine: 'main', hasSwarm: false, swarmCreatedAt: 0,
    stepCount: 0, firstStepAt: 0, lastStepAt: 0, prevStepType: '', lastStepType: '', lastToolName: '', lastStatus: '', lastHasToolCalls: false,
    endedOnSwarmWait: false, endedOnTerminalTool: false, truncated: false,
    bgTaskCount: 0, newestBgTaskAt: 0,
    errorCount: 0, selfCheckOpen: false, selfCheckCycle: null, killed: false,
    swarmWakeMode: '', swarmState: '', swarmWaitSince: 0, planTasks: null, children: new Map(),
  }));
  return rec;
}

function applySwarmMemberMeta(rec, m) {
  if (m.role && !rec.role) rec.role = m.role;
  if (m.model) rec.model = m.model;
  if (m.killed) rec.killed = true;
  if (m.wakeMode) rec.swarmWakeMode = m.wakeMode;
  if (m.state) rec.swarmState = m.state;
  if (m.waitSince > 0) rec.swarmWaitSince = m.waitSince;
}

function convMtimeMs(brainReal, convId, ctx, allowInactive) {
  const key = `${brainReal}\0${convId}`;
  if (ctx.mtimeCache.has(key)) return ctx.mtimeCache.get(key);
  if (allowInactive && ctx.dirInactive?.has(convId)) {
    const cached = ctx.dirInactive.get(convId);
    if (cached < ctx.cutoffMs) { ctx.mtimeCache.set(key, cached); return cached; }
  }
  const convStat = safeContainedStat(brainReal, safeContainedPath(brainReal, convId), true);
  if (!convStat) { ctx.dirInactive?.delete(convId); ctx.mtimeCache.set(key, 0); return 0; }
  ctx.validConvDirs.add(key);
  const txStat = safeContainedStat(brainReal, safeContainedPath(brainReal, convId, '.system_generated', 'logs', 'transcript.jsonl'), false);
  const mtime = Math.max(txStat ? txStat.mtimeMs : 0, swarmSignature(brainReal, convId, ctx.sigCache).maxMtime || 0);
  ctx.mtimeCache.set(key, mtime);
  if (ctx.dirInactive && ctx.cutoffMs > 0) {
    if (mtime >= ctx.cutoffMs) ctx.dirInactive.delete(convId);
    else if (allowInactive && (mtime > 0 || convStat.mtimeMs < ctx.cutoffMs)) ctx.dirInactive.set(convId, mtime);
  }
  return mtime;
}

function withinWindow(brainReal, convId, ctx, allowInactive = false) {
  if (ctx.cutoffMs <= 0 || convId === ctx.currentConvId) return true;
  return convMtimeMs(brainReal, convId, ctx, allowInactive) >= ctx.cutoffMs;
}

function applyTranscriptToRecord(rec, brainReal, convId, tx, ctx) {
  const first = tx.firstStepAt > 0 && (!rec.firstStepAt || tx.firstStepAt < rec.firstStepAt) ? tx.firstStepAt : rec.firstStepAt;
  const bgRefMs = tx.newestBgTaskAt > 0 ? tx.newestBgTaskAt : tx.lastStepAt;
  const bgStale = ctx.nowMs > 0 && bgRefMs > 0 && ctx.nowMs - bgRefMs >= BG_TASK_STALE_MS;
  const bgTaskCount = !bgStale && tx.bgTaskCount > 0 ? tx.bgTaskCount : 0;
  const newestBgTaskAt = bgTaskCount > 0 ? tx.newestBgTaskAt : 0;
  Object.assign(rec, {
    stepCount: tx.stepCount, firstStepAt: first, lastStepAt: Math.max(rec.lastStepAt, tx.lastStepAt),
    prevStepType: tx.prevStepType, lastStepType: tx.lastStepType, lastToolName: tx.lastToolName, lastStatus: tx.lastStatus,
    lastHasToolCalls: tx.lastHasToolCalls, errorCount: tx.errorCount,
    selfCheckOpen: tx.selfCheckOpen, selfCheckCycle: tx.selfCheckCycle,
    endedOnSwarmWait: tx.endedOnSwarmWait, endedOnTerminalTool: tx.endedOnTerminalTool,
    bgTaskCount, newestBgTaskAt,
    truncated: tx.truncated,
  });
  for (const killedId of tx.killedChildIds) ctx.killedIds.add(killedId);
  for (const edge of tx.children) {
    if (edge.childId === convId) continue;
    if (!withinWindow(brainReal, edge.childId, ctx)) continue;
    mergeChildEdge(rec.children, edge.childId, edge);
    ctx.childQueue.push({ brainReal, convId: edge.childId });
  }
}

function applySwarmToRecord(rec, brainReal, convId, swarm, ctx) {
  rec.hasSwarm = true;
  rec.engine = 'swarm';
  if (swarm.title) rec.title = swarm.title;
  if (swarm.planTasks) rec.planTasks = swarm.planTasks;
  if (swarm.swarmCreatedAt > 0 && (!rec.swarmCreatedAt || swarm.swarmCreatedAt < rec.swarmCreatedAt)) rec.swarmCreatedAt = swarm.swarmCreatedAt;
  if (swarm.maxMtime > rec.lastStepAt) rec.lastStepAt = Math.round(swarm.maxMtime);
  for (const m of swarm.members) {
    if (m.convId === convId) { applySwarmMemberMeta(rec, m); continue; }
    if (!withinWindow(brainReal, m.convId, ctx)) continue;
    mergeChildEdge(rec.children, m.convId, { childId: m.convId, role: m.role || m.name, typeName: 'swarm', model: m.model, engine: 'swarm' });
    applySwarmMemberMeta(ensureRecord(ctx.records, m.convId), m);
    ctx.childQueue.push({ brainReal, convId: m.convId });
  }
}

function ingestConversation(brainReal, convId, ctx) {
  const key = `${brainReal}\0${convId}`;
  if (!ctx.validConvDirs.has(key) && !safeContainedStat(brainReal, safeContainedPath(brainReal, convId), true)) return false;
  ctx.validConvDirs.add(key);
  const txPath = safeContainedPath(brainReal, convId, '.system_generated', 'logs', 'transcript.jsonl');
  const tx = readTranscriptSummary(txPath, (p) => Boolean(safeContainedStat(brainReal, p, false)));
  const swarm = readSwarmSummary(brainReal, convId, ctx.sigCache);
  if (!tx && !swarm) return false;
  const rec = ensureRecord(ctx.records, convId);
  if (tx) applyTranscriptToRecord(rec, brainReal, convId, tx, ctx);
  if (swarm) applySwarmToRecord(rec, brainReal, convId, swarm, ctx);
  return true;
}

function collectRecords(appDataDirs, currentConvId, cutoffMs, nowMs) {
  const ctx = { records: new Map(), killedIds: new Set(), childQueue: [], mtimeCache: new Map(), sigCache: new Map(), validConvDirs: new Set(), dirInactive: null, currentConvId, cutoffMs, nowMs };
  const scanned = new Set();
  for (const appData of appDataDirs) {
    let brainReal;
    try { brainReal = realpathSync(join(appData, 'brain')); } catch { continue; }
    const snap = loadDirSnapshot(brainReal, nowMs);
    if (!snap) continue;
    ctx.dirInactive = snap.inactive;
    for (const entry of snap.entries) {
      if (!withinWindow(brainReal, entry, ctx, true)) continue;
      const key = `${brainReal}\0${entry}`;
      if (!scanned.has(key)) { scanned.add(key); ingestConversation(brainReal, entry, ctx); }
    }
  }
  ctx.dirInactive = null;
  while (ctx.childQueue.length > 0) {
    const { brainReal, convId } = ctx.childQueue.shift();
    const key = `${brainReal}\0${convId}`;
    if (scanned.has(key)) continue;
    scanned.add(key);
    if (!ingestConversation(brainReal, convId, ctx)) ensureRecord(ctx.records, convId);
  }
  for (const id of ctx.killedIds) {
    const rec = ctx.records.get(id);
    if (rec) rec.killed = true;
  }
  return ctx.records;
}

function isParkedSwarmMember(rec) {
  if (rec.lastStatus === 'RUNNING') return false;
  if (rec.endedOnSwarmWait) return true;
  if (rec.lastStepType === 'USER_INPUT' || rec.lastStepType === 'SYSTEM_MESSAGE') return false;
  if (rec.swarmWakeMode === 'mentions' && rec.swarmState !== 'working') {
    return rec.stepCount === 0 || (rec.lastStepType === 'PLANNER_RESPONSE' && !rec.lastHasToolCalls);
  }
  return rec.swarmState === 'waiting' || rec.swarmState === 'parked' || rec.swarmState === 'sleeping';
}

function computeSelfStatus(rec, nowMs, activeMs, stalledMs) {
  if (rec.killed) return 'KILLED';
  if (rec.lastStatus === 'ERROR') return 'ERROR';
  if (rec.endedOnTerminalTool) return 'DONE';
  if (rec.lastStatus === 'CANCELED' || rec.lastStatus === 'INVALID') return 'IDLE';
  // Empirical 382/383 mid-turn auto-compactions follow GENERIC/SYSTEM_MESSAGE; only USER_INPUT precedes manual /compact.
  if (rec.lastStepType === 'CHECKPOINT' && rec.lastStatus === 'DONE' && rec.prevStepType === 'USER_INPUT') return 'IDLE';
  if (rec.stepCount === 0 && !rec.hasSwarm) return 'IDLE';
  const ageMs = rec.lastStepAt > 0 ? Math.max(0, nowMs - rec.lastStepAt) : Infinity;
  const parked = isParkedSwarmMember(rec);
  const endedOnNoTool = rec.lastStepType === 'PLANNER_RESPONSE' && !rec.lastHasToolCalls && rec.lastStatus === 'DONE';
  if (endedOnNoTool && rec.bgTaskCount > 0) {
    const bgRefMs = rec.newestBgTaskAt > 0 ? rec.newestBgTaskAt : rec.lastStepAt;
    const bgAgeMs = bgRefMs > 0 ? Math.max(0, nowMs - bgRefMs) : Infinity;
    if (bgAgeMs < BG_TASK_STALE_MS) return bgAgeMs >= stalledMs * 6 ? 'STALLED' : 'ACTIVE';
  }
  const midTurn = !parked && (
    rec.lastStatus === 'RUNNING' || rec.lastStepType === 'GENERIC' || rec.lastStepType === 'SYSTEM_MESSAGE' ||
    rec.lastStepType === 'USER_INPUT' || (rec.lastStepType === 'PLANNER_RESPONSE' && rec.lastHasToolCalls)
  );
  if (midTurn) return ageMs >= stalledMs ? 'STALLED' : 'ACTIVE';
  if (endedOnNoTool) return 'DONE';
  return !parked && ageMs < activeMs ? 'ACTIVE' : 'IDLE';
}

function linkEdgesAndFindRoots(records, currentConvId) {
  const hasParent = new Set();
  for (const rec of records.values()) {
    for (const [childId, edge] of rec.children.entries()) {
      const child = records.get(childId);
      if (!child || childId === rec.convId) continue;
      hasParent.add(childId);
      if (edge.role) child.role = edge.role;
      if (edge.typeName && !child.typeName) child.typeName = edge.typeName;
      if (edge.model && !child.model) child.model = edge.model;
      if (edge.engine === 'swarm' || (child.engine === 'main' && edge.engine)) child.engine = edge.engine;
    }
  }
  const roots = [...records.values()].filter((r) => !hasParent.has(r.convId)).map((r) => r.convId);
  if (roots.length === 0 && records.size > 0) roots.push(records.has(currentConvId) ? currentConvId : records.keys().next().value);
  return roots;
}

function compareNodes(a, b) {
  if (a.containsCurrent !== b.containsCurrent) return a.containsCurrent ? -1 : 1;
  const pa = STATUS_PRIORITY[a.status] ?? 99;
  const pb = STATUS_PRIORITY[b.status] ?? 99;
  if (pa !== pb) return pa - pb;
  if (a.subtreeLastActivityAt !== b.subtreeLastActivityAt) return b.subtreeLastActivityAt - a.subtreeLastActivityAt;
  return a.convId.localeCompare(b.convId);
}

function buildNode(convId, records, selfStatuses, currentConvId, visiting, covered) {
  if (visiting.has(convId) || covered.has(convId)) return null;
  const rec = records.get(convId);
  if (!rec) return null;
  visiting.add(convId);
  covered.add(convId);
  const children = [...rec.children.keys()]
    .map((cid) => buildNode(cid, records, selfStatuses, currentConvId, visiting, covered))
    .filter(Boolean)
    .sort(compareNodes);
  visiting.delete(convId);
  let activeChildCount = 0;
  let subtreeLastActivityAt = rec.lastStepAt;
  let containsCurrent = convId === currentConvId;
  let hasAttention = false;
  let hasSelfCheck = rec.selfCheckOpen;
  for (const c of children) {
    if (ACTIVE_SUBTREE_STATUSES.has(c.status)) activeChildCount += 1;
    if (c.subtreeLastActivityAt > subtreeLastActivityAt) subtreeLastActivityAt = c.subtreeLastActivityAt;
    if (c.isCurrent || c.containsCurrent) containsCurrent = true;
    if (ATTENTION_STATUSES.has(c.status) || c.hasAttention) hasAttention = true;
    if (c.selfCheckOpen || c.hasSelfCheck) hasSelfCheck = true;
  }
  const selfStatus = selfStatuses.get(convId) || 'IDLE';
  const status = selfStatus !== 'KILLED' && selfStatus !== 'ERROR' && activeChildCount > 0 ? 'WAITING_CHILDREN' : selfStatus;
  if (ATTENTION_STATUSES.has(status)) hasAttention = true;
  const shortId = convId.slice(0, 8);
  return {
    convId, label: rec.title || rec.role || (rec.hasSwarm ? `Swarm ${shortId}` : shortId),
    role: rec.role || (rec.hasSwarm ? 'coordinator' : ''), typeName: rec.typeName, model: rec.model,
    engine: rec.hasSwarm ? 'swarm' : rec.engine, stepCount: rec.stepCount, lastStepAt: rec.lastStepAt,
    lastStepType: rec.lastStepType, lastToolName: rec.lastToolName, lastStatus: rec.lastStatus,
    errorCount: rec.errorCount, selfCheckOpen: rec.selfCheckOpen, selfCheckCycle: rec.selfCheckCycle,
    truncated: Boolean(rec.truncated), killed: rec.killed, activeChildCount, bgTaskCount: rec.killed ? 0 : rec.bgTaskCount, status,
    isCurrent: convId === currentConvId, containsCurrent, hasAttention, hasSelfCheck,
    subtreeLastActivityAt, children,
  };
}

function attachFlowEta(flow, records, nowMs, calibrator) {
  const wave = buildWaveStats(flow, records, nowMs);
  const rawEta = computeFlowEta({
    status: flow.status, startedAtMs: wave.startedAtMs,
    lastActivityAtMs: flow.subtreeLastActivityAt || flow.lastStepAt,
    activeChildCount: flow.activeChildCount, descendantCounts: wave.counts,
    planTasks: records.get(flow.convId)?.planTasks || null,
    hasRework: wave.hasRework, waveKey: wave.waveKey, engine: flow.engine,
  }, { nowMs });
  flow.eta = applyCalibration(rawEta, calibrator, flow.engine);
}

function summarizeFlows(flows) {
  const s = { flows: flows.length, totalNodes: 0, active: 0, waiting: 0, stalled: 0, error: 0, done: 0, idle: 0, killed: 0, selfCheckOpen: 0 };
  const visit = (n) => {
    s.totalNodes += 1;
    s[STATUS_SUMMARY_KEY[n.status] || 'idle'] += 1;
    if (n.selfCheckOpen) s.selfCheckOpen += 1;
    for (const c of n.children) visit(c);
  };
  for (const f of flows) visit(f);
  return s;
}

/** Scan configured appDataDirs and return structured, metadata-only agent flows. */
export function buildLandscape({
  appDataDirs = resolveAppDataDirs(), currentConvId = '', scope = 'all', windowMs = DEFAULT_WINDOW_MS,
  hideIdle = false, nowMs = Date.now(), stalledMs = DEFAULT_STALLED_MS, activeMs = DEFAULT_ACTIVE_MS,
  calibrationPath = '',
} = {}) {
  const safeCurrent = isValidConvId(currentConvId) ? currentConvId : '';
  const safeWindow = Number.isFinite(windowMs) && windowMs > 0 ? windowMs : 0;
  const records = collectRecords(appDataDirs, safeCurrent, safeWindow > 0 ? nowMs - safeWindow : 0, nowMs);
  const selfStatuses = new Map([...records.entries()].map(([id, rec]) => [id, computeSelfStatus(rec, nowMs, activeMs, stalledMs)]));
  const roots = linkEdgesAndFindRoots(records, safeCurrent);
  const covered = new Set();
  const flows = [];
  for (const id of [...roots, ...records.keys()]) {
    if (covered.has(id)) continue;
    const node = buildNode(id, records, selfStatuses, safeCurrent, new Set(), covered);
    if (node) flows.push(node);
  }
  const calibrator = calibrationPath ? createCalibrator(calibrationPath) : null;
  let filtered = scope === 'current' ? (safeCurrent ? flows.filter((f) => f.containsCurrent) : []) : flows;
  if (hideIdle) filtered = filtered.filter((f) => f.containsCurrent || f.hasAttention || f.hasSelfCheck);
  filtered.sort(compareNodes);
  for (const flow of filtered) attachFlowEta(flow, records, nowMs, calibrator);
  if (calibrator) {
    const filteredIds = new Set(filtered.map((f) => f.convId));
    const observed = [...filtered, ...flows.filter((f) => !filteredIds.has(f.convId) && calibrator.hasPending(f.convId))];
    calibrator.observeFlows(observed, { nowMs });
  }
  const summary = { ...summarizeFlows(filtered), eta: summarizeLandscapeEta(filtered) };
  return { generatedAt: nowMs, scope: scope === 'current' ? 'current' : 'all', windowMs: safeWindow, hideIdle: Boolean(hideIdle), currentConvId: safeCurrent, summary, flows: filtered };
}
