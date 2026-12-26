/**
 * Incremental transcript.jsonl parser with exact step_index tool pairing.
 * Extracts only metadata (no prompts, message bodies, args, paths, or secrets).
 */
import { closeSync, fstatSync, openSync, readSync, statSync } from 'node:fs';
import { detectSelfCheck } from './self_check.mjs';

export const MAX_FILE_BYTES = 32 * 1024 * 1024;
export const MAX_CACHE_ENTRIES = 4096;
const HEAD_SLICE_BYTES = 512 * 1024, TAIL_SLICE_BYTES = 4 * 1024 * 1024, ANCHOR_BYTES = 64;
const MAX_LABEL_LEN = 120, MAX_TOKEN_LEN = 64, MAX_OPEN_BG_TASKS = 64, BG_TASK_STALE_MS = 2 * 3600_000;
const SPAWN_MARKER = 'Created the following subagent:', NOT_ACTIVE_MARKER = 'is not an active subagent';
const CLAUSE_SPLIT_RE = /[\r\n;]+|(?<=\.)\s+/;
const FOREIGN_TOKEN_RE = /"([a-zA-Z0-9][a-zA-Z0-9_-]{0,95})"|'([a-zA-Z0-9][a-zA-Z0-9_-]{0,95})'|\b[a-zA-Z0-9]+(?:[-_][a-zA-Z0-9]+)+\b|\b(?=[a-zA-Z0-9]*[a-zA-Z])(?=[a-zA-Z0-9]*[0-9])[a-zA-Z0-9]{4,}\b|\b\d{4,}\b/g;
const CONV_ID_RE = /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}$/;
const TASK_ID_RE = /^(?:[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}\/)?task-\d{1,12}$/;
const BG_TASK_START_RE = /task id:\s*(?:"([^"\r\n]+)"|([A-Za-z0-9_.-]+\/task-\d+|task-\d+))/i;
const BG_TASK_RESTART_RE = /All your (?:subagents and )?background tasks have been stopped due to server restart/i;
const BG_TASK_DONE_RE = /Task id\s+"([^"\r\n]+)"\s+(?:finished|was cance[l]{1,2}ed|exited|failed|terminated)\b/gi;
const MSG_HEADER_SENDER_RE = /(?:^|\n)\[Message\][^\n]*?\bsender=([^\s\]]+)/i;
const BG_TASK_SENDER_RE = /(?:^|[\s[])sender=([A-Za-z0-9_.-]+\/task-\d+|task-\d+)\b([^\n]{0,240})/gi;
const BG_TASK_SENDER_END_RE = /\b(?:finished with result|was cance[l]{1,2}ed)\b/i;
const BG_TASK_STILL_RUNNING_RE = /\bBackground command is still running\b/i;
const UUID_ID_RE = /"conversationId"\s*:\s*"([^"]+)"/g;
const SECRET_SRC = '(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{12,}|AIza[0-9A-Za-z_-]{16,}|xox[baprs]-[A-Za-z0-9-]{10,}|npm_[A-Za-z0-9]{12,}|Bearer\\s+\\S+|-----BEGIN [A-Z ]*PRIVATE KEY-----)';
const SECRET_REPLACE_RE = new RegExp(SECRET_SRC, 'gi'), SECRET_TEST_RE = new RegExp(SECRET_SRC, 'i');
const transcriptCache = new Map();

export const safeStat = (fp) => { try { return statSync(fp); } catch { return null; } };
export const transcriptCacheSize = () => transcriptCache.size;
export const lruSet = (map, k, v) => { map.delete(k); map.set(k, v); if (map.size > MAX_CACHE_ENTRIES) map.delete(map.keys().next().value); };
export const isValidConvId = (id) => typeof id === 'string' && !id.includes('\0') && !id.includes('..') && CONV_ID_RE.test(id);
export const isValidTaskId = (id) => typeof id === 'string' && !id.includes('\0') && !id.includes('..') && TASK_ID_RE.test(id);

export function unquoteArg(raw) {
  if (typeof raw !== 'string') return '';
  const s = raw.trim();
  if (s.length >= 2 && s[0] === '"' && s[s.length - 1] === '"') {
    try { const p = JSON.parse(s); if (typeof p === 'string') return p; } catch { return s.slice(1, -1); }
  }
  return s;
}

