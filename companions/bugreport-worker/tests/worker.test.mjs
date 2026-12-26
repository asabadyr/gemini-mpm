import assert from 'node:assert/strict';
import test from 'node:test';
import worker from '../src/index.js';
import { redactText } from '../src/redact.js';

function makeFakeSecrets() {
  return {
    sk: 'sk-' + 'proj-fake' + '1234567890abcdef',
    ghp: 'ghp' + '_' + 'a'.repeat(36),
    pem: '-----BEGIN ' + 'PRIVATE KEY-----\n' + 'TESTKEYMATERIAL123\n' + '-----END ' + 'PRIVATE KEY-----',
    jwt: ['eyJhbGciOiJIUzI1NiJ9', 'eyJzdWIiOiIxMjM0NTY3ODkwIn0', 'abcDEF1234567890'].join('.'),
    token: 'gh' + 'token_placeholder_for_mock_env',
    botToken: '123456789:AA' + 'fakeBotTokenValue1234567890',
  };
}

function basePayload(overrides = {}) {
  return {
    schema_version: 1,
    plugin_version: '2.14.0',
    edition: 'en',
    os: 'macOS 15.2 arm64',
    python_version: '3.12.7',
    node_version: '22.14.0',
    hooks_active: ['PreToolUse', 'Stop'],
    component: 'hooks',
    title: 'Hook exited unexpectedly',
    summary: 'Guard returned non-zero status on valid command.',
    expected: 'Command succeeds.',
    actual: 'Command halted.',
    repro_steps: ['Run step 1', 'Observe failure'],
    error_code: 'HOOK_EXIT_2',
    structural_trace: 'main -> guard -> exit(2)',
    user_note: 'No extra context.',
    ...overrides,
  };
}

function baseEnv(overrides = {}) {
  const { token } = makeFakeSecrets();
  return {
    GITHUB_TOKEN: token,
    GITHUB_REPO: 'my-org/private-reports',
    REPORT_LABELS: 'bug,auto-report',
    ...overrides,
  };
}

function jsonReq(path, body, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
  return new Request(`https://worker.example${path}`, {
    method: opts.method || 'POST',
    headers,
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });
}

function withMockFetch(handler, fn) {
  const orig = globalThis.fetch;
  globalThis.fetch = handler;
  return Promise.resolve()
    .then(fn)
    .finally(() => {
      globalThis.fetch = orig;
    });
}

test('GET /health returns 200 with security headers and no wildcard CORS', async () => {
  const res = await worker.fetch(new Request('https://worker.example/health'), {});
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('content-type'), 'application/json');
  assert.equal(res.headers.get('x-content-type-options'), 'nosniff');
  assert.equal(res.headers.get('cache-control'), 'no-store');
  assert.equal(res.headers.get('access-control-allow-origin'), null);
  assert.deepEqual(await res.json(), { ok: true });
});

test('unknown paths return 404 and wrong methods return 405', async () => {
  const r404 = await worker.fetch(new Request('https://worker.example/missing'), {});
  assert.equal(r404.status, 404);
  const r405a = await worker.fetch(new Request('https://worker.example/health', { method: 'POST' }), {});
  assert.equal(r405a.status, 405);
  const r405b = await worker.fetch(new Request('https://worker.example/v1/report', { method: 'GET' }), {});
  assert.equal(r405b.status, 405);
});

test('rejects non-JSON Content-Type with 415', async () => {
  const req = jsonReq('/v1/report', 'hello', {
    headers: { 'Content-Type': 'text/plain', 'CF-Connecting-IP': '198.51.100.1' },
  });
  const res = await worker.fetch(req, baseEnv());
  assert.equal(res.status, 415);
});

