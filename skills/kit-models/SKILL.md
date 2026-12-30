---
name: kit-models
description: "Manage the local 3-slot model registry (~/.gemini/config/mpm-models.json, 7d TTL) via scripts/mpm-models.py with zero hardcoded vendor or element model names. Manual triggers: /kit-models refresh, /kit-models status, /kit-models approve <id>, /kit-models override <slot> <model> [effort], /kit-models clear <slot>. Anti-trigger: do not run external cron or swap frontier models silently without explicit user approval."
---

# `/kit-models` — Local 3-Slot Model Registry

Manage the dynamic model slots (`fast`, `workhorse`, `frontier`) stored in `~/.gemini/config/mpm-models.json` (7-day freshness TTL) via `scripts/mpm-models.py`.

Resolve the plugin script runner as:
`<mpm-scripts> = ${AGY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}/agy-mpm-core/scripts`

If no subcommand is given, run `/kit-models status` first and present the available actions below.

---

## Subcommands

### 1. `/kit-models refresh` — Force Live Catalog Refresh

Forces an immediate refresh regardless of the 7-day TTL (runs even when `stale: false`).

1. Run **one** live `search_web` query against official documentation (`antigravity.google` / `ai.google.dev`) to verify current released models, supported effort levels, and any deprecations.
2. Construct a validated JSON array of catalog entries matching the `mpm-models.py` schema:
   - Required fields per entry: `id`, `label`, `slot` (`"fast" | "workhorse" | "frontier"`), `strength_rank` (finite non-negative number), `released_at` (`YYYY-MM-DD`), `available` (boolean), `source` (official URL), `verified_at` (`YYYY-MM-DD`).
   - Optional fields: `replaces` (`string | null`), `efforts` (non-empty list from `Minimal | Low | Medium | High | XHigh`), `deprecated` (boolean).
3. Pipe the catalog JSON into `mpm-models.py ingest --stdin` (no shell redirect to workspace files; use stdin heredoc or `<scratch>/models-catalog.json`):
   ```bash
   <mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py ingest --stdin << 'EOF'
   [
     {
       "id": "<model-id>",
       "label": "<Human Readable Label>",
       "slot": "workhorse",
       "strength_rank": 20,
       "released_at": "YYYY-MM-DD",
       "replaces": null,
       "efforts": ["Minimal", "Low", "Medium", "High"],
       "available": true,
       "source": "https://ai.google.dev/...",
       "verified_at": "YYYY-MM-DD",
       "deprecated": false
     }
   ]
   EOF
   ```
4. Summarize the result clearly for the user:
   - Any **auto-promotions** applied to `fast` or `workhorse`;
   - Any **pending** `frontier` upgrades or deprecations waiting for explicit `/kit-models approve <id>`.

---

### 2. `/kit-models status` — Check Active Slots, Freshness & Diff

Run both commands and translate the JSON into a plain-language summary:

```bash
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py status --json
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py diff --json
```

Report:
- **Active model per slot**: `fast`, `workhorse`, `frontier` (or fallback alias if uninitialized);
- **Freshness**: `last_verified_at`, `age_days`, `ttl_days`, and whether `stale` is `true` or `false` (suggest `/kit-models refresh` if stale or missing);
- **User overrides**: any active `user_overrides` pinned per slot;
- **Pending approvals** & **last diff**: queued `frontier_upgrade`, `deprecation`, or `override_warning` items plus recent `added` / `promoted` / `deprecated` entries.

---

### 3. `/kit-models approve <id>` — Opt In to a Pending `frontier` Change

Use after `/kit-models refresh` or `/kit-models status` surfaces a pending `frontier` upgrade or replacement:

```bash
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py approve --slot frontier --id "<id>"
```

Confirm the updated active `frontier` model and remaining `pending_count`.

---

### 4. `/kit-models override <slot> <model> [effort]` & `/kit-models clear <slot>`

Pin a custom model (and optional effort) to a slot, or remove the override:

```bash
# Pin a slot to a specific model (optional --effort: Minimal | Low | Medium | High | XHigh)
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py override --slot <slot> --model "<model>" --effort <lvl>

# Pin without changing default effort
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py override --slot <slot> --model "<model>"

# Clear an override and return control to the registry active slot
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py override --slot <slot> --clear
```

---

## Safety & Error Rules (`🔴`)

- **`frontier` never swaps silently**: New or higher-ranked `frontier` models go into `pending` (`frontier_upgrade`) and stay inactive until you explicitly run `/kit-models approve <id>`.
- **Fail-closed `frontier` locks**: Overriding the `frontier` slot rejects non-frontier models and any `--effort` below `High` (`Minimal`, `Low`, `Medium` fail with an error).
- **`user_overrides` always win**: Once set, a slot override takes precedence over `active` selections until you clear it with `/kit-models clear <slot>`.
- **Zero background cron**: Everything runs on demand or via the lightweight 7-day staleness check — no external automation or cron job is required.
- **Zero hardcoded model names**: Always inspect the live registry or official docs rather than guessing model identifiers from memory.
