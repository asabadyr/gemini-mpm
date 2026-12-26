/**
 * Pure, zero-token range-based ETA estimator for multi-agent flows.
 * Honest bounded ranges only; never emits fake single-minute precision.
 */

export const MAX_ETA_MIN = 180;
export const WAVE_IDLE_GAP_MS = 30 * 60_000;
const YOUNG_ROOT_MS = 60 * 60_000;
const MIN_TASK_RATE = 0.5;
const MAX_TASK_RATE = 20;
const CONFIDENCE_RANK = { low: 0, 'low-med': 1, medium: 2 };
const TERMINAL_STATUSES = new Set(['DONE', 'IDLE', 'KILLED', 'ERROR']);
const ACTIVE_WAVE_STATUSES = new Set(['ACTIVE', 'WAITING_CHILDREN']);
const REWORK_WAVE_STATUSES = new Set(['ACTIVE', 'WAITING_CHILDREN', 'ERROR']);
const STATUS_SUMMARY_KEY = { ACTIVE: 'active', WAITING_CHILDREN: 'waiting', STALLED: 'stalled', ERROR: 'error', DONE: 'done', KILLED: 'killed' };

const clamp = (val, lo, hi) => Math.min(hi, Math.max(lo, val));

export function formatEtaLabel(minMin, maxMin, cappedOver) {
  if (cappedOver) return minMin >= MAX_ETA_MIN ? `ETA ~${MAX_ETA_MIN}+m` : `ETA ~${minMin}–${MAX_ETA_MIN}+m`;
  return minMin === maxMin ? `ETA ~${minMin}m` : `ETA ~${minMin}–${maxMin}m`;
}

function computeElapsedMin(startedAtMs, nowMs) {
  if (!Number.isFinite(startedAtMs) || startedAtMs <= 0) return 0;
  if (!Number.isFinite(nowMs) || nowMs <= startedAtMs) return 0;
  return (nowMs - startedAtMs) / 60_000;
}

function flattenDescendants(root) {
  const out = [];
  const stack = Array.isArray(root?.children) ? [...root.children] : [];
  while (stack.length > 0) {
    const node = stack.pop();
    if (!node) continue;
    out.push(node);
    if (Array.isArray(node.children)) {
      for (const child of node.children) stack.push(child);
    }
  }
  return out;
}

function selectCurrentWave(items, flowLastAt, nowMs) {
  if (items.length === 0) return [];
  items.sort((a, b) => a.startRef - b.startRef || a.endRef - b.endRef);
  let cluster = [];
  let clusterEnd = 0;
  for (const item of items) {
    if (cluster.length === 0 || item.startRef - clusterEnd > WAVE_IDLE_GAP_MS) {
      cluster = [item];
      clusterEnd = item.endRef;
    } else {
      cluster.push(item);
      if (item.endRef > clusterEnd) clusterEnd = item.endRef;
    }
  }
  const hasActive = cluster.some((it) => ACTIVE_WAVE_STATUSES.has(it.node.status));
  const refTime = flowLastAt > 0 ? flowLastAt : nowMs;
  if (!hasActive && clusterEnd > 0 && refTime - clusterEnd > WAVE_IDLE_GAP_MS) return [];
  return cluster;
}