test('rejects oversized body via Content-Length and streamed read with 413', async () => {
  const big = 'x'.repeat(65537);
  const clReq = new Request('https://worker.example/v1/report', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Content-Length': '65537',
      'CF-Connecting-IP': '198.51.100.2',
    },
    body: JSON.stringify(basePayload({ summary: 'small' })),
  });
  assert.equal((await worker.fetch(clReq, baseEnv())).status, 413);

  const stream = new ReadableStream({
    start(controller) {
      const enc = new TextEncoder();
      controller.enqueue(enc.encode(big.slice(0, 40000)));
      controller.enqueue(enc.encode(big.slice(40000)));
      controller.close();
    },
  });
  const streamReq = new Request('https://worker.example/v1/report', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': '198.51.100.3' },
    body: stream,
    duplex: 'half',
  });
  assert.equal((await worker.fetch(streamReq, baseEnv())).status, 413);
});

test('rejects malformed JSON, unknown keys, bad schema_version, and oversized title with 400', async () => {
  const ip = (n) => ({ 'CF-Connecting-IP': `198.51.100.${n}` });
  assert.equal((await worker.fetch(jsonReq('/v1/report', '{bad', { headers: ip(10) }), baseEnv())).status, 400);
  assert.equal(
    (await worker.fetch(jsonReq('/v1/report', basePayload({ extra: true }), { headers: ip(11) }), baseEnv())).status,
    400,
  );
  assert.equal(
    (await worker.fetch(jsonReq('/v1/report', basePayload({ schema_version: 2 }), { headers: ip(12) }), baseEnv())).status,
    400,
  );
  assert.equal(
    (await worker.fetch(jsonReq('/v1/report', basePayload({ title: 't'.repeat(161) }), { headers: ip(13) }), baseEnv())).status,
    400,
  );
  assert.equal(
    (await worker.fetch(jsonReq('/v1/report', '[]', { headers: ip(14) }), baseEnv())).status,
    400,
  );
  assert.equal(
    (await worker.fetch(jsonReq('/v1/report', basePayload({ expected: null }), { headers: ip(15) }), baseEnv())).status,
    400,
  );
});

test('enforces RATE_LIMITER binding and in-memory fallback with 429', async () => {
  let calledKey = null;
  const boundEnv = baseEnv({
    RATE_LIMITER: {
      async limit({ key }) {
        calledKey = key;
        return { success: false };
      },
    },
  });
  const resBound = await worker.fetch(
    jsonReq('/v1/report', basePayload(), { headers: { 'CF-Connecting-IP': '203.0.113.7' } }),
    boundEnv,
  );
  assert.equal(resBound.status, 429);
  assert.equal(calledKey, '203.0.113.7');

  await withMockFetch(
    async () => new Response(JSON.stringify({ html_url: 'https://github.com/my-org/private-reports/issues/1' }), { status: 201 }),
    async () => {
      const headers = { 'CF-Connecting-IP': '203.0.113.99' };
      for (let i = 0; i < 10; i += 1) {
        const res = await worker.fetch(jsonReq('/v1/report', basePayload(), { headers }), baseEnv());
        assert.equal(res.status, 201);
      }
      const blocked = await worker.fetch(jsonReq('/v1/report', basePayload(), { headers }), baseEnv());
      assert.equal(blocked.status, 429);
    },
  );
});

test('returns 503 when GitHub sink is unconfigured or uses placeholder repo', async () => {
  const ip = (n) => ({ 'CF-Connecting-IP': `198.51.100.${n}` });
  const r1 = await worker.fetch(jsonReq('/v1/report', basePayload(), { headers: ip(20) }), {});
  assert.equal(r1.status, 503);
  assert.deepEqual(await r1.json(), { ok: false, error: 'sink_not_configured' });

  const r2 = await worker.fetch(
    jsonReq('/v1/report', basePayload(), { headers: ip(21) }),
    baseEnv({ GITHUB_REPO: 'YOUR_ORG/gemini-mpm-reports' }),
  );
  assert.equal(r2.status, 503);
  assert.deepEqual(await r2.json(), { ok: false, error: 'sink_not_configured' });

  const r3 = await worker.fetch(
    jsonReq('/v1/report', basePayload(), { headers: ip(22) }),
    baseEnv({ GITHUB_REPO: '../secret' }),
  );
  assert.equal(r3.status, 503);
});