export function cleanLabel(raw, maxLen = MAX_LABEL_LEN) {
  const s = unquoteArg(raw).replace(/[\x00-\x1f\x7f]+/g, ' ').replace(/\s+/g, ' ').replace(SECRET_REPLACE_RE, '[redacted]').trim();
  return s.length > maxLen ? `${s.slice(0, maxLen - 1)}…` : s;
}

export function cleanToken(raw, maxLen = MAX_TOKEN_LEN) {
  const s = unquoteArg(raw).replace(/[^a-zA-Z0-9._:@/-]+/g, ' ').replace(/\s+/g, ' ').trim();
  return !s || SECRET_TEST_RE.test(s) ? '' : (s.length > maxLen ? s.slice(0, maxLen) : s);
}

export function parseEpochMs(raw) {
  if (typeof raw === 'number' && Number.isFinite(raw) && raw > 0) return raw < 1e12 ? Math.round(raw * 1000) : Math.round(raw);
  if (typeof raw === 'string' && raw.trim()) {
    const n = Number(raw);
    if (Number.isFinite(n) && n > 0) return n < 1e12 ? Math.round(n * 1000) : Math.round(n);
    const parsed = Date.parse(raw);
    if (Number.isFinite(parsed) && parsed > 0) return parsed;
  }
  return 0;
}

export function mergeChildEdge(childrenMap, childId, incoming) {
  const prev = childrenMap.get(childId);
  childrenMap.set(childId, prev ? {
    childId, role: incoming.role || prev.role, typeName: incoming.typeName || prev.typeName,
    model: incoming.model || prev.model, engine: incoming.engine === 'swarm' ? 'swarm' : prev.engine,
  } : incoming);
}

const createState = () => ({
  parsedLines: 0, stepCount: 0, firstStepAt: 0, lastStepAt: 0, prevStepType: '', lastStepType: '', lastToolName: '', lastPairedTool: '',
  lastStatus: '', lastHasToolCalls: false, errorCount: 0, selfCheckOpen: false, selfCheckCycle: null,
  plannerStep: null, plannerCalls: [], genericOrdinal: 0, lastResults: [], lastResultCount: 0,
  lastSwarmWaitIdx: -1, endedOnSwarmWait: false, endedOnTerminalTool: false, openBgTasks: Object.create(null),
});
const cloneState = (s) => ({
  ...s, plannerCalls: s.plannerCalls.slice(), lastResults: s.lastResults.slice(),
  openBgTasks: Object.assign(Object.create(null), s.openBgTasks),
});
function resetTurn(s) {
  Object.assign(s, { plannerStep: null, plannerCalls: [], genericOrdinal: 0, lastResults: [], lastResultCount: 0, lastSwarmWaitIdx: -1, lastPairedTool: '', endedOnSwarmWait: false, endedOnTerminalTool: false });
}

function isDaemonCall(call) {
  const args = call?.args;
  if (!args || typeof args !== 'object') return false;
  const raw = args.IsDaemon ?? args.isDaemon;
  if (raw === true) return true;
  return unquoteArg(typeof raw === 'string' ? raw : '').trim().toLowerCase() === 'true';
}

function addOpenBgTask(openBgTasks, rawId, startedAtMs) {
  const taskId = unquoteArg(typeof rawId === 'string' ? rawId : '').trim();
  if (!isValidTaskId(taskId)) return;
  const keys = Object.keys(openBgTasks);
  if (!Object.hasOwn(openBgTasks, taskId) && keys.length >= MAX_OPEN_BG_TASKS) {
    let oldestKey = keys[0];
    for (const k of keys) if (openBgTasks[k] < openBgTasks[oldestKey]) oldestKey = k;
    delete openBgTasks[oldestKey];
  }
  openBgTasks[taskId] = startedAtMs > 0 ? startedAtMs : 0;
}

