---
name: kit-bugreport
description: "Package an anonymized, preview-gated bug report for gemini-mpm (agy-mpm-core / agy-mpm-landscape) via scripts/mpm-bugreport.py. Manual trigger: /kit-bugreport. Proactive offer trigger: when a root cause is diagnosed inside gemini-mpm itself (false-positive hook/watchdog, rule conflict, Landscape bug) — NEVER for the user's own project code. Always disclose redaction/anonymization and show the full redacted preview before anything is sent."
---

# `/kit-bugreport` — Anonymized Bug-Report Packer (`gemini-mpm`)

Create a redacted, minimal bug report when a defect, false-positive guard, watchdog hang, rule conflict, or `agy-mpm-landscape` issue is diagnosed inside **`gemini-mpm` itself**.

## Triggers & Strict Anti-Triggers (`🔴`)

- **Manual trigger**: `/kit-bugreport` invoked directly by the user.
- **Proactive offer trigger**: Only when a root cause is confirmed inside `gemini-mpm` itself (e.g. `destructive-cmd-guard.py`, `swarm-stop-guard.py`, `mpm-live-watch.py`, rule conflict, or `agy-mpm-landscape`).
- **Mandatory privacy disclosure in the offer**: State explicitly right in the offer message that **secrets, file paths, project/client names, emails, phones, IPs, non-public URLs, and raw file contents will be redacted/anonymized, and the exact redacted preview will be shown before anything is sent**.
- **Anti-triggers (`NEVER`)**:
  - **NEVER** trigger for bugs in the user's own application code, tests, dependencies, or infrastructure.
  - **NEVER** send silently or pass `--confirmed` without explicit user approval after showing the preview.
  - **NEVER** attach raw `transcript.jsonl` dumps, raw workspace files, secrets, tokens, or unredacted stack traces.

---

## Strict 2-Step Workflow (`🔴`)

Resolve the plugin script runner as:
`<mpm-scripts> = ${AGY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}/agy-mpm-core/scripts`

### Step 1 — Draft Minimal JSON & Show Full Redacted Preview (NO `--confirmed`)

1. Write a minimal structural JSON draft to `<scratch>/bugreport-draft.json` using `write_file` (never inside repo root):
   - Required fields: `component`, `title`, `summary`. Optional fields: `expected`, `actual`, `error_code`, `repro_steps`, `structural_trace` (error codes, hook decision names, rule IDs — **no** raw file bodies or raw `transcript.jsonl`), `user_note`, `redact_terms`, and `edition` (`en` or `ru`, default `en`). Environment metadata (`plugin_version`, `os`, `python_version`, `node_version`, `hooks_active`) is auto-collected by `mpm-bugreport.py`.
   - Do **not** include secrets, real absolute paths, client/project names, emails, phones, IPs, or non-public URLs.
2. Run the packer in **preview-only mode** (omit `--confirmed`, `--send-worker`, and `--gh-issue`):
   ```bash
   <mpm-scripts>/mpm-py <mpm-scripts>/mpm-bugreport.py \
     --input <scratch>/bugreport-draft.json \
     --out <scratch>/bugreport-preview.md
   ```
3. Read `<scratch>/bugreport-preview.md` and show the **ENTIRE** redacted preview verbatim to the user, along with the mandatory residual-risk caveat:
   > **Privacy caveat:** Automated redaction cannot guarantee 100% — review every line of the preview above carefully before sending.
4. Ask the user to approve (or request edits) and pick a delivery channel from Step 2. If the user edits or declines, revise the draft and re-run Step 1 (or stop without sending).

### Step 2 — Deliver ONLY After Explicit User Approval

Only **after** explicit user confirmation of the reviewed preview, run the single channel chosen by the user:

| Channel | Command | When to Use |
|---|---|---|
| **Secure anonymous submission** | `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-bugreport.py --input <scratch>/bugreport-draft.json --send-worker --confirmed` | Preferred path: safely sends the anonymized report over encrypted HTTPS with zero sensitive data to the official intake endpoint (`https://gemini-mpm-bugreport-worker.icehive.workers.dev/v1/report`); set `AGY_MPM_BUGREPORT_URL` (or pass `--worker-url`) to override with a self-hosted endpoint. |
| **Pre-filled Public GitHub Issue URL** | `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-bugreport.py --input <scratch>/bugreport-draft.json --github-url` | Generates a pre-filled public GitHub Issue URL for manual review and submission in a browser (no automatic POST). |
| **GitHub CLI Issue (`gh issue create`)** | `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-bugreport.py --input <scratch>/bugreport-draft.json --gh-issue --confirmed` | Creates a public GitHub issue via authenticated `gh` CLI after explicit confirmation. |
| **Clipboard / Local File** | `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-bugreport.py --input <scratch>/bugreport-draft.json --out <scratch>/bugreport-preview.md --copy --confirmed` | Zero-network handoff: copies the redacted Markdown preview to clipboard (requires `--confirmed`; or keep `<scratch>/bugreport-preview.md` from Step 1). |

> [!CAUTION]
> - Never invent, guess, or hardcode any other intake URL; `--send-worker --confirmed` sends strictly to the official encrypted HTTPS intake endpoint (`https://gemini-mpm-bugreport-worker.icehive.workers.dev/v1/report`) by default, and `AGY_MPM_BUGREPORT_URL` (or `--worker-url`) overrides it for a self-hosted endpoint.
> - Public fallback template lives in `.github/ISSUE_TEMPLATE/bug_report.yml` inside the `gemini-mpm` repository.
> - Clean up or leave draft/preview strictly inside `<scratch>/` — never create report files in the user's repository root.