test('valid POST forwards redacted issue to GitHub and hides private issue URL', async () => {
  const s = makeFakeSecrets();
  const uuid1 = '550e8400-e29b-41d4-a716-446655440000';
  const uuid2 = '6ba7b810-9dad-11d1-80b4-00c04fd430c8';
  const calls = [];
  const payload = basePayload({
    summary: [
      `tokens ${s.sk} ${s.ghp} ${s.jwt}`,
      `pem ${s.pem}`,
      'creds password="supersecretvalue" api_key=abc123def',
      'paths /Users/alice/proj /home/bob/app C:\\Users\\carol\\work',
      'contact dev@example.com +1-415-555-0199 10.20.30.40 fe80::1',
      `urls https://evil.example.org/p?x=1 https://github.com/asabadyr/gemini-mpm/issues/5 https://antigravity.google/docs`,
      `ids ${uuid1} and ${uuid1.toUpperCase()} and ${uuid2}`,
    ].join('\n'),
    structural_trace: `trace uuid=${uuid1} host=192.168.1.25\n\`\`\`\ninner\n\`\`\``,
  });

  await withMockFetch(
    async (url, init) => {
      calls.push({ url, init });
      return new Response(
        JSON.stringify({ number: 42, html_url: 'https://github.com/my-org/private-reports/issues/42' }),
        { status: 201 },
      );
    },
    async () => {
      const res = await worker.fetch(
        jsonReq('/v1/report', payload, { headers: { 'CF-Connecting-IP': '198.51.100.30' } }),
        baseEnv(),
      );
      assert.equal(res.status, 201);
      const body = await res.json();
      assert.equal(body.ok, true);
      assert.match(body.reportId, /^r_[0-9a-f]{12}$/);
      assert.deepEqual(body.delivered, ['github']);
      assert.equal(body.issue_number, undefined);
      assert.equal(body.number, undefined);
      assert.equal(body.html_url, undefined);
      assert.equal(body.url, undefined);
      assert.equal(JSON.stringify(body).includes('private-reports/issues/42'), false);
      assert.equal(JSON.stringify(body).includes('github.com'), false);
    },
  );

  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'https://api.github.com/repos/my-org/private-reports/issues');
  assert.equal(calls[0].init.headers.Authorization, `Bearer ${s.token}`);
  assert.equal(calls[0].init.headers.Accept, 'application/vnd.github+json');
  assert.equal(calls[0].init.headers['X-GitHub-Api-Version'], '2022-11-28');
  assert.equal(calls[0].init.headers['User-Agent'], 'gemini-mpm-bugreport-worker/0.1.0');
  const sent = JSON.parse(calls[0].init.body);
  assert.deepEqual(sent.labels, ['bug', 'auto-report']);
  for (const leaked of [s.sk, s.ghp, s.jwt, 'TESTKEYMATERIAL123', 'supersecretvalue', 'abc123def', '/Users/alice', '/home/bob', 'C:\\Users\\carol', 'dev@example.com', '415-555-0199', '10.20.30.40', 'fe80::1', '192.168.1.25', 'evil.example.org', uuid1, uuid2]) {
    assert.equal(sent.body.includes(leaked), false, `expected leaked value scrubbed: ${leaked}`);
  }
  assert.ok(sent.body.includes('https://github.com/asabadyr/gemini-mpm/issues/5'));
  assert.ok(sent.body.includes('https://antigravity.google/docs'));
  assert.ok(sent.body.includes('<ID_1>'));
  assert.ok(sent.body.includes('<ID_2>'));
  assert.ok(sent.body.includes('````text'));
});