function taskIdsShareScope(rawA, rawB) {
  const a = unquoteArg(typeof rawA === 'string' ? rawA : '').trim();
  const b = unquoteArg(typeof rawB === 'string' ? rawB : '').trim();
  if (!isValidTaskId(a) || !isValidTaskId(b)) return false;
  if (a === b) return true;
  const slashA = a.lastIndexOf('/'), slashB = b.lastIndexOf('/');
  if ((slashA >= 0) === (slashB >= 0)) return false;
  return (slashA >= 0 ? a.slice(slashA + 1) : a) === (slashB >= 0 ? b.slice(slashB + 1) : b);
}

function removeOpenBgTask(openBgTasks, rawId) {
  const taskId = unquoteArg(typeof rawId === 'string' ? rawId : '').trim();
  if (!isValidTaskId(taskId)) return;
  if (Object.hasOwn(openBgTasks, taskId)) { delete openBgTasks[taskId]; return; }
  if (taskId.includes('/')) return;
  for (const k of Object.keys(openBgTasks)) if (k.endsWith(`/${taskId}`)) delete openBgTasks[k];
}

function summarizeOpenBgTasks(openBgTasks, refNowMs) {
  let bgTaskCount = 0, oldestBgTaskAt = 0, newestBgTaskAt = 0;
  for (const key of Object.keys(openBgTasks)) {
    if (!Object.hasOwn(openBgTasks, key)) continue;
    const ts = openBgTasks[key] || 0;
    if (refNowMs > 0 && ts > 0 && refNowMs - ts >= BG_TASK_STALE_MS) continue;
    bgTaskCount += 1;
    if (ts > 0 && (!oldestBgTaskAt || ts < oldestBgTaskAt)) oldestBgTaskAt = ts;
    if (ts > newestBgTaskAt) newestBgTaskAt = ts;
  }
  return { bgTaskCount, oldestBgTaskAt, newestBgTaskAt };
}

function isUiOnlySystemMessage(obj) {
  const type = cleanToken(obj.type || obj.stepType || '').toUpperCase();
  const source = cleanToken(obj.source || '').toUpperCase();
  const status = cleanToken(obj.status || obj.stepStatus || '').toUpperCase();
  const hasContent = typeof obj.content === 'string' ? obj.content.length > 0 : obj.content !== undefined && obj.content !== null;
  return type === 'SYSTEM_MESSAGE' && source === 'SYSTEM_SDK' && status === 'DONE' && !hasContent && !(Array.isArray(obj.media) && obj.media.length > 0) && !obj.error;
}

function extractSpawnedIds(content) {
  const out = [];
  for (let from = 0; from < content.length;) {
    const idx = content.indexOf(SPAWN_MARKER, from);
    if (idx < 0) break;
    const slice = content.slice(idx + SPAWN_MARKER.length);
    const next = slice.indexOf(SPAWN_MARKER);
    const block = next >= 0 ? slice.slice(0, next) : slice.slice(0, 4096);
    UUID_ID_RE.lastIndex = 0;
    let m;
    while ((m = UUID_ID_RE.exec(block)) !== null) if (isValidConvId(m[1])) out.push(m[1]);
    from = idx + SPAWN_MARKER.length;
  }
  return out;
}

function parseConvIdList(raw) {
  if (Array.isArray(raw)) return raw;
  if (typeof raw !== 'string' || !raw.trim()) return [];
  try {
    const parsed = JSON.parse(raw.trim());
    if (Array.isArray(parsed)) return parsed;
    if (typeof parsed === 'string') { const inner = JSON.parse(parsed); return Array.isArray(inner) ? inner : [inner]; }
  } catch { return isValidConvId(unquoteArg(raw)) ? [unquoteArg(raw)] : []; }
  return [];
}

function extractKilledIds(args, childrenMap) {
  if (!args || typeof args !== 'object') return [];
  const action = cleanToken(args.Action ?? args.action ?? '').toLowerCase();
  if (action === 'kill_all') return [...childrenMap.keys()];
  if (action !== 'kill') return [];
  return parseConvIdList(args.ConversationIds ?? args.conversationIds)
    .map((x) => unquoteArg(typeof x === 'string' ? x : '')).filter(isValidConvId);
}

const isIdMentioned = (text, id) => new RegExp(`(?:^|[^a-zA-Z0-9_-])${id}(?:[^a-zA-Z0-9_-]|$)`).test(text);
const hasDirectNotActive = (text, id) => new RegExp(`(?:^|[^a-zA-Z0-9_-])${id}["'\\s:]+is\\s+not\\s+an\\s+active\\s+subagent`, 'i').test(text);

