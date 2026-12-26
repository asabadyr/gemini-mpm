import { after, describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import {
  appendFileSync, closeSync, existsSync, ftruncateSync, mkdtempSync, mkdirSync, openSync,
  readFileSync, rmSync, symlinkSync, unlinkSync, utimesSync, writeFileSync,
} from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import vm from 'node:vm';
import { buildLandscape, isValidConvId } from '../sidecars/landscape/scanner.mjs';
import { computeFlowEta, summarizeLandscapeEta } from '../sidecars/landscape/eta.mjs';
import { applyCalibration, createCalibrator, etaBucketKey } from '../sidecars/landscape/eta_calibrator.mjs';
import { MAX_FILE_BYTES, readTranscriptSummary, transcriptCacheSize } from '../sidecars/landscape/transcript_parser.mjs';
import { detectSelfCheck } from '../sidecars/landscape/self_check.mjs';

const tempDirs = [];
const LANDSCAPE_DIR = fileURLToPath(new URL('../sidecars/landscape', import.meta.url));

const MOCK_SIDECAR_SDK_SRC = `
import { createServer } from 'node:http';

export class Response {
  constructor(body, { contentType = 'text/plain', status = 200, headers } = {}) {
    this.body = body;
    this.contentType = contentType;
    this.status = status;
    this.headers = headers;
  }
}

export class SidecarApp {
  #port = parseInt(process.env.ANTIGRAVITY_SIDECAR_WEB_PORT || '0', 10);
  #token = process.env.ANTIGRAVITY_SIDECAR_UI_TOKEN || '';
  #pages = new Map();
  #apis = new Map();
  #server;
  get config() {
    return {
      projectId: process.env.ANTIGRAVITY_PROJECT_ID,
      conversationId: process.env.ANTIGRAVITY_CONVERSATION_ID,
    };
  }
  page(path, handler) { this.#pages.set(path, handler); }
  api(path, handler, method = 'POST') {
    if (!this.#apis.has(path)) this.#apis.set(path, new Map());
    this.#apis.get(path).set(method.toUpperCase(), handler);
  }
  run() {
    const server = createServer(async (req, res) => {
      const url = new URL(req.url, 'http://127.0.0.1:' + this.#port);
      if (req.method !== 'GET' && this.#token) {
        const provided = req.headers['x-sidecar-token'] || url.searchParams.get('token');
        if (provided !== this.#token) {
          res.writeHead(401, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'unauthorized' }));
          return;
        }
      }
      if (req.method === 'GET' && this.#pages.has(url.pathname)) {
        const result = await this.#pages.get(url.pathname)();
        if (result instanceof Response) {
          res.writeHead(result.status || 200, { 'Content-Type': result.contentType, ...result.headers });
          res.end(result.body);
          return;
        }
        res.writeHead(200, { 'Content-Type': 'text/html' });
        res.end(result);
        return;
      }
      if (this.#apis.has(url.pathname)) {
        const methodMap = this.#apis.get(url.pathname);
        if (!methodMap.has(req.method)) {
          res.writeHead(405, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'Method Not Allowed' }));
          return;
        }
        let body = '';
        req.on('data', (c) => { body += c; });
        req.on('end', async () => {
          try {
            const data = Object.fromEntries([...url.searchParams.entries()].filter(([k]) => k.toLowerCase() !== 'token'));
            if (body) Object.assign(data, JSON.parse(body));
            const result = await methodMap.get(req.method)(data);
            if (result instanceof Response) {
              res.writeHead(result.status || 200, { 'Content-Type': result.contentType, ...result.headers });
              res.end(result.body);
              return;
            }
            res.writeHead(200, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify(result));
          } catch (err) {
            res.writeHead(500, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify({ error: err.message }));
          }
        });
        return;
      }
      res.writeHead(404);
      res.end('Not found');
    });
    return new Promise((resolve) => {
      this.#server = server.listen(this.#port, '127.0.0.1', () => {
        console.log('[sidecar] listening on 127.0.0.1:' + server.address().port);
        resolve(server);
      });
    });
  }
}
`;

function createAppData() {
  const dir = mkdtempSync(join(tmpdir(), 'agy-landscape-test-'));
  mkdirSync(join(dir, 'brain'), { recursive: true });
  tempDirs.push(dir);
  return dir;
}

function writeTranscript(appData, convId, lines, mtimeMs) {
  const logDir = join(appData, 'brain', convId, '.system_generated', 'logs');
  mkdirSync(logDir, { recursive: true });
  const filePath = join(logDir, 'transcript.jsonl');
  const content = lines.map((obj) => JSON.stringify(obj)).join('\n') + '\n';
  writeFileSync(filePath, content, 'utf-8');
  if (mtimeMs !== undefined) {
    const dt = new Date(mtimeMs);
    utimesSync(filePath, dt, dt);
  }
  return filePath;
}

function writeSwarm(appData, convId, { members, plan, swarm }, mtimeMs) {
  const swDir = join(appData, 'brain', convId, '.system_generated', 'swarm');
  mkdirSync(swDir, { recursive: true });
  const files = [];
  if (members) files.push(['members.json', members]);
  if (plan) files.push(['plan.json', plan]);
  if (swarm) files.push(['swarm.json', swarm]);
  for (const [name, data] of files) {
    const fp = join(swDir, name);
    writeFileSync(fp, JSON.stringify(data), 'utf-8');
    if (mtimeMs !== undefined) utimesSync(fp, new Date(mtimeMs), new Date(mtimeMs));
  }
}

function invokeCall(role, typeName, model, promptText = 'TOP_SECRET_PROMPT_XYZ') {
  return {
    name: 'invoke_subagent',
    args: {
      Role: JSON.stringify(role),
      TypeName: JSON.stringify(typeName),
      Model: JSON.stringify(model),
      Prompt: JSON.stringify(promptText),
    },
  };
}

function invokeLine(stepIndex, createdAt, role, typeName, model, promptText) {
  return {
    step_index: stepIndex,
    created_at: new Date(createdAt).toISOString(),
    type: 'PLANNER_RESPONSE',
    status: 'DONE',
    thinking: 'HIDDEN_THINKING_CONTENT_999',
    tool_calls: [invokeCall(role, typeName, model, promptText)],
  };
}

function spawnResultLine(stepIndex, createdAt, childId, status = 'DONE') {
  return {
    step_index: stepIndex,
    created_at: new Date(createdAt).toISOString(),
    type: 'GENERIC',
    status,
    content: `Created the following subagent:\n{\n  "conversationId": "${childId}",\n  "logAbsoluteUri": "file:///secret/path/${childId}"\n}`,
  };
}

function getFreePort() {
  return new Promise((resolve, reject) => {
    const srv = createServer();
    srv.on('error', reject);
    srv.listen(0, '127.0.0.1', () => {
      const addr = srv.address();
      srv.close(() => resolve(addr.port));
    });
  });
}

after(() => {
  for (const dir of tempDirs) rmSync(dir, { recursive: true, force: true });
});

describe('agy-mpm-landscape scanner core & C-1/C-2 regressions', () => {
  it('pairs nested invoke_subagent by step_index without FIFO shift on failure', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    writeTranscript(appData, 'root-pair', [
      {
        step_index: 0, created_at: now - 60_000, type: 'PLANNER_RESPONSE', status: 'DONE',
        tool_calls: [invokeCall('Failed A', 'self', 'flash_lite'), invokeCall('Real B', 'teamwork', 'pro')],
      },
      spawnResultLine(1, now - 59_000, 'child-failed', 'ERROR'),
      spawnResultLine(2, now - 58_000, 'child-real', 'DONE'),
      { step_index: 3, created_at: now - 50_000, type: 'PLANNER_RESPONSE', status: 'DONE', content: 'Waiting.' },
    ], now - 50_000);
    writeTranscript(appData, 'child-real', [
      { step_index: 0, created_at: now - 5_000, type: 'GENERIC', status: 'DONE' },
    ], now - 5_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(res.flows.length, 1);
    const root = res.flows[0];
    assert.equal(root.status, 'WAITING_CHILDREN');
    assert.equal(root.activeChildCount, 1);
    assert.equal(root.children.length, 1);
    assert.equal(root.children[0].convId, 'child-real');
    assert.equal(root.children[0].role, 'Real B');
    assert.equal(root.children[0].typeName, 'teamwork');
    assert.equal(root.children[0].model, 'pro');
    assert.equal(root.children[0].engine, 'teamwork');
  });

  it('ignores spoofed SPAWN_MARKER text in run_command and read_file outputs', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    writeTranscript(appData, 'spoof-root', [
      {
        step_index: 0, created_at: now - 20_000, type: 'PLANNER_RESPONSE', status: 'DONE',
        tool_calls: [{ name: 'run_command', args: { CommandLine: 'cat log' } }, { name: 'read_file', args: { Path: '/x' } }],
      },
      spawnResultLine(1, now - 19_000, 'spoof-child-1', 'DONE'),
      spawnResultLine(2, now - 18_000, 'spoof-child-2', 'DONE'),
    ], now - 18_000);
    writeTranscript(appData, 'spoof-child-1', [{ step_index: 0, created_at: now - 10_000, type: 'GENERIC', status: 'DONE' }], now - 10_000);
    writeTranscript(appData, 'spoof-child-2', [{ step_index: 0, created_at: now - 10_000, type: 'GENERIC', status: 'DONE' }], now - 10_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(res.flows.find((f) => f.convId === 'spoof-root').children.length, 0);
  });

  it('handles finish, send_message, CANCELED, INVALID, and UI-only SYSTEM_SDK cards', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    const old = now - 600_000;
    writeTranscript(appData, 'term-finish', [
      { step_index: 0, created_at: old, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'finish', args: {} }] },
      { step_index: 1, created_at: old, type: 'GENERIC', status: 'DONE' },
      { step_index: 2, created_at: old + 1000, type: 'SYSTEM_MESSAGE', source: 'SYSTEM_SDK', status: 'DONE', content: '' },
    ], old + 1000);
    writeTranscript(appData, 'term-send', [
      { step_index: 0, created_at: old, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'send_message', args: {} }] },
      { step_index: 1, created_at: old, type: 'GENERIC', status: 'DONE' },
    ], old);
    writeTranscript(appData, 'term-canceled', [
      { step_index: 0, created_at: old, type: 'PLANNER_RESPONSE', status: 'CANCELED' },
    ], old);
    writeTranscript(appData, 'term-invalid', [
      { step_index: 0, created_at: old, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'read_file', args: {} }] },
      { step_index: 1, created_at: old, type: 'GENERIC', status: 'INVALID' },
    ], old);
    writeTranscript(appData, 'woken-after-send', [
      { step_index: 0, created_at: now - 30_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'send_message', args: {} }] },
      { step_index: 1, created_at: now - 29_000, type: 'GENERIC', status: 'DONE' },
      { step_index: 2, created_at: now - 5_000, type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE', content: 'wake up' },
    ], now - 5_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(res.summary.stalled, 0);
    assert.equal(res.flows.find((f) => f.convId === 'term-finish').status, 'DONE');
    assert.equal(res.flows.find((f) => f.convId === 'term-send').status, 'DONE');
    assert.equal(res.flows.find((f) => f.convId === 'term-canceled').status, 'IDLE');
    assert.equal(res.flows.find((f) => f.convId === 'term-invalid').status, 'IDLE');
    assert.equal(res.flows.find((f) => f.convId === 'woken-after-send').status, 'ACTIVE');
  });

  it('treats manual USER_INPUT CHECKPOINT DONE as IDLE (ignoring UI-only SDK cards) while keeping RUNNING/ERROR', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    const tenSecAgo = now - 10_000;
    writeTranscript(appData, 'ckpt-done', [
      { step_index: 0, created_at: now - 60_000, type: 'USER_INPUT', status: 'DONE' },
      { step_index: 1, created_at: tenSecAgo, source: 'SYSTEM', type: 'CHECKPOINT', status: 'DONE' },
    ], tenSecAgo);
    const sdkFp = writeTranscript(appData, 'ckpt-sdk-gap', [
      { step_index: 0, created_at: now - 60_000, type: 'USER_INPUT', status: 'DONE' },
      { step_index: 1, created_at: now - 20_000, source: 'SYSTEM_SDK', type: 'SYSTEM_MESSAGE', status: 'DONE', content: '' },
    ], now - 20_000);
    buildLandscape({ appDataDirs: [appData], nowMs: now - 15_000 });
    appendFileSync(sdkFp, JSON.stringify({ step_index: 2, created_at: tenSecAgo, source: 'SYSTEM', type: 'CHECKPOINT', status: 'DONE' }) + '\n', 'utf-8');
    utimesSync(sdkFp, new Date(tenSecAgo), new Date(tenSecAgo));
    writeTranscript(appData, 'ckpt-running', [
      { step_index: 0, created_at: now - 60_000, type: 'USER_INPUT', status: 'DONE' },
      { step_index: 1, created_at: tenSecAgo, source: 'SYSTEM', type: 'CHECKPOINT', status: 'RUNNING' },
    ], tenSecAgo);
    writeTranscript(appData, 'ckpt-error', [
      { step_index: 0, created_at: now - 60_000, type: 'USER_INPUT', status: 'DONE' },
      { step_index: 1, created_at: tenSecAgo, source: 'SYSTEM', type: 'CHECKPOINT', status: 'ERROR' },
    ], tenSecAgo);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-done').status, 'IDLE');
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-done').eta, null);
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-sdk-gap').status, 'IDLE');
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-sdk-gap').eta, null);
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-running').status, 'ACTIVE');
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-error').status, 'ERROR');
  });

  it('keeps mid-turn GENERIC/SYSTEM_MESSAGE CHECKPOINT DONE ACTIVE for activeMs and parent WAITING_CHILDREN', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    const tenSecAgo = now - 10_000;
    const old130 = now - 130_000;
    writeTranscript(appData, 'ckpt-parent', [
      invokeLine(0, now - 60_000, 'Compacting Child', 'self', 'flash'),
      spawnResultLine(1, now - 59_000, 'ckpt-gen-10'),
      { step_index: 2, created_at: now - 50_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 50_000);
    writeTranscript(appData, 'ckpt-gen-10', [
      { step_index: 0, created_at: now - 60_000, type: 'GENERIC', status: 'DONE' },
      { step_index: 1, created_at: tenSecAgo, source: 'SYSTEM', type: 'CHECKPOINT', status: 'DONE' },
    ], tenSecAgo);
    writeTranscript(appData, 'ckpt-gen-solo-10', [
      { step_index: 0, created_at: now - 60_000, type: 'GENERIC', status: 'DONE' },
      { step_index: 1, created_at: tenSecAgo, source: 'SYSTEM', type: 'CHECKPOINT', status: 'DONE' },
    ], tenSecAgo);
    writeTranscript(appData, 'ckpt-gen-130', [
      { step_index: 0, created_at: now - 180_000, type: 'GENERIC', status: 'DONE' },
      { step_index: 1, created_at: old130, source: 'SYSTEM', type: 'CHECKPOINT', status: 'DONE' },
    ], old130);
    writeTranscript(appData, 'ckpt-sys-10', [
      { step_index: 0, created_at: now - 60_000, source: 'SYSTEM', type: 'SYSTEM_MESSAGE', status: 'DONE', content: 'wake' },
      { step_index: 1, created_at: tenSecAgo, source: 'SYSTEM', type: 'CHECKPOINT', status: 'DONE' },
    ], tenSecAgo);
    writeTranscript(appData, 'ckpt-sys-130', [
      { step_index: 0, created_at: now - 180_000, source: 'SYSTEM', type: 'SYSTEM_MESSAGE', status: 'DONE', content: 'wake' },
      { step_index: 1, created_at: old130, source: 'SYSTEM', type: 'CHECKPOINT', status: 'DONE' },
    ], old130);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const parent = res.flows.find((f) => f.convId === 'ckpt-parent');
    assert.equal(parent.status, 'WAITING_CHILDREN');
    assert.equal(parent.activeChildCount, 1);
    const genChild = parent.children.find((c) => c.convId === 'ckpt-gen-10');
    assert.equal(genChild.status, 'ACTIVE');
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-gen-solo-10').status, 'ACTIVE');
    assert.notEqual(res.flows.find((f) => f.convId === 'ckpt-gen-solo-10').eta, null);
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-gen-130').status, 'IDLE');
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-sys-10').status, 'ACTIVE');
    assert.notEqual(res.flows.find((f) => f.convId === 'ckpt-sys-10').eta, null);
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-sys-130').status, 'IDLE');
    assert.equal(res.flows.find((f) => f.convId === 'ckpt-sys-130').eta, null);
  });

  it('marks children killed on manage_subagents kill and kill_all', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    writeTranscript(appData, 'killer-1', [
      invokeLine(0, now - 60_000, 'Kid A', 'self', 'flash'),
      spawnResultLine(1, now - 59_000, 'kid-a'),
      invokeLine(2, now - 58_000, 'Kid B', 'self', 'flash'),
      spawnResultLine(3, now - 57_000, 'kid-b'),
      { step_index: 4, created_at: now - 50_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["kid-a"]' } }] },
      { step_index: 5, created_at: now - 49_000, type: 'GENERIC', status: 'DONE' },
      { step_index: 6, created_at: now - 40_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: '"kill_all"' } }] },
      { step_index: 7, created_at: now - 39_000, type: 'GENERIC', status: 'DONE' },
      invokeLine(8, now - 30_000, 'Kid C', 'self', 'flash'),
      spawnResultLine(9, now - 29_000, 'kid-c'),
      { step_index: 10, created_at: now - 25_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 25_000);
    for (const id of ['kid-a', 'kid-b', 'kid-c']) {
      writeTranscript(appData, id, [{ step_index: 0, created_at: now - 10_000, type: 'GENERIC', status: 'DONE' }], now - 10_000);
    }

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const root = res.flows[0];
    assert.equal(root.children.find((c) => c.convId === 'kid-a').status, 'KILLED');
    assert.equal(root.children.find((c) => c.convId === 'kid-b').status, 'KILLED');
    assert.equal(root.children.find((c) => c.convId === 'kid-c').status, 'ACTIVE');
    assert.equal(root.activeChildCount, 1);
  });

  it('excludes ancient descendants beyond cutoffMs and prevents STALLED from forcing WAITING_CHILDREN', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    const ancient = now - 28 * 24 * 3600_000;
    writeTranscript(appData, 'recent-parent', [
      invokeLine(0, now - 60_000, 'Old Kid', 'self', 'flash'),
      spawnResultLine(1, now - 59_000, 'old-kid'),
      invokeLine(2, now - 58_000, 'Stalled Kid', 'self', 'flash'),
      spawnResultLine(3, now - 57_000, 'stalled-kid'),
      { step_index: 4, created_at: now - 50_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 50_000);
    writeTranscript(appData, 'old-kid', [{ step_index: 0, created_at: ancient, type: 'GENERIC', status: 'DONE' }], ancient);
    writeTranscript(appData, 'stalled-kid', [
      { step_index: 0, created_at: now - 600_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'run_command', args: {} }] },
    ], now - 600_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const root = res.flows[0];
    assert.equal(root.children.some((c) => c.convId === 'old-kid'), false);
    assert.equal(root.children.find((c) => c.convId === 'stalled-kid').status, 'STALLED');
    assert.equal(root.activeChildCount, 0);
    assert.equal(root.status, 'DONE');
    assert.equal(root.hasAttention, true);
  });

  it('deduplicates multi-parent DAG edges and treats members.json state=killed as killed', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    writeTranscript(appData, 'dag-a', [
      invokeLine(0, now - 30_000, 'Shared', 'self', 'flash'),
      spawnResultLine(1, now - 29_000, 'dag-shared'),
      { step_index: 2, created_at: now - 20_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 20_000);
    writeTranscript(appData, 'dag-b', [
      invokeLine(0, now - 25_000, 'Shared', 'self', 'flash'),
      spawnResultLine(1, now - 24_000, 'dag-shared'),
      { step_index: 2, created_at: now - 15_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 15_000);
    writeTranscript(appData, 'dag-shared', [{ step_index: 0, created_at: now - 5_000, type: 'GENERIC', status: 'DONE' }], now - 5_000);
    writeSwarm(appData, 'sw-state-kill', {
      members: {
        coord: { conversation_id: 'sw-state-kill', role: 'coordinator', wake_mode: 'mentions' },
        dead: { conversation_id: 'sw-dead-1', role: 'worker', status: 'KILLED' },
      },
    }, now - 5_000);
    writeTranscript(appData, 'sw-dead-1', [{ step_index: 0, created_at: now - 5_000, type: 'GENERIC', status: 'DONE' }], now - 5_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(res.summary.totalNodes, 5);
    assert.equal(res.flows.find((f) => f.convId === 'sw-state-kill').children[0].status, 'KILLED');
  });

  it('tracks woken swarm_wait strictly from newest turn', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    writeSwarm(appData, 'sw-wake', {
      members: {
        coord: { conversation_id: 'sw-wake', role: 'coordinator', wake_mode: 'mentions' },
        parked: { conversation_id: 'sw-parked', role: 'worker', wake_mode: 'mentions' },
        woken: { conversation_id: 'sw-woken', role: 'worker', wake_mode: 'mentions' },
      },
    }, now - 5_000);
    writeTranscript(appData, 'sw-parked', [
      { step_index: 0, created_at: now - 10_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'swarm_wait', args: {} }] },
      { step_index: 1, created_at: now - 9_000, type: 'GENERIC', status: 'DONE' },
    ], now - 9_000);
    writeTranscript(appData, 'sw-woken', [
      { step_index: 0, created_at: now - 20_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'swarm_wait', args: {} }] },
      { step_index: 1, created_at: now - 19_000, type: 'GENERIC', status: 'DONE' },
      { step_index: 2, created_at: now - 5_000, type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE', content: 'New post' },
    ], now - 5_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const flow = res.flows.find((f) => f.convId === 'sw-wake');
    assert.equal(flow.children.find((c) => c.convId === 'sw-parked').status, 'IDLE');
    assert.equal(flow.children.find((c) => c.convId === 'sw-woken').status, 'ACTIVE');
  });
});