/** Cluster descendants into the current wave and derive anchored timing and rework signals. */
export function buildWaveStats(flow, records, nowMs) {
  const rootRec = records.get(flow.convId);
  const flowLastAt = flow.subtreeLastActivityAt || flow.lastStepAt || 0;
  const items = [];
  for (const node of flattenDescendants(flow)) {
    const rec = records.get(node.convId);
    const firstAt = rec?.firstStepAt || 0;
    const lastAt = node.lastStepAt || rec?.lastStepAt || 0;
    const startRef = firstAt > 0 ? firstAt : lastAt;
    if (startRef <= 0) continue;
    const activeEnd = ACTIVE_WAVE_STATUSES.has(node.status) ? Math.max(node.subtreeLastActivityAt || 0, nowMs) : 0;
    items.push({ node, firstAt, startRef, endRef: Math.max(lastAt, startRef, activeEnd) });
  }
  const wave = selectCurrentWave(items, flowLastAt, nowMs);
  const counts = { total: 0, done: 0, killed: 0, active: 0, waiting: 0, stalled: 0, error: 0, idle: 0, leafActive: 0 };
  let waveFirstAt = 0;
  let hasRework = Boolean(flow.selfCheckOpen);
  for (const { node, firstAt } of wave) {
    counts.total += 1;
    counts[STATUS_SUMMARY_KEY[node.status] || 'idle'] += 1;
    if (node.status === 'ACTIVE' && (node.activeChildCount || 0) === 0) counts.leafActive += 1;
    if (firstAt > 0 && (!waveFirstAt || firstAt < waveFirstAt)) waveFirstAt = firstAt;
    if (node.selfCheckOpen || (REWORK_WAVE_STATUSES.has(node.status) && (node.errorCount || 0) > 0)) hasRework = true;
  }
  const swarmCreatedAt = rootRec?.swarmCreatedAt || 0;
  const rootFirstAt = rootRec?.firstStepAt || 0;
  const youngRoot = rootFirstAt > 0 && nowMs - rootFirstAt < YOUNG_ROOT_MS ? rootFirstAt : 0;
  const anchor = swarmCreatedAt > 0 ? swarmCreatedAt : (waveFirstAt > 0 ? waveFirstAt : youngRoot);
  const startedAtMs = anchor > 0 ? anchor : (flowLastAt > 60_000 ? flowLastAt - 60_000 : Math.max(1, nowMs - 60_000));
  const waveKey = anchor > 0 ? `w-${Math.round(anchor / 60_000)}` : 'w-cur';
  return { counts, startedAtMs, hasRework, waveKey };
}

function estimateFromPlanTasks(planTasks, elapsedRaw) {
  if (!planTasks || !Number.isFinite(planTasks.total) || planTasks.total <= 0) return null;
  if (!Number.isFinite(planTasks.done) || planTasks.done <= 0 || planTasks.done >= planTasks.total) return null;
  if (elapsedRaw < 0.5) return null;
  const rate = clamp(elapsedRaw / planTasks.done, MIN_TASK_RATE, MAX_TASK_RATE);
  const baseRemaining = (planTasks.total - planTasks.done) * rate;
  const remaining = baseRemaining + Math.max(1.5, baseRemaining * 0.15);
  return {
    minMin: Math.max(1, Math.floor(remaining * 0.75)),
    maxMin: Math.max(2, Math.ceil(remaining * 1.45)),
    confidence: 'medium',
    basis: `${planTasks.done}/${planTasks.total} tasks`,
  };
}

function estimateFromSubtree(dc, elapsedRaw) {
  const closed = (dc.done || 0) + (dc.killed || 0);
  const open = Number.isFinite(dc.leafActive) ? dc.leafActive : (dc.active || 0);
  const effectiveTotal = Number.isFinite(dc.leafActive) && (dc.waiting || 0) > 0
    ? Math.max(closed + open, (dc.total || 0) - (dc.waiting || 0))
    : (dc.total || 0);
  if (effectiveTotal < 2 || closed <= 0 || open <= 0) return null;
  const perNode = elapsedRaw >= 0.5 ? clamp(elapsedRaw / closed, 2, 12) : 4;
  const remaining = open * perNode;
  return {
    minMin: Math.max(1, Math.floor(remaining * 0.7)),
    maxMin: Math.max(2, Math.ceil(remaining * 1.5)),
    confidence: 'low-med',
    basis: `${closed}/${effectiveTotal} workers`,
  };
}

function estimateHeuristic(engine, activeCount, elapsedRaw) {
  const isOrchestrated = engine === 'swarm' || engine === 'teamwork';
  const baseMin = isOrchestrated ? 4 + activeCount * 1.0 : 2 + activeCount * 0.75;
  const baseMax = isOrchestrated ? 10 + activeCount * 1.5 : (engine === 'subagent' ? 6 : 5) + activeCount * 1.5;
  return {
    minMin: Math.max(1, Math.round(baseMin - elapsedRaw * 0.5)),
    maxMin: Math.max(4, Math.round(baseMax - elapsedRaw * 0.4)),
    confidence: 'low',
    basis: 'heuristic',
  };
}