test('optional Telegram secondary sink sends concise redacted alert and is non-fatal', async () => {
  const s = makeFakeSecrets();
  const calls = [];
  await withMockFetch(
    async (url, init) => {
      calls.push({ url, init });
      if (url.includes('api.github.com')) return new Response('{}', { status: 201 });
      return new Response('{}', { status: 200 });
    },
    async () => {
      const res = await worker.fetch(
        jsonReq('/v1/report', basePayload({ title: `Fail for dev@example.com` }), {
          headers: { 'CF-Connecting-IP': '198.51.100.40' },
        }),
        baseEnv({ TELEGRAM_BOT_TOKEN: s.botToken, TELEGRAM_CHAT_ID: '12345' }),
      );
      assert.equal(res.status, 201);
      const data = await res.json();
      assert.deepEqual(data.delivered, ['github', 'telegram']);
    },
  );
  assert.equal(calls.length, 2);
  const tgBody = JSON.parse(calls[1].init.body);
  assert.equal(tgBody.chat_id, '12345');
  assert.equal(tgBody.text.includes('dev@example.com'), false);
  assert.equal(tgBody.text.includes('main -> guard'), false);
  assert.ok(tgBody.text.includes('<REDACTED_EMAIL>'));

  await withMockFetch(
    async (url) => (url.includes('api.github.com') ? new Response('{}', { status: 201 }) : new Response('err', { status: 500 })),
    async () => {
      const res = await worker.fetch(
        jsonReq('/v1/report', basePayload(), { headers: { 'CF-Connecting-IP': '198.51.100.41' } }),
        baseEnv({ TELEGRAM_BOT_TOKEN: s.botToken, TELEGRAM_CHAT_ID: '12345' }),
      );
      assert.equal(res.status, 201);
      assert.deepEqual((await res.json()).delivered, ['github']);
    },
  );
});

test('upstream GitHub 500 returns sanitized 502 with no token or upstream leak', async () => {
  const s = makeFakeSecrets();
  await withMockFetch(
    async () => new Response(`internal error ${s.token} stacktrace`, { status: 500 }),
    async () => {
      const res = await worker.fetch(
        jsonReq('/v1/report', basePayload(), { headers: { 'CF-Connecting-IP': '198.51.100.50' } }),
        baseEnv(),
      );
      assert.equal(res.status, 502);
      const data = await res.json();
      assert.equal(data.ok, false);
      assert.equal(data.error, 'upstream_failed');
      assert.match(data.reportId, /^r_[0-9a-f]{12}$/);
      assert.equal(JSON.stringify(data).includes(s.token), false);
      assert.equal(JSON.stringify(data).includes('stacktrace'), false);
    },
  );
});

test('redactText is idempotent and blocks userinfo or query strings on allowlisted hosts', () => {
  const sample = [
    'https://user:pass@github.com/asabadyr/gemini-mpm',
    'https://github.com/asabadyr/gemini-mpm?token=abc',
    'https://github.com/asabadyr/gemini-mpm-evil/issues/1',
    'https://github.com/asabadyr/gemini-mpm',
    'token=mysecretvalue',
    'Bearer abcdef123456',
    'Authorization: Bearer short1',
  ].join('\n');
  const once = redactText(sample);
  const twice = redactText(once);
  assert.equal(twice, once);
  assert.equal(once.includes('user:pass'), false);
  assert.equal(once.includes('?token=abc'), false);
  assert.equal(once.includes('gemini-mpm-evil'), false);
  assert.ok(once.includes('https://github.com/asabadyr/gemini-mpm\n'));
  assert.equal(once.includes('mysecretvalue'), false);
  assert.equal(once.includes('abcdef123456'), false);
  assert.equal(once.includes('short1'), false);
});