describe('self_check.mjs parity (C-3)', () => {
  it('ignores fenced code, handles bold sub-labels, dispositions, negation, and 3/3 escalation', () => {
    const fenced = '```md\n### Visible Self-Check\n- Foo: ACTION_REQUIRED\n```';
    assert.equal(detectSelfCheck(fenced).open, false);

    const boldSub = '**Visible Self-Check**\n**1. Units:** `ACTION_REQUIRED` (cycle 2/3)';
    assert.deepEqual({ open: detectSelfCheck(boldSub).open, cycle: detectSelfCheck(boldSub).cycle }, { open: true, cycle: '2/3' });

    const dispClose = '### Visible Self-Check\n| Check | Status |\n|---|---|\n| Tests | `ACTION_REQUIRED` |\n\n### Self-Check Disposition\n- Tests: FIXED.';
    assert.equal(detectSelfCheck(dispClose).open, false);

    const escClose = '### Visible Self-Check\n- Build: BLOCKED\n\nReached 3/3 circuit breaker — escalate to operator to unblock?';
    assert.equal(detectSelfCheck(escClose).open, false);

    const negEsc = '### Visible Self-Check\n- Build: BLOCKED\n\nNot a 3/3 circuit breaker yet — retry?';
    assert.equal(detectSelfCheck(negEsc).open, true);

    const negWide = '### Visible Self-Check\n- Summary: no open ACTION_REQUIRED, 0 open BLOCKED.';
    assert.equal(detectSelfCheck(negWide).open, false);

    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    writeTranscript(appData, 'sc-persist', [
      { step_index: 0, created_at: now - 30_000, type: 'PLANNER_RESPONSE', status: 'DONE', content: '### Visible Self-Check\n- Lint: `ACTION_REQUIRED`' },
      { step_index: 1, created_at: now - 20_000, type: 'PLANNER_RESPONSE', status: 'DONE', content: '', tool_calls: [{ name: 'edit_file', args: {} }] },
      { step_index: 2, created_at: now - 19_000, type: 'GENERIC', status: 'DONE' },
    ], now - 19_000);
    const openRes = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(openRes.flows[0].selfCheckOpen, true);

    appendFileSync(join(appData, 'brain', 'sc-persist', '.system_generated', 'logs', 'transcript.jsonl'),
      JSON.stringify({ step_index: 3, created_at: now - 5_000, type: 'PLANNER_RESPONSE', status: 'DONE', content: '### Self-Check Disposition\n- Lint: RESOLVED.' }) + '\n');
    const closedRes = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(closedRes.flows[0].selfCheckOpen, false);
  });
});

describe('incremental tailing, truncation, symlink guard, cache eviction (C-7/C-8)', () => {
  it('tails appends incrementally, handles torn lines, detects truncation, and evicts deleted files', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    const fp = writeTranscript(appData, 'inc-1', [
      invokeLine(0, now - 30_000, 'Sub', 'self', 'flash'),
    ], now - 30_000);
    const p1 = readTranscriptSummary(fp, () => true);
    assert.equal(p1.stepCount, 1);

    const partial = JSON.stringify(spawnResultLine(1, now - 20_000, 'inc-child'));
    appendFileSync(fp, partial.slice(0, 20), 'utf-8');
    utimesSync(fp, new Date(now - 20_000), new Date(now - 20_000));
    const p2 = readTranscriptSummary(fp, () => true);
    assert.equal(p2.children.length, 0);

    appendFileSync(fp, `${partial.slice(20)}\n`, 'utf-8');
    utimesSync(fp, new Date(now - 10_000), new Date(now - 10_000));
    const p3 = readTranscriptSummary(fp, () => true);
    assert.equal(p3.children.length, 1);
    assert.equal(p3.children[0].childId, 'inc-child');
    assert.equal(p3.children[0].role, 'Sub');

    const beforeDel = transcriptCacheSize();
    unlinkSync(fp);
    assert.equal(readTranscriptSummary(fp, () => true), null);
    assert.equal(transcriptCacheSize(), beforeDel - 1);
  });

  it('sets truncated: true for >32 MiB transcripts without hiding the node', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T01:00:00Z');
    const logDir = join(appData, 'brain', 'big-1', '.system_generated', 'logs');
    mkdirSync(logDir, { recursive: true });
    const fp = join(logDir, 'transcript.jsonl');
    const fd = openSync(fp, 'w');
    ftruncateSync(fd, MAX_FILE_BYTES + 2048);
    closeSync(fd);
    const tailLine = Buffer.from(`\n${JSON.stringify({ step_index: 99, created_at: now - 5_000, type: 'PLANNER_RESPONSE', status: 'DONE' })}\n`);
    appendFileSync(fp, tailLine);
    utimesSync(fp, new Date(now - 5_000), new Date(now - 5_000));

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const big = res.flows.find((f) => f.convId === 'big-1');
    assert.equal(Boolean(big), true);
    assert.equal(big.truncated, true);
    assert.equal(big.status, 'DONE');
  });

  it('rejects symlinked swarm files escaping brain/ and validates conv IDs', () => {
    assert.equal(isValidConvId('../etc/passwd'), false);
    assert.equal(isValidConvId('a/b'), false);
    assert.equal(isValidConvId('valid-id_123'), true);

    const appData = createAppData();
    const outside = mkdtempSync(join(tmpdir(), 'agy-outside-'));
    tempDirs.push(outside);
    const secretFile = join(outside, 'members.json');
    writeFileSync(secretFile, JSON.stringify({ members: { x: { conversation_id: 'secret-node', role: 'LEAKED' } } }));
    const swDir = join(appData, 'brain', 'sym-conv', '.system_generated', 'swarm');
    mkdirSync(swDir, { recursive: true });
    symlinkSync(secretFile, join(swDir, 'members.json'));

    const res = buildLandscape({ appDataDirs: [appData], nowMs: Date.now() });
    assert.equal(JSON.stringify(res).includes('LEAKED'), false);
    assert.equal(res.flows.length, 0);
  });
});

