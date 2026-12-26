import { createRedactionState, redactText } from './redact.js';

const VERSION = '0.1.0';
const MAX_BODY_BYTES = 65536;
const GITHUB_TIMEOUT_MS = 10000;
const TELEGRAM_TIMEOUT_MS = 5000;
const DEFAULT_RL_MAX = 10;
const DEFAULT_RL_WINDOW_MS = 10 * 60 * 1000;
const MAX_RL_KEYS = 1000;
const MAX_GLOBAL_REPORTS = 60;
const REPO_PATTERN = /^[a-zA-Z0-9_.-]+\/[a-zA-Z0-9_.-]+$/;
const LABEL_PATTERN = /^[a-zA-Z0-9._: -]{1,50}$/;

const FIELD_SPECS = [
  ['plugin_version', 32, 'req'], ['os', 80, 'req'], ['component', 64, 'req'],
  ['title', 160, 'req'], ['summary', 4000, 'req'], ['python_version', 32, 'null'],
  ['node_version', 32, 'null'], ['error_code', 64, 'null'], ['expected', 2000, 'opt'],
  ['actual', 2000, 'opt'], ['structural_trace', 12000, 'opt'], ['user_note', 2000, 'opt'],
];
const ALLOWED_KEYS = new Set(['schema_version', 'edition', 'hooks_active', 'repro_steps', ...FIELD_SPECS.map(([k]) => k)]);

const rateLimitStore = new Map();
const globalRateLimit = { count: 0, resetAt: 0 };