test('F-02: 12 KiB email ReDoS payloads complete in <15ms', () => {
  const payloadNoAt = '+1 ' + '1.'.repeat(5998) + 'x';
  const payloadWithAt = '+1 ' + '1.'.repeat(5998) + 'x dev@example.com';
  const payloadManyLabels = 'a@' + 'a.'.repeat(5000) + 'x';

  const t0 = performance.now();
  const r0 = redactText(payloadNoAt);
  const elapsed0 = performance.now() - t0;
  assert.ok(elapsed0 < 15, `expected <15ms without @, got ${elapsed0.toFixed(2)}ms`);
  assert.ok(r0.length > 0);

  const t1 = performance.now();
  const r1 = redactText(payloadWithAt);
  const elapsed1 = performance.now() - t1;
  assert.ok(elapsed1 < 15, `expected <15ms with @, got ${elapsed1.toFixed(2)}ms`);
  assert.equal(r1.includes('dev@example.com'), false);
  assert.ok(r1.includes('<REDACTED_EMAIL>'));

  const t2 = performance.now();
  redactText(payloadManyLabels);
  const elapsed2 = performance.now() - t2;
  assert.ok(elapsed2 < 15, `expected <15ms on label flood, got ${elapsed2.toFixed(2)}ms`);
});

test('R2-01: O(N) trimUnmatchedSuffix handles 12 KiB delimiters and 30 KiB payload in <15ms', () => {
  const cases = [
    ['parens', 'https://a' + ')'.repeat(11990), '<REDACTED_URL>' + ')'.repeat(11990)],
    ['brackets', 'https://a' + ']'.repeat(11990), '<REDACTED_URL>' + ']'.repeat(11990)],
    ['mixed', 'https://a' + '()'.repeat(3000) + ')'.repeat(6000), '<REDACTED_URL>' + ')'.repeat(6000)],
  ];
  for (const [label, input, expected] of cases) {
    const t0 = performance.now();
    const out = redactText(input);
    const elapsed = performance.now() - t0;
    assert.ok(elapsed < 15, `expected <15ms for ${label}, got ${elapsed.toFixed(2)}ms`);
    assert.equal(out, expected);
  }

  const valid30k = 'https://github.com/asabadyr/gemini-mpm/issues/' + '1'.repeat(29950);
  const t30 = performance.now();
  const out30 = redactText(valid30k);
  const elapsed30 = performance.now() - t30;
  assert.ok(elapsed30 < 15, `expected <15ms for 30 KiB payload, got ${elapsed30.toFixed(2)}ms`);
  assert.equal(out30, valid30k);
});

test('C-3 & F-03: Authorization/Proxy-Authorization/Cookie/Set-Cookie full-value redaction and escaped quotes', () => {
  const sample = [
    'token=https://evil.example/a?x=1&y=2',
    'Authorization: Token tok_secret_value_1234',
    'Authorization: Digest username="Mufasa", realm="test@host", nonce="dcd98b71", response="6629fae4"',
    'Proxy-Authorization: AWS4-HMAC-SHA256 Credential=ABCD/20250101/us-east-1/s3/aws4_request, Signature=deadbeef',
    'Authorization: ApiKey key_secret_value_999',
    'Authorization: Bearer <REDACTED_TOKEN> trailing_leak',
    'Cookie: sid=secret123; csrftoken=csrf456',
    'Set-Cookie: sid=secret789; Path=/; HttpOnly',
    '{"Authorization": "Digest username=\\"u\\", response=\\"secret\\"", "keep": "yes"}',
    'password="escaped\\"quote_secret_tail" keep_after=ok',
    'token = <REDACTED_SECRET>',
    'AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYSECRET',
    'AWS_ACCESS_KEY=AKFAKEACCESSKEYVALUE',
  ].join('\n');

  const out = redactText(sample);
  assert.equal(redactText(out), out);
  for (const leaked of [
    'evil.example', 'tok_secret_value_1234', 'Mufasa', 'dcd98b71', '6629fae4',
    'deadbeef', 'key_secret_value_999', 'trailing_leak', 'secret123', 'csrf456',
    'secret789', 'quote_secret_tail', 'wJalrXUtnFEMI', 'AKFAKEACCESSKEYVALUE',
  ]) {
    assert.equal(out.includes(leaked), false, `expected scrubbed: ${leaked}`);
  }
  assert.ok(out.includes('token=<REDACTED_URL>'));
  assert.ok(out.includes('Authorization: <REDACTED_SECRET>'));
  assert.ok(out.includes('{"Authorization": <REDACTED_SECRET>, "keep": "yes"}'));
  assert.ok(out.includes('password=<REDACTED_SECRET> keep_after=ok'));
  assert.ok(out.includes('token = <REDACTED_SECRET>'));
});