function hasForeignIdToken(clause, expectedId) {
  FOREIGN_TOKEN_RE.lastIndex = 0;
  let m;
  while ((m = FOREIGN_TOKEN_RE.exec(clause)) !== null) {
    const tok = m[1] || m[2] || m[0];
    if (tok !== expectedId && isValidConvId(tok)) return true;
  }
  return false;
}

function extractKillIdsFromStep(call, status, content, childrenMap) {
  if (status === 'DONE') return extractKilledIds(call.args, childrenMap);
  if (status !== 'ERROR' || typeof content !== 'string') return [];
  const action = cleanToken(call?.args?.Action ?? call?.args?.action ?? '').toLowerCase();
  if (action !== 'kill') return [];
  const clauses = content.split(CLAUSE_SPLIT_RE).filter((c) => c.toLowerCase().includes(NOT_ACTIVE_MARKER));
  if (clauses.length === 0) return [];
  const requested = extractKilledIds(call.args, childrenMap);
  if (requested.length === 0) return [];
  const matched = new Set();
  for (const clause of clauses) {
    const mentioned = requested.filter((id) => isIdMentioned(clause, id));
    if (mentioned.length === 1) {
      if (hasDirectNotActive(clause, mentioned[0]) || !hasForeignIdToken(clause, mentioned[0])) matched.add(mentioned[0]);
    } else if (mentioned.length > 1) {
      for (const id of mentioned) if (hasDirectNotActive(clause, id)) matched.add(id);
    } else if (requested.length === 1 && !hasForeignIdToken(clause, requested[0])) {
      matched.add(requested[0]);
    }
  }
  return [...matched];
}

function handlePlannerStep(obj, idx, toolCalls, state) {
  resetTurn(state);
  state.plannerStep = Number.isInteger(idx) && idx >= 0 ? idx : null;
  state.plannerCalls = toolCalls;
  state.lastSwarmWaitIdx = toolCalls.findIndex((tc) => cleanToken(tc?.name || '') === 'swarm_wait');
  for (const tc of toolCalls) {
    const name = tc && typeof tc === 'object' ? cleanToken(tc.name || '') : '';
    if (name) state.lastToolName = name;
  }
  const check = detectSelfCheck(typeof obj.content === 'string' ? obj.content : '');
  if (check.hasHeading) { state.selfCheckOpen = check.open; state.selfCheckCycle = check.cycle; }
  else if (check.resolvedStandalone) { state.selfCheckOpen = false; state.selfCheckCycle = null; }
}

function handleSystemMessage(obj, state) {
  resetTurn(state);
  const content = typeof obj.content === 'string' ? obj.content : '';
  if (!content) return;
  const headerMatch = MSG_HEADER_SENDER_RE.exec(content);
  const headerSender = headerMatch ? headerMatch[1].trim() : '';
  const hasHeader = Boolean(headerSender);
  const senderIsSystem = headerSender.toLowerCase() === 'system';
  const senderIsTask = TASK_ID_RE.test(headerSender);
  if ((!hasHeader || senderIsSystem) && BG_TASK_RESTART_RE.test(content)) {
    state.openBgTasks = Object.create(null);
    return;
  }
  if (!hasHeader || senderIsSystem || senderIsTask) {
    for (const m of content.matchAll(BG_TASK_DONE_RE)) {
      if (senderIsTask && !taskIdsShareScope(m[1], headerSender)) continue;
      removeOpenBgTask(state.openBgTasks, m[1]);
    }
  }
  if (hasHeader && !senderIsTask) return;
  for (const m of content.matchAll(BG_TASK_SENDER_RE)) {
    const tail = m[2] || '';
    if (senderIsTask && !taskIdsShareScope(m[1], headerSender)) continue;
    if (!BG_TASK_STILL_RUNNING_RE.test(tail) && BG_TASK_SENDER_END_RE.test(tail)) removeOpenBgTask(state.openBgTasks, m[1]);
  }
}

