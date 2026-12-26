# `gemini-mpm-bugreport-worker`

Zero-dependency Cloudflare Worker template that receives redacted bug reports from `mpm-bugreport.py` and opens issues in a **private GitHub repository** (plus an optional Telegram alert).

## 5-Step Deployment

### 1. Create a private reports repository and fine-grained PAT

Create a private GitHub repository (for example, `my-org/gemini-mpm-reports`).

Then create a **fine-grained personal access token** scoped strictly to:
- **Repository access:** *Only select repositories* → your private reports repo only.
- **Repository permissions:** **Issues: Read and write** (no other permissions).

### 2. Configure `wrangler.toml`

Set `GITHUB_REPO` (and optionally `REPORT_LABELS`) in `wrangler.toml`:

```toml
[vars]
GITHUB_REPO = "my-org/gemini-mpm-reports"
REPORT_LABELS = "bug,auto-report"
```

**Production requirement:** You MUST enable the `[[ratelimits]]` binding (requires Wrangler `>= 4.36.0`) with a unique integer `namespace_id` for your Cloudflare account—or use Durable Object rate limiting—for production deployments. Without `[[ratelimits]]`, the Worker falls back to a best-effort in-memory per-isolate limiter (`10` requests per `10` minutes per IP or IPv6 `/64`, max `1000` unexpired keys shedding new unknown keys with `429` when full, plus a `60` requests / `10` minutes per-isolate global sink circuit breaker), which does not coordinate across edge isolates.

### 3. Set secrets via Wrangler

Never store tokens in `wrangler.toml` or git.

```bash
npx wrangler secret put GITHUB_TOKEN
```

Optional Telegram alert (non-fatal if Telegram fails after GitHub succeeds):

```bash
npx wrangler secret put TELEGRAM_BOT_TOKEN
npx wrangler secret put TELEGRAM_CHAT_ID
```

The alert sends only `reportId`, `component`, `version`, and the redacted `title` (no raw trace, summary, or secrets).

### 4. Deploy and verify

```bash
npx wrangler deploy
curl -sf https://<your-worker-subdomain>.workers.dev/health
```

Expected response: `{"ok":true}`.

### 5. Point the client at your Worker

```bash
export AGY_MPM_BUGREPORT_URL="https://<your-worker-subdomain>.workers.dev/v1/report"
```

## Local Tests

Zero external dependencies; runs with Node's built-in test runner:

```bash
npm test
```

## Privacy & Security Guarantees

- **Strict validation & size cap:** accepts only `POST /v1/report` with `application/json`, a `64 KiB` streamed body limit (`413`), and a strict 16-key schema allowlist (`400` on unknown keys, invalid types, bad `schema_version`, or oversized fields).
- **Second-pass redaction:** scrubs PEM keys, bearer/basic/JWT/API tokens, secret assignments, local home paths (`/Users/<x>/`, `/home/<x>/`, `C:\Users\<x>\`), emails, IPv4/IPv6 addresses, phone numbers, non-allowlisted URLs (only `https://github.com/asabadyr/gemini-mpm` and `https://antigravity.google` without userinfo or query strings pass), and UUIDs (mapped consistently to `<ID_N>`).
- **No private metadata leakage:** returns only `201 { ok: true, reportId, delivered }` with `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, and no wildcard CORS. Private GitHub issue URLs, issue numbers, tokens, and upstream error bodies are never returned to callers.
- **Unconfigured sink guard:** returns `503 { ok: false, error: "sink_not_configured" }` if `GITHUB_TOKEN` is missing or `GITHUB_REPO` is still the `YOUR_ORG/...` placeholder.