test('C-3 & F-03: provider token prefixes and unsigned/spaced JWT variants', () => {
  const stripeLive = 'sk_' + 'live_' + 'abcdef1234567890';
  const stripeTest = 'sk_' + 'test_' + 'abcdef1234567890';
  const stripeRk = 'rk_' + 'live_' + 'abcdef1234567890';
  const slackXoxe = 'xoxe-' + '1-abcdef1234567890';
  const slackXapp = 'xapp-' + '1-A0123-123456-abcdef';
  const awsAsia = 'ASIA' + '1234567890ABCDEF';
  const tgBot = '123456789:AA' + 'fakeBotTokenValue1234567890';
  const glpat = 'glpat-' + 'abcdef1234567890';
  const hf = 'hf_' + 'abcdef1234567890';
  const r8 = 'r8_' + 'abcdef1234567890';
  const ghu = 'ghu_' + 'abcdef1234567890';
  const ghs = 'ghs_' + 'abcdef1234567890';
  const ghr = 'ghr_' + 'abcdef1234567890';
  const skLive = 'sk-' + 'live-' + 'abcdef1234567890';
  const skAnt = 'sk-' + 'ant-' + 'abcdef1234567890';
  const skTest = 'sk-' + 'test-' + 'abcdef1234567890';
  const unsignedJwt = 'eyJhbGciOiJub25lIn0.eyJzdWIiOiIxMjM0NTY3ODkwIn0.';
  const spacedJwt = 'eyAiYWxnIjogIm5vbmUifQ.eyAic3ViIjogIjEyMzQ1In0.sig123456';

  const sample = [
    `${stripeLive} ${stripeTest} ${stripeRk} ${slackXoxe} ${slackXapp}`,
    `${awsAsia} bot${tgBot} ${glpat} ${hf} ${r8}`,
    `${ghu} ${ghs} ${ghr} ${skLive} ${skAnt} ${skTest}`,
    `${unsignedJwt} ${spacedJwt}`,
  ].join('\n');

  const out = redactText(sample);
  assert.equal(redactText(out), out);
  for (const leaked of [
    stripeLive, stripeTest, stripeRk, slackXoxe, slackXapp, awsAsia, tgBot,
    glpat, hf, r8, ghu, ghs, ghr, skLive, skAnt, skTest, unsignedJwt, spacedJwt,
  ]) {
    assert.equal(out.includes(leaked), false, `expected scrubbed: ${leaked}`);
  }
});

test('C-3 & F-03: local phones without space after area code and IPv6 namespace preservation', () => {
  const sample = [
    'call (415)555-0199 or (415) 555-0198',
    'rust aa::bb and std::vec and cafe::babe and ::',
    'ipv6 fe80::1 2001:db8::1 fd12::1 ff02::1 ::1',
  ].join('\n');

  const out = redactText(sample);
  assert.equal(redactText(out), out);
  for (const leaked of ['555-0199', '555-0198', 'fe80::1', '2001:db8::1', 'fd12::1', 'ff02::1', '::1']) {
    assert.equal(out.includes(leaked), false, `expected scrubbed: ${leaked}`);
  }
  assert.ok(out.includes('aa::bb'));
  assert.ok(out.includes('std::vec'));
  assert.ok(out.includes('cafe::babe'));
  assert.ok(out.includes('::\n'));
});