function handleGenericStep(obj, idx, status, createdAt, state, childrenMap, killedIds) {
  const byIndex = Number.isInteger(idx) && idx >= 0 && Number.isInteger(state.plannerStep);
  const slot = byIndex ? idx - state.plannerStep - 1 : state.genericOrdinal;
  const call = slot >= 0 && slot < state.plannerCalls.length ? state.plannerCalls[slot] : null;
  state.genericOrdinal += 1;
  const callName = call && typeof call === 'object' ? cleanToken(call.name || '') : '';
  if (slot >= 0) { if (!state.lastResults[slot]) state.lastResultCount += 1; state.lastResults[slot] = { status, name: callName }; }
  state.lastPairedTool = callName;
  if (callName) state.lastToolName = callName;
  const batchDone = state.plannerCalls.length > 0 && state.lastResultCount >= state.plannerCalls.length;
  state.endedOnSwarmWait = state.lastSwarmWaitIdx >= 0 && batchDone && state.lastResults[state.lastSwarmWaitIdx]?.status === 'DONE';
  state.endedOnTerminalTool = batchDone && !state.lastResults.some((r) => r?.status === 'RUNNING') && status === 'DONE' && (callName === 'finish' || callName === 'send_message');
  if (callName === 'manage_subagents') {
    for (const id of extractKillIdsFromStep(call, status, obj.content, childrenMap)) killedIds.add(id);
    return;
  }
  if (callName === 'manage_task') {
    if (status === 'DONE' && cleanToken(call?.args?.Action ?? call?.args?.action ?? '').toLowerCase() === 'kill') {
      removeOpenBgTask(state.openBgTasks, call?.args?.TaskId ?? call?.args?.taskId);
    }
    return;
  }
  if (status === 'RUNNING') {
    if (callName !== 'schedule' && !isDaemonCall(call) && typeof obj.content === 'string') {
      const m = BG_TASK_START_RE.exec(obj.content);
      if (m) addOpenBgTask(state.openBgTasks, m[1] || m[2], createdAt || state.lastStepAt);
    }
    return;
  }
  if (status !== 'DONE') return;
  if (callName === 'invoke_subagent' && typeof obj.content === 'string' && obj.content.includes(SPAWN_MARKER)) {
    const a = call.args && typeof call.args === 'object' ? call.args : {};
    const typeName = cleanToken(a.TypeName ?? a.typeName ?? '');
    const meta = { role: cleanLabel(a.Role ?? a.role ?? ''), typeName, model: cleanToken(a.Model ?? a.model ?? ''), engine: typeName.toLowerCase() === 'teamwork' ? 'teamwork' : 'subagent' };
    for (const childId of extractSpawnedIds(obj.content)) { killedIds.delete(childId); mergeChildEdge(childrenMap, childId, { childId, ...meta }); }
  }
}

function processLine(line, state, childrenMap, killedIds) {
  if (!line || !line.trim()) return;
  let obj; try { obj = JSON.parse(line); } catch { return; }
  if (!obj || typeof obj !== 'object') return;
  state.parsedLines += 1;
  const rawIdx = obj.step_index ?? obj.stepIndex;
  const idx = Number.isFinite(rawIdx) && rawIdx >= 0 ? Math.floor(rawIdx) : null;
  if (idx !== null) state.stepCount = Math.max(state.stepCount, idx + 1);
  if (isUiOnlySystemMessage(obj)) return;
  const type = cleanToken(obj.type || obj.stepType || '').toUpperCase();
  const status = cleanToken(obj.status || obj.stepStatus || '').toUpperCase();
  const createdAt = parseEpochMs(obj.created_at ?? obj.createdAt ?? obj.timestamp);
  if (createdAt > 0 && (!state.firstStepAt || createdAt < state.firstStepAt)) state.firstStepAt = createdAt;
  if (createdAt > state.lastStepAt) state.lastStepAt = createdAt;
  if (status === 'ERROR' || status === 'FAILED') state.errorCount += 1;
  const toolCalls = Array.isArray(obj.tool_calls) ? obj.tool_calls : (Array.isArray(obj.toolCalls) ? obj.toolCalls : []);
  Object.assign(state, { prevStepType: state.lastStepType, lastStepType: type, lastStatus: status, lastHasToolCalls: toolCalls.length > 0 });
  if (type === 'PLANNER_RESPONSE') handlePlannerStep(obj, idx, toolCalls, state);
  else if (type === 'GENERIC') handleGenericStep(obj, idx, status, createdAt, state, childrenMap, killedIds);
  else if (type === 'SYSTEM_MESSAGE') handleSystemMessage(obj, state);
  else resetTurn(state);
}