function jsonResponse(status, payload, extraHeaders = {}) {
  const headers = { 'Content-Type': 'application/json', 'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'no-store', ...extraHeaders };
  return new Response(JSON.stringify(payload), { status, headers });
}

function generateReportId() {
  const bytes = new Uint8Array(6);
  crypto.getRandomValues(bytes);
  return 'r_' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

function safeSingleLine(value, maxLen) {
  return String(value).replace(/[`\r\n\t]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, maxLen);
}

function expandIpv6Prefix64(addr) {
  let clean = addr.toLowerCase().split('%')[0];
  if (clean.startsWith('[') && clean.endsWith(']')) clean = clean.slice(1, -1);
  let mappedIpv4 = null;
  const lastColon = clean.lastIndexOf(':');
  if (clean.includes('.') && lastColon !== -1) {
    const tail = clean.slice(lastColon + 1);
    const octets = tail.split('.').map(Number);
    if (/^\d{1,3}(?:\.\d{1,3}){3}$/.test(tail) && octets.every((n) => n >= 0 && n <= 255)) {
      const hi = ((octets[0] << 8) | octets[1]).toString(16);
      const lo = ((octets[2] << 8) | octets[3]).toString(16);
      clean = `${clean.slice(0, lastColon)}:${hi}:${lo}`;
      mappedIpv4 = tail;
    }
  }
  const halves = clean.split('::');
  if (halves.length > 2) return clean;
  let groups;
  if (halves.length === 2) {
    const left = halves[0] ? halves[0].split(':').filter(Boolean) : [];
    const right = halves[1] ? halves[1].split(':').filter(Boolean) : [];
    const fill = 8 - (left.length + right.length);
    if (fill < 0) return clean;
    groups = [...left, ...Array(fill).fill('0'), ...right];
  } else {
    groups = clean.split(':');
    if (groups.length !== 8) return clean;
  }
  const norm = groups.map((g) => g.replace(/^0+/, '') || '0');
  if (mappedIpv4 && norm.slice(0, 5).every((g) => g === '0') && norm[5] === 'ffff') return mappedIpv4;
  return `${norm.slice(0, 4).join(':')}::/64`;
}

function normalizeClientKey(rawHeader) {
  const ip = (rawHeader || '').trim();
  if (!ip) return 'unknown';
  return ip.includes(':') ? expandIpv6Prefix64(ip) : ip;
}

function purgeExpiredRateLimitEntries(now) {
  for (const [key, entry] of rateLimitStore) if (entry.resetAt <= now) rateLimitStore.delete(key);
}

function checkGlobalSinkLimit() {
  const now = Date.now();
  if (now >= globalRateLimit.resetAt) {
    globalRateLimit.count = 1;
    globalRateLimit.resetAt = now + DEFAULT_RL_WINDOW_MS;
    return { ok: true };
  }
  if (globalRateLimit.count >= MAX_GLOBAL_REPORTS) return { ok: false, status: 429, error: 'rate_limited' };
  globalRateLimit.count += 1;
  return { ok: true };
}

async function checkRateLimit(request, env) {
  const clientKey = normalizeClientKey(request.headers.get('cf-connecting-ip'));
  if (env?.RATE_LIMITER && typeof env.RATE_LIMITER.limit === 'function') {
    try {
      const outcome = await env.RATE_LIMITER.limit({ key: clientKey });
      return outcome?.success ? { ok: true } : { ok: false, status: 429, error: 'rate_limited' };
    } catch {
      return { ok: false, status: 503, error: 'rate_limit_unavailable' };
    }
  }
  const now = Date.now();
  const current = rateLimitStore.get(clientKey);
  if (!current || current.resetAt <= now) {
    if (!current && rateLimitStore.size >= MAX_RL_KEYS) {
      purgeExpiredRateLimitEntries(now);
      if (rateLimitStore.size >= MAX_RL_KEYS) return { ok: false, status: 429, error: 'rate_limited' };
    }
    rateLimitStore.set(clientKey, { count: 1, resetAt: now + DEFAULT_RL_WINDOW_MS });
    return { ok: true };
  }
  if (current.count >= DEFAULT_RL_MAX) return { ok: false, status: 429, error: 'rate_limited' };
  current.count += 1;
  return { ok: true };
}

async function readBoundedBody(request) {
  const clHeader = request.headers.get('content-length');
  if (clHeader !== null) {
    const trimmed = clHeader.trim();
    if (!/^\d+$/.test(trimmed)) return { ok: false, status: 400, error: 'invalid_content_length' };
    if (Number(trimmed) > MAX_BODY_BYTES) return { ok: false, status: 413, error: 'payload_too_large' };
  }
  if (!request.body) return { ok: false, status: 400, error: 'invalid_json' };
  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > MAX_BODY_BYTES) {
        await reader.cancel().catch(() => {});
        return { ok: false, status: 413, error: 'payload_too_large' };
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const buf = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) { buf.set(chunk, offset); offset += chunk.byteLength; }
  try { return { ok: true, text: new TextDecoder('utf-8', { fatal: true }).decode(buf) }; }
  catch { return { ok: false, status: 400, error: 'invalid_encoding' }; }
}

function validateStringArray(value, maxItems, maxItemLen, field) {
  if (!Array.isArray(value) || value.length > maxItems) return field;
  for (const item of value) {
    if (typeof item !== 'string' || item.length > maxItemLen) return field;
  }
  return null;
}

function isValidStringField(val, max, mode) {
  if (val === undefined) return mode !== 'req';
  if (val === null) return mode === 'null';
  if (typeof val !== 'string' || val.length > max) return false;
  return mode !== 'req' || val.trim().length > 0;
}

function validateReport(payload) {
  if (payload === null || typeof payload !== 'object' || Array.isArray(payload)) {
    return { ok: false, error: 'invalid_payload', field: 'root' };
  }
  for (const key of Object.keys(payload)) {
    if (!ALLOWED_KEYS.has(key)) return { ok: false, error: 'unknown_field', field: key };
  }
  if (payload.schema_version !== 1) return { ok: false, error: 'invalid_payload', field: 'schema_version' };
  if (payload.edition !== 'en' && payload.edition !== 'ru') {
    return { ok: false, error: 'invalid_payload', field: 'edition' };
  }
  for (const [key, max, mode] of FIELD_SPECS) {
    if (!isValidStringField(payload[key], max, mode)) {
      return { ok: false, error: 'invalid_payload', field: key };
    }
  }
  if (validateStringArray(payload.hooks_active, 20, 64, 'hooks_active')) {
    return { ok: false, error: 'invalid_payload', field: 'hooks_active' };
  }
  if (payload.repro_steps !== undefined && validateStringArray(payload.repro_steps, 20, 400, 'repro_steps')) {
    return { ok: false, error: 'invalid_payload', field: 'repro_steps' };
  }
  return { ok: true, value: payload };
}

function redactReport(raw) {
  const state = createRedactionState();
  const out = {
    schema_version: 1,
    edition: raw.edition,
    hooks_active: raw.hooks_active.map((h) => redactText(h, state)),
    repro_steps: (raw.repro_steps || []).map((s) => redactText(s, state)),
  };
  for (const [key, , mode] of FIELD_SPECS) {
    const val = raw[key];
    out[key] = typeof val === 'string' ? redactText(val, state) : (mode === 'null' ? null : '');
  }
  return out;
}

function resolveGitHubConfig(env) {
  const token = typeof env?.GITHUB_TOKEN === 'string' ? env.GITHUB_TOKEN.trim() : '';
  const repo = typeof env?.GITHUB_REPO === 'string' ? env.GITHUB_REPO.trim() : '';
  if (!token || !REPO_PATTERN.test(repo) || repo.toUpperCase().startsWith('YOUR_ORG/')) return null;
  const [owner, name] = repo.split('/');
  if (owner === '.' || owner === '..' || name === '.' || name === '..') return null;
  return { token, repo };
}

function parseLabels(rawLabels) {
  if (typeof rawLabels !== 'string' || rawLabels.trim().length === 0) return ['bug', 'auto-report'];
  const labels = rawLabels.split(',').map((item) => item.trim()).filter((item) => LABEL_PATTERN.test(item)).slice(0, 10);
  return labels.length > 0 ? labels : ['bug', 'auto-report'];
}

function fencedBlock(text) {
  const maxRun = Math.max(2, ...(text.match(/`+/g) || []).map((m) => m.length));
  const fence = '`'.repeat(maxRun + 1);
  return `${fence}text\n${text}\n${fence}`;
}

function formatIssueBody(reportId, r) {
  const lines = [
    `- **Report ID:** \`${reportId}\``,
    `- **Schema:** \`${r.schema_version}\``,
    `- **Plugin Version:** \`${safeSingleLine(r.plugin_version, 64)}\``,
    `- **Edition:** \`${r.edition}\``,
    `- **OS:** \`${safeSingleLine(r.os, 120)}\``,
    `- **Python:** \`${r.python_version ? safeSingleLine(r.python_version, 64) : 'n/a'}\``,
    `- **Node:** \`${r.node_version ? safeSingleLine(r.node_version, 64) : 'n/a'}\``,
    `- **Hooks Active:** ${r.hooks_active.length ? r.hooks_active.map((h) => `\`${safeSingleLine(h, 80)}\``).join(', ') : 'none'}`,
    `- **Component:** \`${safeSingleLine(r.component, 80)}\``,
    `- **Error Code:** \`${r.error_code ? safeSingleLine(r.error_code, 80) : 'n/a'}\``,
    '', '## Summary', fencedBlock(r.summary),
  ];
  if (r.expected) lines.push('', '## Expected', fencedBlock(r.expected));
  if (r.actual) lines.push('', '## Actual', fencedBlock(r.actual));
  if (r.repro_steps.length) {
    lines.push('', '## Repro Steps', ...r.repro_steps.map((s, i) => `${i + 1}. \`${safeSingleLine(s, 400) || 'n/a'}\``));
  }
  if (r.structural_trace) {
    lines.push('', '## Structural Trace', fencedBlock(r.structural_trace));
  }
  if (r.user_note) lines.push('', '## User Note', fencedBlock(r.user_note));
  return lines.join('\n');
}