test('F-06, C-7 & F-07: strict URL allowlist and balanced parens/brackets', () => {
  const sample = [
    'https://evil.example/foo(1)/secret_tail',
    '(https://evil.example/bar(2))',
    'https://evil.example/arr[0]/tail',
    'https://github.com/asabadyr/gemini-mpm#frag',
    'https://github.com/asabadyr/gemini-mpm#',
    'https://github.com/asabadyr/gemini-mpm?x=1',
    'https://github.com/asabadyr/gemini-mpm?#',
    'https://github.com:8443/asabadyr/gemini-mpm',
    'https://github.com:443/asabadyr/gemini-mpm',
    'https://github.com/asabadyr/gemini-mpm/%2e%2e/secret',
    'https://github.com/asabadyr/gemini-mpm/%2fsecret',
    'https://github.com/asabadyr/gemini-mpm\\evil',
    'https://antigravity.google:8443/docs',
    'https://antigravity.google/docs#sec',
    'https://antigravity.google/docs?x=1',
    'http://github.com/asabadyr/gemini-mpm',
    'https://github.com/asabadyr/gemini-mpm/issues/9',
    '[ok](https://antigravity.google/docs)',
  ].join('\n');

  const out = redactText(sample);
  assert.equal(redactText(out), out);
  for (const leaked of [
    'secret_tail', 'evil.example', '#frag', ':8443', ':443', '%2e%2e', '%2fsecret',
    '\\evil', '#sec', '?x=1', 'http://github.com', 'gemini-mpm#', 'gemini-mpm?#',
  ]) {
    assert.equal(out.includes(leaked), false, `expected URL scrubbed: ${leaked}`);
  }
  assert.ok(out.includes('(<REDACTED_URL>)'));
  assert.ok(out.includes('https://github.com/asabadyr/gemini-mpm/issues/9'));
  assert.ok(out.includes('[ok](https://antigravity.google/docs)'));
});

test('C-7 & MIME: rejects application/json-evil with 415 and disables fetch redirects', async () => {
  const resMime = await worker.fetch(
    jsonReq('/v1/report', basePayload(), {
      headers: { 'Content-Type': 'application/json-evil', 'CF-Connecting-IP': '198.51.100.60' },
    }),
    baseEnv(),
  );
  assert.equal(resMime.status, 415);

  let seenRedirect = null;
  await withMockFetch(
    async (_url, init) => {
      seenRedirect = init.redirect;
      return new Response(null, { status: 302, headers: { Location: 'https://evil.example/' } });
    },
    async () => {
      const res = await worker.fetch(
        jsonReq('/v1/report', basePayload(), {
          headers: { 'Content-Type': 'application/json; charset=utf-8', 'CF-Connecting-IP': '198.51.100.61' },
        }),
        baseEnv(),
      );
      assert.equal(res.status, 502);
      assert.equal(seenRedirect, 'manual');
    },
  );
});

test('F-05: formatIssueBody fences untrusted sections dynamically and sanitizes inline/repro fields', async () => {
  let sentBody = '';
  const payload = basePayload({
    component: 'hooks`\n@admin #123',
    summary: 'Ping @security #42\n<script>alert(1)</script>\n````\nbreakout',
    expected: 'Expected @ops #9',
    actual: 'Actual ```\n# Heading',
    repro_steps: ['Run `cmd`\n## Injected @team #7'],
    user_note: 'Note @owner <b>hi</b>',
  });

  await withMockFetch(
    async (_url, init) => {
      sentBody = JSON.parse(init.body).body;
      return new Response('{}', { status: 201 });
    },
    async () => {
      const res = await worker.fetch(
        jsonReq('/v1/report', payload, { headers: { 'CF-Connecting-IP': '198.51.100.62' } }),
        baseEnv(),
      );
      assert.equal(res.status, 201);
    },
  );

  assert.ok(sentBody.includes('- **Component:** `hooks @admin #123`'));
  assert.ok(sentBody.includes('## Summary\n`````text\nPing @security #42'));
  assert.ok(sentBody.includes('## Expected\n```text\nExpected @ops #9\n```'));
  assert.ok(sentBody.includes('## Actual\n````text\nActual ```\n# Heading\n````'));
  assert.ok(sentBody.includes('1. `Run cmd ## Injected @team #7`'));
  assert.ok(sentBody.includes('## User Note\n```text\nNote @owner <b>hi</b>\n```'));
  assert.equal(sentBody.includes('\n## Injected'), false);
});