function readExactBytes(fd, length, position) {
  if (length <= 0) return Buffer.alloc(0);
  const buf = Buffer.allocUnsafe(length);
  for (let total = 0; total < length;) {
    const n = readSync(fd, buf, total, length - total, position + total);
    if (n <= 0) return null;
    total += n;
  }
  return buf;
}

function nextAnchor(prev, slice, completeLen, fromHead) {
  if (fromHead) return prev.length >= ANCHOR_BYTES || completeLen <= 0 ? prev : Buffer.from(Buffer.concat([prev, slice.subarray(0, completeLen)]).subarray(0, ANCHOR_BYTES));
  if (completeLen >= ANCHOR_BYTES) return Buffer.from(slice.subarray(completeLen - ANCHOR_BYTES, completeLen));
  const keep = Buffer.concat([prev, slice.subarray(0, completeLen)]);
  return Buffer.from(keep.subarray(Math.max(0, keep.length - ANCHOR_BYTES)));
}

function processBufferLines(buf, state, childrenMap, killedIds) {
  for (let pos = 0; pos < buf.length;) {
    const nl = buf.indexOf(0x0a, pos);
    const end = nl < 0 ? buf.length : nl;
    if (end > pos) processLine(buf.toString('utf-8', pos, end), state, childrenMap, killedIds);
    pos = end + 1;
  }
}

const normalizeStatus = (raw) => (raw === 'ERROR' || raw === 'FAILED') ? 'ERROR' : (['RUNNING', 'DONE', 'CANCELED', 'INVALID'].includes(raw) ? raw : '');

function buildParsed(state, childrenMap, killedIds, mtimeMs, truncated) {
  const { bgTaskCount, oldestBgTaskAt, newestBgTaskAt } = summarizeOpenBgTasks(state.openBgTasks, state.lastStepAt);
  return {
    stepCount: Math.max(state.stepCount, state.parsedLines), firstStepAt: state.firstStepAt, lastStepAt: state.lastStepAt || Math.round(mtimeMs),
    prevStepType: state.prevStepType, lastStepType: state.lastStepType, lastToolName: state.lastToolName, lastStatus: normalizeStatus(state.lastStatus),
    lastHasToolCalls: state.lastHasToolCalls, errorCount: state.errorCount, selfCheckOpen: state.selfCheckOpen,
    selfCheckCycle: state.selfCheckCycle, endedOnSwarmWait: state.endedOnSwarmWait, endedOnTerminalTool: state.endedOnTerminalTool,
    bgTaskCount, oldestBgTaskAt, newestBgTaskAt,
    truncated, children: [...childrenMap.values()], killedChildIds: [...killedIds],
  };
}

function parseRemainderView(rem, state, childrenMap, killedIds, mtimeMs) {
  const s = rem.length ? cloneState(state) : state;
  const c = rem.length ? new Map(childrenMap) : childrenMap;
  const k = rem.length ? new Set(killedIds) : killedIds;
  if (rem.length) processBufferLines(rem, s, c, k);
  return buildParsed(s, c, k, mtimeMs, false);
}

function readTruncatedTranscript(fd, fs) {
  const head = readExactBytes(fd, Math.min(HEAD_SLICE_BYTES, fs.size), 0)?.toString('utf-8') ?? '';
  const tailLen = Math.min(TAIL_SLICE_BYTES, fs.size);
  const tail = readExactBytes(fd, tailLen, Math.max(0, fs.size - tailLen))?.toString('utf-8') ?? '';
  const hCut = head.lastIndexOf('\n'), tCut = tail.indexOf('\n');
  const state = createState(), childrenMap = new Map(), killedIds = new Set();
  for (const text of [hCut >= 0 ? head.slice(0, hCut) : '', tCut >= 0 ? tail.slice(tCut + 1) : '']) {
    resetTurn(state);
    for (const line of text.split('\n')) processLine(line, state, childrenMap, killedIds);
  }
  return { mtimeMs: fs.mtimeMs, size: fs.size, ino: fs.ino, truncated: true, readOffset: 0, headAnchor: Buffer.alloc(0), tailAnchor: Buffer.alloc(0), parsed: buildParsed(state, childrenMap, killedIds, fs.mtimeMs, true) };
}