async function postJson(url, headers, body, timeoutMs) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify(body),
      redirect: 'manual',
      signal: controller.signal,
    });
    await res.body?.cancel?.().catch(() => {});
    return res.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

function sendGitHubIssue(config, labels, reportId, report) {
  const title = safeSingleLine(`[${safeSingleLine(report.component, 64)}] ${report.title} (${reportId})`, 250);
  const headers = {
    Authorization: `Bearer ${config.token}`,
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
    'User-Agent': `gemini-mpm-bugreport-worker/${VERSION}`,
  };
  const body = { title, body: formatIssueBody(reportId, report), labels };
  return postJson(`https://api.github.com/repos/${config.repo}/issues`, headers, body, GITHUB_TIMEOUT_MS);
}

function sendTelegramAlert(env, reportId, report) {
  const botToken = typeof env?.TELEGRAM_BOT_TOKEN === 'string' ? env.TELEGRAM_BOT_TOKEN.trim() : '';
  const chatId = typeof env?.TELEGRAM_CHAT_ID === 'string' ? env.TELEGRAM_CHAT_ID.trim() : '';
  if (!botToken || !chatId) return Promise.resolve(false);
  const text = [
    `New bug report ${reportId}`,
    `Component: ${safeSingleLine(report.component, 64)}`,
    `Version: ${safeSingleLine(report.plugin_version, 32)}`,
    `Title: ${safeSingleLine(report.title, 160)}`,
  ].join('\n');
  const url = `https://api.telegram.org/bot${botToken}/sendMessage`;
  return postJson(url, {}, { chat_id: chatId, text, disable_web_page_preview: true }, TELEGRAM_TIMEOUT_MS);
}