test('F-04: RATE_LIMITER normalizes IPv6 client keys to /64', async () => {
  let boundKey = null;
  const boundRes = await worker.fetch(
    jsonReq('/v1/report', basePayload(), {
      headers: { 'CF-Connecting-IP': '2001:0db8:0001:0002:aaaa::1' },
    }),
    baseEnv({
      RATE_LIMITER: {
        async limit({ key }) {
          boundKey = key;
          return { success: false };
        },
      },
    }),
  );
  assert.equal(boundRes.status, 429);
  assert.equal(boundKey, '2001:db8:1:2::/64');

  let mappedKey = null;
  await worker.fetch(
    jsonReq('/v1/report', basePayload(), {
      headers: { 'CF-Connecting-IP': '::ffff:203.0.113.55' },
    }),
    baseEnv({
      RATE_LIMITER: {
        async limit({ key }) {
          mappedKey = key;
          return { success: false };
        },
      },
    }),
  );
  assert.equal(mappedKey, '203.0.113.55');
});

test('F-04: global sink circuit breaker caps at 60 reports per 10m window', async () => {
  const origNow = Date.now;
  Date.now = () => origNow() + 11 * 60 * 1000;
  try {
    await withMockFetch(
      async () => new Response('{}', { status: 201 }),
      async () => {
        for (let i = 1; i <= 60; i += 1) {
          const res = await worker.fetch(
            jsonReq('/v1/report', basePayload(), { headers: { 'CF-Connecting-IP': `192.0.2.${i}` } }),
            baseEnv(),
          );
          assert.equal(res.status, 201, `expected 201 for global report #${i}`);
        }
        const capped = await worker.fetch(
          jsonReq('/v1/report', basePayload(), { headers: { 'CF-Connecting-IP': '192.0.2.200' } }),
          baseEnv(),
        );
        assert.equal(capped.status, 429);
        assert.deepEqual(await capped.json(), { ok: false, error: 'rate_limited' });
      },
    );
  } finally {
    Date.now = origNow;
  }
});

test('F-04: IPv6 /64 fallback blocks suffix rotation and sheds new keys instead of evicting', async () => {
  const origNow = Date.now;
  Date.now = () => origNow() + 22 * 60 * 1000;
  try {
    const req415 = (ip) =>
      jsonReq('/v1/report', 'x', { headers: { 'Content-Type': 'text/plain', 'CF-Connecting-IP': ip } });

    for (let i = 1; i <= 10; i += 1) {
      const res = await worker.fetch(req415(`2001:db8:dead:beef::${i.toString(16)}`), baseEnv());
      assert.equal(res.status, 415);
    }
    const blockedV6 = await worker.fetch(req415('2001:0db8:dead:beef:ffff::9999'), baseEnv());
    assert.equal(blockedV6.status, 429);

    for (let i = 1; i <= 999; i += 1) {
      const ip = `10.${Math.floor(i / 256)}.${i % 256}.1`;
      const res = await worker.fetch(req415(ip), baseEnv());
      assert.equal(res.status, 415);
    }

    const shed = await worker.fetch(req415('198.51.100.250'), baseEnv());
    assert.equal(shed.status, 429);
    assert.deepEqual(await shed.json(), { ok: false, error: 'rate_limited' });

    const stillBlocked = await worker.fetch(req415('2001:db8:dead:beef::42'), baseEnv());
    assert.equal(stillBlocked.status, 429);
  } finally {
    Date.now = origNow;
  }
});