function readFullTranscript(fd, fs) {
  const buf = readExactBytes(fd, fs.size, 0);
  if (!buf) return null;
  const lastNl = buf.lastIndexOf(0x0a), readOffset = lastNl >= 0 ? lastNl + 1 : 0;
  const state = createState(), childrenMap = new Map(), killedIds = new Set();
  if (lastNl >= 0) processBufferLines(buf.subarray(0, readOffset), state, childrenMap, killedIds);
  const headAnchor = Buffer.from(buf.subarray(0, Math.min(ANCHOR_BYTES, readOffset)));
  const tailAnchor = Buffer.from(buf.subarray(Math.max(0, readOffset - ANCHOR_BYTES), readOffset));
  return { mtimeMs: fs.mtimeMs, size: fs.size, ino: fs.ino, truncated: false, readOffset, headAnchor, tailAnchor, state, childrenMap, killedIds, parsed: parseRemainderView(buf.subarray(readOffset), state, childrenMap, killedIds, fs.mtimeMs) };
}

function tryIncrementalRead(fd, fs, hit) {
  if (hit.truncated || fs.size > MAX_FILE_BYTES || fs.ino !== hit.ino || fs.size < hit.size || hit.readOffset <= 0 || hit.readOffset > fs.size) return null;
  const head = hit.headAnchor.length ? readExactBytes(fd, hit.headAnchor.length, 0) : Buffer.alloc(0);
  const tail = hit.tailAnchor.length ? readExactBytes(fd, hit.tailAnchor.length, hit.readOffset - hit.tailAnchor.length) : Buffer.alloc(0);
  if (!head?.equals(hit.headAnchor) || !tail?.equals(hit.tailAnchor)) return null;
  const slice = readExactBytes(fd, fs.size - hit.readOffset, hit.readOffset);
  if (!slice) return null;
  const lastNl = slice.lastIndexOf(0x0a);
  if (lastNl >= 0) {
    processBufferLines(slice.subarray(0, lastNl + 1), hit.state, hit.childrenMap, hit.killedIds);
    hit.headAnchor = nextAnchor(hit.headAnchor, slice, lastNl + 1, true);
    hit.tailAnchor = nextAnchor(hit.tailAnchor, slice, lastNl + 1, false);
    hit.readOffset += lastNl + 1;
  }
  return { ...hit, mtimeMs: fs.mtimeMs, size: fs.size, ino: fs.ino, parsed: parseRemainderView(slice.subarray(lastNl + 1), hit.state, hit.childrenMap, hit.killedIds, fs.mtimeMs) };
}

/** Read and cache a transcript summary using incremental byte-offset tailing. */
export function readTranscriptSummary(filePath, isAllowed) {
  const st = filePath && isAllowed(filePath) ? safeStat(filePath) : null;
  if (!st || !st.isFile()) { if (filePath) transcriptCache.delete(filePath); return null; }
  const hit = transcriptCache.get(filePath);
  if (hit && hit.mtimeMs === st.mtimeMs && hit.size === st.size && hit.ino === st.ino) { lruSet(transcriptCache, filePath, hit); return hit.parsed; }
  let fd = -1;
  try {
    fd = openSync(filePath, 'r');
    const fs = fstatSync(fd);
    if (!fs.isFile()) { transcriptCache.delete(filePath); return null; }
    const entry = fs.size > MAX_FILE_BYTES ? readTruncatedTranscript(fd, fs) : ((hit && tryIncrementalRead(fd, fs, hit)) || readFullTranscript(fd, fs));
    if (!entry) { transcriptCache.delete(filePath); return null; }
    lruSet(transcriptCache, filePath, entry);
    return entry.parsed;
  } catch { transcriptCache.delete(filePath); return null; }
  finally { if (fd >= 0) { try { closeSync(fd); } catch {} } }
}