async function handleReport(request, env) {
  const rl = await checkRateLimit(request, env);
  if (!rl.ok) return jsonResponse(rl.status, { ok: false, error: rl.error });
  const contentType = (request.headers.get('content-type') || '').split(';')[0].trim().toLowerCase();
  if (contentType !== 'application/json') {
    return jsonResponse(415, { ok: false, error: 'unsupported_media_type' });
  }
  const body = await readBoundedBody(request);
  if (!body.ok) return jsonResponse(body.status, { ok: false, error: body.error });
  let parsed;
  try {
    parsed = JSON.parse(body.text);
  } catch {
    return jsonResponse(400, { ok: false, error: 'invalid_json' });
  }
  const validated = validateReport(parsed);
  if (!validated.ok) return jsonResponse(400, { ok: false, error: validated.error, field: validated.field });
  const ghConfig = resolveGitHubConfig(env);
  if (!ghConfig) return jsonResponse(503, { ok: false, error: 'sink_not_configured' });
  const globalRl = checkGlobalSinkLimit();
  if (!globalRl.ok) return jsonResponse(globalRl.status, { ok: false, error: globalRl.error });
  const reportId = generateReportId();
  const redacted = redactReport(validated.value);
  const ok = await sendGitHubIssue(ghConfig, parseLabels(env?.REPORT_LABELS), reportId, redacted);
  if (!ok) return jsonResponse(502, { ok: false, error: 'upstream_failed', reportId });
  const delivered = ['github'];
  if (await sendTelegramAlert(env, reportId, redacted)) delivered.push('telegram');
  return jsonResponse(201, { ok: true, reportId, delivered });
}

export default {
  async fetch(request, env) {
    let url;
    try {
      url = new URL(request.url);
    } catch {
      return jsonResponse(400, { ok: false, error: 'invalid_url' });
    }
    if (url.pathname === '/health') {
      if (request.method !== 'GET') return jsonResponse(405, { ok: false, error: 'method_not_allowed' }, { Allow: 'GET' });
      return jsonResponse(200, { ok: true });
    }
    if (url.pathname === '/v1/report') {
      if (request.method !== 'POST') return jsonResponse(405, { ok: false, error: 'method_not_allowed' }, { Allow: 'POST' });
      return handleReport(request, env);
    }
    return jsonResponse(404, { ok: false, error: 'not_found' });
  },
};