function finalizeEstimate(est, flow, dc, elapsedMin, activeLeafCount) {
  const hasRework = typeof flow.hasRework === 'boolean'
    ? flow.hasRework
    : ((flow.errorCount || 0) > 0 || (dc.error || 0) > 0 || Boolean(flow.selfCheckOpen || flow.hasSelfCheck));
  const rawMax = hasRework ? Math.ceil(est.maxMin * 1.4) : est.maxMin;
  const basis = hasRework ? `${est.basis} + rework` : est.basis;
  const cappedOver = rawMax > MAX_ETA_MIN;
  const minMin = clamp(Math.round(est.minMin), 1, MAX_ETA_MIN);
  const maxMin = clamp(Math.round(rawMax), minMin, MAX_ETA_MIN);
  return {
    state: 'estimate',
    minMin,
    maxMin,
    elapsedMin,
    activeLeafCount,
    hasRework,
    doneTasks: flow.planTasks?.done ?? null,
    totalTasks: flow.planTasks?.total ?? null,
    confidence: est.confidence,
    basis,
    label: formatEtaLabel(minMin, maxMin, cappedOver),
    cappedOver,
    engine: flow.engine || 'main',
    waveKey: flow.waveKey || 'w-cur',
  };
}

/** Compute an honest range-based ETA object for a single root flow, or null if terminal. */
export function computeFlowEta(flow, { nowMs = Date.now() } = {}) {
  if (!flow || typeof flow !== 'object') return null;
  const dc = flow.descendantCounts || {};
  const activeDesc = (dc.active || 0) + (dc.waiting || 0);
  const activeChild = flow.activeChildCount || 0;
  if (TERMINAL_STATUSES.has(flow.status) && activeDesc === 0 && activeChild === 0) return null;

  const activeLeafCount = Number.isFinite(dc.leafActive)
    ? dc.leafActive
    : (activeDesc > 0 ? (dc.active || 0) : activeChild);
  const elapsedRaw = computeElapsedMin(flow.startedAtMs, nowMs);
  const elapsedMin = Math.round(elapsedRaw);
  if (flow.status === 'STALLED' && activeDesc === 0 && activeChild === 0) {
    return {
      state: 'stalled',
      minMin: null,
      maxMin: null,
      elapsedMin,
      activeLeafCount: 0,
      hasRework: false,
      doneTasks: flow.planTasks?.done ?? null,
      totalTasks: flow.planTasks?.total ?? null,
      confidence: 'low',
      basis: 'no recent progress',
      label: 'ETA: stalled',
    };
  }

  const est = estimateFromPlanTasks(flow.planTasks, elapsedRaw)
    || estimateFromSubtree(dc, elapsedRaw)
    || estimateHeuristic(flow.engine, Math.max(activeLeafCount, activeDesc > 0 ? (dc.active || 0) : activeChild), elapsedRaw);
  return finalizeEstimate(est, flow, dc, elapsedMin, activeLeafCount);
}

/** Aggregate ETAs across concurrent root flows using parallel max (never summing). */
export function summarizeLandscapeEta(flows) {
  if (!Array.isArray(flows) || flows.length === 0) return null;
  const etas = flows.map((f) => (f?.eta !== undefined ? f.eta : computeFlowEta(f))).filter(Boolean);
  if (etas.length === 0) return null;
  const estimates = etas.filter((e) => e.state === 'estimate');
  const stalled = etas.filter((e) => e.state === 'stalled');
  const elapsedMin = Math.max(...etas.map((e) => e.elapsedMin || 0));
  if (estimates.length === 0) {
    return {
      state: 'stalled', minMin: null, maxMin: null, elapsedMin, doneTasks: null, totalTasks: null,
      confidence: 'low', basis: stalled.length > 1 ? `${stalled.length} stalled flows` : 'no recent progress', label: 'ETA: stalled',
    };
  }
  const minMin = Math.max(...estimates.map((e) => e.minMin));
  const maxMin = Math.max(...estimates.map((e) => e.maxMin));
  const cappedOver = estimates.some((e) => Boolean(e.cappedOver) || String(e.label).includes('180+'));
  const confidence = estimates.reduce((b, e) => ((CONFIDENCE_RANK[e.confidence] ?? 0) > (CONFIDENCE_RANK[b] ?? 0) ? e.confidence : b), estimates[0].confidence);
  const taskFlows = estimates.filter((e) => Number.isFinite(e.totalTasks) && e.totalTasks > 0);
  const doneTasks = taskFlows.length > 0 ? taskFlows.reduce((s, e) => s + (e.doneTasks || 0), 0) : null;
  const totalTasks = taskFlows.length > 0 ? taskFlows.reduce((s, e) => s + e.totalTasks, 0) : null;
  const basis = `${estimates.length} active flow${estimates.length > 1 ? 's' : ''}${stalled.length > 0 ? ` (${stalled.length} stalled)` : ''}`;
  return { state: 'estimate', minMin, maxMin, elapsedMin, doneTasks, totalTasks, confidence, basis, label: formatEtaLabel(minMin, maxMin, cappedOver) };
}
