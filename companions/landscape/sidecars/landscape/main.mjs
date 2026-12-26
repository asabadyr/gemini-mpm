/**
 * Read-only Antigravity Agent Landscape sidecar server.
 *
 * Serves static assets under a strict Content-Security-Policy and exposes a
 * single metadata-only GET /api/landscape endpoint. Zero mutation endpoints.
 */
import { readFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SidecarApp, Response } from 'sidecar_sdk';
import {
  DEFAULT_WINDOW_MS,
  buildLandscape,
  isValidConvId,
  resolveAppDataDirs,
} from './scanner.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));

const CSP =
  "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; " +
  "img-src 'self' data:; base-uri 'none'; frame-ancestors *";

const STATIC_HEADERS = {
  'Content-Security-Policy': CSP,
  'X-Content-Type-Options': 'nosniff',
  'Cache-Control': 'no-store',
};

const API_HEADERS = {
  'X-Content-Type-Options': 'nosniff',
  'Cache-Control': 'no-store',
};

const WINDOW_MS_MAP = {
  '15m': 15 * 60 * 1000,
  '1h': 60 * 60 * 1000,
  '6h': DEFAULT_WINDOW_MS,
  '24h': 24 * 60 * 60 * 1000,
  all: 0,
};

const STATIC_FILES = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/styles.css': ['styles.css', 'text/css; charset=utf-8'],
  '/app.js': ['app.js', 'application/javascript; charset=utf-8'],
};

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    contentType: 'application/json; charset=utf-8',
    headers: API_HEADERS,
  });
}

function parseQueryParams(data, defaultConvId) {
  const rawScope = data.scope === undefined ? 'all' : String(data.scope).trim().toLowerCase();
  if (rawScope !== 'all' && rawScope !== 'current') {
    return { error: 'Invalid scope parameter' };
  }
  const rawWindow = data.window === undefined ? '6h' : String(data.window).trim().toLowerCase();
  if (!Object.prototype.hasOwnProperty.call(WINDOW_MS_MAP, rawWindow)) {
    return { error: 'Invalid window parameter' };
  }
  const rawHideIdle = data.hideIdle === undefined ? '0' : String(data.hideIdle).trim().toLowerCase();
  if (!['0', '1', 'true', 'false'].includes(rawHideIdle)) {
    return { error: 'Invalid hideIdle parameter' };
  }
  const rawConv = String(data.conversationId || defaultConvId || '').trim();
  if (rawConv && !isValidConvId(rawConv)) {
    return { error: 'Invalid conversationId parameter' };
  }
  return {
    scope: rawScope,
    windowKey: rawWindow,
    windowMs: WINDOW_MS_MAP[rawWindow],
    hideIdle: rawHideIdle === '1' || rawHideIdle === 'true',
    currentConvId: rawConv,
  };
}

function createStaticHandler(filename, contentType) {
  const fullPath = join(__dirname, filename);
  return () =>
    new Response(readFileSync(fullPath, 'utf-8'), {
      status: 200,
      contentType,
      headers: STATIC_HEADERS,
    });
}

const DEFAULT_CALIBRATION_PATH = process.env.ANTIGRAVITY_EXECUTABLE_DATA_DIR
  ? join(process.env.ANTIGRAVITY_EXECUTABLE_DATA_DIR, 'eta-calibration.json')
  : join(homedir(), '.gemini', 'antigravity', 'scratch', 'agy-mpm-landscape', 'eta-calibration.json');

const app = new SidecarApp();

for (const [route, [filename, contentType]] of Object.entries(STATIC_FILES)) {
  app.page(route, createStaticHandler(filename, contentType));
}

app.api(
  '/api/landscape',
  (data = {}) => {
    const params = parseQueryParams(data, app.config.conversationId || '');
    if (params.error) {
      return jsonResponse({ error: params.error }, 400);
    }
    try {
      const payload = buildLandscape({
        appDataDirs: resolveAppDataDirs(),
        currentConvId: params.currentConvId,
        scope: params.scope,
        windowMs: params.windowMs,
        hideIdle: params.hideIdle,
        calibrationPath: DEFAULT_CALIBRATION_PATH,
      });
      return jsonResponse({ ...payload, window: params.windowKey }, 200);
    } catch {
      console.error('[landscape] scan failed');
      return jsonResponse({ error: 'Failed to scan agent landscape' }, 500);
    }
  },
  'GET',
);

app.run();