describe('main.mjs HTTP contract & app.js reqSeq poll recovery', () => {
  it('enforces CSP, 400 on bad params, and 405 on POST /api/landscape', async () => {
    const appData = createAppData();
    const port = await getFreePort();
    const realSdkPath = join(homedir(), '.gemini', 'config', 'node_modules', 'sidecar_sdk', 'index.mjs');
    const sdkUrl = existsSync(realSdkPath)
      ? pathToFileURL(realSdkPath).href
      : `data:text/javascript,${encodeURIComponent(MOCK_SIDECAR_SDK_SRC)}`;
    const loaderSrc = `export async function resolve(s, c, next) { if (s === 'sidecar_sdk') return { url: ${JSON.stringify(sdkUrl)}, shortCircuit: true }; return next(s, c); }`;
    const sdkHook = `data:text/javascript,${encodeURIComponent(
      `import { register } from 'node:module'; register(${JSON.stringify(`data:text/javascript,${encodeURIComponent(loaderSrc)}`)});`,
    )}`;
    const child = spawn(process.execPath, ['--import', sdkHook, join(LANDSCAPE_DIR, 'main.mjs')], {
      env: {
        ...process.env,
        ANTIGRAVITY_LS_ADDRESS: '127.0.0.1:1',
        ANTIGRAVITY_CSRF_TOKEN: 'test-csrf',
        ANTIGRAVITY_SIDECAR_WEB_PORT: String(port),
        ANTIGRAVITY_SIDECAR_UI_TOKEN: 'test-token',
        ANTIGRAVITY_SIDECAR_APP_DATA_DIR: appData,
      },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let stderr = '';
    child.stderr.on('data', (d) => { stderr += String(d); });
    try {
      await new Promise((resolve, reject) => {
        const timer = setTimeout(() => reject(new Error(`sidecar start timeout: ${stderr}`)), 4000);
        child.stdout.on('data', (d) => { if (String(d).includes('listening')) { clearTimeout(timer); resolve(); } });
        child.once('exit', (code) => { clearTimeout(timer); reject(new Error(`exited ${code}: ${stderr}`)); });
      });
      const base = `http://127.0.0.1:${port}`;
      const page = await fetch(`${base}/`);
      assert.equal(page.status, 200);
      assert.match(page.headers.get('content-security-policy') || '', /default-src 'self'/);
      assert.equal(page.headers.get('x-content-type-options'), 'nosniff');

      const bad = await fetch(`${base}/api/landscape?scope=invalid`);
      assert.equal(bad.status, 400);

      const badMethod = await fetch(`${base}/api/landscape`, { method: 'POST', headers: { 'x-sidecar-token': 'test-token' } });
      assert.equal(badMethod.status, 405);

      const ok = await fetch(`${base}/api/landscape?window=6h`);
      assert.equal(ok.status, 200);
      const body = await ok.json();
      assert.equal(body.summary.flows, 0);
    } finally {
      if (child.exitCode === null && child.signalCode === null) {
        const exited = new Promise((resolve) => child.once('exit', resolve));
        child.kill('SIGTERM');
        await exited;
      }
    }
  });

  it('recovers poll timer after aborted in-flight refresh (C-4)', async () => {
    const src = readFileSync(join(LANDSCAPE_DIR, 'app.js'), 'utf-8');
    const makeEl = () => ({
      className: '', textContent: '', value: '6h', checked: false, style: {}, dataset: {},
      classList: { toggle() {}, add() {} }, setAttribute() {}, addEventListener() {},
      appendChild() {}, replaceChildren() {},
    });
    const timers = new Map();
    let timerSeq = 1;
    const pending = [];
    const sandbox = {
      console, URLSearchParams, AbortController,
      navigator: {},
      window: {
        location: { search: '' },
        addEventListener() {},
        matchMedia: () => ({ matches: false, addEventListener() {} }),
      },
      document: {
        hidden: false, body: makeEl(), documentElement: makeEl(),
        getElementById: () => makeEl(),
        createElement: () => makeEl(),
        createDocumentFragment: () => makeEl(),
        addEventListener() {},
      },
      getComputedStyle: () => ({ getPropertyValue: () => '#ffffff', backgroundColor: '#ffffff' }),
      setTimeout: (fn) => { const id = timerSeq++; timers.set(id, fn); return id; },
      clearTimeout: (id) => { timers.delete(id); },
      fetch: (_url, opts) => new Promise((resolve, reject) => {
        const entry = { resolve, reject, signal: opts.signal };
        opts.signal.addEventListener('abort', () => {
          const err = new Error('aborted');
          err.name = 'AbortError';
          reject(err);
        });
        pending.push(entry);
      }),
    };
    const listeners = {};
    const origGet = sandbox.document.getElementById;
    sandbox.document.getElementById = (id) => {
      const el = origGet(id);
      if (id === 'btn-refresh') el.addEventListener = (evt, fn) => { listeners[evt] = fn; };
      return el;
    };
    vm.runInNewContext(src, sandbox);
    assert.equal(pending.length, 1);
    listeners.click();
    assert.equal(pending.length, 2);
    pending[1].resolve({ ok: true, json: async () => ({ generatedAt: Date.now(), summary: {}, flows: [] }) });
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    assert.equal(timers.size, 1);
  });

  it('uses matchMedia when --background is unset and rejects untrusted theme-change source (W-1)', () => {
    const src = readFileSync(join(LANDSCAPE_DIR, 'app.js'), 'utf-8');
    const makeEl = () => ({
      className: '', textContent: '', value: '6h', checked: false, style: {}, dataset: {},
      classList: { toggle() {}, add() {} }, setAttribute() {}, addEventListener() {},
      appendChild() {}, replaceChildren() {},
    });
    const docEl = makeEl();
    const fakeParent = { tag: 'parent' };
    const winHandlers = {};
    const queued = [];
    const sandbox = {
      console, URLSearchParams, AbortController,
      navigator: {},
      window: {
        parent: fakeParent,
        location: { search: '' },
        addEventListener: (evt, fn) => { winHandlers[evt] = fn; },
        matchMedia: () => ({ matches: true, addEventListener() {} }),
      },
      document: {
        hidden: true, body: makeEl(), documentElement: docEl,
        getElementById: () => makeEl(), createElement: () => makeEl(), createDocumentFragment: () => makeEl(),
        addEventListener() {},
      },
      getComputedStyle: () => ({ getPropertyValue: () => '', backgroundColor: '#fafafa' }),
      setTimeout: (fn) => { queued.push(fn); return queued.length; },
      clearTimeout() {},
      fetch: () => new Promise(() => {}),
    };
    vm.runInNewContext(src, sandbox);
    assert.equal(docEl.dataset.theme, 'dark');

    winHandlers.message({ source: { tag: 'evil' }, data: { type: 'theme-change', payload: { cssVariables: { '--background': '#ffffff' } } } });
    while (queued.length) queued.shift()();
    assert.equal(docEl.dataset.theme, 'dark');

    winHandlers.message({ source: fakeParent, data: { type: 'theme-change', payload: { cssVariables: { '--background': '#ffffff' } } } });
    while (queued.length) queued.shift()();
    assert.equal(docEl.dataset.theme, 'light');
  });
});

describe('zero-token range-based ETA estimator & scanner/UI integration', () => {
  it('returns null for terminal flows and stalled state for stalled flows', () => {
    const now = Date.parse('2026-12-26T02:00:00Z');
    for (const status of ['DONE', 'IDLE', 'KILLED', 'ERROR']) {
      assert.equal(computeFlowEta({
        status, startedAtMs: now - 300_000, activeChildCount: 0,
        descendantCounts: { total: 2, done: 2, killed: 0, active: 0, waiting: 0, stalled: 0, error: 0 },
      }, { nowMs: now }), null);
    }

    const stalled = computeFlowEta({
      status: 'STALLED', startedAtMs: now - 600_000, activeChildCount: 0,
      descendantCounts: { total: 0, done: 0, killed: 0, active: 0, waiting: 0, stalled: 0, error: 0 },
    }, { nowMs: now });
    assert.equal(stalled.state, 'stalled');
    assert.equal(stalled.minMin, null);
    assert.equal(stalled.maxMin, null);
    assert.equal(stalled.elapsedMin, 10);
    assert.equal(stalled.basis, 'no recent progress');
    assert.equal(stalled.confidence, 'low');
    assert.equal(stalled.label, 'ETA: stalled');
  });

  it('estimates task progress (2/5 done), subtree progress, and heuristic fallback with floors & caps', () => {
    const now = Date.parse('2026-12-26T02:00:00Z');
    const taskEta = computeFlowEta({
      status: 'WAITING_CHILDREN', startedAtMs: now - 4 * 60_000, activeChildCount: 2,
      planTasks: { done: 2, total: 5 }, engine: 'swarm',
    }, { nowMs: now });
    assert.equal(taskEta.state, 'estimate');
    assert.equal(taskEta.confidence, 'medium');
    assert.equal(taskEta.basis, '2/5 tasks');
    assert.equal(taskEta.doneTasks, 2);
    assert.equal(taskEta.totalTasks, 5);
    assert.equal(taskEta.minMin, 5);
    assert.equal(taskEta.maxMin, 11);
    assert.equal(taskEta.label, 'ETA ~5–11m');

    const subtreeEta = computeFlowEta({
      status: 'WAITING_CHILDREN', startedAtMs: now - 6 * 60_000, activeChildCount: 1,
      descendantCounts: { total: 3, done: 2, killed: 0, active: 1, waiting: 0, stalled: 0, error: 0 },
      engine: 'teamwork',
    }, { nowMs: now });
    assert.equal(subtreeEta.confidence, 'low-med');
    assert.equal(subtreeEta.basis, '2/3 workers');
    assert.equal(subtreeEta.minMin >= 1 && subtreeEta.minMin < subtreeEta.maxMin, true);

    const longRunning = computeFlowEta({
      status: 'ACTIVE', startedAtMs: now - 90 * 60_000, activeChildCount: 0, engine: 'subagent',
    }, { nowMs: now });
    assert.equal(longRunning.confidence, 'low');
    assert.equal(longRunning.basis, 'heuristic');
    assert.equal(longRunning.minMin, 1);
    assert.equal(longRunning.maxMin, 4);
    assert.notEqual(longRunning.label, 'ETA ~0–0m');

    const hugeEta = computeFlowEta({
      status: 'ACTIVE', startedAtMs: now - 100 * 60_000, activeChildCount: 1,
      planTasks: { done: 1, total: 10 }, errorCount: 2, engine: 'swarm',
    }, { nowMs: now });
    assert.equal(hugeEta.maxMin <= 180, true);
    assert.equal(hugeEta.minMin <= hugeEta.maxMin, true);
    assert.match(hugeEta.label, /180\+m$/);
  });

  it('widens upper bound on errorCount or selfCheckOpen and takes parallel max in summarizeLandscapeEta', () => {
    const now = Date.parse('2026-12-26T02:00:00Z');
    const clean = computeFlowEta({
      status: 'ACTIVE', startedAtMs: now - 4 * 60_000, planTasks: { done: 2, total: 5 }, engine: 'swarm',
    }, { nowMs: now });
    const withErr = computeFlowEta({
      status: 'ACTIVE', startedAtMs: now - 4 * 60_000, planTasks: { done: 2, total: 5 }, errorCount: 1, engine: 'swarm',
    }, { nowMs: now });
    const withSelfCheck = computeFlowEta({
      status: 'ACTIVE', startedAtMs: now - 4 * 60_000, planTasks: { done: 2, total: 5 }, selfCheckOpen: true, engine: 'swarm',
    }, { nowMs: now });
    assert.equal(withErr.maxMin > clean.maxMin, true);
    assert.equal(withSelfCheck.maxMin > clean.maxMin, true);
    assert.match(withErr.basis, /\+ rework$/);
    assert.match(withSelfCheck.basis, /\+ rework$/);

    const parallelSummary = summarizeLandscapeEta([
      { eta: { state: 'estimate', minMin: 5, maxMin: 10, elapsedMin: 3, confidence: 'medium', basis: '1/3 tasks', label: 'ETA ~5–10m' } },
      { eta: { state: 'estimate', minMin: 5, maxMin: 10, elapsedMin: 4, confidence: 'low', basis: 'heuristic', label: 'ETA ~5–10m' } },
    ]);
    assert.equal(parallelSummary.minMin, 5);
    assert.equal(parallelSummary.maxMin, 10);
    assert.equal(parallelSummary.label, 'ETA ~5–10m');

    const stalledOnly = summarizeLandscapeEta([
      { eta: { state: 'stalled', minMin: null, maxMin: null, elapsedMin: 8, confidence: 'low', basis: 'no recent progress', label: 'ETA: stalled' } },
    ]);
    assert.equal(stalledOnly.state, 'stalled');
    assert.equal(stalledOnly.label, 'ETA: stalled');
    assert.equal(summarizeLandscapeEta([{ eta: null }]), null);
  });

  it('preserves firstStepAt across incremental tailing and prevents task-text leakage from plan.json', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T02:00:00Z');
    const t0 = now - 6 * 60_000;
    const fp = writeTranscript(appData, 'eta-inc', [
      { step_index: 0, created_at: t0, type: 'USER_INPUT', status: 'DONE' },
    ], t0);
    const p1 = readTranscriptSummary(fp, () => true);
    assert.equal(p1.firstStepAt, t0);

    appendFileSync(fp, `${JSON.stringify({ step_index: 1, created_at: now - 10_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'swarm_wait', args: {} }] })}\n`, 'utf-8');
    utimesSync(fp, new Date(now - 10_000), new Date(now - 10_000));
    const p2 = readTranscriptSummary(fp, () => true);
    assert.equal(p2.firstStepAt, t0);

    writeSwarm(appData, 'eta-swarm', {
      members: {
        coord: { conversation_id: 'eta-swarm', role: 'coordinator', wake_mode: 'mentions', state: 'working' },
        w1: { conversation_id: 'eta-w1', role: 'worker', wake_mode: 'mentions', state: 'working' },
      },
      plan: {
        goal: { title: 'Swarm Build' },
        tasks: [
          { id: 't1', title: 'SECRET_TASK_TITLE_1', body: 'SECRET_BODY_1', status: 'done' },
          { id: 't2', title: 'SECRET_TASK_TITLE_2', body: 'SECRET_BODY_2', status: 'completed' },
          { id: 't3', title: 'SECRET_TASK_TITLE_3', body: 'SECRET_BODY_3', status: 'in_progress' },
          { id: 't4', title: 'SECRET_TASK_TITLE_4', body: 'SECRET_BODY_4', status: 'pending' },
          { id: 't5', title: 'SECRET_TASK_TITLE_5', body: 'SECRET_BODY_5', status: 'pending' },
        ],
      },
    }, now - 5_000);
    writeTranscript(appData, 'eta-swarm', [
      { step_index: 0, created_at: now - 4 * 60_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'read_file', args: {} }] },
    ], now - 4 * 60_000);
    writeTranscript(appData, 'eta-w1', [
      { step_index: 0, created_at: now - 3 * 60_000, type: 'PLANNER_RESPONSE', status: 'RUNNING', tool_calls: [{ name: 'edit_file', args: {} }] },
    ], now - 5_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const serialized = JSON.stringify(res);
    assert.equal(serialized.includes('SECRET_TASK_TITLE'), false);
    assert.equal(serialized.includes('SECRET_BODY'), false);
    const swFlow = res.flows.find((f) => f.convId === 'eta-swarm');
    assert.equal(swFlow.eta.state, 'estimate');
    assert.equal(swFlow.eta.confidence, 'medium');
    assert.equal(swFlow.eta.basis, '2/5 tasks');
    assert.equal(res.summary.eta.state, 'estimate');
    assert.equal(res.summary.eta.label, swFlow.eta.label);
  });

  it('renders ETA pill on flow card and header summary chip in app.js without innerHTML', async () => {
    const src = readFileSync(join(LANDSCAPE_DIR, 'app.js'), 'utf-8');
    const createdNodes = [];
    const makeEl = (tag = 'div') => {
      const node = {
        tag, id: '', className: '', textContent: '', title: '', hidden: false,
        value: '6h', checked: false, style: {}, dataset: {}, children: [],
        classList: { toggle() {}, add(c) { node.className = `${node.className} ${c}`.trim(); } },
        setAttribute() {}, addEventListener() {},
        appendChild(c) { node.children.push(c); return c; },
        replaceChildren(...args) { node.children = args; },
      };
      return node;
    };
    const liveParent = makeEl('div');
    const liveIndicator = makeEl('span');
    liveParent.insertBefore = (newNode) => { liveParent.children.unshift(newNode); };
    liveIndicator.parentNode = liveParent;
    const landscapeEl = makeEl('main');
    const byId = { 'live-indicator': liveIndicator, landscape: landscapeEl };
    const payload = {
      generatedAt: Date.now(),
      summary: { active: 1, waiting: 0, stalled: 0, error: 0, flows: 1, totalNodes: 1, eta: { state: 'estimate', elapsedMin: 3, basis: '1 flow', confidence: 'medium', label: 'ETA ~4–9m' } },
      flows: [{ convId: 'flow-ui-1', label: 'Test Flow', status: 'ACTIVE', engine: 'swarm', stepCount: 2, lastStepAt: Date.now(), activeChildCount: 0, errorCount: 0, children: [], eta: { state: 'estimate', elapsedMin: 3, basis: '2/5 tasks', confidence: 'medium', label: 'ETA ~4–9m' } }],
    };
    const sandbox = {
      console, URLSearchParams, AbortController, navigator: {},
      window: { location: { search: '' }, addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }) },
      document: {
        hidden: false, body: makeEl(), documentElement: makeEl(),
        getElementById: (id) => (byId[id] ||= makeEl()),
        createElement: (tag) => { const n = makeEl(tag); createdNodes.push(n); return n; },
        createDocumentFragment: () => makeEl('frag'),
        addEventListener() {},
      },
      getComputedStyle: () => ({ getPropertyValue: () => '#ffffff', backgroundColor: '#ffffff' }),
      setTimeout: () => 1, clearTimeout() {},
      fetch: async () => ({ ok: true, json: async () => payload }),
    };
    vm.runInNewContext(src, sandbox);
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    const etaPills = createdNodes.filter((n) => n.className.includes('eta-pill'));
    assert.equal(etaPills.length >= 2, true);
    assert.equal(etaPills.some((n) => n.id === 'summary-eta' && !n.hidden && n.textContent === 'ETA ~4–9m'), true);
    assert.equal(etaPills.some((n) => n.id !== 'summary-eta' && n.textContent === 'ETA ~4–9m' && n.title.includes('2/5 tasks')), true);
  });

  it('C-1: anchors elapsedMin to current wave, ignores lifetime root/old errors, and clamps task rate', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T02:00:00Z');
    const rootFirst = now - 43 * 24 * 3600_000;
    writeTranscript(appData, 'old-root', [
      { step_index: 0, created_at: rootFirst, type: 'USER_INPUT', status: 'DONE' },
      { step_index: 1, created_at: rootFirst + 1000, type: 'GENERIC', status: 'ERROR' },
      invokeLine(2, now - 200 * 60_000, 'Old Worker', 'self', 'flash'),
      spawnResultLine(3, now - 199 * 60_000, 'old-w-err'),
      invokeLine(4, now - 22 * 60_000, 'Wave Done', 'self', 'flash'),
      spawnResultLine(5, now - 21.5 * 60_000, 'cur-w-done'),
      invokeLine(6, now - 2 * 60_000, 'Wave Active', 'self', 'flash'),
      spawnResultLine(7, now - 1.5 * 60_000, 'cur-w-act'),
      { step_index: 8, created_at: now - 30_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 30_000);
    writeTranscript(appData, 'old-w-err', [
      { step_index: 0, created_at: now - 200 * 60_000, type: 'GENERIC', status: 'ERROR' },
      { step_index: 1, created_at: now - 193 * 60_000, type: 'GENERIC', status: 'DONE' },
    ], now - 193 * 60_000);
    writeTranscript(appData, 'cur-w-done', [
      { step_index: 0, created_at: now - 22 * 60_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
      { step_index: 1, created_at: now - 17 * 60_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 17 * 60_000);
    writeTranscript(appData, 'cur-w-act', [
      { step_index: 0, created_at: now - 2 * 60_000, type: 'PLANNER_RESPONSE', status: 'RUNNING', tool_calls: [{ name: 'edit_file', args: {} }] },
    ], now - 10_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const flow = res.flows.find((f) => f.convId === 'old-root');
    assert.equal(flow.eta.elapsedMin, 22);
    assert.equal(flow.eta.hasRework, false);
    assert.equal(flow.eta.basis, '1/2 workers');
    assert.equal(flow.eta.activeLeafCount, 1);

    // Current-wave active error DOES trigger hasRework
    appendFileSync(join(appData, 'brain', 'cur-w-act', '.system_generated', 'logs', 'transcript.jsonl'),
      JSON.stringify({ step_index: 1, created_at: now - 5_000, type: 'GENERIC', status: 'ERROR' }) + '\n' +
      JSON.stringify({ step_index: 2, created_at: now - 2_000, type: 'PLANNER_RESPONSE', status: 'RUNNING', tool_calls: [{ name: 'read_file', args: {} }] }) + '\n');
    utimesSync(join(appData, 'brain', 'cur-w-act', '.system_generated', 'logs', 'transcript.jsonl'), new Date(now - 2_000), new Date(now - 2_000));
    const resErr = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const flowErr = resErr.flows.find((f) => f.convId === 'old-root');
    assert.equal(flowErr.eta.hasRework, true);
    assert.match(flowErr.eta.basis, /\+ rework$/);

    // Rate clamped to [0.5, 20] min/task so a long chat never blows up
    const clampedHigh = computeFlowEta({
      status: 'ACTIVE', startedAtMs: now - 60_000 * 60_000,
      planTasks: { done: 2, total: 5 }, engine: 'swarm',
    }, { nowMs: now });
    assert.equal(clampedHigh.minMin, 51);
    assert.equal(clampedHigh.maxMin, 101);
    assert.equal(clampedHigh.cappedOver, false);

    // Old root with no recent wave falls back to ~1m (never 43 days)
    writeTranscript(appData, 'ancient-solo', [
      { step_index: 0, created_at: rootFirst, type: 'USER_INPUT', status: 'DONE' },
      { step_index: 1, created_at: now - 5_000, type: 'PLANNER_RESPONSE', status: 'RUNNING', tool_calls: [{ name: 'read_file', args: {} }] },
    ], now - 5_000);
    const soloRes = buildLandscape({ appDataDirs: [appData], currentConvId: 'ancient-solo', scope: 'current', nowMs: now });
    assert.equal(soloRes.flows[0].eta.elapsedMin, 1);
  });

  it('C-2: parses real swarm.json created_at and handles string-valued plan.json without leaking text', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T02:00:00Z');
    const swarmCreated = now - 12 * 60_000;
    writeSwarm(appData, 'real-sw', {
      swarm: { version: 1, backend: 'local', swarm_id: 'sw-1', created_at: new Date(swarmCreated).toISOString() },
      members: {
        coord: { conversation_id: 'real-sw', role: 'coordinator', wake_mode: 'mentions', state: 'working' },
        w1: { conversation_id: 'real-sw-w1', role: 'worker', wake_mode: 'mentions', state: 'working' },
      },
      plan: {
        goal: { title: 'Real Schema Swarm', line: 'Goal line' },
        tasks: {
          'secret-id-1': 'TOP_SECRET_TASK_DESC_ALPHA',
          'secret-id-2': 'TOP_SECRET_TASK_DESC_BETA',
        },
        threads: [{ name: 'impl' }],
      },
    }, now - 5_000);
    writeTranscript(appData, 'real-sw', [
      { step_index: 0, created_at: now - 40 * 60_000, type: 'USER_INPUT', status: 'DONE' },
      { step_index: 1, created_at: now - 10_000, type: 'PLANNER_RESPONSE', status: 'RUNNING' },
    ], now - 10_000);
    writeTranscript(appData, 'real-sw-w1', [
      { step_index: 0, created_at: now - 3 * 60_000, type: 'PLANNER_RESPONSE', status: 'RUNNING', tool_calls: [{ name: 'edit_file', args: {} }] },
    ], now - 5_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const serialized = JSON.stringify(res);
    assert.equal(serialized.includes('TOP_SECRET_TASK_DESC'), false);
    assert.equal(serialized.includes('secret-id-1'), false);
    const sw = res.flows.find((f) => f.convId === 'real-sw');
    assert.equal(sw.eta.elapsedMin, 12);
    assert.equal(sw.eta.doneTasks, null);
    assert.equal(sw.eta.totalTasks, null);
    assert.equal(sw.eta.basis, 'heuristic');
    assert.equal(sw.eta.activeLeafCount, 1);
  });

  it('C-3 & C-4: counts leafActive only across nested wrappers and keeps STALLED root with live grandchild estimating', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T02:00:00Z');
    writeTranscript(appData, 'nest-root', [
      invokeLine(0, now - 10 * 60_000, 'Sentinel', 'teamwork', 'flash'),
      spawnResultLine(1, now - 9.9 * 60_000, 'nest-sentinel'),
      { step_index: 2, created_at: now - 9 * 60_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 9 * 60_000);
    writeTranscript(appData, 'nest-sentinel', [
      invokeLine(0, now - 9 * 60_000, 'Orchestrator', 'self', 'flash'),
      spawnResultLine(1, now - 8.9 * 60_000, 'nest-orch'),
      { step_index: 2, created_at: now - 8 * 60_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 8 * 60_000);
    writeTranscript(appData, 'nest-orch', [
      invokeLine(0, now - 8 * 60_000, 'Done W', 'self', 'flash'),
      spawnResultLine(1, now - 7.9 * 60_000, 'nest-done'),
      invokeLine(2, now - 4 * 60_000, 'Leaf W', 'self', 'flash'),
      spawnResultLine(3, now - 3.9 * 60_000, 'nest-leaf'),
      { step_index: 4, created_at: now - 3 * 60_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 3 * 60_000);
    writeTranscript(appData, 'nest-done', [
      { step_index: 0, created_at: now - 7 * 60_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 7 * 60_000);
    writeTranscript(appData, 'nest-leaf', [
      { step_index: 0, created_at: now - 3 * 60_000, type: 'PLANNER_RESPONSE', status: 'RUNNING', tool_calls: [{ name: 'edit_file', args: {} }] },
    ], now - 5_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const flow = res.flows.find((f) => f.convId === 'nest-root');
    assert.equal(flow.eta.activeLeafCount, 1);
    assert.equal(flow.eta.basis, '1/2 workers');

    // C-4: STALLED root with activeDesc > 0 must NOT emit stalled
    const stalledWithGrandchild = computeFlowEta({
      status: 'STALLED', startedAtMs: now - 10 * 60_000, activeChildCount: 0,
      descendantCounts: { total: 2, done: 0, killed: 0, active: 1, waiting: 1, stalled: 0, error: 0 },
      engine: 'teamwork',
    }, { nowMs: now });
    assert.equal(stalledWithGrandchild.state, 'estimate');
    assert.notEqual(stalledWithGrandchild.label, 'ETA: stalled');
  });

  it('self-calibrates via EWMA on >25% misses, caps buffers, persists atomically, and renders cal tooltip', async () => {
    const calDir = mkdtempSync(join(tmpdir(), 'agy-cal-test-'));
    tempDirs.push(calDir);
    const calPath = join(calDir, 'eta-calibration.json');
    const t0 = Date.parse('2026-12-26T02:00:00Z');
    const cal = createCalibrator(calPath);

    // Record pending for f-hit, f-miss, f-kill
    cal.observeFlows([
      { convId: 'f-hit', status: 'ACTIVE', engine: 'swarm', eta: { state: 'estimate', minMin: 8, maxMin: 12, basis: '2/5 tasks', waveKey: 'w-1' } },
      { convId: 'f-miss', status: 'WAITING_CHILDREN', engine: 'subagent', eta: { state: 'estimate', minMin: 4, maxMin: 8, basis: '1/2 workers', waveKey: 'w-2' } },
      { convId: 'f-kill', status: 'ACTIVE', engine: 'subagent', eta: { state: 'estimate', minMin: 4, maxMin: 8, basis: 'heuristic', waveKey: 'w-3' } },
    ], { nowMs: t0 });
    assert.equal(cal.hasPending('f-hit'), true);
    // Re-observing same waveKey does not shift predictedAt
    cal.observeFlows([
      { convId: 'f-hit', status: 'ACTIVE', engine: 'swarm', eta: { state: 'estimate', minMin: 8, maxMin: 12, basis: '2/5 tasks', waveKey: 'w-1' } },
    ], { nowMs: t0 + 60_000 });
    assert.equal(cal.state.pending['f-hit'].predictedAt, t0);

    // Hit (11m vs predMid 10m -> 10% err <= 25%), Miss (10m vs predMid 6m -> 66.7% err > 25%), Killed (ignored)
    cal.observeFlows([
      { convId: 'f-hit', status: 'DONE', lastActivityAtMs: t0 + 11 * 60_000 },
      { convId: 'f-miss', status: 'DONE', lastActivityAtMs: t0 + 10 * 60_000 },
      { convId: 'f-kill', status: 'KILLED', lastActivityAtMs: t0 + 2 * 60_000 },
    ], { nowMs: t0 + 11 * 60_000 });

    const hitBucket = cal.state.buckets[etaBucketKey('swarm', '2/5 tasks')];
    assert.equal(hitBucket.samples, 1);
    assert.equal(hitBucket.hits, 1);
    assert.equal(hitBucket.misses, 0);
    assert.equal(hitBucket.mult, 1.0);

    const missBucket = cal.state.buckets[etaBucketKey('subagent', '1/2 workers')];
    assert.equal(missBucket.samples, 1);
    assert.equal(missBucket.hits, 0);
    assert.equal(missBucket.misses, 1);
    assert.equal(Math.abs(missBucket.mult - (0.75 + 0.25 * (10 / 6))) < 0.001, true);
    assert.equal(cal.state.misses.length, 1);
    assert.equal(cal.state.buckets['subagent:heuristic'], undefined);

    // Reload from disk and verify applyCalibration scales range and attaches cal stats
    const reloaded = createCalibrator(calPath);
    const scaled = applyCalibration({ state: 'estimate', minMin: 4, maxMin: 8, basis: '1/2 workers', engine: 'subagent', label: 'ETA ~4–8m' }, reloaded);
    assert.equal(scaled.minMin, 5);
    assert.equal(scaled.maxMin, 9);
    assert.equal(scaled.label, 'ETA ~5–9m');
    assert.deepEqual(scaled.cal, { mult: 1.17, samples: 1, misses: 1, mape: 0.6667 });

    // Ring buffer caps: pending <= 200, misses <= 50, size < 32 KiB, 12h TTL prune
    const bulkPending = Array.from({ length: 215 }, (_, i) => ({
      convId: `bulk-${i}`, status: 'ACTIVE', engine: 'subagent',
      eta: { state: 'estimate', minMin: 4, maxMin: 8, basis: 'heuristic', waveKey: `w-${i}` },
    }));
    reloaded.observeFlows(bulkPending, { nowMs: t0 + 12 * 60_000 });
    assert.equal(Object.keys(reloaded.state.pending).length, 200);
    const bulkMiss = Array.from({ length: 60 }, (_, i) => ({
      convId: `bulk-${i + 15}`, status: 'DONE', lastActivityAtMs: t0 + 12 * 60_000 + 20 * 60_000,
    }));
    reloaded.observeFlows(bulkMiss, { nowMs: t0 + 32 * 60_000 });
    assert.equal(reloaded.state.misses.length, 50);
    assert.equal(readFileSync(calPath, 'utf-8').length < 32 * 1024, true);

    // TTL prunes stale >12h pending entries
    reloaded.observeFlows([], { nowMs: t0 + 14 * 3600_000 });
    assert.equal(Object.keys(reloaded.state.pending).length, 0);

    // End-to-end buildLandscape preserves DONE observation even with hideIdle: true
    const appData = createAppData();
    const e2eCal = join(calDir, 'e2e-cal.json');
    writeTranscript(appData, 'e2e-1', [
      { step_index: 0, created_at: t0, type: 'PLANNER_RESPONSE', status: 'RUNNING', tool_calls: [{ name: 'edit_file', args: {} }] },
    ], t0);
    buildLandscape({ appDataDirs: [appData], nowMs: t0, hideIdle: true, calibrationPath: e2eCal });
    writeTranscript(appData, 'e2e-1', [
      { step_index: 0, created_at: t0, type: 'PLANNER_RESPONSE', status: 'DONE' },
      { step_index: 1, created_at: t0 + 10 * 60_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], t0 + 10 * 60_000);
    buildLandscape({ appDataDirs: [appData], nowMs: t0 + 10 * 60_000, hideIdle: true, calibrationPath: e2eCal });
    const e2eState = JSON.parse(readFileSync(e2eCal, 'utf-8'));
    assert.equal(e2eState.buckets['main:heuristic'].samples, 1);

    // app.js renders calibration summary in .eta-pill tooltip via .title
    const src = readFileSync(join(LANDSCAPE_DIR, 'app.js'), 'utf-8');
    const createdNodes = [];
    const makeEl = (tag = 'div') => ({
      tag, id: '', className: '', textContent: '', title: '', hidden: false,
      value: '6h', checked: false, style: {}, dataset: {}, children: [],
      classList: { toggle() {}, add() {} }, setAttribute() {}, addEventListener() {},
      appendChild(c) { this.children.push(c); return c; }, replaceChildren(...a) { this.children = a; },
    });
    const payload = {
      generatedAt: t0,
      summary: { active: 1, waiting: 0, stalled: 0, error: 0, flows: 1, totalNodes: 1, eta: { state: 'estimate', elapsedMin: 3, basis: '1 active flow', confidence: 'low-med', label: 'ETA ~5–9m', cal: { mult: 1.18, samples: 6, misses: 2, mape: 0.3 } } },
      flows: [{ convId: 'cal-ui-1', label: 'Cal Flow', status: 'ACTIVE', engine: 'subagent', stepCount: 2, lastStepAt: t0, activeChildCount: 0, errorCount: 0, children: [], eta: { state: 'estimate', elapsedMin: 3, basis: '1/2 workers', confidence: 'low-med', label: 'ETA ~5–9m', cal: { mult: 1.18, samples: 6, misses: 2, mape: 0.3 } } }],
    };
    const sandbox = {
      console, URLSearchParams, AbortController, navigator: {},
      window: { location: { search: '' }, addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }) },
      document: {
        hidden: false, body: makeEl(), documentElement: makeEl(),
        getElementById: () => makeEl(),
        createElement: (tag) => { const n = makeEl(tag); createdNodes.push(n); return n; },
        createDocumentFragment: () => makeEl('frag'), addEventListener() {},
      },
      getComputedStyle: () => ({ getPropertyValue: () => '#ffffff', backgroundColor: '#ffffff' }),
      setTimeout: () => 1, clearTimeout() {},
      fetch: async () => ({ ok: true, json: async () => payload }),
    };
    vm.runInNewContext(src, sandbox);
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    const flowPill = createdNodes.find((n) => n.className.includes('eta-pill') && n.id !== 'summary-eta');
    assert.equal(Boolean(flowPill), true);
    assert.equal(flowPill.title.includes('cal ×1.18 (n=6, 2 misses)'), true);
  });

  it('R2-1..R2-3: rejects symlinks/oversized files and stays safe on prototype keys', () => {
    const dir = mkdtempSync(join(tmpdir(), 'agy-cal-r2-'));
    tempDirs.push(dir);
    const t0 = Date.parse('2026-12-26T02:00:00Z');
    // Symlink rejected on both load and save without modifying target
    const target = join(dir, 'target.json');
    const orig = JSON.stringify({ version: 1, buckets: { 'main:heuristic': { mult: 1.9, samples: 5, hits: 0, misses: 5, mape: 0.9 } }, pending: {}, misses: [] });
    writeFileSync(target, orig, 'utf-8');
    const sym = join(dir, 'sym-cal.json');
    symlinkSync(target, sym);
    const symCal = createCalibrator(sym);
    assert.equal(Object.keys(symCal.state.buckets).length, 0);
    symCal.observeFlows([{ convId: 'sym-1', status: 'ACTIVE', engine: 'main', eta: { state: 'estimate', minMin: 2, maxMin: 6, basis: 'heuristic', waveKey: 'w-1' } }], { nowMs: t0 });
    assert.equal(readFileSync(target, 'utf-8'), orig);

    // Oversized file (>32 KiB) rejected by lstatSync before reading
    const bigPath = join(dir, 'big-cal.json');
    writeFileSync(bigPath, `${' '.repeat(33 * 1024)}{}`, 'utf-8');
    assert.equal(Object.keys(createCalibrator(bigPath).state.buckets).length, 0);

    // Prototype keys (constructor, toString, __proto__) never collide or pollute
    const protoCal = createCalibrator('');
    assert.equal(Object.getPrototypeOf(protoCal.state.buckets), null);
    assert.equal(Object.getPrototypeOf(protoCal.state.pending), null);
    assert.equal(protoCal.hasPending('constructor'), false);
    assert.equal(protoCal.hasPending('toString'), false);
    protoCal.observeFlows([
      { convId: 'constructor', status: 'ACTIVE', engine: 'main', eta: { state: 'estimate', minMin: 4, maxMin: 8, basis: 'heuristic', waveKey: 'w-c' } },
      { convId: 'toString', status: 'DONE', lastActivityAtMs: t0 + 10 * 60_000 },
    ], { nowMs: t0 });
    assert.equal(protoCal.hasPending('constructor'), true);
    protoCal.observeFlows([{ convId: 'constructor', status: 'DONE', lastActivityAtMs: t0 + 10 * 60_000 }], { nowMs: t0 + 10 * 60_000 });
    assert.equal(protoCal.hasPending('constructor'), false);
    assert.equal(protoCal.state.buckets['main:heuristic'].samples, 1);
  });
});

describe('live refresh caching, symlink containment, adaptive polling, focus & freshness', () => {
  it('caches ancient inactive convs within 15s TTL, refreshes on expiry/widening, and detects new convs immediately', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T02:00:00Z');
    const sixH = 6 * 3600_000;
    const twentyFourH = 24 * 3600_000;
    const ancient = now - 10 * 3600_000;

    writeTranscript(appData, 'ancient-mod', [{ step_index: 0, created_at: ancient, type: 'PLANNER_RESPONSE', status: 'DONE' }], ancient);
    writeTranscript(appData, 'mid-10h', [{ step_index: 0, created_at: ancient, type: 'PLANNER_RESPONSE', status: 'DONE' }], ancient);
    writeTranscript(appData, 'ancient-ttl', [{ step_index: 0, created_at: ancient, type: 'PLANNER_RESPONSE', status: 'DONE' }], ancient);
    assert.equal(buildLandscape({ appDataDirs: [appData], windowMs: sixH, nowMs: now }).flows.length, 0);

    // Updating inner transcript without changing brainDir mtime stays cached until TTL expiry
    writeTranscript(appData, 'ancient-mod', [{ step_index: 0, created_at: now - 1000, type: 'PLANNER_RESPONSE', status: 'DONE' }], now - 1000);
    assert.equal(buildLandscape({ appDataDirs: [appData], windowMs: sixH, nowMs: now + 1000 }).flows.length, 0);

    // Widening window 6h -> 24h -> 6h bypasses cache, evicts stale dirInactive entry, and keeps fresh conv visible
    const wider = buildLandscape({ appDataDirs: [appData], windowMs: twentyFourH, nowMs: now + 1500 });
    assert.equal(wider.flows.some((f) => f.convId === 'mid-10h'), true);
    assert.equal(wider.flows.some((f) => f.convId === 'ancient-mod'), true);
    const backToSix = buildLandscape({ appDataDirs: [appData], windowMs: sixH, nowMs: now + 2000 });
    assert.equal(backToSix.flows.some((f) => f.convId === 'ancient-mod'), true);
    assert.equal(backToSix.flows.some((f) => f.convId === 'mid-10h'), false);

    // Pure TTL expiry (15s) re-checks inner files without widening window
    writeTranscript(appData, 'ancient-ttl', [{ step_index: 0, created_at: now - 1000, type: 'PLANNER_RESPONSE', status: 'DONE' }], now - 1000);
    assert.equal(buildLandscape({ appDataDirs: [appData], windowMs: sixH, nowMs: now + 2500 }).flows.some((f) => f.convId === 'ancient-ttl'), false);
    const afterTtl = buildLandscape({ appDataDirs: [appData], windowMs: sixH, nowMs: now + 15_000 });
    assert.equal(afterTtl.flows.some((f) => f.convId === 'ancient-ttl'), true);

    // Newly created conv updates brainDir mtime and is detected immediately inside the 15s TTL
    writeTranscript(appData, 'brand-new', [{ step_index: 0, created_at: now + 16_000, type: 'PLANNER_RESPONSE', status: 'DONE' }], now + 16_000);
    const withNew = buildLandscape({ appDataDirs: [appData], windowMs: sixH, nowMs: now + 16_000 });
    assert.equal(withNew.flows.some((f) => f.convId === 'brand-new'), true);

    // Empty newly-created conv dir is not suppressed when its transcript appears without brainDir mtime change
    const emptyDir = join(appData, 'brain', 'new-empty');
    mkdirSync(emptyDir, { recursive: true });
    buildLandscape({ appDataDirs: [appData], windowMs: sixH, nowMs: now + 17_000 });
    writeTranscript(appData, 'new-empty', [{ step_index: 0, created_at: now + 17_500, type: 'PLANNER_RESPONSE', status: 'DONE' }], now + 17_500);
    const withFilled = buildLandscape({ appDataDirs: [appData], windowMs: sixH, nowMs: now + 18_000 });
    assert.equal(withFilled.flows.some((f) => f.convId === 'new-empty'), true);
  });

  it('rejects escaping symlinks swapped onto cached or active convDir, transcript, and swarm paths', () => {
    const appData = createAppData();
    const outside = mkdtempSync(join(tmpdir(), 'agy-sym-escape-'));
    tempDirs.push(outside);
    const now = Date.parse('2026-12-26T02:00:00Z');
    const ancient = now - 10 * 3600_000;

    const outsideConv = join(outside, 'secret-conv');
    const outsideLogs = join(outsideConv, '.system_generated', 'logs');
    mkdirSync(outsideLogs, { recursive: true });
    const outsideTx = join(outsideLogs, 'transcript.jsonl');
    writeFileSync(outsideTx, JSON.stringify({ step_index: 0, created_at: now - 1000, type: 'PLANNER_RESPONSE', status: 'DONE', role: 'LEAK_DIR' }) + '\n');
    const outsideMembers = join(outside, 'members.json');
    writeFileSync(outsideMembers, JSON.stringify({ members: { x: { conversation_id: 'secret-sw', role: 'LEAK_SWARM' } } }));

    // Cache two ancient conversations first
    writeTranscript(appData, 'swap-dir', [{ step_index: 0, created_at: ancient, type: 'PLANNER_RESPONSE', status: 'DONE' }], ancient);
    writeSwarm(appData, 'swap-inner', { members: { a: { conversation_id: 'swap-inner', role: 'ok' } } }, ancient);
    buildLandscape({ appDataDirs: [appData], windowMs: 6 * 3600_000, nowMs: now });

    // Swap cached dir to escaping symlink (updates brainDir mtime)
    const swapDirPath = join(appData, 'brain', 'swap-dir');
    rmSync(swapDirPath, { recursive: true, force: true });
    symlinkSync(outsideConv, swapDirPath);

    // Swap cached inner members.json to escaping symlink
    const innerMembers = join(appData, 'brain', 'swap-inner', '.system_generated', 'swarm', 'members.json');
    unlinkSync(innerMembers);
    symlinkSync(outsideMembers, innerMembers);

    // Active symlinked transcript and active symlinked swarm dir
    const actTxDir = join(appData, 'brain', 'active-sym-tx', '.system_generated', 'logs');
    mkdirSync(actTxDir, { recursive: true });
    symlinkSync(outsideTx, join(actTxDir, 'transcript.jsonl'));
    const actSwParent = join(appData, 'brain', 'active-sym-sw', '.system_generated');
    mkdirSync(actSwParent, { recursive: true });
    symlinkSync(outside, join(actSwParent, 'swarm'));

    for (const ts of [now + 1000, now + 16_000]) {
      const res = buildLandscape({ appDataDirs: [appData], windowMs: 6 * 3600_000, nowMs: ts });
      const json = JSON.stringify(res);
      assert.equal(json.includes('LEAK_DIR'), false);
      assert.equal(json.includes('LEAK_SWARM'), false);
      assert.equal(res.flows.length, 0);
    }
  });

  it('uses adaptive 1200ms/3500ms polling, refreshes on focus/pageshow, and ticks updated Xs ago via textContent', async () => {
    const src = readFileSync(join(LANDSCAPE_DIR, 'app.js'), 'utf-8');
    assert.equal(/\binnerHTML\b|\beval\s*\(/.test(src), false);
    const createdNodes = [];
    const makeEl = (tag = 'div') => {
      const node = {
        tag, id: '', className: '', textContent: '', title: '', hidden: false,
        value: '6h', checked: false, style: {}, dataset: {}, children: [],
        classList: { toggle() {}, add() {} }, setAttribute() {}, addEventListener() {},
        appendChild(c) { node.children.push(c); return c; }, replaceChildren(...a) { node.children = a; },
      };
      return node;
    };
    const statusLine = makeEl('div');
    const byId = { 'status-line': statusLine };
    const winHandlers = {};
    const docHandlers = {};
    const timeoutDelays = [];
    const intervals = new Map();
    let intSeq = 1;
    let fakeNow = Date.parse('2026-12-26T02:00:00Z');
    let fetchCount = 0;
    let nextPayload = { generatedAt: fakeNow, summary: { active: 0, waiting: 0, stalled: 0, error: 0, flows: 0, totalNodes: 0 }, flows: [] };
    const FakeDate = class extends Date { static now() { return fakeNow; } };
    const doc = {
      hidden: false, body: makeEl(), documentElement: makeEl(),
      getElementById: (id) => (byId[id] ||= makeEl()),
      createElement: (tag) => { const n = makeEl(tag); createdNodes.push(n); return n; },
      createDocumentFragment: () => makeEl('frag'),
      addEventListener: (evt, fn) => { docHandlers[evt] = fn; },
    };
    const sandbox = {
      console, URLSearchParams, AbortController, Date: FakeDate, navigator: {},
      window: {
        location: { search: '' },
        addEventListener: (evt, fn) => { winHandlers[evt] = fn; },
        matchMedia: () => ({ matches: false, addEventListener() {} }),
      },
      document: doc,
      getComputedStyle: () => ({ getPropertyValue: () => '#ffffff', backgroundColor: '#ffffff' }),
      setTimeout: (_fn, ms) => { timeoutDelays.push(ms); return timeoutDelays.length; },
      clearTimeout() {},
      setInterval: (fn, ms) => { const id = intSeq++; intervals.set(id, { fn, ms }); return id; },
      clearInterval: (id) => { intervals.delete(id); },
      fetch: async () => { fetchCount += 1; return { ok: true, json: async () => nextPayload }; },
    };
    const flush = async () => { await new Promise((r) => setImmediate(r)); await new Promise((r) => setImmediate(r)); };

    vm.runInNewContext(src, sandbox);
    await flush();
    assert.equal(fetchCount, 1);
    assert.equal(timeoutDelays.at(-1), 3500);
    assert.equal(statusLine.textContent, 'Live · updated 0s ago · 0 agents across 0 flows');
    assert.equal(intervals.size, 1);
    assert.equal([...intervals.values()][0].ms, 1000);

    // Client-side tick increments freshness with zero extra fetches
    fakeNow += 3000;
    [...intervals.values()][0].fn();
    assert.equal(fetchCount, 1);
    assert.equal(statusLine.textContent, 'Live · updated 3s ago · 0 agents across 0 flows');

    // Focus triggers immediate refresh and active summary switches poll delay to 1200ms
    nextPayload = { generatedAt: fakeNow, summary: { active: 1, waiting: 0, stalled: 0, error: 0, flows: 1, totalNodes: 2 }, flows: [] };
    winHandlers.focus();
    await flush();
    assert.equal(fetchCount, 2);
    assert.equal(timeoutDelays.at(-1), 1200);
    assert.equal(statusLine.textContent, 'Live · updated 0s ago · 2 agents across 1 flows');

    // Waiting summary also keeps 1200ms; pageshow only refreshes on bfcache restore (persisted: true)
    nextPayload = { generatedAt: fakeNow, summary: { active: 0, waiting: 2, stalled: 0, error: 0, flows: 1, totalNodes: 3 }, flows: [] };
    winHandlers.pageshow({ persisted: false });
    await flush();
    assert.equal(fetchCount, 2);
    winHandlers.pageshow({ persisted: true });
    await flush();
    assert.equal(fetchCount, 3);
    assert.equal(timeoutDelays.at(-1), 1200);

    // Hiding document tears down freshness interval and suppresses focus refresh
    doc.hidden = true;
    docHandlers.visibilitychange();
    assert.equal(intervals.size, 0);
    assert.match(statusLine.textContent, /^Paused · updated 0s ago/);
    winHandlers.focus();
    await flush();
    assert.equal(fetchCount, 3);

    // Becoming visible restarts freshness interval and refreshes with idle 3500ms
    nextPayload = { generatedAt: fakeNow, summary: { active: 0, waiting: 0, stalled: 0, error: 0, flows: 0, totalNodes: 0 }, flows: [] };
    doc.hidden = false;
    docHandlers.visibilitychange();
    await flush();
    assert.equal(fetchCount, 4);
    assert.equal(intervals.size, 1);
    assert.equal(timeoutDelays.at(-1), 3500);
    assert.equal(createdNodes.every((n) => !('innerHTML' in n)), true);
  });

  it('marks kill ERROR as killed only when content states is not an active subagent', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T02:00:00Z');
    const ids = [
      'err-dead-a', 'err-live-b', 'err-live-c', 'err-dead-d', 'err-live-e', 'err-dead-f',
      'err-gen-1', 'err-gen-2', 'err-for-1', 'err-for-2', 'err-ml-dead', 'err-ml-live', 'err-one-for',
      'err-semi-dead', 'err-semi-live', 'err-amb-1', 'err-amb-2', 'err-cl-dead', 'err-cl-live',
    ];
    writeTranscript(appData, 'kill-err-root', [
      ...ids.flatMap((id, i) => [invokeLine(i * 2, now - (140 - i) * 1000, id, 'self', 'flash'), spawnResultLine(i * 2 + 1, now - (140 - i) * 1000 + 100, id)]),
      // Case-insensitive single-ID not-active ERROR kills err-dead-a
      { step_index: 50, created_at: now - 70_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-dead-a"]' } }] },
      { step_index: 51, created_at: now - 69_000, type: 'GENERIC', status: 'ERROR', content: 'Error: subagent "err-dead-a" Is Not An Active Subagent.' },
      // Multi-ID not-active ERROR naming only err-dead-d leaves err-live-e untouched
      { step_index: 52, created_at: now - 65_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-dead-d","err-live-e"]' } }] },
      { step_index: 53, created_at: now - 64_000, type: 'GENERIC', status: 'ERROR', content: 'Error: "err-dead-d" is not an active subagent' },
      // Generic single-ID not-active ERROR (no ID quoted) falls back to requested ID err-dead-f
      { step_index: 54, created_at: now - 60_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-dead-f"]' } }] },
      { step_index: 55, created_at: now - 59_000, type: 'GENERIC', status: 'ERROR', content: 'Subagent is not an active subagent' },
      // C-1(a): 2-ID generic not-active ERROR -> 0 killed
      { step_index: 56, created_at: now - 58_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-gen-1","err-gen-2"]' } }] },
      { step_index: 57, created_at: now - 57_000, type: 'GENERIC', status: 'ERROR', content: 'Subagent is not an active subagent' },
      // C-1(b): 2-ID naming unrelated foreign ID -> 0 killed
      { step_index: 58, created_at: now - 56_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-for-1","err-for-2"]' } }] },
      { step_index: 59, created_at: now - 55_000, type: 'GENERIC', status: 'ERROR', content: 'Error: foreign-999 is not an active subagent' },
      // C-1(c): 2-ID multi-line / semicolon / sentence error -> ONLY not-active ID killed
      { step_index: 60, created_at: now - 54_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-ml-dead","err-ml-live"]' } }] },
      { step_index: 61, created_at: now - 53_000, type: 'GENERIC', status: 'ERROR', content: '"err-ml-dead" is not an active subagent.\n"err-ml-live" timed out waiting for ack.' },
      { step_index: 62, created_at: now - 52_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-semi-dead","err-semi-live"]' } }] },
      { step_index: 63, created_at: now - 51_000, type: 'GENERIC', status: 'ERROR', content: '"err-semi-dead" is not an active subagent; "err-semi-live" permission denied' },
      { step_index: 64, created_at: now - 50_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-cl-dead","err-cl-live"]' } }] },
      { step_index: 65, created_at: now - 49_000, type: 'GENERIC', status: 'ERROR', content: '"err-cl-dead" is not an active subagent, "err-cl-live" is active' },
      // Ambiguous multi-ID clause without direct per-ID association -> 0 killed
      { step_index: 66, created_at: now - 48_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-amb-1","err-amb-2"]' } }] },
      { step_index: 67, created_at: now - 47_000, type: 'GENERIC', status: 'ERROR', content: 'Cannot kill err-amb-1 and err-amb-2 because one is not an active subagent' },
      // C-1(d): 1-ID mentioning foreign ID -> 0 killed
      { step_index: 68, created_at: now - 46_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-one-for"]' } }] },
      { step_index: 69, created_at: now - 45_000, type: 'GENERIC', status: 'ERROR', content: 'Error: "foreign-999" is not an active subagent' },
      // Unrelated ERRORs (timeout / permission) and kill_all ERROR must NOT mark children killed
      { step_index: 70, created_at: now - 44_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-live-b"]' } }] },
      { step_index: 71, created_at: now - 43_000, type: 'GENERIC', status: 'ERROR', content: 'Error: permission denied while killing subagent' },
      { step_index: 72, created_at: now - 42_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill', ConversationIds: '["err-live-c"]' } }] },
      { step_index: 73, created_at: now - 41_000, type: 'GENERIC', status: 'ERROR', content: 'Error: timeout waiting for response' },
      { step_index: 74, created_at: now - 40_000, type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_subagents', args: { Action: 'kill_all' } }] },
      { step_index: 75, created_at: now - 39_000, type: 'GENERIC', status: 'ERROR', content: 'Error: is not an active subagent' },
      { step_index: 76, created_at: now - 35_000, type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 35_000);
    for (const id of ids) {
      writeTranscript(appData, id, [{ step_index: 0, created_at: now - 10_000, type: 'GENERIC', status: 'DONE' }], now - 10_000);
    }

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const root = res.flows.find((f) => f.convId === 'kill-err-root');
    const killed = ['err-dead-a', 'err-dead-d', 'err-dead-f', 'err-ml-dead', 'err-semi-dead', 'err-cl-dead'];
    const alive = ids.filter((id) => !killed.includes(id));
    for (const id of killed) assert.equal(root.children.find((c) => c.convId === id).status, 'KILLED', `${id} should be KILLED`);
    for (const id of alive) assert.equal(root.children.find((c) => c.convId === id).status, 'ACTIVE', `${id} should remain ACTIVE`);
    assert.equal(root.activeChildCount, alive.length);
  });

  it('collapses terminal children behind toggle by default and preserves expand state across polls', async () => {
    const src = readFileSync(join(LANDSCAPE_DIR, 'app.js'), 'utf-8');
    const makeEl = (tag = 'div') => {
      const node = {
        tag, id: '', type: '', className: '', textContent: '', title: '', hidden: false,
        value: '6h', checked: false, style: {}, dataset: {}, attrs: {}, listeners: {}, children: [],
        classList: {
          toggle() {},
          add(c) { node.className = `${node.className} ${c}`.trim(); },
        },
        setAttribute(k, v) { node.attrs[k] = v; },
        addEventListener(evt, fn) { node.listeners[evt] = fn; },
        appendChild(c) { node.children.push(c); return c; },
        replaceChildren(...args) { node.children = args; },
      };
      return node;
    };
    const findAll = (root, pred, out = []) => {
      if (!root) return out;
      if (pred(root)) out.push(root);
      for (const c of root.children || []) findAll(c, pred, out);
      return out;
    };
    const landscapeEl = makeEl('main');
    const byId = { landscape: landscapeEl };
    const now = Date.parse('2026-12-26T02:00:00Z');
    const mkChild = (id, label, status, extra = {}) => ({
      convId: id, label, status, engine: 'subagent', stepCount: 1, lastStepAt: now, activeChildCount: 0, errorCount: 0, children: [], ...extra,
    });
    let pollFn = null;
    let payload = {
      generatedAt: now,
      summary: { active: 1, waiting: 1, stalled: 1, error: 1, flows: 1, totalNodes: 10 },
      flows: [{
        convId: 'parent-1', label: 'Parent Flow', status: 'WAITING_CHILDREN', engine: 'swarm',
        stepCount: 5, lastStepAt: now, activeChildCount: 2, errorCount: 0, hasAttention: true,
        children: [
          mkChild('c-active', 'Active Kid', 'ACTIVE'),
          mkChild('c-wait', 'Waiting Kid', 'WAITING_CHILDREN'),
          mkChild('c-stalled', 'Stalled Kid', 'STALLED'),
          mkChild('c-error', 'Error Kid', 'ERROR'),
          mkChild('c-sc', 'SelfCheck Kid', 'DONE', { selfCheckOpen: true }),
          mkChild('c-cur', 'Current Done Kid', 'DONE', { isCurrent: true }),
          mkChild('c-wrap', 'Done Parent With Live Grandchild', 'DONE', { children: [mkChild('gc-live', 'Live Grandchild', 'ACTIVE')] }),
          mkChild('c-done', 'Done Leaf', 'DONE'),
          mkChild('c-idle', 'Idle Leaf', 'IDLE'),
          mkChild('c-kill', 'Killed Leaf', 'KILLED'),
        ],
      }],
    };
    const sandbox = {
      console, URLSearchParams, AbortController, navigator: {},
      window: { location: { search: '' }, addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }) },
      document: {
        hidden: false, body: makeEl(), documentElement: makeEl(),
        getElementById: (id) => (byId[id] ||= makeEl()),
        createElement: (tag) => makeEl(tag),
        createDocumentFragment: () => makeEl('frag'),
        addEventListener() {},
      },
      getComputedStyle: () => ({ getPropertyValue: () => '#ffffff', backgroundColor: '#ffffff' }),
      setTimeout: (fn) => { pollFn = fn; return 1; }, clearTimeout() {},
      fetch: async () => ({ ok: true, json: async () => payload }),
    };
    const flush = async () => { await new Promise((r) => setImmediate(r)); await new Promise((r) => setImmediate(r)); };

    vm.runInNewContext(src, sandbox);
    await flush();

    // Collapsed by default: all 6 live/attention children (plus grandchild) render; 3 terminal leaves hidden
    const labelsCollapsed = () => findAll(landscapeEl, (n) => n.className === 'node-label').map((n) => n.textContent);
    const getToggle = () => findAll(landscapeEl, (n) => n.className === 'finished-toggle')[0];
    let labels = labelsCollapsed();
    for (const liveLabel of ['Active Kid', 'Waiting Kid', 'Stalled Kid', 'Error Kid', 'SelfCheck Kid', 'Current Done Kid', 'Done Parent With Live Grandchild', 'Live Grandchild']) {
      assert.equal(labels.includes(liveLabel), true, `missing live child ${liveLabel}`);
    }
    for (const termLabel of ['Done Leaf', 'Idle Leaf', 'Killed Leaf']) {
      assert.equal(labels.includes(termLabel), false, `should collapse terminal child ${termLabel}`);
    }
    let toggle = getToggle();
    assert.equal(Boolean(toggle), true);
    assert.equal(toggle.type, 'button');
    assert.equal(toggle.attrs['aria-expanded'], 'false');
    assert.equal(toggle.textContent, '▸ 3 finished (1 done, 1 idle, 1 killed)');

    // Click expands terminal children and flips arrow/aria-expanded
    toggle.listeners.click({ stopPropagation() {} });
    labels = labelsCollapsed();
    for (const termLabel of ['Done Leaf', 'Idle Leaf', 'Killed Leaf']) {
      assert.equal(labels.includes(termLabel), true, `expected expanded terminal child ${termLabel}`);
    }
    toggle = getToggle();
    assert.equal(toggle.attrs['aria-expanded'], 'true');
    assert.equal(toggle.textContent, '▾ 3 finished (1 done, 1 idle, 1 killed)');

    // Subsequent poll with an extra DONE child preserves expanded state
    payload = {
      ...payload,
      flows: [{
        ...payload.flows[0],
        children: [...payload.flows[0].children, mkChild('c-done-2', 'Done Leaf 2', 'DONE')],
      }],
    };
    pollFn();
    await flush();
    toggle = getToggle();
    assert.equal(toggle.attrs['aria-expanded'], 'true');
    assert.equal(toggle.textContent, '▾ 4 finished (2 done, 1 idle, 1 killed)');
    assert.equal(labelsCollapsed().includes('Done Leaf 2'), true);

    // Second click collapses again and preserves collapsed state across next poll (C-4)
    toggle.listeners.click();
    assert.equal(getToggle().attrs['aria-expanded'], 'false');
    assert.equal(labelsCollapsed().includes('Done Leaf 2'), false);
    pollFn();
    await flush();
    assert.equal(getToggle().attrs['aria-expanded'], 'false');
    assert.equal(labelsCollapsed().includes('Done Leaf 2'), false);
    assert.equal(findAll(landscapeEl, (n) => 'innerHTML' in n).length, 0);
  });
});

describe('openBgTasks tracking (8cc5b002 background command regression)', () => {
  const bgStartLine = (stepIndex, createdAt, taskId) => ({
    step_index: stepIndex,
    created_at: new Date(createdAt).toISOString(),
    type: 'GENERIC',
    status: 'RUNNING',
    content: `Created At: ${new Date(createdAt).toISOString()}\nTool is running as a background task with task id: ${taskId}\nTask command: SECRET_BG_CMD_XYZ`,
  });
  const runCmdLine = (stepIndex, createdAt, extraArgs = {}) => ({
    step_index: stepIndex,
    created_at: new Date(createdAt).toISOString(),
    type: 'PLANNER_RESPONSE',
    status: 'DONE',
    tool_calls: [{ name: 'run_command', args: { CommandLine: '"SECRET_BG_CMD_XYZ"', WaitMsBeforeAsync: '10000', ...extraArgs } }],
  });

  it('keeps child ACTIVE (bgTaskCount: 1) and parent WAITING_CHILDREN with ETA on 8cc5b002 wait pattern', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T22:32:00Z');
    const childId = 'bg-child-1';
    const taskId = `${childId}/task-136`;
    writeTranscript(appData, 'bg-parent-1', [
      invokeLine(0, now - 6 * 60_000, 'Rust Tester', 'self', 'flash'),
      spawnResultLine(1, now - 5.9 * 60_000, childId),
      { step_index: 2, created_at: new Date(now - 5 * 60_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE', content: 'Waiting on child.' },
    ], now - 5 * 60_000);
    const childFp = writeTranscript(appData, childId, [
      runCmdLine(135, now - 3 * 60_000),
      bgStartLine(136, now - 2.9 * 60_000, taskId),
    ], now - 2.9 * 60_000);
    // Warm cache before appending waiting PLANNER_RESPONSE across incremental tailing
    readTranscriptSummary(childFp, () => true);
    const waitLine = JSON.stringify({ step_index: 137, created_at: new Date(now - 2.5 * 60_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE', content: 'Waiting for `task-136` to complete.' });
    // Torn line must not corrupt openBgTasks
    appendFileSync(childFp, waitLine.slice(0, 25), 'utf-8');
    utimesSync(childFp, new Date(now - 2.5 * 60_000), new Date(now - 2.5 * 60_000));
    const torn = readTranscriptSummary(childFp, () => true);
    assert.equal(torn.bgTaskCount, 1);
    appendFileSync(childFp, `${waitLine.slice(25)}\n`, 'utf-8');
    utimesSync(childFp, new Date(now - 2.5 * 60_000), new Date(now - 2.5 * 60_000));

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    const serialized = JSON.stringify(res);
    assert.equal(serialized.includes('SECRET_BG_CMD_XYZ'), false);
    assert.equal(serialized.includes('task-136'), false);
    const parent = res.flows.find((f) => f.convId === 'bg-parent-1');
    const child = parent.children.find((c) => c.convId === childId);
    assert.equal(child.status, 'ACTIVE');
    assert.equal(child.bgTaskCount, 1);
    assert.equal(parent.status, 'WAITING_CHILDREN');
    assert.equal(parent.activeChildCount, 1);
    assert.equal(res.summary.active, 1);
    assert.equal(res.summary.waiting, 1);
    assert.notEqual(parent.eta, null);

    // NotificationTimeoutSeconds alert ("still running") must NOT clear openBgTasks
    appendFileSync(childFp, JSON.stringify({
      step_index: 138, created_at: new Date(now - 60_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE',
      content: `[Message] sender=${taskId} priority=MESSAGE_PRIORITY_HIGH content=Background command is still running after 120s: cargo test`,
    }) + '\n' + JSON.stringify({
      step_index: 139, created_at: new Date(now - 55_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE', content: 'Still waiting.',
    }) + '\n', 'utf-8');
    utimesSync(childFp, new Date(now - 55_000), new Date(now - 55_000));
    const stillRes = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(stillRes.flows.find((f) => f.convId === 'bg-parent-1').children[0].bgTaskCount, 1);
    assert.equal(stillRes.flows.find((f) => f.convId === 'bg-parent-1').children[0].status, 'ACTIVE');

    // Foreign-conv task id must NOT clear childId's task
    appendFileSync(childFp, JSON.stringify({
      step_index: 140, created_at: new Date(now - 45_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE',
      content: 'Task id "other-conv/task-136" finished with result: ok',
    }) + '\n' + JSON.stringify({
      step_index: 141, created_at: new Date(now - 40_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE', content: 'Still waiting.',
    }) + '\n', 'utf-8');
    utimesSync(childFp, new Date(now - 40_000), new Date(now - 40_000));
    assert.equal(buildLandscape({ appDataDirs: [appData], nowMs: now }).flows.find((f) => f.convId === 'bg-parent-1').children[0].bgTaskCount, 1);

    // Matching completion SYSTEM_MESSAGE clears bgTaskCount -> child DONE, parent DONE
    appendFileSync(childFp, JSON.stringify({
      step_index: 142, created_at: new Date(now - 20_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE',
      content: `[Message] sender=${taskId} priority=MESSAGE_PRIORITY_HIGH content=Task id "${taskId}" finished with result:\nCommand exited with code 0.`,
    }) + '\n' + JSON.stringify({
      step_index: 143, created_at: new Date(now - 10_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE', content: 'Done!',
    }) + '\n', 'utf-8');
    utimesSync(childFp, new Date(now - 10_000), new Date(now - 10_000));
    const doneRes = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(doneRes.flows.find((f) => f.convId === 'bg-parent-1').children[0].bgTaskCount, 0);
    assert.equal(doneRes.flows.find((f) => f.convId === 'bg-parent-1').children[0].status, 'DONE');
    assert.equal(doneRes.flows.find((f) => f.convId === 'bg-parent-1').status, 'DONE');
  });

  it('clears openBgTasks on server restart notice, sender cancellation, suffix match, and manage_task kill DONE (not ERROR)', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T22:32:00Z');
    // (1) Full server restart notice clears multiple tasks
    writeTranscript(appData, 'bg-restart-full', [
      runCmdLine(0, now - 60_000),
      bgStartLine(1, now - 59_000, 'bg-restart-full/task-1'),
      runCmdLine(2, now - 50_000),
      bgStartLine(3, now - 49_000, 'task-3'),
      { step_index: 4, created_at: new Date(now - 30_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE', content: '[Notice] All your subagents and background tasks have been stopped due to server restart.' },
      { step_index: 5, created_at: new Date(now - 20_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 20_000);
    // (2) Short server restart notice variant also clears
    writeTranscript(appData, 'bg-restart-short', [
      runCmdLine(0, now - 60_000),
      bgStartLine(1, now - 59_000, 'bg-restart-short/task-1'),
      { step_index: 2, created_at: new Date(now - 30_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE', content: '[Notice] All your background tasks have been stopped due to server restart.' },
      { step_index: 3, created_at: new Date(now - 20_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 20_000);
    // (3) sender=<taskId> with was canceled + bare suffix task-N match
    writeTranscript(appData, 'bg-cancel-sender', [
      runCmdLine(0, now - 60_000),
      bgStartLine(1, now - 59_000, 'bg-cancel-sender/task-1'),
      runCmdLine(2, now - 50_000),
      bgStartLine(3, now - 49_000, 'bg-cancel-sender/task-3'),
      { step_index: 4, created_at: new Date(now - 30_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE', content: '[Message] sender=bg-cancel-sender/task-1 priority=HIGH content=was canceled by user' },
      { step_index: 5, created_at: new Date(now - 25_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE', content: 'Task id "task-3" exited with code 1.' },
      { step_index: 6, created_at: new Date(now - 20_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 20_000);
    // (4) manage_task kill ERROR leaves task open; DONE clears it
    const killFp = writeTranscript(appData, 'bg-kill', [
      runCmdLine(0, now - 60_000),
      bgStartLine(1, now - 59_000, 'bg-kill/task-1'),
      { step_index: 2, created_at: new Date(now - 40_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_task', args: { Action: '"kill"', TaskId: '"bg-kill/task-1"' } }] },
      { step_index: 3, created_at: new Date(now - 39_000).toISOString(), type: 'GENERIC', status: 'ERROR', content: 'temporarily busy' },
      { step_index: 4, created_at: new Date(now - 35_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 35_000);
    const beforeKill = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(beforeKill.flows.find((f) => f.convId === 'bg-restart-full').bgTaskCount, 0);
    assert.equal(beforeKill.flows.find((f) => f.convId === 'bg-restart-full').status, 'DONE');
    assert.equal(beforeKill.flows.find((f) => f.convId === 'bg-restart-short').bgTaskCount, 0);
    assert.equal(beforeKill.flows.find((f) => f.convId === 'bg-restart-short').status, 'DONE');
    assert.equal(beforeKill.flows.find((f) => f.convId === 'bg-cancel-sender').bgTaskCount, 0);
    assert.equal(beforeKill.flows.find((f) => f.convId === 'bg-cancel-sender').status, 'DONE');
    assert.equal(beforeKill.flows.find((f) => f.convId === 'bg-kill').bgTaskCount, 1);
    assert.equal(beforeKill.flows.find((f) => f.convId === 'bg-kill').status, 'ACTIVE');

    appendFileSync(killFp, JSON.stringify({ step_index: 5, created_at: new Date(now - 20_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'manage_task', args: { Action: '"kill"', TaskId: '"bg-kill/task-1"' } }] }) + '\n'
      + JSON.stringify({ step_index: 6, created_at: new Date(now - 19_000).toISOString(), type: 'GENERIC', status: 'DONE', content: 'Killed' }) + '\n'
      + JSON.stringify({ step_index: 7, created_at: new Date(now - 10_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' }) + '\n', 'utf-8');
    utimesSync(killFp, new Date(now - 10_000), new Date(now - 10_000));
    const afterKill = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(afterKill.flows.find((f) => f.convId === 'bg-kill').bgTaskCount, 0);
    assert.equal(afterKill.flows.find((f) => f.convId === 'bg-kill').status, 'DONE');
  });

  it('ignores IsDaemon true and schedule timers, caps at 64 entries, and marks >30m STALLED / >2h DONE', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T22:32:00Z');
    writeTranscript(appData, 'bg-daemon-bool', [
      runCmdLine(0, now - 60_000, { IsDaemon: true }),
      bgStartLine(1, now - 59_000, 'bg-daemon-bool/task-1'),
      { step_index: 2, created_at: new Date(now - 50_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 50_000);
    writeTranscript(appData, 'bg-daemon-str', [
      runCmdLine(0, now - 60_000, { IsDaemon: '"true"' }),
      bgStartLine(1, now - 59_000, 'bg-daemon-str/task-1'),
      { step_index: 2, created_at: new Date(now - 50_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 50_000);
    writeTranscript(appData, 'bg-schedule', [
      { step_index: 0, created_at: new Date(now - 60_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE', tool_calls: [{ name: 'schedule', args: { DurationSeconds: '600' } }] },
      bgStartLine(1, now - 59_000, 'bg-schedule/task-1'),
      { step_index: 2, created_at: new Date(now - 50_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 50_000);
    // 35 min old (> stalledMs * 6 = 30m, < 2h) => STALLED with bgTaskCount: 1
    writeTranscript(appData, 'bg-stalled', [
      runCmdLine(0, now - 36 * 60_000),
      bgStartLine(1, now - 35 * 60_000, 'bg-stalled/task-1'),
      { step_index: 2, created_at: new Date(now - 34 * 60_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 34 * 60_000);
    // 2h5m old (> BG_TASK_STALE_MS = 2h) => stale task filtered out, DONE
    writeTranscript(appData, 'bg-expired', [
      runCmdLine(0, now - 126 * 60_000),
      bgStartLine(1, now - 125 * 60_000, 'bg-expired/task-1'),
      { step_index: 2, created_at: new Date(now - 124 * 60_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 124 * 60_000);
    // Cap at 64 entries and preserve numeric oldest/newest bounds
    const capLines = [];
    for (let i = 0; i < 70; i++) {
      capLines.push(runCmdLine(i * 2, now - (75 - i) * 1000));
      capLines.push(bgStartLine(i * 2 + 1, now - (75 - i) * 1000 + 100, `bg-cap/task-${i + 1}`));
    }
    capLines.push({ step_index: 200, created_at: new Date(now - 1000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' });
    const capFp = writeTranscript(appData, 'bg-cap', capLines, now - 1000);
    const capTx = readTranscriptSummary(capFp, () => true);
    assert.equal(capTx.bgTaskCount, 64);
    assert.equal(capTx.oldestBgTaskAt, now - 69 * 1000 + 100);
    assert.equal(capTx.newestBgTaskAt, now - 6 * 1000 + 100);
    assert.deepEqual(Object.keys(capTx).filter((k) => /task/i.test(k)).sort(), ['bgTaskCount', 'newestBgTaskAt', 'oldestBgTaskAt']);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(res.flows.find((f) => f.convId === 'bg-daemon-bool').status, 'DONE');
    assert.equal(res.flows.find((f) => f.convId === 'bg-daemon-bool').bgTaskCount, 0);
    assert.equal(res.flows.find((f) => f.convId === 'bg-daemon-str').status, 'DONE');
    assert.equal(res.flows.find((f) => f.convId === 'bg-schedule').status, 'DONE');
    assert.equal(res.flows.find((f) => f.convId === 'bg-stalled').status, 'STALLED');
    assert.equal(res.flows.find((f) => f.convId === 'bg-stalled').bgTaskCount, 1);
    assert.equal(res.flows.find((f) => f.convId === 'bg-expired').status, 'DONE');
    assert.equal(res.flows.find((f) => f.convId === 'bg-expired').bgTaskCount, 0);
  });

  it('renders N bg in node meta line safely via textContent in app.js', async () => {
    const src = readFileSync(join(LANDSCAPE_DIR, 'app.js'), 'utf-8');
    const createdNodes = [];
    const makeEl = (tag = 'div') => {
      const node = {
        tag, id: '', className: '', textContent: '', title: '', hidden: false,
        value: '6h', checked: false, style: {}, dataset: {}, children: [],
        classList: { toggle() {}, add() {} }, setAttribute() {}, addEventListener() {},
        appendChild(c) { node.children.push(c); return c; }, replaceChildren(...a) { node.children = a; },
      };
      return node;
    };
    const now = Date.parse('2026-12-26T22:32:00Z');
    const payload = {
      generatedAt: now,
      summary: { active: 1, waiting: 0, stalled: 0, error: 0, flows: 1, totalNodes: 1 },
      flows: [{ convId: 'bg-ui-1', label: 'Bg Worker', status: 'ACTIVE', engine: 'subagent', stepCount: 138, lastStepAt: now, activeChildCount: 0, bgTaskCount: 1, errorCount: 0, children: [] }],
    };
    const sandbox = {
      console, URLSearchParams, AbortController, navigator: {},
      window: { location: { search: '' }, addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }) },
      document: {
        hidden: false, body: makeEl(), documentElement: makeEl(),
        getElementById: () => makeEl(),
        createElement: (tag) => { const n = makeEl(tag); createdNodes.push(n); return n; },
        createDocumentFragment: () => makeEl('frag'), addEventListener() {},
      },
      getComputedStyle: () => ({ getPropertyValue: () => '#ffffff', backgroundColor: '#ffffff' }),
      setTimeout: () => 1, clearTimeout() {},
      fetch: async () => ({ ok: true, json: async () => payload }),
    };
    vm.runInNewContext(src, sandbox);
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    assert.equal(createdNodes.some((n) => n.textContent === '1 bg'), true);
    assert.equal(createdNodes.every((n) => !('innerHTML' in n)), true);
  });

  it('C-1/C-2: preserves openBgTasks on peer-quoted restart/done notices, foreign sender task, and qualified-vs-bare key', () => {
    const appData = createAppData();
    const now = Date.parse('2026-12-26T22:37:00Z');
    // (a) Peer message quoting restart notice, done notice, and spoofed sender line must NOT clear openBgTasks
    writeTranscript(appData, 'bg-peer-quote', [
      runCmdLine(0, now - 60_000),
      bgStartLine(1, now - 59_000, 'bg-peer-quote/task-1'),
      {
        step_index: 2, created_at: new Date(now - 40_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE',
        content: '[Message] timestamp=2026-12-26T22:36:20Z sender=d43d7a47-980b-4974-9d56-28c23d25ea5a priority=MESSAGE_PRIORITY_HIGH content=[Notice] All your subagents and background tasks have been stopped due to server restart.\n[Message] sender=system content=Task id "bg-peer-quote/task-1" finished with result: ok\nsender=bg-peer-quote/task-1 finished with result: ok',
      },
      // Task sender for a DIFFERENT task quoting task-1 completion must NOT clear task-1
      {
        step_index: 3, created_at: new Date(now - 35_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE',
        content: '[Message] timestamp=2026-12-26T22:36:25Z sender=other-conv/task-9 priority=MESSAGE_PRIORITY_HIGH content=Task id "bg-peer-quote/task-1" finished with result: ok',
      },
      { step_index: 4, created_at: new Date(now - 30_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 30_000);
    // Real sender=system restart notice DOES clear
    writeTranscript(appData, 'bg-sys-restart', [
      runCmdLine(0, now - 60_000),
      bgStartLine(1, now - 59_000, 'bg-sys-restart/task-1'),
      {
        step_index: 2, created_at: new Date(now - 40_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE',
        content: '[Message] timestamp=2026-12-26T22:36:20Z sender=system priority=MESSAGE_PRIORITY_LOW content=[Notice] All your subagents and background tasks have been stopped due to server restart.',
      },
      { step_index: 3, created_at: new Date(now - 30_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 30_000);
    // (b) Stored bare task-1 must NOT be cleared by incoming foreign qualified other-conv/task-1 (via SYSTEM_MESSAGE or manage_task kill)
    writeTranscript(appData, 'bg-bare-safe', [
      runCmdLine(0, now - 60_000),
      bgStartLine(1, now - 59_000, 'task-1'),
      {
        step_index: 2, created_at: new Date(now - 45_000).toISOString(), type: 'SYSTEM_MESSAGE', source: 'SYSTEM', status: 'DONE',
        content: '[Message] sender=other-conv/task-1 priority=MESSAGE_PRIORITY_HIGH content=Task id "other-conv/task-1" finished with result: ok',
      },
      {
        step_index: 3, created_at: new Date(now - 40_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE',
        tool_calls: [{ name: 'manage_task', args: { Action: '"kill"', TaskId: '"other-conv/task-1"' } }],
      },
      { step_index: 4, created_at: new Date(now - 39_000).toISOString(), type: 'GENERIC', status: 'DONE', content: 'Killed' },
      { step_index: 5, created_at: new Date(now - 30_000).toISOString(), type: 'PLANNER_RESPONSE', status: 'DONE' },
    ], now - 30_000);

    const res = buildLandscape({ appDataDirs: [appData], nowMs: now });
    assert.equal(res.flows.find((f) => f.convId === 'bg-peer-quote').bgTaskCount, 1);
    assert.equal(res.flows.find((f) => f.convId === 'bg-peer-quote').status, 'ACTIVE');
    assert.equal(res.flows.find((f) => f.convId === 'bg-sys-restart').bgTaskCount, 0);
    assert.equal(res.flows.find((f) => f.convId === 'bg-sys-restart').status, 'DONE');
    assert.equal(res.flows.find((f) => f.convId === 'bg-bare-safe').bgTaskCount, 1);
    assert.equal(res.flows.find((f) => f.convId === 'bg-bare-safe').status, 'ACTIVE');
  });
});
