<img src="assets/logo.svg" width="88" align="right" alt="agy-mpm-kit logo" />

# `gemini-mpm` (`agy-mpm-core`)

**Portable Multi-Agent Engineering, Context-Isolated Code Review & Zero-Overhead Rule Kit for Google Antigravity (IDE, Antigravity 2.0 App & `agy` CLI)**

**[🇬🇧 English](README.md) | [🇷🇺 Русский](README.ru.md)**

`v4.4.0` · **MIT License** · **Native PreToolUse + Stop Hooks & 0 Daemon Overhead** · **`~7.5K` Startup Tokens (`~37.4%` Budget)** · **EN + RU Editions**

---

`gemini-mpm` (`agy-mpm-kit`) packages battle-tested multi-agent engineering, market research, financial modeling, Go-To-Market, and client retention discipline into **100% native Google Antigravity primitives**—with zero external CLI wrappers or background daemons. Install it once globally as a local plugin, scaffold thin per-repository adapters in ~90 seconds, and keep architectural rigor, verification discipline, and predictable model costs across every repo at **`~7.5K` startup tokens** (`~37.4%` of the `20K` budget; `rules/30` adds `0` rule-body startup tokens via `model_decision`):

> **What Makes `v4.0.0` a Major Leap:**
> - **Closed-Loop Execution Accountability**: `Visible Self-Check` is no longer a passive report footer — across analytical/business deliverables **and every multi-agent flow completion** (`teamwork`, `/swarm`, Mode 3), open `ACTION_REQUIRED` / `BLOCKED` items drive in-place disposition (`Contour A`, obeying `T0` & `Zero-Fix-On-Audit`) or parallel fan-out to **every** participating orchestrator (`Contour B`, with deferred orchestrator reap), backed by a global `3/3` circuit breaker (`self-check-state.json` -> `ask_question`) and deterministic `Stop`-hook enforcement.
> - **Zero-Waste Delta Re-Reviews (`DELTA_CHECK` / `SKIP` / `FULL_RESET`)**: Post-rework audits route untouched critic domains to `SKIP` or scope strictly to `prev_findings` + `rework_diff` (`DELTA_CHECK`), reserving `FULL_RESET` for architecture/contract rewrites or repeated `S1` failures.
> - **Honest Range-Based ETA Reporting (Zero Timer Spam)**: Event-driven `ETA ~X–Y min | elapsed Xm | phase P/T | N active` lines fire strictly on Wave 1 launch, real phase transitions, rework escalations, and user status checks — widening bounds dynamically or stating `ETA: stalled / paused` with zero 5-minute chat timer spam (pairable with the optional zero-token local companion panel `agy-mpm-landscape`).
> - **AST-Hardened Zero-False-Positive Safety Guards (`232+` tests)**: AST-backed inline Python analyzer (`python_inline_guard.py`), recursive quote-aware shell/heredoc/subshell inspection (`shell_scan_ops.py`, `shell_subst_guard.py`, trap `EXIT` unwinding, literal scratch vars), and denoised `mpm-live-watch.py` (`watch_transcript_io.py`, `--max-errors 3` defaults).

- **Hooks & Safety Guardrails (`hooks.json` + `scripts/`)**: `PreToolUse` Deletion Shield & `shell_heredoc_write` guard (`destructive-cmd-guard.py` + AST inline-Python analyzer `python_inline_guard.py`, recursive `shell_scan_ops.py`/`shell_subst_guard.py`, safe intra-command `mktemp -d` cleanup, and `${TMPDIR:-/tmp}` / literal `/tmp` subdir hardening), deterministic `Stop` Hook (`swarm-stop-guard.py` + `stop_guard_checks.py` for `/swarm` stalls, `Visible Self-Check` closing enforcement & `dangling_question`), portable `mpm-py` Python auto-pinning, zero-dependency Git safety (`mpm-git-guard.py`), deterministic business/financial CLI (`business_calc.py`), and denoised zero-token `mpm-live-watch.py` (`--checkpoint`, `--after-epoch`, exit codes `10..20` incl. sliding `12: ERROR_LOOP`, hybrid `19: NO_WRITE_TILT`, `20: WRITE_REWRITE_LOOP` + `JUSTIFICATION_CHECK`).
- **Adaptive Rules & Orchestration (`rules/00..04`, `20..28`, `30`)**: Caveman-compressed core rules featuring `Closed-Loop Visible Self-Check` (`3/3` breaker + Contour A/B fan-out), `Re-Review Mode` (`DELTA_CHECK` / `SKIP` / `FULL_RESET`), event-driven range `ETA` (zero 5m timer spam + optional local companion panel `agy-mpm-landscape`), `Organic Ideation Gate` & `Pre-Push Changelog Gate`, 3-mode orchestration (`T0` inline, `teamwork`/`/swarm` exact model+effort pinning, coarse `invoke_subagent` fallback), deterministic 1–3 file routing away from `teamwork`, tool-first `/swarm` `open_board` echo + `swarm_pane` + `>150K` rotation, unified `S1`/`S2` sensitive-domain `frontier High` lock, conditional `Post-APPROVE Public Surface Sync`, `T0` Circuit-Breaker, `Promote-on-Review`, `Zero-Fix-On-Audit`, proactive subagent reaping & nested `conversation://` links, `<=60%` CPU/RAM bounded parallelism, `Read-Once`, `Knowledge-First Boot`, Hypothesis Ledger & Comparison Matrix (`03`), Dependency/Lockfile & Negative API Contract gates (`02`/`20`), Visual & Design Critique Gate (`28`), `9` zero-idle-cost polyglot `glob` packs (`20..28`), and `rules/30-domain-business-rigor.md` (`model_decision`, `0` rule-body startup tokens: `[VERIFIED]`/`[ESTIMATED]`/`[ASSUMED]` tags, deterministic `business_calc.py`, PII/SLA/`NON-BINDING PROPOSAL` guard & `business-critic` gate).
- **On-Demand Skills (`skills/`, `12` skills)**: `/kit-brainstorm` (auto-triggered or manual 4-stage ideation: `Elephant` Diverge -> `Goldfish` Fresh-Eyes -> Adaptive Owner Gate -> `3-Gate Nygard ADR`/`generative_ui`/`HSDF`), `/kit-research` (auto-triggered or manual 5-phase market, competitor, pricing & VoC research + `business-critic` gate + optional zero-cost Tavily/Firecrawl/Semrush/Notion bridges), `/kit-strategy` (auto-triggered or manual Lean/BMC Canvas, JTBD, GTM, OKRs/North Star/AARRR, Pre-Mortem & `S1` 3-scenario Bear/Base/Bull financial modeling via `business_calc.py` + optional Stripe/Sheets/Looker/Databricks bridges), `/kit-gtm` (auto-triggered or manual 4-phase ICP tiering, `ICE`/`RICE` experiments, `MEDDPICC`/`BANT` pipeline, GM-adjusted CAC payback & 4-week launch + `business-critic` gate + optional Zoho CRM/Bigin/HubSpot/Canva/Docs/Sheets bridges), `/kit-clients` (auto-triggered or manual 30/60/90 `TTFV` onboarding, `Green`/`Yellow`/`Red` Account Health & Save Play, Value QBR, `Scope-Guard` / Change Order, `business_calc.py` `NDR` & `.agents/rules/11-*` / `business-critic` gate + optional Zoho CRM/Bigin/Atlassian/Any.do/Docs/Sheets bridges), `/kit-bootstrap` (`--lite`, `--full`, `--migrate`, `--deep-kb` with `workspace_profile: code | hybrid | business-repo` detection, `external_surfaces:`, `Phase 2.5` Adaptive Owner Gate, 2-round KB verification & post-`APPROVE` `BRIEF.md` / `DEEP-DIVE.md`), `/kit-architecture` (God-file refactoring & 12-stack deep dives), `/kit-orchestration` (Tracks 4–7: Deploy, Schema/Backfills, Deep Forensics, Business/Revenue Campaigns + `/swarm` vs `teamwork`), `/kit-roles` (`15` portable `role_preset:` boot contracts incl. `qa-user-tester`, `public-surface-sync`, `market-researcher`, `finance-modeler`, `business-critic`, `gtm-growth-strategist`, `client-success-lead` + `define_subagent` tool-mask recipes), `/kit-handoff` (redacted `LATEST.md`), `/kit-bugreport` (anonymized, 2-step preview-gated bug-report packer for `gemini-mpm` itself with secure, encrypted, anonymous submission & GitHub Issue fallback), and `/kit-wiki-sync` (3-agent background wiki sync with `Wiki Analyst` on `pro`, plus `--init` Deep KB onboarding alias).
- **Context-Isolated Read-Only Critics (`agents/`, `4` agents)**: Four tool-masked reviewers (`code-critic.md`, `incident-verifier.md`, `security-auditor.md`, `business-critic.md`) locked to read/verify tools with zero repo-write permissions, `>=80%` confidence filtering, and unanchored diff/evidence/math audits.

Ships with **native `EN` (root) and `RU` (`./ru/`) editions** managed via a single symlink (`./install.sh --lang en|ru`) to prevent double-loading, plus 1-click toggling in `/plugin`.

### See It in Action

![PreToolUse Deletion Shield & Doctor Live Output](assets/demo-pretooluse-guard.gif)

*Deterministic stdlib `PreToolUse` guard blocking `git clean`, `git push --force`, and `shell_heredoc_write` before execution, paired with `--doctor` and live verification tests (`232+` Python tests across `tests/`, plus companion feedback-intake and `scanner.test.mjs` tests).*

![AGY MPM Kit v3.2.0 Pipeline](assets/demo-orchestration-cycle.png)

*Full-lifecycle multi-agent pipeline: organic `/kit-brainstorm` + `--deep-kb` → bounded `Wave 1` (`<=60%` CPU/RAM) → context-isolated `code-critic` → `Post-APPROVE` Public Surface Sync & `Pre-Push Changelog Gate`.*

### 30-Second Quickstart

**1-Command GitHub CLI Install (No `git clone`):**

```bash
agy plugin install https://github.com/asabadyr/gemini-mpm
```

> `agy plugin install` installs the **English (`EN`) edition** cleanly without a manual `git clone` (ideal for `agy` CLI and quick onboarding).

**Full Installer (`EN`/`RU` Switching & GUI Dock Python Pinning):**

```bash
git clone https://github.com/asabadyr/gemini-mpm.git ~/Projects/gemini-mpm
cd ~/Projects/gemini-mpm

# Install globally as a live-toggleable Antigravity plugin (English or Russian edition)
# Automatically symlinks BOTH agy-mpm-core and the bundled companions/landscape UI sidecar (--no-landscape opts out)
./install.sh --lang en      # Default: English Core (~35-40% lower token footprint) + agy-mpm-landscape
# ./install.sh --lang ru    # Alternative: Native Russian Core + agy-mpm-landscape
# ./install.sh --lang en --no-landscape  # Core rules/hooks only (skip UI sidecar)
```

> `./install.sh --lang en|ru` installs **both** `agy-mpm-core` and the bundled [`companions/landscape/`](companions/landscape/) UI sidecar (zero external npm dependencies; pass `--no-landscape` to opt out), plus `EN`/`RU` edition switching and explicit Python binary pinning (`~/.gemini/config/agy-mpm-core.env`) for GUI Dock launches without `$PATH`. Restart the Antigravity App **once** after enabling `agy-mpm-landscape` for the first time.

Then open any repository in **Google Antigravity** (IDE, App, or `agy` CLI) and run:

```text
/kit-bootstrap --migrate    # Losslessly migrate existing GEMINI.md / CLAUDE.md / .cursorrules
/kit-bootstrap --full       # Scaffold a production / multi-service / K8s workspace adapter
/kit-bootstrap --deep-kb    # Deep KB onboarding (or /kit-wiki-sync --init): owner gate, 2-round audit & BRIEF/DEEP-DIVE
/kit-bootstrap --lite       # Scaffold a lightweight library / CLI adapter
/kit-brainstorm             # 4-stage ideation (Elephant -> Goldfish -> Owner Gate -> ADR/HSDF)
/kit-research               # 5-phase market, competitor, pricing & VoC research (business-critic gate)
/kit-strategy               # Business planning (Lean/JTBD/OKR/AARRR/Pre-Mortem) & 3-scenario financial model
/kit-gtm                    # Go-To-Market: ICP, ICE/RICE channels, MEDDPICC/BANT funnel & launch plan
/kit-clients                # Client lifecycle: 30/60/90 TTFV, Health Score, Save Play, QBR & Scope-Guard
/kit-architecture audit     # Scan for God files (>400/600 LOC), DRY duplicates & pattern gaps
/kit-wiki-sync              # Sync hierarchical wiki & docs via 3-agent background workflow
/kit-orchestration          # Load Tracks 4-7 playbooks (Deploy, Migration, Forensics, Business)
/kit-roles                  # Load 15 portable role presets (role_preset:) & tool-mask recipes
```

#### Starting in an Existing Project — Which Command & What Happens on Step 1

| Existing Project State | Recommended Command |
|---|---|
| **Large existing project with NO AI docs/memory** | `/kit-bootstrap --deep-kb` *(or `/kit-bootstrap --full --deep-kb`)* |
| **Existing project that ALREADY has rules** (`CLAUDE.md`, `.cursorrules`, `GEMINI.md`, etc.) | `/kit-bootstrap --migrate` *(or `--migrate --deep-kb` to also build a verified KB)* |
| **Small existing library / CLI** (`<5` modules) | `/kit-bootstrap --lite` |
| **Already bootstrapped project needing a deep KB backfill** | `/kit-wiki-sync --init` |

**What happens on Step 1 (before any files in your repo are touched):**
1. **Read-Only Discovery (`0` Repo Writes)**: Inspects `.git` topology vs multi-repo `*/*/.git` umbrellas, stack manifests, `external_surfaces:`, `git log`, and any legacy AI instruction files without modifying a single workspace byte.
2. **Automatic Rule Protection**: Copies every discovered instruction/rule file to `scratch/rule-migration-backup/` and **automatically switches `--lite`/`--full` to `--migrate`** so existing rules are never silently overwritten or duplicated.
3. **One Confirmation Before Writing**: Displays the discovery/triage summary and asks **one confirmation (`ask_question`)** before writing `GEMINI.md` / `.agents/` — and with `--deep-kb` / `--init`, follows scaffolding with `Index Surveyor` -> parallel `Code Researchers` -> **Adaptive Owner Gate (`Phase 2.5`, silent skip at `>=90%` confidence)** -> `KB Editor` -> **Two-Round Verification (Round 1 Fact Critic vs code + Round 2 Blind Cold-Start Reader vs Assessor)** -> **Post-`APPROVE` `BRIEF.md` & `DEEP-DIVE.md`**.

**Want to see it in action? Jump to [§1.1 Deep Project Onboarding & Verified Knowledge Base](#11-deep-project-onboarding--verified-knowledge-base-kit-bootstrap---deep-kb--kit-wiki-sync---init) for the visual pipeline, Adaptive Owner Gate example, Two-Round Verification catches, and `BRIEF.md` / `DEEP-DIVE.md` previews.**

---

## Table of Contents

1. [Project Onboarding & Day-to-Day Workflows](#1-project-onboarding--day-to-day-workflows)
   - [1.1 Deep Project Onboarding & Verified Knowledge Base (`/kit-bootstrap --deep-kb` / `/kit-wiki-sync --init`)](#11-deep-project-onboarding--verified-knowledge-base-kit-bootstrap---deep-kb--kit-wiki-sync---init)
   - [1.2 Standard Onboarding & Lossless Migration (`--lite`, `--full`, `--migrate`)](#12-standard-onboarding--lossless-migration---lite---full---migrate)
   - [1.3 Pausing, Resuming & Compounding Knowledge (`/kit-handoff` & `/learn`)](#13-pausing-resuming--compounding-knowledge-kit-handoff--learn)
   - [1.4 Clean Architecture, Safe God-File Refactoring & Polyglot Best Practices (`/kit-architecture`)](#14-clean-architecture-safe-god-file-refactoring--polyglot-best-practices-kit-architecture)
   - [1.5 Synergy with Built-In Antigravity Slash Commands](#15-synergy-with-built-in-antigravity-slash-commands)
   - [1.6 Upgrading & Migrating Existing Installs (`v1.x` / `v2.0–v3.1` -> `v3.2.0`)](#16-upgrading--migrating-existing-installs-pre-v20-v1x--v20v31---v320)
2. [Motivation: Why Monolithic Instruction Files Break at Scale](#2-motivation-why-monolithic-instruction-files-break-at-scale)
3. [Origins & Inspiration (`bobmatnyc/claude-mpm`) — Built-In Deletion Shield vs Heavy CLI Daemons](#3-origins--inspiration-bobmatnycclaude-mpm--built-in-deletion-shield-vs-heavy-cli-daemons)
4. [Thirty-Three Core Innovations Inside `agy-mpm-kit`](#4-thirty-three-core-innovations-inside-agy-mpm-kit)
5. [Architecture Diagram & Token Budget](#5-architecture-diagram--token-budget)
6. [Native Bilingual Support (`EN` Root vs `RU` `./ru/` Edition)](#6-native-bilingual-support-en-root-vs-ru-ru-edition)
7. [Four Installation & Multi-Project Topologies (`realpath` Guide)](#7-four-installation--multi-project-topologies-realpath-guide)
   - [Python Runtime, Package Managers & Virtual Environments (`v2.3.0`)](#python-runtime-package-managers--virtual-environments-v230)
8. [Repository Structure Map (`/` EN & `/ru` RU)](#8-repository-structure-map--en--ru-ru)
9. [Customization & Extending the Kit](#9-customization--extending-the-kit)
10. [Changelog](#10-changelog)
11. [Credits, Attribution & MIT License](#11-credits-attribution--mit-license)

---

## 1. Project Onboarding & Day-to-Day Workflows

### 1.1 Deep Project Onboarding & Verified Knowledge Base (`/kit-bootstrap --deep-kb` / `/kit-wiki-sync --init`)

When you drop into a large existing codebase that has **zero prior AI documentation or memory**, single-pass summaries routinely miss dead-vs-live modules, invent configs, or leave implicit cross-service contracts undocumented. Run **`/kit-bootstrap --deep-kb`** on a fresh repo (or **`/kit-wiki-sync --init`** if `GEMINI.md` already exists) to execute the full pipeline in [`skills/kit-bootstrap/references/deep-kb-onboarding.md`](skills/kit-bootstrap/references/deep-kb-onboarding.md):

```mermaid
flowchart TD
    S1["Step 1: Read-Only Discovery & 1 Scaffold Confirm"] --> P1["Phase 1: Index Surveyor (kb_map.json, 3-8 slices)"]
    P1 --> P2["Phase 2: Parallel Researchers (UNRESOLVED_AMBIGUITIES)"]
    P2 --> P25["Phase 2.5: Adaptive Owner Gate"]
    P25 -->|">=90% confidence: silent skip"| P3["Phase 3: KB Editor (.agents/knowledge/*)"]
    P25 -->|"<90% confidence: 1 batched prompt"| P3
    P3 --> R1["Phase 4 Round 1: Fact Critic vs Live Code"]
    R1 -->|"BLOCK"| P3
    R1 -->|"APPROVE"| R2["Phase 4 Round 2: Blind Cold-Start Reader + Assessor"]
    R2 -->|"BLOCK (UNDERSTANDING_GAP)"| P3
    R2 -->|"APPROVE"| P5["Phase 5: Post-APPROVE BRIEF.md & DEEP-DIVE.md"]
```

#### Example 1 — Step 1 Discovery & Adaptive Owner Confirmation Gate (`Phase 2.5`)

Before touching any repository file, Step 1 performs **read-only discovery** (`0` writes) and asks **one confirmation** to scaffold the base adapter. Once `Index Surveyor` partitions the codebase (`kb_map.json`) and parallel `Code Researchers` finish scanning without interrupting you mid-scan, `Phase 2.5` aggregates every `UNRESOLVED_AMBIGUITIES` entry:
- **High Confidence (`>= 90%`)**: **Silent skip (`0` user questions)** — proceeds directly to `KB Editor`.
- **Ambiguous (`< 90%`)**: Surfaces **one compact batched checkpoint** (`2–5` items) for business/ops context that static code cannot prove, stamping confirmed facts `[Verified by Owner YYYY-MM-DD]`:

```text
[Step 1 — Read-Only Discovery (0 repo writes)]
Detected: Git root | Node/TS + Python monorepo (api/, workers/, billing_v1/, billing_v2/)
Legacy AI rules: none | external_surfaces: api: api/openapi.yaml | user_docs: docs/
-> 1 confirmation (ask_question): "Scaffold --full adapter and launch Deep KB Onboarding?" -> Yes

[Phase 2.5 — Adaptive Owner Gate (3 ambiguities aggregated from Wave 1 slices)]
1. [DEAD_VS_LIVE] billing_v1/ vs billing_v2/: docker-compose.yml only boots billing_v2/,
   but billing_v1/ still has unit tests. Is billing_v1/ retired legacy kept for audit?
2. [EXTERNAL_CONTRACT] Partner payment webhook (POST /webhooks/billing): HMAC + idempotency
   key verified in code, but partner retry window/SLA is out-of-repo. What is the retry TTL?
3. [OWNERSHIP_BOUNDARY] packages/shared-events/: consumed by both api/ and workers/.
   Must schema changes stay backward-compatible across 2 releases?

Owner reply: "1) billing_v1 is dead read-only legacy; 2) Partner retries 72h; 3) Yes, 2-release compat."
-> Stored in owner_confirmations.md & tagged [Verified by Owner 2026-12-14] in .agents/knowledge/
```

#### Example 2 — Mandatory Two-Round Verification (`Phase 4`) Catching Real Defects

All synthesis and fixes obey `Zero-Fix-On-Audit` (`KB Editor` edits; context-isolated `code-critic` verifies):

```text
[Round 1 — Fact Critic (pro High) vs Live Code]
- Inspects .agents/knowledge/services/workers.md against workers/scheduler.py
- CATCHES MISMATCH: Doc claims "health probe on :8080; polls queue every 30s",
  but live workers/scheduler.py:L42-58 binds PORT=9090 and sets POLL_INTERVAL_SEC=15.
- Verdict: BLOCK (FACT_MISMATCH) -> KB Editor patches workers.md -> Re-audit: APPROVE.

[Round 2 — Blindfolded Cold-Start Reader (flash Med) + Comprehension Assessor (pro High)]
- Blindfold Rule: Reader sees ONLY GEMINI.md, .agents/rules/10-*, and .agents/knowledge/**
  (strictly forbidden from reading source code, tests, Dockerfiles, git log, or scratch/).
- Reader answers 5 cross-cutting prompts -> flags COMPREHENSION_GAPS on Prompt #2:
  "architecture/data-and-invariants.md names idempotency_keys, but doesn't specify if a
   DB failover mid-webhook causes double-charging or uses an atomic guard."
- Assessor checks workers/webhook_handler.py -> confirms missing "INSERT ... ON CONFLICT DO NOTHING
  + 24h TTL" explanation -> Verdict: BLOCK (UNDERSTANDING_GAP).
- Contaminated Reader killed -> KB Editor clarifies flow -> Round 1 Delta Audit ->
  Brand-new uncached Cold-Start Reader passes all 5 prompts -> Verdict: APPROVE.
```

#### Example 3 — What You Receive at the End (`BRIEF.md` & `DEEP-DIVE.md`)

Only **after BOTH Round 1 and Round 2 emit `APPROVE`** does `KB Editor` synthesize two human-first guides (`<24,000 B` each, `0` secrets, indexed in `00-INDEX.md`). The final handoff leads with links to `BRIEF.md`, `DEEP-DIVE.md`, and `00-INDEX.md` rather than dumping a dozen raw KB files:

```markdown
# .agents/knowledge/BRIEF.md (Preview)
> **Generated from verified KB:** 2026-12-14

- **Purpose**: B2B SaaS subscription billing & webhook ingestion pipeline.
- **Subsystems**:
  | Module | Status | Role |
  |---|---|---|
  | `api/` | Live | Public REST API (`api/openapi.yaml`), HMAC webhook ingress |
  | `workers/` | Live | Async Python queue workers (`:9090`), ledger posting |
  | `billing_v2/` | Live | Active invoicing engine (`docker-compose.yml`) |
  | `billing_v1/` | Legacy `[Verified by Owner 2026-12-14]` | Retired read-only archive |
- **Top Red Lines**: Never bypass `idempotency_keys` `ON CONFLICT` guard; keep `shared-events`
  backward-compatible for 2 releases `[Verified by Owner 2026-12-14]`.
- **Canonical Commands**: `pnpm lint && pnpm test` (`api/`), `pytest -n 4` (`workers/`).
```

```markdown
# .agents/knowledge/DEEP-DIVE.md (Preview)
> **Generated from verified KB:** 2026-12-14

- **Entrypoints & Services**: `api/src/server.ts` (`:3000`), `workers/scheduler.py` (`:9090`, `15s` poll).
- **Data & State Layer**: PostgreSQL (`invoices` UUIDv7 PK, numeric `Decimal` cents; `idempotency_keys` 24h TTL) + Redis stream `billing:events`.
- **External Integrations**: Partner payment webhook (`72h` retry window `[Verified by Owner 2026-12-14]`), HMAC-SHA256 signature verification.
- **E2E Flow**: `POST /webhooks/billing` -> HMAC check -> Redis enqueue -> `workers/` `INSERT ... ON CONFLICT DO NOTHING` -> `billing_v2/` ledger entry.
- **Operational Caveats**: `30s` graceful drain before `SIGTERM` on workers; `billing_v1/` stays offline.
```

### 1.2 Standard Onboarding & Lossless Migration (`--lite`, `--full`, `--migrate`)

- **How to Start in an Existing Project**:
  1. *Existing large project with NO AI docs/memory*: run **`/kit-bootstrap --deep-kb`** (see [§1.1](#11-deep-project-onboarding--verified-knowledge-base-kit-bootstrap---deep-kb--kit-wiki-sync---init) above).
  2. *Existing project that ALREADY has rules (`CLAUDE.md`, `.cursorrules`, `GEMINI.md`, etc.)*: run **`/kit-bootstrap --migrate`** (or `--migrate --deep-kb` to also build a verified KB).
  3. *Small existing library / CLI (`<5` modules)*: run **`/kit-bootstrap --lite`**.
  4. *Already bootstrapped project needing a deep KB backfill*: run **`/kit-wiki-sync --init`**.
- **Standard Bootstrap Modes**:
  - **`/kit-bootstrap --lite`** *(~90s — small libraries, CLIs, `<5` modules)*: creates a compact plain-Markdown `GEMINI.md` (`~1.8 KB`), seeded `.agents/knowledge/memories.md`, and `.gitignore` entry for `.agents/handoffs/` and `.agents/teamwork/`.
  - **`/kit-bootstrap --full`** *(~90s — production services, monorepos, multi-repo umbrellas, K8s/cloud)*: adds `.agents/rules/10-project-operations.md` (`model_decision` — keeping CI/CD, K8s rollout, namespace, and secret runbooks out of pure coding turns), optional `.agents/rules/11-project-confidentiality.md` (`always_on`), and `.agents/knowledge/{00-INDEX.md, active-tasks.md, postmortems.md}`.
- **Lossless Cross-Agent Migration (`/kit-bootstrap --migrate`)** consolidates legacy setups into a clean Tier-2 Project Adapter in five verified steps *(also auto-triggered if `--lite`/`--full` detects pre-existing rules)*:
  1. **Exhaustive Discovery**: Scans `GEMINI.md`, `AGENTS.md` (root & nested), `.agents/rules/*.md`, legacy `.agents/workflows/*.md`, `CLAUDE.md`, `.claude/**`, `.cursorrules`, `.cursor/rules/**`, `.windsurfrules`, `CODEX.md`, `.remember/**`, and agent sections in `CONTRIBUTING.md`.
  2. **Lossless Backup Gate**: Copies every discovered file preserving relative paths into `<appDataDir>/brain/<conversation-id>/scratch/rule-migration-backup/` before touching a single workspace byte.
  3. **4-Bucket Triage Matrix**:
     - *Bucket 1 (Universal Core Duplicates)* -> **Dropped** (already covered by `00..04` & `20..28`, immediately reclaiming prompt tokens).
     - *Bucket 2 (Behavioral Conflicts)* -> **Surfaced via `ask_question`** (e.g., unsafe auto-commits or skipped tests).
     - *Bucket 3 (Always-On Identity & Red Lines)* -> **Condensed** into plain-Markdown `GEMINI.md` (or shared `AGENTS.md` for multi-tool Claude + Cursor + Antigravity teams).
     - *Bucket 4 (Ops, Subdir Rules, Lore & Workflows)* -> **Structured** into `10-project-operations.md` (`model_decision`), `11-project-confidentiality.md` (`always_on`), optional `12-<subproject>.md` (`trigger: glob`, `globs: "**/<subdir>/**"`), `.agents/knowledge/*`, and converts legacy `.agents/workflows/*.md` into `.agents/skills/<name>/SKILL.md`.
  4. **Single `ask_question` Confirmation**: Confirms triage plan, collaboration mode (Mode A / B / C / multi-tool `AGENTS.md`), and confidentiality rule inclusion.
  5. **Mandatory `code-critic` Lossless Verification Audit**: Spawns `code-critic` (`Model="pro"`, `Effort: High`) to diff the generated adapter against `scratch/rule-migration-backup/`, blocking completion unless **0 project invariants, canonical commands, regexes, namespace maps, or links were lost**.

### 1.3 Pausing, Resuming & Compounding Knowledge (`/kit-handoff` & `/learn`)

- **`/kit-handoff pause`**: Checks active background tasks/subagents without interrupting them, redacts credentials (`sk-`, `ghp_`, `AKIA`, `npm_`, `xox`, `AIza`, PEM, Bearer tokens), ensures `.agents/handoffs/` is gitignored, and writes `.agents/handoffs/LATEST.md` (`<=10K` tokens). Recommends `/compact` if continuing in a long chat.
- **`/kit-handoff resume`**: Reads `LATEST.md` + `memories.md` and **reconciles them against live `git status -s` and `git log --oneline -10`** (across root `.git` or child `*/*/.git` sub-repos). Live Git state always wins over stale handoff notes.
- **`/kit-handoff postmortem`**: Audits session errors, `code-critic` `BLOCK` verdicts, and 3-strike pivots from session logs, records 1-line `FIFO`-bounded lessons in `memories.md` (+ detailed timelines in `postmortems.md`), and recommends Antigravity's native **`/learn`** command when a lesson warrants a permanent cross-repo rule or skill.

### 1.4 Clean Architecture, Safe God-File Refactoring & Polyglot Best Practices (`/kit-architecture`)

- **`/kit-architecture audit [path]`**: Quantitatively scans files `>400/600` LOC, classes `>300` LOC, functions `>50` LOC, deep nesting `>3`, `>80%` duplicated blocks, concrete I/O coupled inside domain classes, and repeated type-tag switches, separating **Production Mainline** from `scratch/` prototypes.
- **`/kit-architecture refactor <target>`**: Decomposes monolithic `600–5,000+` LOC files in behavior-preserving **`<=200` LOC chunks** with pre/post test gates, **One Implementation Per Feature** dead-code cleanup, and `Added / Removed / Net LOC` reporting.
- **`/kit-architecture patterns [problem]` & `/kit-architecture lang <stack>`**: Consults progressive-disclosure references (`design-patterns-and-solid.md`, `language-best-practices.md`, `stack-deep-dives.md`) for problem-first OOP/SOLID selection, base engineering habits (`git log`, Search-Before-Implement, fail-fast entry checks), and deep Python/Rust/TS/React/Next/Go decision tables across **12 language ecosystems** (`+ PHP, Ruby, Elixir/OTP, Swift/Dart, C/C++`).

### 1.5 Synergy with Built-In Antigravity Slash Commands

| Scenario | Recommended Command |
|---|---|
| Align on architecture or ambiguous requirements before coding (`>500` LOC) | `/kit-brainstorm`, `/plan`, or `/grill-me` |
| Deep multi-perspective reasoning & rigorous verification on hard problems | `/boost` |
| Coordinated autonomous multi-agent execution across a large project | `/teamwork` or `/goal` |
| Inject calibrated role boot contracts across `/swarm`, `teamwork`, or `invoke_subagent` | `/kit-roles` |
| Free up context window mid-session (pair with `/kit-handoff pause`) | `/compact` |
| Promote a project discovery into a reusable global skill or rule | `/learn` |

### 1.6 Upgrading & Migrating Existing Installs (Pre-v2.0 v1.x / v2.0–v3.1 -> v3.2.0)

#### Dedicated Migration Steps for Pre-v2.0 (`v1.x`) Users
Pre-v2.0 (`v1.x`) installations had zero Python dependencies, may have copied directories physically without symlinks, and lacked `hooks.json` lifecycle hooks. Follow this 4-step migration path to upgrade safely to `v3.2.0`:

1. **Pull Latest Release**:
   ```bash
   cd ~/Projects/gemini-mpm
   git pull --ff-only
   ```
2. **Execute Automated Migration**:
   ```bash
   ./install.sh --migrate --lang en
   ```
   `--migrate` automatically:
   - Detects if `~/.gemini/config/plugins/agy-mpm-core` is a legacy real directory and archives it with a timestamped backup (`.bak.<timestamp>`).
   - Creates a clean symlink to the repository.
   - Discovers and pins a verified `Python >= 3.8` interpreter into `~/.gemini/config/agy-mpm-core.env` (or creates an isolated `.venv` via `uv`, `virtualenv`, or stdlib `venv`).
   - Runs a live smoke test of `destructive-cmd-guard.py` **before** activating hooks to guarantee zero disruption.
3. **Verify Environment Health**:
   ```bash
   ./install.sh --doctor
   ```
4. **Scan and Migrate Project Workspaces**:
   ```bash
   ./install.sh --check-projects ~/Projects/*
   ```
   For any repository flagged with missing gitignores or legacy rules, open the workspace in Antigravity and execute:
   ```text
   /kit-bootstrap --migrate
   ```

#### Upgrade Reference Matrix

| Layer | Auto-Updated on `git pull`? | Action Required for Existing Users / Repos |
|---|---|---|
| **Global Plugin (`00..04`, `20..28`, `30`, `hooks.json`, `scripts/`, `agents/`, `/kit-*`)** | **Yes** *(if symlinked via `./install.sh`)* | Run `git pull --ff-only` inside your cloned `gemini-mpm` folder (or re-run `./install.sh --force` if copied without a symlink; verify via `./install.sh --status` to confirm `Hook Guard: ACTIVE` and Python runtime pinned). If you used Mode D fallback, refresh copied `90..92` playbooks. |
| **PreToolUse & Stop Lifecycle Hooks (`hooks.json` -> `scripts/mpm-py`)** | **Immediate** | **Active immediately** via `./scripts/mpm-py` without modifying repo files or breaking project virtualenvs (`Python >= 3.8` stdlib):<br>• `PreToolUse` (`destructive-cmd-guard.py`): intercepts `run_command` across all sessions and child subagents; includes `v2.3.1` false-`parse_failure` fixes, `v2.11.1` `${TMPDIR:-/tmp}` & heredoc quote-parity checks, and `v2.12.1` inline `VAR="$VAR"` preservation + literal `/tmp` subdir tracking.<br>• `Stop` (`swarm-stop-guard.py`, `v2.12.0`): guards `/swarm` coordinator `NO_TOOL_CALL` exits against omitted `swarm(add)`/`swarm_wait` calls (`0` tokens on clean turns; fail-open on Q&A/summaries/workers). |
| **Existing Bootstrapped Repos (`GEMINI.md`, `.gitignore`)** | **No** *(local repo files stay on bootstrap version)* | Open the repo and run **`/kit-bootstrap --migrate`** — backs up current files to `scratch/`, ensures `.agents/teamwork/` is in `.gitignore`, and refreshes `GEMINI.md` without losing repo invariants:<br>• **Core & Safety (`v2.3–v2.6`)**: `PreToolUse` Deletion & shell-heredoc write shields, portable `mpm-py`, `mpm-git-guard` (`snapshot`/`audit`/`restore`), `Read-Once`, local-branch `teamwork` commits, Contract-First `DISPATCH`, frozen `acceptance_checks`, `T1` opt-in, `Zero-Fix-On-Audit`, `/kit-wiki-sync` (`04` §5), `Send Now` (`Alt+M`) / `/btw` / `Cmd+D` queue tips, Background Task Drain, `T0` Circuit-Breaker, `Deploy/Verify Runner`, and `code-critic` zero-repo-write boundary.<br>• **Pipeline, Roles & Watchdog (`v2.7–v2.10`)**: Lightweight Prod Incident Pipeline (`Collector -> Validator/Analyst -> Verifier`), `S1`/`S2` sensitive-domain `<frontier-model> (High)` lock, `/kit-orchestration` (Tracks 4–6), 1–3 file routing away from `teamwork`, `/swarm` `open_board` echo + `swarm_pane`, `Wiki Analyst pro`, `/kit-roles` (`role_preset:` + `incident-verifier` & `security-auditor`), `/kit-architecture` deep stack packs, persistent `mpm-live-watch` (`--checkpoint`, `--after-epoch`, exit codes `10..20` incl. sliding `12` & `20: WRITE_REWRITE_LOOP`) + `JUSTIFICATION_CHECK`, and `<=60%` CPU/RAM bounded parallelism.<br>• **Surfaces, `/swarm`, Reaping & Deep KB (`v2.11–v2.14.0`)**: Conditional `Post-APPROVE Public Surface Sync` (`external_surfaces:` Level A/B skip gate + `public-surface-sync` preset `#10`), `/swarm` Coordinator `Stop` Hook + tool-first `open_board` sequencing + `swarm_monitor` defense-in-depth + `>150K` rotation, proactive per-wave/`>=10–15` subagent reaping (excluding active `teamwork` `Sentinel`), nested leaf `conversation://` visibility links, and **`v2.13.0 – v2.14.0` Deep KB Onboarding (`/kit-bootstrap --deep-kb` / `/kit-wiki-sync --init`)** (`Index Surveyor` -> `Code Researchers` + `UNRESOLVED_AMBIGUITIES` -> `Phase 2.5` Adaptive Owner Gate [`>=90%` silent skip / 1 batched `2–5` checkpoint] -> `KB Editor` -> Mandatory Two-Round Fact Critic & Blind Cold-Start Reader/Assessor -> Post-`APPROVE` `BRIEF.md` & `DEEP-DIVE.md`). |
| **Long Open Chats / Feature Worktrees** | Core rules reload on next turn | Run `/compact` (or open a fresh chat) to clear stale in-context habits; merge/rebase `main` into long-lived research worktrees when ready to sync `GEMINI.md`. |

---

## 2. Motivation: Why Monolithic Instruction Files Break at Scale

Most AI-assisted engineering setups start with a single `GEMINI.md` or `CLAUDE.md` file and steadily accrete rules after every bug. Across real production multi-service workspaces, monolithic instruction files fail in six predictable ways:

| Failure Mode | What Goes Wrong in Practice |
|---|---|
| **1. Context-Window Pollution** | Stuffing universal coding rules, Python/TS/K8s style guides, CI/CD runbooks, and database gotchas into a single `15–50 KB` always-on file burns **`4,000–13,000+` tokens on every turn**—even for a 10-second status question. |
| **2. Middle-Context Attention Dilution** | Long prose paragraphs and verbose `<example>` blocks bury critical `🔴` red lines in the middle of the system prompt, causing models to skip verification steps or drop items from multi-part user prompts. |
| **3. Self-Review Confirmation Bias** | When a single agent reviews its own code—or when a reviewer subagent reads the author's persuasive commit rationale—anchoring bias causes it to rationalize edge-case bugs instead of falsifying behavior. |
| **4. Tautological, Flaky & Silently-Skipped Tests** | Agents routinely write existence-only assertions (`assert res is not None`), use `sleep(0.5)` in async tests, mock the System Under Test, or treat `"0 tests collected"` / `"N skipped"` as a passing test suite. |
| **5. Cross-Session Amnesia & Stale Handoffs** | Hard-won architectural constraints vanish between sessions, while unverified session handoff notes go stale and contradict live `git status`, risking accidental destruction of uncommitted developer WIP. |
| **6. Copy-Paste Drift & Double-Loading** | Copying `.agents/rules/` across 5–20 repositories guarantees instant version drift—and in Antigravity, copying global rules into a workspace **injects both files simultaneously**, silently doubling token usage. |

---

## 3. Origins & Inspiration (`bobmatnyc/claude-mpm`) — Built-In Deletion Shield vs Heavy CLI Daemons

`agy-mpm-kit` is deeply inspired by Bob Matsuoka's pioneering open-source [**`bobmatnyc/claude-mpm`**](https://github.com/bobmatnyc/claude-mpm) framework, along with [**`claude-mpm-agents`**](https://github.com/bobmatnyc/claude-mpm-agents) and [**`claude-mpm-skills`**](https://github.com/bobmatnyc/claude-mpm-skills).

### Why `claude-mpm` Required a Heavy Python CLI Wrapper — And How Antigravity Compares

In Claude Code, `claude-mpm` had to grow into a ~250-file Click/FastAPI/Socket.IO Python wrapper around the CLI binary because:
1. Claude Code plugins initialized *after* system prompt assembly and could not inject top-level orchestration rules pre-turn.
2. An upstream model-routing bug ignored subagent frontmatter `model:` fields, requiring Python `PreToolUse` hooks to route model tiers.
3. Subagents were stateless one-shot calls (`~95K`-token cold reload on every lint/test rework), and monitoring required an external Socket.IO + Svelte web server.

**Google Antigravity solves orchestration, stateful reactive subagents, and slash UI natively.** Rather than running a monolithic external Python CLI or socket server, `agy-mpm-kit v3.2.0` leverages native plugin primitives plus lightweight, pure Python standard library lifecycle hooks (**`PreToolUse` Deletion Shield** `hooks.json` -> `scripts/mpm-py` -> `scripts/destructive-cmd-guard.py` and **`Stop` `/swarm` Coordinator Guard** -> `scripts/swarm-stop-guard.py`), git safety helper (`scripts/mpm-git-guard.py`), and deterministic business calculator (`scripts/business_calc.py`):

| Capability | `claude-mpm` (`v6.5+`) | `agy-mpm-kit` on Google Antigravity (`v3.2.0`) |
|---|---|---|
| **Pre-Turn Rule Loading & Progressive Disclosure** | Python CLI wrapper assembling system prompts + `build-agent.py` | Native pre-turn `GEMINI.md` / `.agents/rules/*.md` / Plugin `rules/` with `always_on`, `model_decision`, `glob`, and `manual` triggers + `@[label](path)` includes |
| **Dynamic Subagent Model & Sandbox Routing** | Python `PreToolUse` hook (`model_tier_hook.py`) | Native `invoke_subagent(Model="flash_lite"\|"flash"\|"pro"\|"inherit", Workspace="inherit"\|"branch"\|"share")` |
| **Rework Continuation & Live Subagent UI** | Stateless re-dispatch + external Socket.IO/Svelte monitor | Stateful subagents woken reactively via **`send_message(Recipient=conversationId)`** (zero cold reload!) + native Subagents/Tasks UI |
| **Strategic Planning, Business Suite & Learning Flows** | Custom CLI commands & hook scripts | Native `/plan`, `/grill-me`, `/boost`, `/teamwork`, `/goal`, `/compact`, `/learn` + cross-surface `/kit-bootstrap`, `/kit-brainstorm`, `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, `/kit-architecture`, `/kit-handoff`, `/kit-wiki-sync`, `/kit-orchestration` & `/kit-roles` skills |
| **PreToolUse Deletion Shield & Shell Safety** | External CLI wrapper & prompt checks | Native **`hooks.json` PreToolUse hook** executing stdlib `scripts/destructive-cmd-guard.py` (hard-blocks `git clean`, `git reset --hard`, worktree `git checkout/restore`, catastrophic `rm`, force-push to `main`; forces confirmation for deletes outside `<scratch>/` or `/tmp/`) |
| **Real-World Dirty-Tree & Multi-Repo Safety** | Mandates `ONE FILE PER COMMIT`, auto-commits every phase, and assumes root `.git` | **Upgraded**: Pure stdlib `scripts/mpm-git-guard.py` (`snapshot`, `audit`, `restore`, `secret-scan`), protects dirty user WIP, enforces explicit-path `git add <file>`, and checks `<workspace>/.git` for multi-repo non-git umbrellas |

---

## 4. Thirty-Three Core Innovations Inside `agy-mpm-kit`

### 1. Caveman Table-Driven Prompt Compression & HSDF Messaging
Grounded in empirical MPM benchmarks where converting verbose prose rules (`47 KB` / `~12.7K` tokens) into dense decision tables (`10.8 KB` / `~2.7K` tokens) cut system-prompt tokens by **`-77%`**, reduced total session tokens by **`-47%`**, and **improved QA rubric adherence by `+17%` (`3.75/5 -> 4.40/5`)**. Subagent delegations use **HSDF (Hybrid Structured Delegation Format)** (`tier`, `Effort`, `task`, `scope_allowlist`, `contracts`, `observable`, `return`, `context`), keeping prompts compact while never compressing exact file paths, line numbers, tool names, or stack traces.

### 2. Two-Tier Architecture (Universal Core vs Thin Project Adapter)
Separates **Tier 1 (`agy-mpm-core` Global Plugin)**—which is byte-for-byte identical across Python, TypeScript, Go, Rust, JVM/.NET, Frontend UI, and Kubernetes projects—from **Tier 2 (Thin Per-Repo Project Adapter)** generated by `/kit-bootstrap`. Tier 1 session-start overhead stays at **`~7.5K` tokens** (`~37.4%` of Antigravity's `20,000`-token `defaultRulesBudget`), while `model_decision` rules (`02..04`, `30`) load only short descriptions and stack-specific `glob` rules (`20..28`) consume **`0` tokens** until matching files are active.

### 3. Context-Isolated Adversarial `code-critic`
`agents/code-critic.md` defines a dedicated Checker subagent restricted to `[read_file, run_command, manage_task, send_message]` (omitting `edit_file` and `write_file` for tool-surface hygiene). When invoked, the orchestrator **strips the Maker's narrative rationale and commit prose**, supplying only requirements, contracts, `git diff`, raw test stdout, and the exact runtime observable. `code-critic` applies a strict **`>=80%` confidence filter**, enforces a strictness-upgraded verdict rule (**any `CRITICAL` or `HIGH` defect => mandatory `BLOCK`**), and runs automatic **OWASP + multi-tenant security audits** whenever diffs touch auth/JWT, crypto/secrets, SQL/NoSQL queries, shell execution, file uploads/paths, deserialization, or tenant boundaries.

### 4. 5-Phase Systematic Debugging + 3-Strike Circuit Breaker
Bans guess-and-patch debugging in `02-code-debug-and-critic.md` by enforcing five sequential gates: **1. Reproduce deterministically -> 2. Isolate (`git bisect` / minimal repro) -> 3. Trace Root Cause backward -> 4. Fix Root Cause (banning symptom-masking `try/catch`, arbitrary sleeps, or blind retries) -> 5. Add Deterministic Regression Test**. If **3 attempts** fail on the same bug, test, or subagent loop, `00-core-guardrails.md` trips the **3-Strike Stop Rule**: stop patching in circles, summarize falsified hypotheses, question the architectural assumption, and escalate options to the user.

### 5. Closed-Loop 6-Point `Visible Self-Check` & `3/3` Circuit Breaker
Whenever an agent produces metrics, cloud cost/utilization reports, database count/rate queries, benchmarks, log forensics, **or completes any multi-agent flow** (`teamwork`, `/swarm`, Mode 3), `03-analytical-forensics.md` + `01-orchestration.md` mandate an explicit **`### Visible Self-Check`** footer tagging every item `PASS | N/A — <reason> | ACTION_REQUIRED | BLOCKED` across: (1) Dimensional & Unit Consistency (`s` vs `ms`, `MiB` vs `GiB`, base64 wire expansion `× 4/3`), (2) Time-Series Aggregation Semantics (weighting bursty gauges by runtime rather than summing window means / `avg_over_time`), (3) Denominator & Population Survival (`deleted: false`), (4) Control Cohort Baseline, (5) Artifact Over Abstraction, and (6) Single-Hypothesis Falsification. Clean replies exit immediately (`0` extra turns); open items enter closed-loop **Contour A** (in-place `T0`/`Zero-Fix-On-Audit`) or **Contour B** (parallel fan-out to every participating orchestrator with deferred orchestrator reap), guarded by a global `3/3` circuit breaker (`ask_question`) and deterministic `Stop`-hook enforcement (`stop_guard_checks.py`).

### 6. Test Quality Inspector & 3-Level Contract Pyramid
Combines `00-core-guardrails.md` and `20-domain-tests-and-contracts.md` to eliminate hollow test suites:
- **Silent-Skip & Target-Env Guard**: `"0 tests collected"`, `"N skipped"` on target code, empty stdout, or running outside the repo's real virtual environment/toolchain **fails** verification immediately.
- **Anti-Tautology & Mental Mutation Check**: Bans `assert res is not None` / `toBeDefined()` and requires checking *"if I invert the target `if` branch or shift `<` to `<=`, does at least one test fail?"*
- **Deterministic Async & Clean Prod Boundaries**: Bans fixed wall-clock `sleep()` / `setTimeout()` in favor of bounded condition polling (`waitFor`), bans mocking internal SUT methods, and bans `_for_testing()` methods on production classes.
- **3-Level Contract Pyramid**: Layers (L1) Postcondition & boundary unit tests, (L2) Generator-encoded property-based tests (`hypothesis` / `fast-check`), and (L3) Negative precondition tests.

### 7. Dirty-Tree Git & Non-Git Multi-Repo Umbrella Safety
Built for real developer workspaces with uncommitted WIP and multi-repository parent folders:
- **WIP & Secret Protection**: Bans `git checkout <file>`, `git restore <file>`, `git reset --hard`, `git clean`, and wildcard staging (`git add .`, `git add -A`, `git commit -a`). Enforces explicit-path staging (`git add path/a path/b`), pre/post `git status -s` + `git show --stat HEAD` audits, and guilty-until-verified secret stops (`sk-`, `ghp_`, `AKIA`, `npm_`, `xox`, `AIza`, PEM).
- **`<workspace>/.git` Precondition**: Verifies `<workspace>/.git` exists *before* passing `Workspace="share"` or `"branch"` to `invoke_subagent`. In non-git multi-repo umbrella directories (where `.git` lives inside child `<subrepo>/.git` folders), agents automatically use `Workspace="inherit"` with disjoint sub-repo ownership or explicit `git -C <subrepo> worktree add`—preventing immediate worktree crashes and fake root `.git/info/exclude` files.

### 8. Bounded 5-Section `FIFO` `memories.md` (`<=4 KB`) + Chronological Authority Matrix
`04-memory-knowledge-adr.md` automatically captures persistent user directives (`"remember"`, `"always"`, `"never"`, `"going forward"`) as single-line ISO-dated facts (`- [YYYY-MM-DD] <fact>`) across 5 bounded sections: `CRITICAL` (max `20`, never auto-evicted), `Environment` (`15`), `Decisions` (`20`), `Patterns` (`20`), and `Gotchas` (`15`), using deterministic **FIFO (oldest-first) eviction** within a **`<=4 KB`** cap. Multi-paragraph lessons graduate to `postmortems.md` under a **Chronological Authority Matrix (`00-INDEX.md`)** where newer verified timestamps + live code win on conflict, paired with a **3-Gate Nygard ADR filter** and `/learn` integration.

### 9. Redacted 7-Section Session Handoffs (`LATEST.md`)
`/kit-handoff pause` is advisory and fail-open (never killing in-flight background subagents). It scans and redacts secrets to `<REDACTED:VAR_NAME>` before writing a compact, gitignored 7-section snapshot (`.agents/handoffs/LATEST.md`, `<=10K` tokens). On `/kit-handoff resume`, the agent **mandatory-reconciles `LATEST.md` against live `git status -s` and `git log --oneline -10`** so live repository state always overrides stale handoff prose.

### 10. Clean Architecture, Anti-God-File, DRY, OOP/Design Patterns & Polyglot Packs (`20..28` + `/kit-architecture`)
Prevents AI-generated spaghetti, copy-paste proliferation, and monolithic files while distinguishing **Production Mainline** code (default) from **Throwaway Prototypes / `scratch/`** (`<200–300` LOC single-file allowed, banned from mainline imports):
- **Hard Size & Complexity Caps (`02` + `code-critic`)**: Plans modular splits at **`400` LOC** (hard cap **`600` LOC** per file), **`<=300` LOC** per class (`<=200` LOC UI components), **`<=30/50` LOC** per function, cyclomatic complexity **`<=10`**, and nesting depth **`<=3`** via guard clauses.
- **Search-Before-Create & DRY Consolidation**: Mandates searching existing helpers first, **One Implementation Per Feature** (deleting superseded dead code), and extracting reusable functions/collaborators whenever **`2+` same-domain blocks exceed `>80%` similarity** or **`>=30` LOC** (while guarding against wrong-DRY cross-domain coupling).
- **Problem-First OOP, SOLID & Design Patterns**: Enforces Composition over Inheritance (`depth <=2`), Constructor Dependency Injection, and concrete smell-to-pattern mappings (`3+` repeated `if/else`/`switch` chains -> **Strategy / Handler Registry**, persistence leakage -> **Repository**, external 3rd-party APIs -> **Adapter / Anti-Corruption Layer**, complex assembly -> **Factory / Builder**, cyclic calls -> **Domain Events**, slow upstream cascades -> **Circuit Breaker**).
- **Zero-Idle-Cost Polyglot Best Practices**: Ships `9` `trigger: glob` domain packs (`20..28`: Tests/Contracts, Python, TypeScript/Node.js, K8s/Infra, SQL/MongoDB, Go, Rust, Java/Kotlin/C# `.NET`, and React/Next/Vue/Svelte Frontend UI) plus the progressive-disclosure `/kit-architecture` skill covering **12 language ecosystems** (`+ PHP, Ruby, Elixir/OTP, Swift/Dart, C/C++`), `stack-deep-dives.md` (Python DI/script tree, Rust MSRV + 4-command gate, TS/React/Next watch-mode & CWV, Go `-race`, base habits), and safe `<=200`-LOC chunked God-file refactoring.

### 11. 3-Mode Orchestration (`T0` Inline, `teamwork`/`swarm` Exact Model+Effort Pinning & Live `Promote-on-Review`)
Solves the fundamental limitation of standard `invoke_subagent` (which is restricted to 4 coarse tier aliases and exposes no API-level thinking effort control) by establishing three distinct execution modes across `01-orchestration.md`, `02-code-debug-and-critic.md`, and `agents/code-critic.md`:
- **Mode 1 — Direct Inline (`T0`)**: Zero subagent overhead for `<=3` file reads, quick Q&A, and trivial `<20` LOC single-step edits in the Main Agent.
- **Mode 2 — Exact Model + Effort Multi-Agent Flow (`teamwork` & Native `swarm`)**: Required whenever a project (`GEMINI.md`/`AGENTS.md`) defines exact role profiles, featuring the **Velocity-Optimized 5-Role Matrix** to eliminate multi-agent turn latency:
  * **1. Orchestrator (`Sentinel`, `teamwork_orchestrator`)**: `<fast-workhorse-model> (High)` — prevents coordination and dispatch latency bottlenecks.
  * **2. Researcher & Analyst (`teamwork_explorer`)**: `<frontier-model> (Medium)` — cuts deep exploration latency while retaining frontier analytical depth.
  * **3. Developer & Tester (`teamwork_worker`)**: `<fast-workhorse-model> (High)` — rapid coding and test execution; escalates to `<frontier-model> (High)` on `Promote-on-Review` (2 Stage 3.5 stalls or reviewer `BLOCK`).
  * **4. Reviewers of All Kinds (`code-critic`, `teamwork_reviewer`, `teamwork_challenger`, `teamwork_victory_auditor`)**: `<frontier-model> (High)` — maximum frontier rigor unconditionally for every verification gate.
  * **5. Task Setter / Spec Author (`teamwork_interviewer`)**: `<frontier-model> (Medium)` — structured problem framing without `High` overhead (bypassed via `[skip-interview]` when requirements are concrete).
  * **Built-in `teamwork` Flow (`/teamwork`)**: Enforces the **Prompt-Top Matrix Rule (`🔴`)** by prepending the workspace's Role -> Model + Effort Matrix verbatim at the prompt top (`teamwork` subagents cannot see parent conversation history). Supports **`[skip-interview]`** for rapid execution when specs are concrete (`>=90%`), single-iteration workers with unanchored promotion (`iterN+1` at `+1/+2` tiers on Stage 3.5 stall or reviewer `BLOCK`), and strict `.gitignore` tracking for `.agents/teamwork/`.
  * **`teamwork` Anti-Latency, Visibility & Honest Range ETA Guardrails (`🟡`)**: Routes deterministic 1–3 file fixes **away from `TypeName="teamwork"`** (whose internal `Sentinel -> interviewer -> orchestrator -> ...` graph is runtime-immutable; only `[skip-interview]` is supported) directly to Mode 3 `invoke_subagent` or `/swarm`. Reserves `teamwork` for multi-file campaigns (`>=3` files or cross-module workflows), defaults to `[skip-interview]` when clear, enforces **Milestone Visibility, Child Links (`[Role](conversation://<id>)`) & Event-Driven Range ETA** (`ETA ~X–Y min | elapsed Xm | phase P/T | N active` on launch, phase transitions, rework & status checks — zero 5m timer spam, pairable with the optional local companion panel `agy-mpm-landscape`), applies **Zero-Waste Re-Review Mode** (`DELTA_CHECK` / `SKIP` / `FULL_RESET`), uses **single persistent `mpm-live-watch` (`--checkpoint`, `--after-epoch`, exit codes `10..20` incl. `20: WRITE_REWRITE_LOOP`) + `JUSTIFICATION_CHECK` drift protocol** with a **600s Emergency Dead-Man Switch** strictly inside background orchestrators (`0` `schedule` timers on root Main Agent; Queue Mode users can use **`Send Now`** `Alt+M`, **`Send Immediately`**, **`/btw`**, or Split View `Cmd+D`), and pairs Knowledge-First Boot with Cache-First gates.
  * **Native `swarm` Flow**: Leverages `swarm{action:"models"}` discovery, pins exact model+effort per worker (`swarm{action:"add"}`), performs **live in-place promotion** (`swarm{action:"model"}`), loads `swarm_pane` (`plan.json`), keeps `disable-model-invocation: true` discipline, and **echoes `open_board` verbatim** on its own line on Wave 1 launch, every phase transition, and every status reply (never fabricating `sidecar://` links in `teamwork`).
- **Mode 3 — Coarse `invoke_subagent` Fallback (`flash_lite | flash | pro | inherit`)**: Follows the `T1..T3` pre-dispatch rubric with Maker `1–2` tiers below max and Checker at top tier (`pro` + `High`). Spawns a fresh higher-tier subagent on `Promote-on-Review`.
- **Knowledge-First Subagent Boot (`🔴`)**: Eliminates wasteful cold surveys by requiring parent orchestrators to pass `knowledge_refs:` (`GEMINI.md`, `00-INDEX.md`, `memories.md`, and topic guides) in every prompt/dispatch/brief. Subagents read these in Step 0 before scanning files, skipping blind discovery waves when architectural context already exists.
- **Cache-First Gate (`🟡`)**: When `>=75%` of requested analytics or report data exists in local cached files, agents slice/render cached data directly rather than spawning heavy top-tier subagents to recompute from scratch.

### 12. Reference-Aware `Read-Once` & `Symbol-First` Reading Protocol
Stops context-window pollution, token waste, and turn latency caused by redundant re-reads, unreferenced curiosity browsing, or blind micro-stepping across large files:
- **Mode-Calibrated Read Scope (Zero Foot-Guns)**:
  * **Targeted Coding & Bugfixes**: Directs agents to inspect `scope_allowlist` + target tests + **any real code references** (`imports`, base classes, interfaces, callers/callees, shared types/configs) across files to whatever hop depth is required for call-chain correctness. Bans *only* unreferenced curiosity reads (unrelated sibling implementations, other-environment configs, blanket directory dumps) lacking a code reference or search hit.
  * **General Analysis, DRY & Similarity Audits**: Cross-module `grep -rn` and multi-file pattern reads are **explicitly unrestricted**—agents discover candidates via `00-INDEX.md` + `grep -rn` first, then inspect exact matched regions.
- **4 Universal Anti-Waste Rules (for All Agents)**:
  1. **`Read-Once` (No Duplicate Reads)**: Never re-read an unchanged `(file, line_range)` twice in the same conversation; keep read signatures and contracts in working notes until disk edits invalidate them.
  2. **No Blind 100-Line Stepping**: For cohesive files `<=600–800` lines, fetch the needed scope in **1** `read_file` call (up to tool max `800` lines) rather than stepping `1-100`, `101-200`, `201-350`.
  3. **`Grep-Before-Read` on Large Files (`>400` lines)**: Run `grep -n` first to pinpoint exact symbol/reference line numbers, then fetch **1** targeted block per needed symbol/call-site (including when jumping across `import` references into another large file).
  4. **`read_anchors:` Handoff (`Explorer -> Developer`)**: `Explorer` and `Task Setter` deliverables (`handoff.md`, `DISPATCH.md`) pass exact `path:start-end | symbol | key_refs` anchors in HSDF delegations so Developers start on target lines immediately without cold re-exploration (while remaining fully free to follow newly discovered code references).

### 13. Active Watchdog, Pre-Wave Snapshot & Scope-Escape Kill Switch (v1.8.0)
Protects developer workspaces from rogue subagents, infinite loops, and silent drift across multi-step turns:
- **Pre-Wave Safety Snapshot (`Pre-Mutation Guard`)**: Prefers isolated `Workspace="share"` where `kill` automatically discards worktree copies. In shared `Workspace="inherit"`, captures a pre-wave baseline (`git status -s` + non-destructive `git stash create` commit SHA, or `<scratch>/pre-wave-backup/` copies in non-git umbrellas) *before* spawning modifying subagents.
- **Continuous `mpm-live-watch` & 600s Emergency Fallback**: Eliminates blind 10–20 minute sleeps and redundant 3-minute polling wakeups by pairing the single persistent zero-token OS monitor `mpm-live-watch.py` (`--checkpoint`, `--follow-children`, `--after-epoch`, triggering `~1–2s` `Reactive Wakeup` on exit codes `10..20`, including `12: ERROR_LOOP`, `19: NO_WRITE_TILT`, and `20: WRITE_REWRITE_LOOP`) with the Bidirectional `JUSTIFICATION_CHECK` drift protocol and a single `schedule(DurationSeconds=600, TimerCondition='any')` emergency dead-man switch—running strictly inside background orchestrators with `0` `schedule` timers on the root Main Agent chat to eliminate artificial timer wakeups (see §20 for Antigravity queue behavior and `Send Now` shortcuts).
- **3-Point Liveness & Tilt Audit**: Audited on any `mpm-live-watch` alert, phase change, or 600s emergency watchdog wakeup (never trusting `progress.md` or `lastStepTime` alone): (1) Coma / Error-Loop (inspecting child `transcript.jsonl` tail and process table; `>=3–4m` idle without CPU, repeated identical errors, silent finish code 16, or unresolved tool wait stall code 17 -> instant `kill` + respawn), (2) Early Tilt (`>=10–15` steps without progress, `Read-Once` thrashing, oscillating edits, or test-weakening attempts -> instant `kill` + reslice/promote), and (3) Scope-Escape Kill Switch (any unapproved edit outside `scope_allowlist` or unmandated destructive command triggers instant `kill` and rolls back *only* rogue worker paths from the pre-wave snapshot, keeping user WIP safe).

### 14. Safe Bounded Multi-Core Batch & Test Parallelism (`<=60%` CPU/RAM, v1.9.0 / v2.10.1)
Eliminates single-core bottlenecks on CPU-bound local test suites and long batch scripts (`>15–30s` independent items/sweeps) while keeping `>=40%` host headroom for OS, IDE, and concurrent agents across `20-domain-tests-and-contracts.md` and `21-domain-python.md`:
- **Bounded Runner Parallelism (`<=60%` CPU Cap)**: Computes `cpu_cap = max(1, math.floor((os.cpu_count() or 2) * 0.6))` (e.g., max `8` workers on a 14-core host) and **bans unbounded auto-parallel flags** like `pytest -n auto`. Uses explicit bounded flags: `pytest -n "$(python3 -c 'import math,os; print(max(1, math.floor((os.cpu_count() or 2)*0.6)))')"` (or `-n <N>` with `N <= cpu_cap`, skipping isolated single-process/monkey-patched suites), `vitest`/`jest --maxWorkers=60%`, `cargo test -j <cpu_cap>`, or `go test -p <cpu_cap>` + `t.Parallel()`.
- **Dual CPU + RAM Budget & Swarm Sharing**: Shards independent scenarios via `ProcessPoolExecutor` / native worker pools across `workers = min(cpu_cap, len(batches), ram_cap)` where `ram_cap = max(1, int((free_RAM * 0.6) / per_worker_peak_RAM))` (`<=60%` CPU AND `<=60%` free RAM — preventing OOM on heavy pandas/numpy/data suites). When `K` parallel subagents (`swarm` / Wave 1) run heavy workloads concurrently, divides the host's `60%` budget across them (`per_agent_cap = max(1, cpu_cap // active_heavy_workers)`), never `K * 60%`.
- **4 Safety Invariants (`🔴`)**:
  1. *Disjoint State & Deterministic Merge*: Workers read immutable slices/paths and write only disjoint temp paths or returned objects (never race on shared files, global dicts, or SQLite); results merge in deterministic input order.
  2. *`__main__` Guard & `spawn` Context*: Always guards pool entrypoints with `if __name__ == "__main__":` and uses `multiprocessing.get_context("spawn")` whenever threads, async loops, DB pools, or monkey-patched C-extensions are loaded (never unsafe `fork`).
  3. *Anti-Oversubscription*: Always pins inner linear-algebra/BLAS threads (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`) to prevent CPU thrashing.
  4. *Memory Budget*: Enforces `ram_cap` (`<=60%` free RAM) and passes file paths or lightweight slice indices rather than duplicating full in-memory datasets.

### 15. Native PreToolUse Deletion Shield, `mpm-git-guard` & Zero-Token `mpm-live-watch` (v2.0.0 / v2.4.1)
Multi-layered hardware defense against destructive commands, rogue subagent loops, and uncommitted WIP loss across autonomous multi-agent turns:
- **Built-in `PreToolUse` Deletion Shield (`hooks.json` -> `destructive-cmd-guard.py`)**: Intercepts `run_command` before execution:
  * **Hard `"deny"`**: `git clean` (except pure dry-run `-n`), `git reset --hard/--merge`, worktree `git checkout` (`--`, `.`, `HEAD <path>`), worktree `git restore` (without pure `--staged`), catastrophic `rm` (`/`, `~`, `.`, `..`, `*`), and force-push to `main`/`master`.
  * **Mandatory `"force_ask"`**: Any file deletion (`rm`, `rmdir`, `unlink`, `shred`, `find -delete`, inline Python deletion) unless target paths resolve strictly inside `<artifactDir>/scratch` or system `/tmp` dirs.
  * Shell statement splitting on `;`, `&&`, `||`, `|`, `\n` outside quotes prevents command-chaining bypasses. Propagates to child subagents automatically.
- **`mpm-git-guard.py` Stdlib Helper**:
  * `snapshot`: Archives untracked files (`git ls-files --others`) + modified tracked files into `pre-wave-backup.tar.gz` and records `git stash create` SHA + manifest before risky delegations (supporting 0-commit repos and spaces in paths cleanly).
  * `audit`: Detects tracked deletions (`git diff --diff-filter=D`), missing baseline untracked files, or banned commands in `transcript.jsonl`, exiting `2` on failure.
  * `restore`: Safely restores missing files without clobbering new work (`--only-missing`).
  * `secret-scan`: Pre-commit regex audit blocking API keys, private keys, and bearer tokens.
- **Zero-Token `mpm-live-watch.py` OS Continuous Monitor (`v2.4.1`)**:
  * Runs as a background watcher (`WaitMsBeforeAsync=500`, 0 LLM tokens while clean) continuously across the entire wave (`--max-runtime 0` or uncapped, explicitly killed via `manage_task` once the wave finishes) polling transcript growth and git working tree every `1.5s`.
  * Automatically discovers grandchild subagents dynamically via `--follow-children` from child transcripts.
  * Exits immediately with structured JSON alert across the complete exit code suite `10..20`:
    - `10..15`: deletions detected (`10`), dangerous commands (`11`, with safe intra-command `mktemp -d` cleanup exemption), sliding-window error loops (`12`, tracking `Command exited with code != 0`, `SyntaxError`, `mypy`, `ruff`, `pytest`, `cargo`), read-only tilt thrashing (`13`), idle coma (`14`), scope escapes (`15`).
    - `16: CHILD_FINISHED_SILENT`: catches subagents that completed execution without sending a closing `send_message` (~15s after turn completes).
    - `17: TOOL_WAIT_STALL`: catches subagents stuck on unresolved `tool_call`s (~60s on approval prompts, hung processes, or stdin wait).
    - `18: ORPHANED_CHILD_TASKS`: catches child subagents that reported via `send_message` while own-UUID non-daemon background tasks remain alive, preventing `waiting_for_dependents` hangs (filtering foreign UUIDs and read-only output headers).
    - `19: NO_WRITE_TILT`: catches stalled subagents via hybrid `--no-write-turns 35` OR `--no-write-sec 900` (`480s` w/ `--deliverable` & `>=8` min turns).
    - `20: WRITE_REWRITE_LOOP`: catches repeated full `write_file` overwrites (`>=3` on the same path in 12 turns / 900s) paired with `>=2` failed verifications or oscillating/non-convergent target sizes (never penalizing incremental `edit_file` TDD cycles).
  * Triggers **`~1–2s` `Reactive Wakeup`** in orchestrator, completely eliminating redundant 3-minute polling wakeups while backed by a single `600s` emergency `schedule` dead-man switch in case the OS monitor fails or misses. Both `mpm-live-watch` and the `600s` fallback execute strictly inside background subagent orchestrators (`teamwork_orchestrator` / `Sentinel`), leaving 0 timers on the root Main Agent chat to eliminate artificial timer wakeups (note: while child tasks execute, Antigravity's default Queue Mode queues incoming messages until completion; use **`Send Now`** (`Alt+M`), set **`Send Immediately`** in Settings, ask side questions via **`/btw`**, or open a Split View chat `Cmd+D`).
- **Mandatory `teamwork` Local-Branch Commit Lifecycle (Zero Push)**: Isolate tasks in `teamwork/<slug>` branch or dedicated worktree, enforce audit + secret scan, and commit strictly to local branch without unexpected push.

### 16. Contract-First DISPATCH, Frozen Acceptance Checks & Pre-Dispatch T3 Escalation (v2.1.0)
Eliminates micro-requirement omission, test tampering, and multi-agent churn across delegated engineering turns:
- **Contract-First `DISPATCH` (`file_contracts:`)**: In multi-agent workflows (`teamwork`, `swarm`), `Explorer` or `Task Setter` (`<frontier-model> (Medium)`) compresses multi-file prose specifications into structured `file_contracts:` inside `DISPATCH.md` / HSDF delegations. Each entry specifies explicit `touchpoints` (all sibling branches/callers e.g. both registration and drop/cleanup handlers across modified files), `boundary_specs` (exact HTTP/error codes e.g. `400` vs clamp, `None`/`NaN`/empty input handling), and `schema_keys` (exact JSON keys, CSV/XLSX columns), ensuring lower-tier Makers do not drop requirements buried across multiple long documents.
- **Frozen Stage 3.5 Acceptance Checks (`acceptance_checks:`)**: Orchestrators specify pre-written immutable verification commands and assertions before Maker dispatch (stored read-only or outside worker write scope). Makers are strictly forbidden from weakening, rewriting, or bypassing `acceptance_checks`.
- **Pre-Handoff Anti-Facade Self-Audit**: Before handing off to Checker, Maker executes a 3-point self-audit: (1) `git status -s` parity check ensuring edits match `baseline + scope_allowlist`, (2) anti-facade verification that zero hardcoded mock verdicts/metrics exist in report generators, and (3) verbatim execution of frozen `acceptance_checks`.
- **Pre-Dispatch `T3` Escalation**: When `Explorer` or `Task Setter` identifies `async locks / RwLock / shutdown coordination`, `auth/crypto/tenant boundaries`, or multi-table schema migrations, initial workers are dispatched directly on `<frontier-model> (High)`, skipping wasteful `Iter1 -> BLOCK -> Iter2` churn on `<fast-workhorse-model>`.
- **Shared Multi-Agent Scratch Path**: Shared multi-agent scratch deliverables and intermediate test outputs reside under `<appDataDir>/scratch/<slug>/` (rather than parent conversation directories), preventing child write-permission traps and shell-redirect workarounds.
- **Code Critic Enforcement**: `code-critic` strictly maps self-weakened acceptance tests, hardcoded facade metrics, missed sibling touchpoints in modified files, and linter/typecheck failures to mandatory `HIGH`/`CRITICAL` `BLOCK` verdicts.

### 17. Pre-Dispatch T1 Trivial Opt-In Downgrade & Hard Veto Gate (v2.2.0)
Maximizes execution velocity and token savings on purely non-functional changes while enforcing absolute verification safeguards:
- **Strict All-4 Trivial Opt-In Gate**: Downgrading `teamwork_worker` to `<fast-workhorse-model> (Low)` (`flash_lite Low` fallback) and Reviewers to `<frontier-model> (Low)` is permitted **only** when all 4 conditions hold simultaneously:
  1. *Scope*: Pure non-executable documentation, comments, copy, translations, or static version/metadata bumps (`<= 3–5` files; `<20` LOC single-file edits go directly to `T0` inline).
  2. *Zero Logic*: ZERO runtime logic, API endpoints, serialization/parsers, SQL/queries, or concurrency/state changes.
  3. *Zero Hard Vetoes*: ZERO touchpoints across critical infrastructure, security, or data assets.
  4. *Deterministic Verification*: Verified via automated deterministic `acceptance_checks` (`json.load`, `wc -c`, `grep`, markdown lint).
- **Absolute Hard Vetoes (NEVER Downgrade Worker or Reviewer)**: Any touchpoint in K8s/Docker/Terraform/CI-CD manifests, `auth`/JWT/RBAC/crypto, `.env`/secrets, `hooks.json`/guard scripts, DB/ClickHouse schemas/migrations, or trading/financial risk parameters unconditionally forces `<frontier-model> (High)`.
- **Reviewer Auto-Escalation**: Any Reviewer dispatched at lowered effort (`<frontier-model> (Low)`) that discovers ANY runtime logic, API, or Hard Veto change in `git diff` MUST reject the submission, emit **`VERDICT: BLOCK`**, and set **`Rework Routing: PROMOTE_REVIEWER -> <frontier-model> (High)`** (alongside `PROMOTE_MAKER` if worker was also downgraded).

### 18. Main Agent & Orchestrator Zero-Fix-On-Audit Rule (v2.4.2)
Enforces strict verification boundaries and eliminates compile/test error loops caused by coordinators bypassing the delegated subagent lifecycle:
- **Zero-Fix-On-Audit (`🔴`)**: Once a task enters delegation (`Maker -> Checker` via `invoke_subagent`, `teamwork`, or `swarm`), **NEITHER the Main Agent NOR an Orchestrator/Coordinator may directly edit source code, tests, or configuration to fix Checker `BLOCK` or `WARN` findings**.
- **No `T0` Bypass**: The `T0` Inline (`<20` LOC) rule NEVER applies to audit rework—even if findings appear to be small typos, single-line assertion adjustments, or isolated import fixes—unless the user explicitly commands the Main Agent in-turn to patch directly.
- **Mandatory `Rework Routing` Execution**: Always execute Checker's designated rework routing:
  1. `WARM_FIX`: Route ONLY to the existing Maker via `send_message(Recipient=conversationId)` in 1 turn (typos, narrow syntax, missing imports).
  2. `PROMOTE_MAKER`: Spawn a fresh promoted Maker (`+1/+2` tiers: e.g. `<fast-workhorse-model>` -> `<frontier-model>`) with an unanchored handoff (stripped failed narrative). Never downgrade to `WARM_FIX` or self-patch.
  3. `PROMOTE_REVIEWER`: Escalate Reviewer to `<frontier-model> (High)` upon discovering logic diffs or Hard Veto touchpoints.
- **Mandatory Round-Trip Re-Audit**: After every rework cycle, re-dispatch the Checker until reaching an explicit `VERDICT: APPROVE` (or non-blocking cosmetic `WARN`) before reporting completion to the user.

### 19. Post-Task Hierarchical Wiki Sync (`kit-wiki-sync`, 3-Agent Background Flow) (v2.5.0)
Eliminates architectural amnesia and documentation drift by automating knowledge base updates after code changes:
- **Non-Blocking Trigger (`run_workflow`)**: Dispatched automatically as a non-blocking background workflow (`WaitMsBeforeAsync=0`) at the end of every task reaching `APPROVE` / `PASS` in repositories with `.agents/knowledge/` (or manually via `/kit-wiki-sync`).
- **3-Agent Isolated Pipeline**:
  1. *Wiki Analyst (`pro`, high effort)*: Analyzes completed task summary, code diffs, and master index (`00-INDEX.md`) to generate an exact `edit_plan` (or `{needs_update: false}` for no-op internal refactors) without false-negative misses.
  2. *Wiki Editor (`flash`, medium effort; auto-promotes to `pro` on retry)*: Updates hierarchical docs (`.agents/knowledge/*`, `GEMINI.md`, `00-INDEX.md`, `memories.md`) adhering strictly to rule `04` FIFO caps (`<=4 KB`) and date stamps.
  3. *Wiki Reviewer (`pro`, high effort, adversarial context-isolation)*: Verifies applied doc diffs against actual codebase reality and rule `04` invariants. On `BLOCK`, restarts Wiki Editor with structured findings for up to 3 rework rounds.
- **Doc-Only Boundary & Anti-Loop Guard (`🔴`)**: Wiki sync agents strictly edit markdown documentation only (never application code, tests, or git commits), and never re-trigger wiki sync upon receiving a workflow completion notification.

### 20. Honest Queue Behavior & `Send Now` Guidance (v2.5.1)
Eliminates confusion around conversation concurrency and subagent turn lifecycles in Google Antigravity:
- **Runtime Turn Lifecycles & Queue Mode**: Removing `schedule(...)` timers and background watchers from the root Main Agent successfully prevents idle timer wakeups. However, the Antigravity runtime keeps a conversation turn active while any child `invoke_subagent`, `teamwork` pipeline, or non-daemon task executes. By default, Antigravity operates in **Queue Mode**, queuing follow-up user inputs until all child subagents finish.
- **Practical User Tips & Workarounds**:
  * **`Send Now` (`Alt+M`)**: Click **`Send Now`** (or press `Alt+M`) directly on any queued message bubble to interrupt or inject the message into the active turn immediately.
  * **`Send Immediately` Setting**: In `Settings > Conversations > Queued Messages`, switch the default handling from queued to **`Send Immediately`** so user inputs are processed concurrently without waiting.
  * **Side Questions (`/btw <question>`)**: Use the built-in **`/btw`** command to ask ephemeral side questions or query documentation without interrupting or stalling the running subagent workflow.
  * **Split View (`Cmd+D` / `Cmd+Shift+D`)**: Open an independent parallel chat session in a side panel to continue interactive work while long-running background tasks or `teamwork` campaigns run to completion.
  * **Antigravity App Version Requirement**: Upgrading the Antigravity Desktop App to **`>= v2.36.0`** (from `v2.34.0`) fixes known `Send Now` draft/focus bugs and improves queued message responsiveness.

### 21. Subagent Background Task Drain, Post-Acceptance Reap & Exit Code 18 (`ORPHANED_CHILD_TASKS`) + Shell-Heredoc Write Shield (v2.6.0)
Eliminates orphaned subagent processes, parent queue locks, and unauthorized heredoc file mutations:
- **Background Task Drain (`🔴`)**: Before sending the final `send_message` report or handing off to Checker, Maker subagents **MUST** call `manage_task(Action="list")` and `kill` every leftover non-daemon background task (timed-out test runners, dev servers, hung commands). This guarantees the subagent transitions cleanly to completed status instead of remaining stuck in `state: "waiting_for_dependents"` blocking the parent agent.
- **Post-Acceptance Subagent Reap (`🔴`)**:
  * On child `send_message` / `manage_subagents(Action="list")`: if any reported child subagent remains in `waiting_for_dependents`, the parent agent or orchestrator immediately warns and invokes `manage_subagents(Action="kill")` to terminate it and reap hung OS processes.
  * After final `APPROVE` (once `WARM_FIX` is no longer needed), parent agents call `manage_subagents(Action="list")` and `kill`/`kill_all` finished workers so idle or stalled subagents do not hold parent conversation turn or queue locks.
- **Continuous OS Monitor Exit Code `18` (`ORPHANED_CHILD_TASKS`)**: `mpm-live-watch.py` monitors child tasks and emits exit code `18` if a child subagent sends its closing report while non-daemon background tasks remain alive, prompting immediate reactive cleanup.
- **Shell-Heredoc Write Shield (`shell_heredoc_write`)**: The `PreToolUse` hook intercepts bash commands attempting to write or overwrite repository files via shell heredocs (`cat << 'EOF' > ...`) outside `/tmp/` and scratch directories, returning a `force_ask` decision so files are written cleanly and safely via Antigravity's native `write_file` and `edit_file` tools.

### 22. Investigation / Multi-Question Complexity Triage & `T0` Escalation Circuit-Breaker (v2.6.1)
Prevents the Main Agent from misclassifying deep, multi-question analytical or forensic investigations as simple "Q&A":
- **Pre-Execution Complexity Triage Gate (`🔴`)**: Before executing tools, the agent performs a 1-step triage. `T0 Inline` is strictly restricted to simple factual Q&A answerable from repository knowledge base (`00-INDEX.md`, `memories.md`) or 1 wave of `<=3` quick file reads without running compute/stat scripts, live cluster/DB probes, or tracing large modules (`>400` LOC).
- **Multi-Track & Forensics Routing**: Requests with `>=2` independent analytical questions, statistical filter validation, live cluster/DB queries (`kubectl exec`, SQL/MongoDB aggregations), or audits of suspicious signal/breakout behavior across large modules (`>400` LOC) route immediately to **Mode 2 (`teamwork` / native `swarm`)** rather than inline Main Agent execution.
- **Immediate `T0` Circuit-Breaker (`🔴`)**: If a task initiated under `T0` cannot complete in 1 wave of `<=3` quick reads and requires running compute/stat scripts, live cluster/DB probes, or `>1` round of tracing in files `>400` LOC, the Main Agent **aborts inline execution immediately** and delegates to `teamwork` or `swarm` with an adversarial Verifier/Checker.
- **Mandatory Adversarial Verification (`Verifier / Critic`)**: Analytical findings are never returned to the user without an independent adversarial verification step on `<frontier-model> (High)` to challenge statistical methodology, falsify optimistic conclusions, and audit raw script/probe artifacts directly (`Artifact Over Abstraction`).

### 23. Mode 3 Silent Watchdog, Delegated Deploy/Verify Runner, Exit Code 19 (`NO_WRITE_TILT`) & Strict Code-Critic Zero-Repo-Write Boundary (v2.6.2)
Addresses silent subagent hangs, Main Agent turn stalls during heavy infrastructure deployments, and working-tree contamination during adversarial audits:
- **Mode 3 Silent Watchdog**: When dispatching a Maker subagent directly via Mode 3 `invoke_subagent`, the Root Main Agent launches a silent, zero-token `mpm-live-watch.py` background process (`WaitMsBeforeAsync=500`, `--parent-transcript <self.jsonl> --follow-children`, codes `10..19`). It leaves 0 `schedule` timers on the root chat, waking the parent reactively only on subagent crashes, comas, or tilt, and is killed cleanly via `manage_task(kill)` immediately upon normal child completion.
- **Delegated Deploy/Verify Runner (`🔴`)**: Heavy post-`APPROVE` operations (`build / Cloud Build / docker build / kubectl rollout / multi-route live verify` exceeding `>30–60s`) must never run inline in the Main Agent for 30 minutes. Instead, the Main Agent delegates these long-running execution and verification suites to a dedicated `Deploy/Verify Runner` subagent (or within `teamwork`), preserving interactive chat responsiveness.
- **Continuous OS Monitor Exit Code `19` (`NO_WRITE_TILT`)**: `mpm-live-watch.py` tracks tool calls and emits exit code `19` if a Maker subagent accumulates `>=35` tool turns without performing any write or edit actions, triggering an immediate reactive wakeup to abort or reslice the runaway subagent before budget exhaustion.
- **Strict Code-Critic Zero-Repo-Write Boundary (`🔴`)**: Strengthens the adversarial `code-critic` boundary: the reviewer is strictly forbidden from creating, redirecting (`git show ... > file.rs`, `>` / `tee`), or writing temporary files in the repository working tree via `run_command`. Diffs must be reviewed via `git diff` in stdout or `read_file`, with `/tmp/` permitted only when an external artifact is strictly unavoidable.

### 24. Lightweight Production Incident Troubleshooting Pipeline (Collector -> Validator/Analyst -> Strong Reviewer) (v2.7.0)
Eliminates heavy, wasteful multi-track exploratory sweeps and uncoordinated subagent trees during live production incidents:
- **The Anti-Pattern Prevented**: When investigating a production anomaly (e.g. connected monitoring shows missing telemetry or single-item anomalies), dispatching heavy parallel exploration tracks where an end-to-end code auditor sweeps 50+ files across multiple services AND spawns its own helper workers *before* live cluster/DB facts are collected wastes 55+ minutes and 270+ tool turns on speculative hypotheses.
- **Lightweight 3-Stage Sequential Pipeline (`03` §5)**:
  1. **Orchestrator Triage**: Dynamically pins `Data Collector` model and effort (`<fast-workhorse-model> (Low/Medium)` for focused 1–2 source checks; `<fast-workhorse-model> (High)` for complex, multi-service, or encrypted production environments) and defines target scratch deliverable `<appDataDir>/scratch/<slug>/evidence.md`.
  2. **Stage 1 — `Data Collector` (Facts-Only, Read-Only)**: Gathers live, raw operational facts (cluster pods, versions, container logs, DB records, config/telemetry) strictly into `evidence.md`. The collector is strictly forbidden from broad cross-service codebase sweeps (limited to 1–2 schema/endpoint lookups only if missing from knowledge references) and cannot spawn sub-workers.
  3. **Stage 2 — `Data Validator & Root-Cause Analyst` (`<frontier-model> (Medium)`)**:
     * **Gate A (Completeness & Accuracy)**: Validates that `evidence.md` contains all required dimensions, filters, and target collections. If incomplete or inconsistent, returns a concrete `missing_queries` list to the Orchestrator for re-collection (capped at max 2 re-collection rounds; workers never spawn uncoordinated grandchildren).
     * **Gate B (Root Cause & Remediation)**: Once live evidence passes validation, performs targeted (`Grep-Before-Read`) code lookups strictly around concrete leads identified in `evidence.md` (banning blind 50-file sweeps) to determine root cause and outline concrete remediation options.
  4. **Stage 3 — `Strong Reviewer / Verifier` (`<frontier-model> (High)`, Context-Isolated)**: Receives only the initial prompt, raw `evidence.md`, targeted code lines cited, and the Analyst's root cause and remediation options (stripping speculative intermediate drafts). Verifies evidence accuracy, missed operational factors, and production invariants, returning `APPROVE` or `BLOCK` (`WARM_FIX` / re-collect). Code modifications occur only afterwards via the standard `Maker -> Code Critic` workflow once remediation is approved.

### 25. Sensitive-Task Frontier Lock (`S1`/`S2`), `kit-orchestration` (Tracks 4–6), Wiki Analyst `pro` & Swarm UI `open_board` Echo (v2.8.0)
Closes high-blast-radius model downgrade loopholes, rule-size pressure, and Swarm UI board visibility gaps without bloating `always_on` context:
- **Unified Sensitive-Domain `frontier High` Lock (`S1`) & One-Way Floor Escalator (`S2`) (`02` §4)**: Unconditionally locks **Maker + Reviewer to `<frontier-model> (High)` (`pro High`)** across 6 sensitive domains: (1) Concurrency/Lifecycle/Locks, (2) Security/Auth/Crypto/Tenant Boundaries, (3) Financial/Trading/Execution/Risk Math & Batch==Streaming/Lookahead, (4) Data/Storage DDL & non-ephemeral Backfills + Stateful Infra, (5) Outbound Irreversible External Side-Effects, and (6) Meta-Safety/Guards/Hooks. `S2` acts strictly as a **one-way upward floor escalator** — sensitive path/symbol hits force `<frontier-model> (High)`, while zero hits **NEVER** authorize downgrading domain/API/DB handlers to `T1` (since missing controls leave zero keyword matches).
- **On-Demand `kit-orchestration` Playbooks (`Tracks 4–6`, Exempt from 24 KB Rule Limit)**: Externalizes heavy operational runbooks out of `rules/01-orchestration.md` (`23.8 KB -> 13.2 KB`, freeing `~2,650` startup tokens per turn):
  * **Track 4 (`Deployment & Infra Rollout`)**: `Pre-Flight Checker` (`frontier High`) -> `Prod Confirmation Gate` -> `Deploy Runner` (`workhorse High`, executing ONLY approved commands in `rollout_plan.md` and **halting + escalating to `frontier High` on any failure** with zero improvised recovery) -> `Post-Deploy Verifier` (`frontier High`).
  * **Track 5 (`Data, Schema & Stateful Migration`)**: Runs ALL stages (`Impact & Invariant Analyst`, `Migration Maker + Dry-Run`, `DBA / Parity Critic`) at **`<frontier-model> (High)`** (zero `workhorse` backfill loophole), capturing a pre-mutation backup/row-count baseline and requiring Prod confirmation.
  * **Track 6 (`Deep Cross-Repo / Transcript Forensics`)**: `Index Surveyor` (`workhorse High`, ONLY `rg`/`grep`/`find`/metadata scripts — zero full multi-MB reads) emits redacted `search_targets.json` with line/byte excerpt caps -> parallel `Partitioned Analysts` (`frontier Medium`) -> `Synthesizer & Verifier` (`frontier High`). Paired with bounded queries (`LIMIT`/time windows) and secret/PII scrubbing inside `03` §5 Stage 1 `Data Collector`.
- **Engine Routing & Swarm UI `open_board` Echo (`references/swarm-and-teamwork.md`)**: Routes deterministic 1–3 file fixes **away from `TypeName="teamwork"`** (whose internal graph is runtime-immutable) to Mode 3 `invoke_subagent` or `/swarm`, enforces `disable-model-invocation: true`, loads `swarm_pane` (`plan.json`), and mandates echoing non-empty `open_board` verbatim on its own line on Wave 1 launch, every phase transition, and every status reply (never fabricating `sidecar://` links in `teamwork`).
- **`Wiki Analyst` Upgrade (`flash` -> `pro`)**: Upgrades Phase 1 `Wiki Analyst` in `scripts/wiki_sync_workflow.py` to `model="pro"` so complex refactors never suffer false-negative `NO_OP` skips.

### 26. Role Pre-Tuning Library (`/kit-roles`), Tool-Masked Agents & Deep Domain/PM/QA Packs (v2.9.0)
Eliminates generic subagent cold-start drift across all 3 engines while bringing deep language, PM/spec, security, and behavioral UX patterns on-demand without touching the `24 KB` rule budget:
- **Two-Layer Engine-Aware Role Pre-Tuning (`/kit-roles`)**:
  * **Layer 1 — 15 Portable Role Presets (`skills/kit-roles/references/*.md`)**: Because `teamwork` and native `/swarm` do not accept `TypeName`, `agents/*.md`, or `define_subagent`, orchestrators inject a compact `role_preset:` Boot Contract (`Role Archetype & Tier`, `Mandatory First-Step Read Anchors`, `Allowed/Forbidden Boundaries`, `Heuristics Checklist`, `Quality Bar`, `Output Schema`) across **ALL 3 engines** (`DISPATCH.md`, `swarm{add}` `brief`, and `invoke_subagent` prompts).
  * **Layer 2 — Hard Tool-Masked Built-Ins & `define_subagent` Recipes**: Ships **3 additional read-only tool-masked agents** alongside `code-critic.md` — [`agents/incident-verifier.md`](agents/incident-verifier.md) (`3.8 KB`, Stage 3/Track 6 Verifier), [`agents/security-auditor.md`](agents/security-auditor.md) (`3.8 KB`, OWASP/STRIDE/tenant/supply-chain Checker), and [`agents/business-critic.md`](agents/business-critic.md) (`7.0 KB`, adversarial 5-gate business/finance Checker), each locked to `[read_file, run_command, manage_task, send_message]` with zero `edit_file`/`write_file` and strict zero-repo-write boundaries — plus `define_subagent(..., EnableSubagentTools=false)` recipes for `incident-collector`, `index-surveyor`, `deploy-runner`, and `spec-architect`.
- **15 Calibrated Role Presets**: `spec-architect`, `code-researcher`, `incident-collector`, `incident-verifier`, `infra-deployer`, `deploy-verifier`, `dba-parity-critic`, `security-auditor`, `qa-user-tester`, `#10` `public-surface-sync` (`v2.11.0`, §28), `#11` `market-researcher`, `#12` `finance-modeler`, `#13` `business-critic` (`v3.1.0`, §32), plus `#14` `gtm-growth-strategist` and `#15` `client-success-lead` (`v3.2.0`, §33).
- **Deep Engineering Stack Packs (`skills/kit-architecture/references/stack-deep-dives.md`)**: Distills universal base habits (`git log --oneline -5`, Search-Before-Implement report, Enum/constants over magic strings, fail-fast entry checks, preserving `02` §1.3 `400/600` LOC module caps), Python (`DI/SOA` vs `<200`-LOC script tree, `asyncio` timeouts, Pydantic v2), Rust (MSRV governed by most-constrained transitive dep, `tokio`, 4-command bar `cargo check && cargo clippy --all-targets -- -D warnings && cargo test && cargo fmt --check`), TypeScript/React/Next (zero `any`, Zod/TypeBox/Valibot validation, watch-mode guard, hooks/CWV targets), Go (1–3 method consumer interfaces, `context.Context`, `go test -race`), and safe `<=200`-LOC chunked refactoring (`git` pre-checkpoint + `Added/Removed/Net` LOC delta).

### 27. Persistent Session Watchdog, `WRITE_REWRITE_LOOP` (`exit 20`), Safe `mktemp -d` Cleanup & Bidirectional Drift Protocol (v2.10.0 / v2.11.1 / v2.12.1)
Closes real-world multi-agent loop and false-positive gaps uncovered by transcript forensics across `mpm-live-watch.py`, `watch_helpers.py`, `shell_guard.py`, `shell_tokens.py`, `tmpdir_guard.py`, `mktemp_guard.py`, and `guard_common.py`:
- **DRY Shell & Safe Intra-Command `mktemp -d` Cleanup (`shell_guard.py` + `shell_tokens.py` + `tmpdir_guard.py` + `mktemp_guard.py` + `guard_common.py`)**: Shares shell statement parsing and command evaluation across both the `PreToolUse` hook and `mpm-live-watch.py`, eliminating false `exit 11` alerts on `rg -n "mktemp|rm "` arguments and permitting safe intra-command `tmp_d=$(mktemp -d) && ... && rm -rf "$tmp_d"` cleanups strictly when `VAR` is not reassigned, avoids `-p <repo>`/`TMPDIR=<repo>`, has zero `..` traversal, and uses no `${VAR:-/}` defaults (while preserving `rm -rf $TMPDIR/* -> force_ask`). Hardened in `v2.11.1` (`${TMPDIR:-/tmp}` resolution + heredoc quote parity) and `v2.12.1` (non-persistent inline `VAR="$VAR"` self-assignment preservation + literal system temp subdir tracking while blocking temp-root deletions).
- **JSON-Quoted Arg Decoding (`_decode_arg`) & Accurate `exit 18` (`ORPHANED_CHILD_TASKS`)**: Decodes serialized JSON tool args before matching `manage_task`, `manage_subagents`, `Path`, and `CommandLine`, drops brittle FIFO queues in favor of own-conversation UUID ownership checks and line-start unquoted header filtering (`Ignoring Showing lines / Partial read / Command output`), and handles out-of-order parallel task completions cleanly.
- **`EXIT_WRITE_REWRITE_LOOP = 20` & Sliding-Window `ERROR_LOOP` (`exit 12`)**: Detects `>=3` full `write_file` overwrites hitting the same path within `12` tool turns / `900s` paired with `>=2` failed post-write verifications or oscillating/non-convergent sizes (measuring LOC via untruncated `Content`, `transcript_full.jsonl`, disk files, `wc -l` stdout, or `<truncated N bytes>` — never counting `\n` on truncated log previews, and never penalizing incremental `edit_file` TDD cycles). Upgrades `exit 12` to a 10-turn tool-result sliding window classifying `Command exited with code [1-9]` (`SyntaxError`, `mypy:<file>`, `ruff:<code>`, `pytest:fail`, `cargo:err`, `edit_mismatch`, `exit:<code>`) while skipping `PLANNER_RESPONSE`/`update_focus OK` and benign `grep`/`rg` exit `1`.
- **Hybrid `NO_WRITE_TILT` (`exit 19`), `--deliverable`, `--checkpoint` & Child Retirement**: Combines turn count (`35`) with wall-clock time (`--no-write-sec 900`, or `480s` when `--deliverable <path>` is passed with `>=8` min turns — holding Collectors/Analysts accountable instead of `--read-tilt 999`). Persists per-child byte offsets, `last_extend_epoch`, `extension_count`, and retired `manage_subagents(kill)` child IDs across `--checkpoint` restarts (`--after-epoch` prevents pre-extend replay and rediscovers `>60s` active children).
- **Bidirectional Drift Verification Protocol (`JUSTIFICATION_CHECK`) & Persistent Watchdog**: Routes hard alerts (`10, 11, 14..18`) to immediate `kill` + restore, and soft drift/loops (`12, 13, 19, 20`) to a 1-turn `send_message` `JUSTIFICATION_CHECK` (`<=5` lines, 0 tool calls) -> either **1x `EXTEND`** (re-arming with `--checkpoint` + `--after-epoch`) or `kill` + unanchored `PROMOTE_MAKER`. Launches **one** session-wide `--parent-transcript --follow-children --checkpoint` watchdog and verifies `manage_task(list)` before sleeping on Mode 3 / `PROMOTE_MAKER` turns (hardened in `v4.0.0` with AST inline-Python checks and `--max-errors 3` noise reduction; currently backed by **`232+` passing Python unit tests** across `tests/`).

### 28. Conditional `Post-APPROVE Public Surface Sync` & Zero-Waste Skip Gate (v2.11.0)
Prevents public API specs and user-facing product documentation from drifting behind shipped code while burning **`0` extra tokens** when a repository has no public surface or a diff is purely internal:
- **Exact Execution Timing (`01` §4, `🔴`)**: Runs **synchronously ONLY AFTER final `code-critic` returns `APPROVE`** on core code changes (`Track 1`, `teamwork`, `/swarm`, Mode 3, `Track 5` public schema changes) — **before** `teamwork` local commit / final handoff and **before** async `/kit-wiki-sync`. Updating public docs before Critic passes risks doing the work twice; running synchronously after `APPROVE` ensures shipped product deliverables (`help`, onboarding, `i18n/`, OpenAPI/Swagger, `proto/`/gateway docs, CLI `--help`) pass `code-critic` alongside the release (distinct from `/kit-wiki-sync`, which updates `.agents/knowledge/` asynchronously).
- **Two-Level Zero-Waste Skip Gate (`0` Tokens When N/A)**:
  * **Level A (Project Declaration)**: Reads `external_surfaces:` from root `GEMINI.md` / `00-INDEX.md` (auto-detected and declared by `/kit-bootstrap` during `--full`/`--lite`/`--migrate`). If `external_surfaces: none`, **skips immediately (`0` tool calls, `0` subagents)**; if absent in a legacy repo, allows at most 1 path-only check (`openapi`/`swagger`/`docs/`/`help`/`onboarding`, zero LLM doc reads) and skips if absent.
  * **Level B (Diff Impact Gate)**: Even when `external_surfaces:` declares `api:` and/or `user_docs:`, inspects the accepted `git diff` after `code-critic APPROVE`. If purely internal (refactor, perf, K8s/CI, internal helper/test fix with zero changed external routes/payloads/schemas/CLI flags or user-visible UI workflows/metrics/shortcuts/help triggers), logs `Public Surface Sync: SKIP (internal diff)` and spawns **0** subagents.
- **Role Preset #10 (`public-surface-sync.md`) & Staged `code-critic` Gate**: Dispatches with `role_preset: "skills/kit-roles/references/public-surface-sync.md"` (`<fast-workhorse-model> (High)` / `flash High`, escalating to `<frontier-model> (High)` on `S1` public auth/contract API changes), deduplicates surfaces already updated in Wave 1, enforces parity across remaining `external_surfaces:`, **never mutates already-approved core logic**, and passes mini `code-critic APPROVE` (`Zero-Fix-On-Audit` applies; base-code `code-critic` never blocks on un-updated downstream help/API docs when `Post-APPROVE Public Surface Sync` is staged next).

### 29. Deterministic `/swarm` Coordinator `Stop` Hook, Tool-First `open_board` Sequencing, Context Rotation & Proactive Reaping (`v2.12.0 – v2.12.2`)
Eliminates silent `/swarm` coordinator hangs caused by dropped `swarm(add)`/`swarm_wait` calls during post-compaction or long-context turns while keeping `0` token overhead on clean turns:
- **Deterministic `/swarm` & Self-Check `Stop` Guard (`hooks.json` -> `scripts/swarm-stop-guard.py` + `scripts/stop_guard_checks.py`)**: Fires on `terminationReason == "NO_TOOL_CALL"` when `fullyIdle == true` and `continuationActive == false`. Resolves `.system_generated/swarm/{swarm,members}.json` and isolates the latest merged logical turn from `transcript_full.jsonl` (falling back to `transcriptPath`), scoping `/swarm` stall checks strictly to the coordinator (`swarm_id == conversationId` or matching `coordinator` member — never firing inside worker conversations), enforcing closing disposition/delegation/escalation whenever `Visible Self-Check` leaves `ACTION_REQUIRED`/`BLOCKED` items (`max_retries=1`), catching non-`/swarm` `dangling_question` promises, and failing open on clean turns, Q&A, summaries, or malformed JSON.
- **Zero-False-Positive Q&A & Summary Exemptions**: Strips fenced/inline code blocks, markdown links (`[...](...)`), and `sidecar://`/`http(s)://`/`file://` URLs before scanning for `?` (so `open_board`'s `?auto_open=false` never masks real stalls) and recognizes explicit RU/EN clarification phrases (`Подскажите`, `Уточните`, `Выберите`, `Подтвердите`, `Please confirm`, `Which option`, `Should I proceed`, `Let me know`) even when ending with `!`, while always allowing clean final `open_board` summaries and async workflow acknowledgments.
- **Worker-State Branching & Precedence (`last_launch_pos > last_done_pos`)**:
  * **Branch A (`0` working non-monitor/non-narrator workers)**: Returns `{"decision": "continue", "reason": ...}` when `0` delegation/wait tools ran and stripped text contains an active launch/handoff phrase appearing after any retrospective completion marker (`last_launch_pos > last_done_pos`).
  * **Branch B (`>0` working workers)**: Returns `{"decision": "continue", "reason": ...}` when `read_board` ran without `swarm_wait`/delegation tools and stripped text expresses ongoing execution (`переходим к ...`, `ждём завершения ...`, `moving to next wave`, `waiting on ...`), instructing the coordinator to arm `swarm_wait`.
- **Rule Hardening (`01-orchestration.md` + `kit-orchestration`)**: Enforces **Tool-First `open_board` Sequencing** (`swarm(add)`/`swarm(model)`/`post_message` + `swarm_wait` in a silent tool step BEFORE launch prose + `open_board`), documents native `swarm_monitor` as active-wave defense-in-depth (noting its `~15m` dormancy window), and sets a `🟡` `/swarm` rotation & escalation threshold (`>150K` context tokens, `~250–300` steps, or post-compaction -> `/kit-handoff pause` + fresh chat or `/compact` + `<frontier-model> (High)` coordinator).
- **Proactive Per-Wave Subagent Reaping & Nested `teamwork` Visibility (`v2.12.2`)**: Prevents Antigravity's `~20`-entry `<CONTEXT_SUMMARY>`/UI Subagents panel truncation and `waiting_for_dependents` `Sentinel` opacity by reaping finished non-rework subagents via `manage_subagents(kill)` immediately after each wave/gate (and before `PROMOTE_MAKER`, plus sweeping stale `idle`/`unspecified` records at `>= 10–15` entries), keeping ONLY active `running` workers or `WARM_FIX`-paused makers and **never** killing an active `teamwork` `Sentinel` with live grandchildren. Requires `Sentinel`/`teamwork_orchestrator` to surface direct `[Role](conversation://<child-id>)` links to executing leaf workers/`code-critic`, directs status queries during `Sentinel` `waiting_for_dependents` silence to inspect descendant transcripts for `[Leaf Role](conversation://<id>)` + latest step timestamp, and recommends `/swarm` (`open_board`) when live multi-worker UI visibility matters.

### 30. Deep Initial KB Onboarding & Mandatory Two-Round Verification (`/kit-bootstrap --deep-kb` & `/kit-wiki-sync --init`) (`v2.13.0 – v2.14.0`)
Solves cold-start onboarding for large existing codebases with zero prior AI docs or memory by replacing ad-hoc single-pass summaries with a structured multi-agent pipeline, an **Adaptive Domain-Owner Gate**, **Two-Round Fact + Blind Cold-Start Verification**, and **Post-`APPROVE` Human Deliverables**:
- **Phase 0–2 — Survey & Bounded Slice Analysis**:
  1. *Phase 0 (Adapter & Git Topology)*: Scaffolds `--full`/`--migrate` if missing and locks `.git` topology (`mpm-git-guard snapshot` or `Workspace="share"` vs `"inherit"` on multi-repo umbrellas).
  2. *Phase 1 (`Index Surveyor`, `flash High`)*: Performs bounded `rg`/manifest discovery (zero multi-MB reads) and emits a redacted `kb_map.json` partitioning the repo into `3–8` disjoint subsystem slices.
  3. *Phase 2 (Parallel `Code Researchers`, `<=60%` CPU/RAM)*: Analyzes disjoint slices (`S1`-sensitive slices locked to `pro High`) under `Read-Once` with zero mid-scan user interruptions, logging unresolvable questions under `## UNRESOLVED_AMBIGUITIES` (`DEAD_VS_LIVE`, `UNDOCUMENTED_WHY`, `EXTERNAL_CONTRACT`, `OWNERSHIP_BOUNDARY`) in `slice_<k>.md` before proactive per-wave reaping.
- **Phase 2.5 — Adaptive Domain-Owner Confirmation Gate (`v2.14.0`)**:
  * Deduplicates `## UNRESOLVED_AMBIGUITIES` across Wave 1 slices before `KB Editor` writes: **skips silently (`0` questions)** when overall confidence is `>= 90%`, or presents **1 batched confirmation checkpoint (`2–5` items)** for `< 90%` gaps.
  * Confirmed answers are tagged **`[Verified by Owner YYYY-MM-DD]`** inside `.agents/knowledge/` (adjudicated in Round 1 unless contradicting live code; `<=1` concise owner follow-up allowed in Round 2 for missing external context).
- **Phase 3–4 — Hierarchical Synthesis & Mandatory Two-Round Verification (`Zero-Fix-On-Audit`, `🔴`)**:
  1. *Phase 3 (`KB Editor`)*: Synthesizes `.agents/knowledge/{architecture/,services/,00-INDEX.md,memories.md}` (`<24 KB` per doc, `<=4 KB` 5-section FIFO `memories.md`, Chronological Authority Matrix) and refines `GEMINI.md` (`0` YAML frontmatter, `0` core-rule duplication).
  2. *Round 1 (`Fact Critic`, `code-critic` `pro High` vs Live Code)*: Unanchored verification of cited paths, symbols, ports, commands, `[Verified by Owner]` adjudication, 100% slice coverage, `<24 KB`/`<=4 KB` caps, and `secret-scan`. Any `BLOCK` routes exclusively to `KB Editor` (`pro High`) until `APPROVE`.
  3. *Round 2 (`Cold-Start Reader` + `Comprehension Assessor`)*: Spawns a **strictly blindfolded `Cold-Start Reader` (`flash Medium`)** reading ONLY `GEMINI.md`/rules/KB (zero access to code, tests, infra, `git log`, or `<scratch>/`) to answer 5 cross-cutting prompts. `Comprehension Assessor` (`code-critic` `pro High`) grades blindfold integrity and mental-model fidelity against live code; any `UNDERSTANDING_GAP` `BLOCK` kills the contaminated Reader, routes clarifications (`+ <=1` optional owner follow-up) to `KB Editor` (`pro High`), runs a Round 1 Delta Fact Audit, and spawns a **fresh uncached Reader** until **both Round 1 and Round 2 emit `APPROVE`**.
- **Phase 5 — Two Post-`APPROVE` Human-Readable Synthesis Deliverables (`v2.14.0`)**:
  * **Hard Gate**: Runs strictly **AFTER BOTH Round 1 & Round 2 emit `APPROVE`** via `KB Editor` (`Zero-Fix-On-Audit`), producing two clean deliverables stamped `> Generated from verified KB: YYYY-MM-DD`, indexed in `00-INDEX.md`, and capped at **`<24,000 B`** each:
    - **`.agents/knowledge/BRIEF.md`** *(Executive & Architecture Brief)*: domain essence, subsystem map (live vs legacy), core stack/patterns, top Red Lines, and canonical run/test/deploy commands.
    - **`.agents/knowledge/DEEP-DIVE.md`** *(Layered System Guide)*: service types/entrypoints, data & state layer, external integrations, E2E cross-service flows, and operational caveats.
  * Final user handoff **leads with clickable links to `BRIEF.md`, `DEEP-DIVE.md`, and `00-INDEX.md`** rather than dumping raw KB files. *(See [§1.1](#11-deep-project-onboarding--verified-knowledge-base-kit-bootstrap---deep-kb--kit-wiki-sync---init) for the full visual pipeline and concrete walkthrough examples.)*

### 31. Organic `/kit-brainstorm`, Visual & Design Critique, Fresh-Eyes `Goldfish Pass`, Negative API / Supply-Chain Pre-Check, Hypothesis Ledger & Pre-Push Changelog Gate (`v3.0.0`)
Extends pre-code ideation, UI/UX verification, public documentation audits, dependency/API contracts, release hygiene, and forensics anti-loop discipline using 100% built-in Antigravity primitives:
1. **Organic `/kit-brainstorm` Auto-Triggering & 4-Stage Ideation (`rules/00`, `rules/01`, `spec-architect`, `skills/kit-brainstorm/SKILL.md`)**: Automatically activates `/kit-brainstorm` via the `Organic Ideation Gate` when architectural ambiguity, competing designs, or `<90%` spec confidence appear (plus manual invocation). **Phase 1 (*Elephant* Diverge)** generates `>=3` genuinely distinct options (Conservative / Balanced / Bold) + Trade-off Matrix under `S1`/`S2` constraints -> **Phase 2 (*Goldfish* Fresh-Eyes Challenge)** dispatches a zero-history unanchored reviewer (`research` / `code-critic`) attacking blind spots, missing states, and YAGNI (with optional **`generative_ui`** interactive wireframes) -> **Phase 3 (Adaptive Owner Gate)** skips silently at `>=90%` clarity on 2-way doors or issues one batched `2–4` item `ask_question` checkpoint -> **Phase 4 (Converge)** produces a **3-Gate Nygard ADR**, **`generative_ui` interactive mockup**, or **Contract-First HSDF/`DISPATCH` brief** (`Zero Premature Implementation`).
2. **Visual & Design Critique Gate (`rules/28-domain-frontend-ui.md` + `skills/kit-roles/references/qa-user-tester.md`)**: Mandates all **4 UI states** (`empty`, `loading`, `error`, `overflow`/long-string), **3-viewport layout fit** (`document.documentElement.scrollWidth <= window.innerWidth` across Desktop `1920x1080`, Tablet `768x1024`, Mobile `375x667`), WCAG contrast (`>=4.5:1` body, `>=3:1` UI/large), visible `:focus-visible`, clear primary CTA hierarchy, zero `CLS` jumps, interactive **`generative_ui`** prototyping first, and live built-in **`browser`** subagent verification grounded in `BROWSER_HOST_FACTS` (zero external SaaS).
3. **Fresh-Eyes Doc Verification (`Goldfish Pass` in `skills/kit-roles/references/public-surface-sync.md`)**: After syncing `api:`, `user_docs:`, `README`, or CLI `--help`, enforces a zero-prior-context audit proving an outside user can execute (1) auth/permissions, (2) configuration/env setup, (3) exact commands/requests/flags, and (4) error handling & recovery using only the updated docs.
4. **Negative API Contract Matrix & Supply-Chain Pre-Check (`rules/20` + `rules/02` + `security-auditor`)**:
   - *Negative API Contract Matrix (`rules/20`)*: Every HTTP/RPC handler must verify deterministic rejection with `0` partial state mutation across `400`/`422` (malformed/validation), `401`/`403` (authn/authz/IDOR), `404` (missing/soft-deleted), `409` (`Idempotency-Key` replay/stale ETag), and `408`/`429`/`504` (bounded timeout/rate-limit).
   - *Dependency, Lockfile & Negative-Contract Pre-Check (`rules/02` §2.1 #5 + `agents/security-auditor.md` + `references/security-auditor.md`)*: Requires manifest-to-lockfile hash/version parity, typosquatting/slopsquatting inspection, install-hook auditing (`preinstall`/`postinstall`/`setup.py` `cmdclass`/`build.rs`), transitive internal import bans, and ecosystem CVE checks (`pip-audit` / `npm audit` / `cargo audit` / `govulncheck`) before Checker handoff.
5. **Hypothesis Ledger & Comparison Matrix (`rules/03` §6 + `incident-verifier`)**: Requires an evidence-grounded Comparison Matrix (`Option / Candidate | Criteria | Raw Evidence Source | Confidence`) for `>=2` candidates, a stateful **Hypothesis Ledger** (`CONFIRMED | FALSIFIED | INCONCLUSIVE`), and a **`🔴` Non-Resurrection Rule** enforced by `incident-verifier` banning revival of `FALSIFIED` hypotheses without citing new disconfirming evidence.
6. **Pre-Push Changelog Gate (`rules/00`)**: Enforces deterministic release documentation hygiene before push—every `MINOR` (`x.Y.0`) or `MAJOR` (`X.0.0`) release must update the Changelog across `README.md`, `README.ru.md`, and `ru/README.md` (single bugfixes and `PATCH` releases `x.y.Z` with `Z > 0` are exempt).

### 32. Business Research, Strategy & Deterministic Financial Modeling Suite (`v3.1.0`)
Extends `agy-mpm-kit` beyond software engineering into evidence-backed market research, business planning, and `S1`-hardened financial modeling at **`0` rule-body startup tokens** (`rules/30` is `trigger: model_decision`):
1. **Business Rigor Protocol ([`rules/30-domain-business-rigor.md`](rules/30-domain-business-rigor.md), `trigger: model_decision`, `4,838 B`)**: Mandates `[VERIFIED]` / `[ESTIMATED]` / `[ASSUMED]` provenance tags (`UNKNOWN — requires validation` when ungrounded), stale-data flags (`>12m` SaaS pricing, `>24m` macro), `Hypothesis Ledger` non-resurrection (`03` §6), PII & `.agents/rules/11-*` redaction, `NON-BINDING PROPOSAL` legal/SLA disclaimers, and mandatory `S1` `<frontier-model> (High)` escalation.
2. **Deterministic Financial Calculator CLI ([`scripts/business_calc.py`](scripts/business_calc.py), `379` LOC pure Python >=3.8 stdlib)**: Eliminates mental math across three subcommands (`unit-economics` with **GM-adjusted CAC payback** `CAC / (ARPU × GM)`, `churn=0` horizon guard, compounded annual churn, and 5-row sensitivity matrix; `runway-pnl` 1..36-month `bear`/`base`/`bull` projections with `break_even_month`, `runway_months`, `peak_funding_need`, and annualized `NDR`; `tam-sam-som` bottom-up funnel + `>25%` top-down divergence alert) while rejecting `NaN`/`Infinity`, `gross_margin=0`, and invalid inputs via structured JSON errors.
3. **On-Demand Workflows (`/kit-research` & `/kit-strategy`)**:
   - [`skills/kit-research/SKILL.md`](skills/kit-research/SKILL.md) (`6,521 B`): Auto-triggered or manual 5-phase market, competitor, pricing & VoC research workflow with optional zero-cost MCP bridges (`Tavily`, `Firecrawl`, `Semrush`, `Notion`).
   - [`skills/kit-strategy/SKILL.md`](skills/kit-strategy/SKILL.md) (`6,589 B`): Auto-triggered or manual Lean/BMC Canvas, JTBD, GTM/pricing, OKRs/North Star/AARRR, Pre-Mortem Risk Register & `S1` 3-scenario financial modeling with optional zero-cost bridges (`Stripe`, `Google Sheets`, `Looker`, `Databricks`).
4. **Tool-Masked `business-critic` & `15` Role Presets**: Adds [`agents/business-critic.md`](agents/business-critic.md) (`7,038 B`, strict read-only `[read_file, run_command, manage_task, send_message]`, zero `edit_file`/`write_file`, `>=80%` confidence filter, independent `business_calc.py` parity re-run) alongside `market-researcher.md`, `finance-modeler.md`, `business-critic.md`, plus `gtm-growth-strategist.md` and `client-success-lead.md` (`v3.2.0`, §33) (`15` total presets in `/kit-roles`).

### 33. Go-To-Market (`/kit-gtm`), Client Retention & QBRs (`/kit-clients`), Track 7 & Business `--deep-kb` (`v3.2.0`)
Completes the end-to-end commercial lifecycle across acquisition, client retention, multi-track orchestration, and business repository onboarding while keeping `0` idle startup token bloat:
1. **Go-To-Market & Pipeline Workflow ([`skills/kit-gtm/SKILL.md`](skills/kit-gtm/SKILL.md), `7,150 B` + [`references/launch-and-channels.md`](skills/kit-gtm/references/launch-and-channels.md))**: Auto-triggered or manual 4-phase GTM engine covering ICP/Anti-ICP tiering, Messaging Pyramid, `ICE`/`RICE` channel experiment cards with Kill Thresholds, `business_calc.py` (`unit-economics` GM-adjusted payback separating blended vs fully-loaded paid CAC + `tam-sam-som`), `MEDDPICC`/`BANT` pipeline qualification (`Lead -> MQL -> SQL -> Closed-Won`), 4-week launch hygiene, PII redaction, `NON-BINDING PROPOSAL` markers, and mandatory `business-critic` Gate (`VERDICT: APPROVE`) + optional zero-cost CRM/asset bridges (`Zoho CRM`, `Bigin`, `HubSpot`, `Canva`, `Google Docs`, `Google Sheets`).
2. **Client Discovery, Onboarding, QBR & Retention ([`skills/kit-clients/SKILL.md`](skills/kit-clients/SKILL.md), `7,357 B` + [`references/retention-and-qbr.md`](skills/kit-clients/references/retention-and-qbr.md))**: Auto-triggered or manual 4-phase retention workflow governing 30/60/90 `TTFV` onboarding, weighted `Green`/`Yellow`/`Red` Account Health Scorecard, `business_calc.py` `runway-pnl` (`NDR`, reporting gross logo churn separately from expansion), 14-day Churn Save Plays, `T-90`/`T-60`/`T-30` Value-Realized QBRs, `Scope-Guard` (`IN-SCOPE` vs paid `Change Order`), strict `.agents/rules/11-*` tenant/PII redaction, and mandatory `business-critic` Gate + optional zero-cost bridges (`Zoho CRM`, `Bigin`, `Atlassian Teamwork Graph CLI`, `Any.do`, `Google Docs`, `Google Sheets`).
3. **Track 7 & 2 New `/kit-roles` Presets ([`skills/kit-orchestration/references/track-7-business.md`](skills/kit-orchestration/references/track-7-business.md), `6,152 B`)**: Bridges `/kit-research -> /kit-strategy -> /kit-gtm -> /kit-clients` under Wave 0 unit/confidentiality anchors, Wave 1 parallel specialists (`S1` `<frontier-model> (High)` lock on `finance-modeler` + `S1` pricing/SLA escalations), and Wave 2 `business-critic` convergence, paired with `gtm-growth-strategist.md` and `client-success-lead.md` (`15` total presets in `/kit-roles`).
4. **Business & Hybrid `--deep-kb` Detection ([`skills/kit-bootstrap/SKILL.md`](skills/kit-bootstrap/SKILL.md))**: Classifies `workspace_profile: code | hybrid | business-repo` (`pitch/`, `financials/`, `pricing/`, `gtm/`, `sales/`, `customers/`, `proposals/`, `qbr*`, `sla*`, `clients/`, `finance/`, `*.csv`/`*.xlsx`), adapts `--deep-kb` slices (`slice_type: code | business`) to `market-icp`/`pricing-unit-economics`/`gtm-funnel`/`client-ops-sla` (`finance-modeler.md` on `pro High`), and pairs Round 1 `Fact Critic` with mandatory `mpm-py business_calc.py` & `business-critic` checks for `hybrid` / `business-repo`.

---

## 5. Architecture Diagram & Token Budget

```mermaid
flowchart TD
    subgraph Tier1["Tier 1: Global Plugin agy-mpm-core (~7.5K Startup Tokens)"]
        A00["00-core-guardrails.md (always_on: Tiers, Verification, Git/WIP, 3-Strike)"]
        A01["01-orchestration.md (always_on: T0..T3, Promote-on-Review, role_preset, Echo open_board, Reap, mpm-live-watch 10..20)"]
        M02["02-code-debug-and-critic.md (model_decision: Clean Arch, DRY, S1/S2 Lock, 5-Phase Debug)"]
        M03["03-analytical-forensics.md (model_decision: 6-Point Self-Check, R&D, Incident Collector)"]
        M04["04-memory-knowledge-adr.md (model_decision: FIFO memories.md, 00-INDEX, ADR, post-task wiki-sync)"]
        M30["30-domain-business-rigor.md (model_decision: Provenance, business_calc, PII/SLA, business-critic)"]
        G20["20..28-domain-*.md (glob: Tests, Py, TS, K8s, DB, Go, Rust, JVM/.NET, UI - 0 Idle Tok)"]
        SK["Slash Skills (11): /kit-brainstorm, /kit-bootstrap, /kit-research, /kit-strategy, /kit-gtm, /kit-clients, /kit-architecture, /kit-handoff, /kit-wiki-sync, /kit-orchestration, /kit-roles"]
        CC["Read-Only Subagents (4): code-critic, incident-verifier, security-auditor, business-critic (Zero Repo Write, >=80% Filter)"]
    end

    subgraph Tier2["Tier 2: Per-Repository Thin Project Adapter (~0.5K-0.9K Startup Tokens)"]
        GM["GEMINI.md or AGENTS.md (Plain MD: Repo Map, Canonical Cmds, Top 3-5 Red Lines)"]
        R10["10-project-operations.md (model_decision: CI/CD, Deploy, Secrets, Telemetry)"]
        R11["11-project-confidentiality.md (Optional always_on: Tenant/Cloud/PII Redaction)"]
        KB[".agents/knowledge/ (memories.md <=4KB, 00-INDEX.md, active-tasks.md, postmortems.md)"]
        HO[".agents/handoffs/ & .agents/teamwork/ (Gitignored: LATEST.md <=10K Tok + iterations)"]
    end

    subgraph Exec["Asymmetric Execution & Promote-on-Review Loop"]
        MA["Main Agent (T0 Inline <=3 Files / <20 LOC, or Non-Blocking Coordinator)"]
        MK["Maker Subagent (Default T1 flash_lite / T2 flash + Stage 3.5 Lint/Test Gate)"]
        CR["Checker Subagent: code-critic (Always T3 pro High — Unanchored Diff & Observable Audit)"]
    end

    Tier1 --> MA
    Tier2 --> MA
    SK -. "Scaffolds, Audits & Reconciles" .-> Tier2
    MA -- "1. invoke_subagent (T1/T2 Maker)" --> MK
    MK -- "2. Raw Test Output + Diff" --> MA
    MA -- "3. invoke_subagent (T3 Critic, Strips Maker Rationale)" --> CR
    CR -- "4. send_message (VERDICT + WARM_FIX | PROMOTE_MAKER)" --> MA
    MA -- "5a. Warm send_message (WARM_FIX) / 5b. Fresh +1/+2 Tier invoke_subagent (PROMOTE_MAKER)" --> MK
```

### Complete File & Token Budget Breakdown

Every rule file in both editions (`EN` and `RU`) sits safely below Antigravity's `24,000`-byte per-file hard cap (at most `~18.5 KB` EN / `~22.4 KB` RU), while heavy playbooks and role presets live in progressive-disclosure skills (`0` body tokens until invoked). Because `02..04` and `30` are `model_decision` (loading only short descriptions at startup, so `rules/30` adds `0` rule-body startup tokens), the Tier 1 startup budget stays compact at **`~7.5K` tokens (`~37.4%` of Antigravity's `20,000`-token `defaultRulesBudget`**, `~39.8%` with a workspace adapter):

| Layer | File | Trigger | Disk Size (EN) | Startup Tokens | On-Demand Tokens |
|---|---|---|---|---|---|
| **Tier 1 Core** | `rules/00-core-guardrails.md` | `always_on` | `7,863 B` (`7.9 KB`) | `~1,966` | *(Already loaded)* |
| **Tier 1 Core** | `rules/01-orchestration.md` | `always_on` | `18,450 B` (`18.5 KB`) | `~4,613` | *(Already loaded)* |
| **Tier 1 Core** | `rules/02-code-debug-and-critic.md` | `model_decision` | `17,693 B` (`17.7 KB`) | `~45` *(desc)* | `~4,423` |
| **Tier 1 Core** | `rules/03-analytical-forensics.md` | `model_decision` | `13,616 B` (`13.6 KB`) | `~35` *(desc)* | `~3,404` |
| **Tier 1 Core** | `rules/04-memory-knowledge-adr.md` | `model_decision` | `7,280 B` (`7.3 KB`) | `~35` *(desc)* | `~1,820` |
| **Tier 1 Business** | `rules/30-domain-business-rigor.md` | `model_decision` | `4,838 B` (`4.8 KB`) | `~42` *(desc)* | `~1,210` |
| **Tier 1 Domain** | `rules/20-domain-tests-and-contracts.md` | `glob` *(test files)* | `6,775 B` (`6.8 KB`) | **`0`** | `~1,694` |
| **Tier 1 Domain** | `rules/21-domain-python.md` | `glob` (`*.py`, `pyproject.toml`) | `3,821 B` (`3.8 KB`) | **`0`** | `~955` |
| **Tier 1 Domain** | `rules/22-domain-typescript-node.md` | `glob` (`*.ts`, `*.tsx`, `*.js`) | `2,890 B` (`2.9 KB`) | **`0`** | `~725` |
| **Tier 1 Domain** | `rules/23-domain-k8s-and-infra.md` | `glob` (`*.yaml`, `Dockerfile`, `*.tf`, `*.sh`) | `2,235 B` (`2.2 KB`) | **`0`** | `~560` |
| **Tier 1 Domain** | `rules/24-domain-sql-mongo-migrations.md` | `glob` (`migrations/**`, `*.sql`, `*schema*`) | `2,186 B` (`2.2 KB`) | **`0`** | `~545` |
| **Tier 1 Domain** | `rules/25-domain-go.md` | `glob` (`*.go`, `go.mod`, `go.sum`) | `3,286 B` (`3.3 KB`) | **`0`** | `~820` |
| **Tier 1 Domain** | `rules/26-domain-rust.md` | `glob` (`*.rs`, `Cargo.toml`) | `3,080 B` (`3.1 KB`) | **`0`** | `~770` |
| **Tier 1 Domain** | `rules/27-domain-jvm-and-dotnet.md` | `glob` (`*.java`, `*.kt`, `*.cs`, `pom.xml`, `*.csproj`) | `3,170 B` (`3.2 KB`) | **`0`** | `~795` |
| **Tier 1 Domain** | `rules/28-domain-frontend-ui.md` | `glob` (`*.tsx`, `*.jsx`, `*.vue`, `*.svelte`, `*.css`) | `5,100 B` (`5.1 KB`) | **`0`** | `~1,275` |
| **Tier 1 Skills** | `skills/kit-architecture/SKILL.md` (+ 4 guides) | Slash `/kit-architecture` | `5,337 B` (`5.3 KB`) | `~40` *(desc)* | `~1,334` *(+ refs)* |
| **Tier 1 Skills** | `skills/kit-bootstrap/SKILL.md` (+ 8 templates & 1 guide) | Slash `/kit-bootstrap` | `28,411 B` (`28.4 KB`) | `~45` *(desc)* | `~7,103` |
| **Tier 1 Skills** | `skills/kit-brainstorm/SKILL.md` | Slash `/kit-brainstorm` | `7,445 B` (`7.4 KB`) | `~40` *(desc)* | `~1,861` |
| **Tier 1 Skills** | `skills/kit-clients/SKILL.md` (+ 1 guide) | Slash `/kit-clients` | `7,357 B` (`7.4 KB`) | `~115` *(desc)* | `~1,839` *(+ refs)* |
| **Tier 1 Skills** | `skills/kit-gtm/SKILL.md` (+ 1 guide) | Slash `/kit-gtm` | `7,150 B` (`7.2 KB`) | `~115` *(desc)* | `~1,788` *(+ refs)* |
| **Tier 1 Skills** | `skills/kit-handoff/SKILL.md` (+ 1 template) | Slash `/kit-handoff` | `4,238 B` (`4.2 KB`) | `~35` *(desc)* | `~1,060` |
| **Tier 1 Skills** | `skills/kit-orchestration/SKILL.md` (+ 3 guides) | Slash `/kit-orchestration` | `7,926 B` (`7.9 KB`) | `~45` *(desc)* | `~1,982` *(+ refs)* |
| **Tier 1 Skills** | `skills/kit-research/SKILL.md` (+ 1 guide) | Slash `/kit-research` | `6,521 B` (`6.5 KB`) | `~130` *(desc)* | `~1,630` *(+ refs)* |
| **Tier 1 Skills** | `skills/kit-roles/SKILL.md` (+ 15 presets) | Slash `/kit-roles` | `12,098 B` (`12.1 KB`) | `~40` *(desc)* | `~3,025` *(+ refs)* |
| **Tier 1 Skills** | `skills/kit-strategy/SKILL.md` (+ 1 guide) | Slash `/kit-strategy` | `6,589 B` (`6.6 KB`) | `~131` *(desc)* | `~1,647` *(+ refs)* |
| **Tier 1 Skills** | `skills/kit-wiki-sync/SKILL.md` | Slash `/kit-wiki-sync` | `6,005 B` (`6.0 KB`) | `~35` *(desc)* | `~1,501` |
| **Tier 1 Agent** | `agents/business-critic.md` | Subagent `business-critic` | `7,038 B` (`7.0 KB`) | `~84` *(desc)* | `~1,760` *(isolated)* |
| **Tier 1 Agent** | `agents/code-critic.md` | Subagent `code-critic` | `11,491 B` (`11.5 KB`) | `~40` *(desc)* | `~2,873` *(isolated)* |
| **Tier 1 Agent** | `agents/incident-verifier.md` | Subagent `incident-verifier` | `3,753 B` (`3.8 KB`) | `~40` *(desc)* | `~938` *(isolated)* |
| **Tier 1 Agent** | `agents/security-auditor.md` | Subagent `security-auditor` | `3,797 B` (`3.8 KB`) | `~40` *(desc)* | `~949` *(isolated)* |
| **Tier 1 Extras** | `extras/manual-rules-fallback/90..92` | `manual` (`@90...`, `@91...`, `@92...`) | `14,582 B` *(3 files: `9,061 + 2,520 + 3,001`)* | **`0`** | *IDE/App fallback* |
| **Tier 2 Adapter** | `<repo>/GEMINI.md` *(or `AGENTS.md`)* | Plain MD (`always_on`) | `~1.8–2.5 KB` | `~450–625` | *(Already loaded)* |
| **Tier 2 Adapter** | `.agents/rules/10-project-operations.md` | `model_decision` *(`--full`)* | `~2.0–5.0 KB` | `~35` *(desc)* | `~500–1,250` |
| **Tier 2 Adapter** | `.agents/rules/11-project-confidentiality.md` | `always_on` *(optional)* | `~1.1–1.5 KB` | `~275–375` *(opt)* | *(Already loaded)* |
| **Tier 2 Lore** | `.agents/knowledge/*` & `handoffs/LATEST.md` | Read on demand | `<=4 KB` (`memories.md`) | **`0`** | Read selectively |
| **TOTAL** | **Baseline Session Start (`Tier 1 ~7.5K + Adapter`)** | — | — | **`~7,961–8,136` tokens** (`~8.3K–8.5K` w/ `11-*`) | **`~39.8%` of `20K` budget** |

---

## 6. Native Bilingual Support (`EN` Root vs `RU` `./ru/` Edition)

`agy-mpm-kit` ships two complete, self-contained plugin trees inside the same repository:
- **English Edition (`/` repository root)** — English rules (`00..04`, `20..28`, `30`), English skills (`/kit-brainstorm`, `/kit-bootstrap`, `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, `/kit-architecture`, `/kit-handoff`, `/kit-orchestration`, `/kit-roles`, `/kit-wiki-sync`), English read-only agents (`code-critic`, `incident-verifier`, `security-auditor`, `business-critic`), and English project adapter templates.
- **Russian Edition (`./ru/` directory)** — 100% native Russian translations of every rule, skill, read-only verifier agent, fallback playbook, and `/kit-bootstrap` + `/kit-handoff` template (`GEMINI.md`, `memories.md`, `00-INDEX.md`, `LATEST.md`).

Because `~/.gemini/config/plugins/agy-mpm-core` is a **single symlink** pointing to *either* `<repo>` (`EN`) *or* `<repo>/ru` (`RU`), **both editions never load at the same time**—guaranteeing zero rule duplication.

| Aspect | `EN` Edition (`--lang en`, Default) | `RU` Edition (`--lang ru`, `./ru/`) |
|---|---|---|
| **Session-Start Token Cost** | **`~7.5K` Tier 1 startup tokens** (~35–40% fewer BPE tokens per rule) | **`~9.3K–9.7K` Tier 1 startup tokens** *(Cyrillic BPE tokenization; still safely below `20K` budget)* |
| **Chat Response Language** | Agent still answers fluently in **English, Russian, or any language** you prompt in | Agent answers in Russian with Russian audit/self-check headers |
| **Generated Repo Templates (`/kit-bootstrap`)** | Scaffolds `GEMINI.md`, `memories.md`, `00-INDEX.md`, `LATEST.md` in **English** | Scaffolds `GEMINI.md`, `memories.md`, `00-INDEX.md`, `LATEST.md` in **Russian** |
| **Best For** | Maximum context-window efficiency, OSS/international repos, mixed-language coding | Russian-first engineering teams wanting native Russian project docs & memory files |

### One-Command Switching (`install.sh`)

```bash
./install.sh --lang en      # Point ~/.gemini/config/plugins/agy-mpm-core -> <repo>
./install.sh --lang ru      # Point ~/.gemini/config/plugins/agy-mpm-core -> <repo>/ru
./install.sh --status       # Inspect active symlink target, version & edition
./install.sh --uninstall    # Safely remove symlink (refuses if target is a real directory)
```

<details>
<summary><strong>Manual <code>ln -s</code> installation (without <code>install.sh</code>)</strong></summary>

```bash
mkdir -p ~/.gemini/config/plugins
rm -f ~/.gemini/config/plugins/agy-mpm-core

# English edition:
ln -s ~/Projects/gemini-mpm ~/.gemini/config/plugins/agy-mpm-core

# OR Russian edition:
ln -s ~/Projects/gemini-mpm/ru ~/.gemini/config/plugins/agy-mpm-core
```
</details>

---

## 7. Four Installation & Multi-Project Topologies (`realpath` Guide)

> [!CAUTION]
> **Critical Antigravity Invariant: `realpath`-Only Deduplication & Cumulative Rules**
> Antigravity deduplicates rule files **strictly by resolved physical path on disk (`realpath`)**—never by content hash—and Global + Workspace rules are **cumulative**.
> **NEVER run `cp` to copy Universal Core rules (`00..04`, `20..28`) into `<repo>/.agents/rules/` while the global `agy-mpm-core` plugin is enabled!** Two physical files have two distinct `realpath`s and will be injected into your prompt **twice**, doubling token consumption.

Choose the topology that matches each repository's collaboration model:

### Mode A (Recommended Solo / Multi-Project): Global Local Plugin + Thin Repo Adapter
Install `agy-mpm-core` once globally via `./install.sh --lang en` (or `--lang ru`). Inside each project repository, keep **only** the Tier-2 Project Adapter (`GEMINI.md`, optional `10-*`/`11-*`, `.agents/knowledge/`).
- **Live 1-Click Toggle**: Manage via `/plugin` or open `customization://agy-mpm-core` in Antigravity chat (always keyed on the install directory name `agy-mpm-core`; never hand-edit `~/.gemini/config/config.json`).
- **Multi-Repo Subfolder Safe**: Because `agy-mpm-core` is global (`isGlobal: true`), Universal Core stays active even when you open an individual child repo (`<umbrella>/<service>/`) directly—where directory walk-up stops at `<service>/.git`.

### Mode B (Shared Team Repository in Git)
When teammates want the full rule/skill/critic bundle committed directly inside `<team-repo>/.agents/{rules,skills,agents}/` so `git clone` works out of the box without installing a global plugin:
1. Commit the rules, skills, and `code-critic.md` into `<team-repo>/.agents/`.
2. On your machine, **toggle `agy-mpm-core` off in 1 click** via `/plugin` (`customization://agy-mpm-core`) while working in `<team-repo>` *(or symlink `<team-repo>/.agents/rules/{0*,2*}.md` locally to `~/Projects/gemini-mpm/rules/` so `realpath` resolves both paths to the exact same inode and loads each rule once)*.

### Mode C (Personal Stealth Overlay on a Shared Team Repo via `.git/info/exclude`)
When contributing to a company or open-source repo where you do **not** want to commit `GEMINI.md` or `.agents/` into team PRs:
1. Keep global `agy-mpm-core` enabled.
2. Run `/kit-bootstrap` and choose **`Personal overlay on shared repo`**.
3. `/kit-bootstrap` appends `GEMINI.md`, `AGENTS.md`, and `.agents/` to `<repo>/.git/info/exclude` (**strictly when `<repo>/.git` exists as a real Git directory**; in a non-git multi-repo umbrella root, root adapter files already sit outside child `<subrepo>/.git` repositories, so a fake `.git/info/exclude` is never created). Result: **zero footprint in `git status` or pull requests**.

### Mode D (Pure-Rules Zero-Skill Fallback for IDE & App)
If your environment permits `.agents/rules/*.md` only (no `skills/` directory):
1. Copy or symlink `extras/manual-rules-fallback/90-playbook-bootstrap.md`, `91-playbook-handoff.md`, and `92-playbook-architecture.md` (`trigger: manual`, `0` idle tokens) into `.agents/rules/`.
2. Invoke them in **Antigravity IDE** or **Antigravity 2.0 App** chat via `@90-playbook-bootstrap.md`, `@91-playbook-handoff.md`, and `@92-playbook-architecture.md`.
3. *Platform Note*: The **`agy` CLI does not support `@` rule mentions**—use Modes A–C (`skills/`) whenever working in `agy` CLI.

| Topology | Where Tier-1 Core Lives | Where Tier-2 Adapter Lives | Prevents Double-Loading Via | `agy` CLI Support |
|---|---|---|---|---|
| **Mode A: Global Plugin** *(Recommended)* | `~/.gemini/config/plugins/agy-mpm-core` symlink | `<repo>/GEMINI.md` + `.agents/{rules/10-*,knowledge}` | Single physical Core copy | Yes (`/kit-*`) |
| **Mode B: Team Repo in Git** | `<team-repo>/.agents/{rules,skills,agents}` | `<team-repo>/GEMINI.md` + `.agents/{rules/10-*,knowledge}` | Toggle `agy-mpm-core` off in `/plugin` (or `ln -s` same `realpath`) | Yes (`/kit-*`) |
| **Mode C: Stealth Overlay** | `~/.gemini/config/plugins/agy-mpm-core` symlink | Local `<repo>/GEMINI.md` + `.agents/` in `.git/info/exclude` | Single physical Core copy + local Git exclude | Yes (`/kit-*`) |
| **Mode D: Zero-Skill Fallback** | `rules/` + `90..92-playbook-*.md` (`manual`) | `<repo>/GEMINI.md` + `.agents/knowledge/` | Single rule directory | IDE & App only (`@90...`) |

### Python Runtime, Package Managers & Virtual Environments (`v2.3.0`)

`agy-mpm-kit v2.3.0` introduces an environment-resilient Python execution architecture designed to operate reliably across arbitrary system setups, virtual environment managers, and GUI IDE Dock launches with empty shell `$PATH` environments.

#### Requirements & Zero Runtime Dependencies
- **`Python >= 3.8` (Standard Library Only)**: All safety hooks, audit tools, and continuous monitors (`scripts/destructive-cmd-guard.py`, `scripts/swarm-stop-guard.py`, `scripts/shell_guard.py`, `scripts/shell_tokens.py`, `scripts/tmpdir_guard.py`, `scripts/mktemp_guard.py`, `scripts/mpm-git-guard.py`, `scripts/mpm-live-watch.py`, `scripts/watch_helpers.py`, `scripts/guard_common.py`, plus `scripts/wiki_sync_workflow.py` for workflow runs) are implemented strictly using the Python standard library (`os`, `sys`, `json`, `subprocess`, `re`, `tarfile`, `time`, `pathlib`).
- **Zero PyPI Runtime Dependencies**: No `pip install` or external package installation is required to run the kit. Optional development dependencies (`pytest>=7`, `ruff>=0.4`) are defined in `pyproject.toml` under `[project.optional-dependencies] dev`.

#### How `scripts/mpm-py` & `install.sh` Resolve Python
Antigravity executes `PreToolUse` and `Stop` hooks registered in `hooks.json`. When the Antigravity IDE or 2.0 App is launched from a desktop GUI launcher (macOS Dock, Finder, Linux desktop entry), the process does not inherit shell profile variables (`.zshrc`, `.bashrc`) and runs with a minimal system `$PATH`. To eliminate crashes without modifying tracked repository files, `hooks.json` routes execution through `./scripts/mpm-py`.

`scripts/mpm-py` automatically resolves a valid `Python >= 3.8` executable through a prioritized fallback chain:
1. **`$AGY_MPM_PYTHON`**: Explicit shell environment variable override.
2. **Pinned Environment File (`~/.gemini/config/agy-mpm-core.env`)**: Written automatically by `./install.sh` upon installation or edition switch. Pins the exact verified Python binary path across all sessions.
3. **Kit-Local Virtual Environment (`<kit-root>/.venv/bin/python`)**: Used when an isolated virtual environment is provisioned within the kit repository.
4. **Active Virtual Environment**: Detects and respects an active `$VIRTUAL_ENV/bin/python` or `$CONDA_PREFIX/bin/python`.
5. **System & Toolchain Search**: Checks `PATH` (`python3`, `python`), Homebrew (`/opt/homebrew/bin/python3`, `/usr/local/bin/python3`), system (`/usr/bin/python3`), and popular toolchain shims (`$HOME/.pyenv/shims/python3`, `$HOME/.asdf/shims/python3`, `~/.local/share/uv/python/*/bin/python3`, `~/.local/share/mise/installs/python/*/bin/python3`, or `uv python find '>=3.8'`).

#### Package & Environment Managers

`install.sh` seamlessly supports all major package and environment managers:

| Environment / Tool | Recommended Setup Command | How It Works |
|---|---|---|
| **System / Homebrew** | `./install.sh --lang en` | Discovers and pins system or Homebrew `python3 >= 3.8` automatically. |
| **`virtualenv` / stdlib `venv`** | `./install.sh --venv=stdlib`<br>*(or `virtualenv .venv && ./install.sh --python .venv/bin/python`)* | Provisions an isolated `.venv` inside the kit directory and pins it in `agy-mpm-core.env`. |
| **`uv`** | `./install.sh --venv=uv`<br>*(or `uv venv && ./install.sh --venv=uv`)* | Fast virtualenv creation via `uv`. Can also auto-install managed Python runtimes (`uv python install 3.12`). |
| **`poetry` / `pdm` / `hatch`** | `./install.sh --python "$(poetry run which python)"` | Pins an existing Poetry, PDM, or Hatch project virtualenv executable. |
| **`conda` / `mamba`** | `./install.sh --python "$CONDA_PREFIX/bin/python"` | Pins the active Conda or Mamba environment interpreter into the pin file. |
| **`pyenv` / `mise` / `asdf`** | `./install.sh --python "$(pyenv which python3)"` | Resolves and pins the version manager's selected Python binary directly. |

#### Workspace `.venv` Coexistence
A fundamental design invariant in `v2.3.0` is **decoupled interpreter isolation**:
- **Plugin Hooks & Guards**: Always execute via `scripts/mpm-py`, resolving the kit's pinned interpreter from `agy-mpm-core.env` (or kit `.venv`).
- **Workspace Repositories & Tests**: Antigravity agents running project verification commands (`pytest`, `npm test`, `cargo test`, `go test`) run within the active target repository environment and virtualenv.
- **Zero Interference**: Activating an arbitrary virtual environment or alternative Python version in a target project never breaks the global plugin's guards or hooks.

#### Health Diagnostics: `--doctor` & `--status`
- **`./install.sh --status`**: Inspects installation topology, active edition (`EN` or `RU`), resolved Python binary, and `hooks.json` hook registration.
- **`./install.sh --doctor`**: Runs a full 5-stage diagnostic verifying installation status & `agy-mpm-core.env` pin validity, Python environment managers (`uv`, `virtualenv`, `poetry`, `conda`, `pyenv`, stdlib `venv`), Python resolution origin, live `destructive-cmd-guard.py` hook smoke execution, and the unit test suite (`tests/test_guards.py`; **`232+` total Python tests** across `tests/`, plus companion feedback-intake and `scanner.test.mjs` tests when Node.js is available) *(pass `--check-projects <dir...>` to also inspect project adapter readiness)*.
- **`agy plugin validate . --strict` & `agy plugin validate ru --strict`**: Validates both Marketplace-compliant `plugin.json` manifests (`$schema`, `license`, `keywords`, `<=450`-char description, `3` `suggestedPrompts`, `assets/logo.svg`), skills, agents, and `hooks.json` with `0` errors and `0` warnings (`[ok]`).

---

## 8. Repository Structure Map (`/` EN & `/ru` RU)

```text
gemini-mpm/
├── .github/
│   └── ISSUE_TEMPLATE/
│       └── bug_report.yml                          # Structured public GitHub Issue Form fallback for /kit-bugreport
├── pyproject.toml                                  # Python packaging & tool metadata (Python >=3.8, optional dev extras)
├── plugin.json                                     # EN plugin manifest (agy-mpm-core v4.4.0; passes agy plugin validate . --strict)
├── hooks.json                                      # PreToolUse Deletion Shield & Stop /swarm coordinator hooks (via ./scripts/mpm-py)
├── install.sh                                      # Safe installer & switcher (--lang, --python, --venv, --no-pin, --no-landscape, --status, --doctor, --migrate, --check-projects, --uninstall, --force)
├── LICENSE                                         # MIT License + claude-mpm conceptual attribution
├── README.md                                       # English flagship documentation
├── README.ru.md                                    # Russian flagship documentation (100% parity)
├── assets/{logo.svg,social-preview.png,demo-pretooluse-guard.gif,demo-orchestration-cycle.png}  # 256x256 icon, social card & visual demos
├── scripts/                                        # Pure Python 3 stdlib guards & continuous OS watchdogs
│   ├── mpm-py                                      # Environment-resilient Python wrapper (auto-pins Python >=3.8)
│   ├── guard_common.py                             # Shared git porcelain/baseline utilities, secret patterns & command check facade
│   ├── shell_tokens.py                             # Quote-aware shell lexer, statement/heredoc splitter & redirection parser
│   ├── tmpdir_guard.py                             # Leaf TMPDIR resolution, mktemp -d CLI validation & allowed-path checks
│   ├── mktemp_guard.py                             # Intra-command mktemp -d state tracker & conditional/pipe TMPDIR isolation
│   ├── shell_scan_ops.py                           # Linear-time recursive shell substitution scanner & heredoc walker
│   ├── shell_subst_guard.py                        # Recursive command-substitution & unquoted heredoc safety evaluator
│   ├── shell_guard.py                              # Shell unwrapper, mktemp -d intra-command tracker & git/rm evaluator
│   ├── python_inline_guard.py                      # AST-based safety checker for inline python -c and heredocs
│   ├── destructive-cmd-guard.py                    # PreToolUse hook script (hard-deny destructive git/rm, heredoc guard, AST python, force-ask)
│   ├── stop_guard_checks.py                        # Visible Self-Check & dangling-question Stop-hook analyzers
│   ├── swarm-stop-guard.py                         # Stop hook script (/swarm coordinator stalls, Visible Self-Check, dangling_question)
│   ├── mpm-git-guard.py                            # CLI helper: snapshot, audit, restore, secret-scan, review-trailer, review-config, review-log
│   ├── watch_helpers.py                            # Transcript JSON arg decoder, error classifier (--max-errors 3), LOC & checkpoint helpers
│   ├── watch_transcript_io.py                      # Per-line JSONL offsets, transcript_full.jsonl reader & noise filters
│   ├── mpm-live-watch.py                           # Zero-token continuous OS monitor (codes 10..20, --checkpoint, ~1–2s Wakeup)
│   ├── wiki_sync_workflow.py                       # 3-agent background /kit-wiki-sync workflow (Wiki Analyst on pro)
│   ├── mpm-bugreport.py                            # 2-step anonymized bug-report packer (preview -> secure anonymous intake / GitHub / clipboard)
│   └── business_calc.py                            # Deterministic business/financial calculator CLI (379 LOC: unit-economics, runway-pnl, tam-sam-som)
├── tests/                                          # Comprehensive test suite (unittest, 232+ Python tests)
│   ├── test_bugreport.py                           # Redaction, draft validation, preview gate, CLI delivery & Worker contract tests
│   ├── test_guards.py                              # Core guard, stop hook, mktemp, git-guard, live-watch, business_calc & manifest/rule contracts
│   ├── test_guard_fp_fixes.py                      # AST inline-Python & shell false-positive / S1 regression tests
│   ├── test_live_watch_noise.py                    # Watchdog error-loop noise-reduction & read_file miss tests
│   └── test_self_check_guard.py                    # Closed-loop Visible Self-Check & Stop-hook enforcement tests
├── rules/                                          # FLAT 1-level directory (Antigravity scans 1 level deep!)
│   ├── 00-core-guardrails.md                       # always_on: severity tiers, item-by-item, verification, Git/WIP, deletion shield, 3-strike
│   ├── 01-orchestration.md                         # always_on: T0..T3 Maker<Checker, Promote-on-Review, role_preset, mpm-live-watch & 600s fallback
│   ├── 02-code-debug-and-critic.md                 # model_decision: Clean Arch, LOC/DRY caps, S1/S2 lock, supply-chain pre-check, 5-phase debug, Gate 6 audit
│   ├── 03-analytical-forensics.md                  # model_decision: 6-point Visible Self-Check, R&D tracks, Incident Collector, Hypothesis Ledger
│   ├── 04-memory-knowledge-adr.md                  # model_decision: FIFO memories.md (<=4KB), 00-INDEX matrix, 3-gate ADRs, post-task wiki-sync
│   ├── 20-domain-tests-and-contracts.md            # glob: anti-tautology, mental mutation, 3-level & negative API contracts, safe multi-core parallelism
│   ├── 21-domain-python.md                         # glob: uv/ruff/mypy, Protocol/DI, frozen dataclasses, import purity, async timeouts, multi-core compute
│   ├── 22-domain-typescript-node.md                # glob: unknown narrowing, discriminated unions, interface DI, no barrel cycles
│   ├── 23-domain-k8s-and-infra.md                  # glob: dynamic spec.replicas guard, registry-anchored regex, shell safety
│   ├── 24-domain-sql-mongo-migrations.md           # glob: ID/timestamp units, driver shapes, tenant/survival filters, ESR
│   ├── 25-domain-go.md                             # glob: consumer interfaces, context/errgroup lifecycle, %w errors, -race
│   ├── 26-domain-rust.md                           # glob: borrowing over .clone(), enum ADTs/traits, Result discipline, clippy
│   ├── 27-domain-jvm-and-dotnet.md                 # glob: constructor DI, immutable records, sealed hierarchies, N+1/ORM boundaries
│   ├── 28-domain-frontend-ui.md                    # glob: <=150-200 LOC components, derived state, cleanup, a11y & Visual/Design Critique Gate
│   └── 30-domain-business-rigor.md                 # model_decision: provenance tags, business_calc.py, Hypothesis Ledger, PII/SLA guard, business-critic
├── skills/                                         # Cross-surface slash skills (12 skills: IDE, Antigravity 2.0 App & agy CLI)
│   ├── kit-architecture/
│   │   ├── SKILL.md                                # /kit-architecture [audit | refactor | patterns | lang]
│   │   └── references/                             # SOLID/design patterns, <=200 LOC God-file refactoring, 12-stack polyglot & stack-deep-dives.md
│   ├── kit-bootstrap/
│   │   ├── SKILL.md                                # /kit-bootstrap [--lite | --full | --migrate | --deep-kb] (incl. workspace_profile business/hybrid)
│   │   ├── references/deep-kb-onboarding.md        # Deep KB Onboarding guide (Owner Gate, Two-Round Fact + Cold-Start, BRIEF/DEEP-DIVE)
│   │   └── resources/                              # GEMINI.{lite,full}.md, 10/11 rule templates, knowledge/* templates
│   ├── kit-brainstorm/
│   │   └── SKILL.md                                # /kit-brainstorm (Elephant Diverge -> Goldfish Fresh-Eyes -> Adaptive Gate -> Converge ADR/HSDF)
│   ├── kit-bugreport/
│   │   └── SKILL.md                                # /kit-bugreport (2-step redacted preview -> secure anonymous intake / GitHub Issue / clipboard)
│   ├── kit-clients/
│   │   ├── SKILL.md                                # /kit-clients (30/60/90 TTFV onboarding, Account Health, Save Play, QBR, NDR, Scope-Guard)
│   │   └── references/retention-and-qbr.md         # 30/60/90, Green/Yellow/Red Health Scorecard, Save Play, QBR & Change Order templates
│   ├── kit-gtm/
│   │   ├── SKILL.md                                # /kit-gtm (ICP tiering, ICE/RICE experiments, MEDDPICC/BANT funnel, CAC payback, launch plan)
│   │   └── references/launch-and-channels.md       # ICP matrix, Messaging Pyramid, ICE/RICE scorecard, MEDDPICC & 4-week launch checklists
│   ├── kit-handoff/
│   │   ├── SKILL.md                                # /kit-handoff [pause | resume | postmortem]
│   │   └── resources/LATEST.template.md            # 7-section redacted handoff template (<=10K tokens)
│   ├── kit-orchestration/
│   │   ├── SKILL.md                                # /kit-orchestration (Tracks 4-7, /swarm vs teamwork router & /kit-roles wiring)
│   │   └── references/                             # tracks-4-5-6.md, track-7-business.md, swarm-and-teamwork.md
│   ├── kit-research/
│   │   ├── SKILL.md                                # /kit-research (5-phase decision-anchored market, competitor, pricing & VoC research)
│   │   └── references/competitive-and-voc.md       # Competitive pricing teardown & VoC clustering templates
│   ├── kit-roles/
│   │   ├── SKILL.md                                # /kit-roles (role_preset: boot contracts across all 3 engines + define_subagent recipes)
│   │   └── references/                             # 15 role presets (incl. market-researcher, finance-modeler, business-critic, gtm-growth-strategist, client-success-lead)
│   ├── kit-strategy/
│   │   ├── SKILL.md                                # /kit-strategy (Lean/JTBD/GTM/OKR/AARRR/Pre-Mortem + S1 3-scenario financial modeling)
│   │   └── references/unit-economics-and-pnl.md    # JSON schemas & canonical formulas for scripts/business_calc.py
│   └── kit-wiki-sync/
│       └── SKILL.md                                # /kit-wiki-sync (3-agent background sync + --init Deep KB onboarding alias)
├── agents/
│   ├── business-critic.md                          # Context-isolated 5-gate business/strategy/finance Checker (read-only)
│   ├── code-critic.md                              # Context-isolated adversarial Checker (no edit_file/write_file)
│   ├── incident-verifier.md                        # Context-isolated Stage 3 Incident & Track 6 Forensics Verifier (read-only + Hypothesis Ledger)
│   └── security-auditor.md                         # Context-isolated OWASP/STRIDE/tenant/secret/supply-chain Checker (read-only)
├── companions/
│   ├── bugreport-worker/                           # Optional self-hosted receiver for secure, anonymous bug-report intake (zero embedded secrets)
│   └── landscape/                                  # Bundled agy-mpm-landscape read-only UI sidecar (zero external npm deps; auto-symlinked unless --no-landscape)
├── extras/
│   └── manual-rules-fallback/                      # Optional zero-skill fallback (trigger: manual, IDE/App @mentions)
│       ├── 90-playbook-bootstrap.md
│       ├── 91-playbook-handoff.md
│       └── 92-playbook-architecture.md
└── ru/                                             # Complete standalone Russian plugin edition (--lang ru)
    ├── README.md                                   # Russian edition quickstart & Python runtime guide
    ├── plugin.json                                 # RU plugin manifest (agy-mpm-core-ru v4.4.0; passes agy plugin validate ru --strict)
    ├── hooks.json                                  # RU PreToolUse Deletion Shield (--lang ru) & Stop /swarm hooks
    ├── scripts -> ../scripts                       # Symlink to shared scripts (pure Python stdlib guards & mpm-py)
    ├── assets/logo.svg
    ├── rules/{00..04,20..28,30}-*.md               # Native Russian core, polyglot & business rigor rules (15 rules)
    ├── skills/{kit-architecture,kit-bootstrap,kit-brainstorm,kit-bugreport,kit-clients,kit-gtm,kit-handoff,kit-orchestration,kit-research,kit-roles,kit-strategy,kit-wiki-sync}/
    ├── agents/{business-critic,code-critic,incident-verifier,security-auditor}.md
    └── extras/manual-rules-fallback/{90..92}-*.md  # Native Russian manual playbooks
```

---

## 9. Customization & Extending the Kit

1. **Adding New Stack Domain Packs (`29-domain-<stack>.md`)**:
   Place new stack rules directly inside `rules/` (and `ru/rules/` if maintaining bilingual parity) using a flat filename—Antigravity scans `rules/`, `skills/`, and `agents/` **one directory level deep only**.
   ```yaml
   ---
   trigger: glob
   globs: "**/*.rb, **/Gemfile, **/Rakefile"
   description: "Ruby & Rails guardrails: service/query objects keeping ActiveRecord models lean, immutable Data.define DTOs, and strict_loading N+1 prevention."
   ---
   ```
   *Frontmatter Guardrails*: Always use plural `globs:` as a single quoted comma-separated string with `**/` prefixes and **expanded extensions (never `{a,b}` braces)**.
2. **Keeping Root `GEMINI.md` / `AGENTS.md` Clean**:
   Plain root `GEMINI.md` and `AGENTS.md` files are automatically `always_on` and **must not** include `---` YAML frontmatter. Keep operational runbooks in `.agents/rules/10-project-operations.md` (`trigger: model_decision`) so coding turns stay lean.
3. **Hard Size Caps**:
   Keep every individual rule file strictly `<24,000` bytes (evaluated *after* expanding any `@[label](path)` includes) and total `always_on` rules well below the `20,000`-token `defaultRulesBudget`.

---

## 10. Changelog

> **Changelog Policy**: This Changelog records **MAJOR (`X.0.0`)** and **MINOR (`x.Y.0`)** milestones from tagged releases only. Single bugfixes and **PATCH (`x.y.Z`, `Z > 0`)** releases are excluded.

### `v4.4.0` — Per-Project Trailer Opt-In & Always-On Local Review Log (`review-config`, `review-log`)
- **Per-Project Opt-In (`scripts/mpm-git-guard.py review-config`)**: Reads and atomically persists `.agents/mpm-config.json` (`review_trailers_in_commit: null | true | false`, states `unset | on | off`), preserving existing dict keys, rejecting malformed/non-dict/non-bool values and symlink escapes, and reporting `audit_gitignored` + `gitignore_hint` without mutating `.gitignore`.
- **Always-On Local Audit Log (`scripts/mpm-git-guard.py review-log`)**: Appends sanitized single-line reviewer-only JSONL records to `.agents/audit/review-log.jsonl` (gitignored) regardless of commit trailer opt-in, and supports `--query` filtering (`--commit` prefix, normalized `--role`, `--limit`, newest-first, explicit `corrupt_lines` count). Reuses reviewer allowlisting, deduplication, and secret scanning with zero maker/worker metadata.
- **Ask-Once Governance & Tests (`rules/00`, `rules/02` EN + RU, `tests/test_review_trailer.py`, `tests/test_guards.py`)**: Prompts once per project when `unset` before the first commit/PR/merge and persists the choice while always logging locally; adds unit, symlink-escape, filter, and contract/byte-cap coverage.

### `v4.3.0` — Reviewer-Only Audit Trailers (`mpm-git-guard.py review-trailer`)
- **Pure-Stdlib `review-trailer` CLI (`scripts/mpm-git-guard.py`)**: Validates and emits sanitized RFC-822/Git reviewer-only trailers (`Reviewed-By-Model: <role> | <model> (<effort>)`, `Review-Verdict: APPROVE`, optional `Review-Round: <N>`) in `text` or `json` (`trailers` + `git_args`) format, with strict reviewer role allowlisting, order-preserving deduplication, control-char/pipe/length checks, `--round` (`1..99`), and `SECRET_PATTERNS` scanning.
- **Reviewer-Only Governance (`rules/00-core-guardrails.md`, `rules/02-code-debug-and-critic.md`, EN + RU)**: Requires authorized post-`APPROVE` commits, PRs, and merges to record approving reviewer model/effort trailers while strictly banning maker/implementer/worker/orchestrator metadata or narratives (Mode 3 records actual dispatched alias + effort header without fabricating names).
- **Regression & End-to-End Tests (`tests/test_review_trailer.py`, `tests/test_guards.py`)**: Adds unit and real `git commit --trailer` verification plus EN+RU contract/byte-cap checks (`TestV430ReviewTrailersContract`).

### `v4.2.0` — Secure Anonymous Bug-Report Packer (`/kit-bugreport`)
- **Skill & Proactive Privacy-Annotated Offer (`skills/kit-bugreport/SKILL.md`, `rules/00-core-guardrails.md`, EN + RU)**: Triggers manually via `/kit-bugreport` or proactively only when a root cause is confirmed inside `gemini-mpm` itself (never user app code), explicitly disclosing that secrets, paths, project/client names, emails, phones, IPs, non-public URLs, and raw files are redacted/anonymized and previewed before sending.
- **2-Step Preview + Confirm Packer (`scripts/mpm-bugreport.py`)**: Drafts and redacts minimal structural JSON into a full Markdown preview (with the residual-risk caveat), blocking outbound/gh/clipboard actions unless `--confirmed` is supplied after user review. Supports secure, encrypted, anonymous submission (`--send-worker --confirmed` via `AGY_MPM_BUGREPORT_URL`), pre-filled public GitHub Issue URL (`--github-url`), `gh issue create` (`--gh-issue --confirmed`), and clipboard/local handoff (`--copy --confirmed`).
- **Secure Intake & Public Issue Template (`companions/bugreport-worker/`, `.github/ISSUE_TEMPLATE/bug_report.yml`)**: Ships an optional self-hosted receiver for validated, anonymized reports — zero embedded secrets — alongside a structured public GitHub Issue Form fallback.

### `v4.1.0` — Bundled `agy-mpm-landscape` Companion & Auto-Install
- **Bundled Zero-Dependency UI Sidecar ([`companions/landscape/`](companions/landscape/))**: Ships the read-only `agy-mpm-landscape` auxiliary pane plugin (Node.js ESM + `sidecar_sdk`, zero external npm dependencies) as a first-class bundled companion monitoring `brain/` transcripts and `.system_generated/swarm/` subagent trees with wave-scoped self-calibrating range ETAs and zero chat token overhead.
- **Unified Installer (`install.sh`)**: Automatically symlinks **both** `agy-mpm-core` and `agy-mpm-landscape` (`~/.gemini/config/plugins/agy-mpm-landscape`), adds `--no-landscape` opt-out, extends `--status` / `--doctor` (running `node --test` when Node.js is available) / `--uninstall`, warns cleanly without failing core install if Node.js is absent, and reminds users to restart Antigravity App once on first UI-plugin enable.

### `v4.0.0` — Closed-Loop `Visible Self-Check`, Multi-Orchestrator Fan-Out, Honest ETA & Hardened Guards
- **Closed-Loop Execution Accountability (`rules/03` §2.1, `rules/01`, `skills/kit-orchestration`, `scripts/stop_guard_checks.py`, EN + RU)**: Upgrades `Visible Self-Check` from a passive report footer into a mandatory closing gate across analytical/business deliverables **and every multi-agent flow completion** (`teamwork`, `/swarm`, Mode 3). Clean `PASS | N/A — <reason>` outputs exit at `0` extra turns; open `ACTION_REQUIRED` / `BLOCKED` items route to **Contour A** (in-place disposition obeying `T0` & `Zero-Fix-On-Audit`) or **Contour B** (parallel fan-out to **every** participating orchestrator with deferred orchestrator reap), enforced by a global `3/3` circuit breaker (`self-check-state.json` -> `ask_question`) and deterministic `Stop`-hook backing (`max 1` retry, `0` tokens on clean turns). *(Includes the `v3.4.0` closed-loop milestone shipped earlier the same night.)*
- **Zero-Waste Delta Re-Reviews (`DELTA_CHECK` / `SKIP` / `FULL_RESET`, `rules/01`, EN + RU)**: Replaces blind full-diff re-reads after rework with targeted `DELTA_CHECK` (`prev_findings` + `rework_diff` + real code-reference expansion) and `SKIP` for untouched critic domains, reserving `FULL_RESET` for architecture/contract rewrites or repeated `S1` failures.
- **Honest Range-Based ETA Reporting (`rules/01`, `skills/kit-orchestration/references/swarm-and-teamwork.md`, EN + RU)**: Standardizes event-driven `ETA ~X–Y min | elapsed Xm | phase P/T | N active` updates exclusively on Wave 1 launch, phase transitions, rework escalations, and user status queries — widening bounds on rework or reporting `ETA: stalled / paused` with zero 5-minute chat timer spam (pairable with the optional zero-token local companion panel `agy-mpm-landscape`).
- **AST-Hardened Safety Guards & Denoised Watchdog (`213` total tests)**: Adds AST-backed inline Python safety analysis (`scripts/python_inline_guard.py`), recursive shell false-positive hardening (`shell_guard.py`, `shell_tokens.py`, `mktemp_guard.py`, `tmpdir_guard.py` — trap `EXIT` unwinding, literal scratch vars, backtick quoting), and noise-reduced `mpm-live-watch.py` (`--max-errors 3` default, `watch_helpers.py`, `watch_transcript_io.py`, `test_guard_fp_fixes.py`, `test_live_watch_noise.py`, `test_self_check_guard.py`).

### `v3.4.0` — Closed-Loop `Visible Self-Check`, Multi-Orchestrator Fan-Out & Hardened Guards
- **Closed-Loop `Visible Self-Check` Protocol (`rules/03` §2.1, `rules/01`, `skills/kit-orchestration`, EN + RU)**: Assigns explicit per-item tags (`PASS | N/A — <reason> | ACTION_REQUIRED | BLOCKED`) on analytical/business deliverables **and after ANY multi-agent flow completion** (`teamwork`, `/swarm`, Mode 3). Clean replies exit immediately (`0` extra turns); open items trigger global `Cycle k/3` (`self-check-state.json`): **Contour A** in-place (`T0` Circuit-Breaker + `Zero-Fix-On-Audit`) or **Contour B** parallel fan-out to **every** participating orchestrator (`send_message` / `post_message` + `swarm_wait`, deferred orchestrator reap, `S1`/`S2` locks). Reaching `3/3` halts looping and escalates via `ask_question`.
- **Deterministic `Stop`-Hook Backing (`scripts/swarm-stop-guard.py`, `scripts/stop_guard_checks.py`)**: Enforces closing disposition, delegation, or escalation whenever `ACTION_REQUIRED`/`BLOCKED` items remain (max 1 retry per turn, `0` tokens on clean replies).
- **Guard, Watchdog & Re-Review Refinements (`98110d5`)**: AST-backed inline Python guard (`python_inline_guard.py`), reduced watchdog noise (`mpm-live-watch.py`, `watch_helpers.py`, `watch_transcript_io.py`), and `DELTA_CHECK` / `SKIP` / `FULL_RESET` Re-Review Mode (`rules/01`).

### `v3.3.0` — Live Source & Freshness Gate, Greenfield Bootstrap & Hardened Shell/Stop Guards
- **Live Source & Freshness Gate (`rules/{00,02,30}`, `agents/{code-critic,business-critic}`, `kit-roles`, `kit-research`, `kit-brainstorm`)**: Bans relying on training memory or outdated vendored copies for external API contracts, SDK versions, pricing, market stats, or product state. Adds `external_contracts_verified` (`[Verified Live YYYY-MM-DD]`) to HSDF / `spec-architect` / `code-critic` (`HIGH` `BLOCK` on unverified `S1` external APIs), `LIVE_CHECK_REQUIRED` for offline `TypeName="research"` subagents, a 3-tier volatility freshness table (`<=3m` live APIs/SDKs/pricing/features, `<=6–12m` benchmarks/regs, `<=24m` macro), and mandatory **Product Evolution & Changelog Checks** (`v1→v2`, shutdowns, rebrands) across EN + RU.
- **Greenfield `/kit-bootstrap --greenfield` & `TypeName="self"` Research Routing**: Empty non-git folders with no instruction files auto-switch to `--greenfield` (`--migrate` takes precedence), routing web/market discovery to network-capable `TypeName="self"` workers instead of offline `TypeName="research"` and banning `[VERIFIED]` on raw search snippets.
- **Hardened `Stop` Hook, Watchdog & Shell Substitution Guard (`178` tests)**: Adds non-`/swarm` `dangling_question` Stop guard (`stop_guard_checks.py`, linear-time regexes) and `raw_dump`/post-alert stall guards; adds per-line JSONL offsets, `transcript_full.jsonl` lookup before `exit 11`, and parent-retirement pre-checks (`watch_transcript_io.py`); handles nested `$(...)`/`${...}` in double quotes (`shell_tokens.py`) and recursively audits command substitutions & unquoted heredocs in linear time (`shell_scan_ops.py`, `shell_subst_guard.py`).

### `v3.2.0` — Go-To-Market, Client Success, Track 7 Orchestration & Business `--deep-kb`
- **On-Demand `/kit-gtm` & `/kit-clients` Skills (`skills/kit-{gtm,clients}/`)**: Adds auto-triggered and manual 4-phase commercial workflows — `/kit-gtm` (ICP/Anti-ICP tiering, Messaging Pyramid, `ICE`/`RICE` experiments, `business_calc.py` GM-adjusted payback, `MEDDPICC`/`BANT` pipeline, 4-week launch + optional Zoho CRM/Bigin/HubSpot/Canva/Docs/Sheets bridges) and `/kit-clients` (30/60/90 `TTFV` onboarding, `Green`/`Yellow`/`Red` Health Score, Churn Save Play, Value QBR, `Scope-Guard`/Change Order, `business_calc.py` `NDR`, `.agents/rules/11-*` PII guard + optional Zoho CRM/Bigin/Atlassian/Any.do/Docs/Sheets bridges), both gated by `business-critic` (`VERDICT: APPROVE`).
- **Track 7 Multi-Track Business Orchestration (`skills/kit-orchestration/references/track-7-business.md`)**: Bridges `/kit-research -> /kit-strategy -> /kit-gtm -> /kit-clients` across Wave 0 unit/confidentiality anchors, Wave 1 parallel specialists (`S1` `<frontier-model> (High)` lock on `finance-modeler` & pricing/SLA terms), and Wave 2 `business-critic` convergence.
- **`15` `/kit-roles` Presets & Business `--deep-kb`**: Adds `gtm-growth-strategist.md` and `client-success-lead.md` (`15` total role presets) and extends `/kit-bootstrap --deep-kb` with `workspace_profile: code | hybrid | business-repo` detection plus optional `business_calc.py` / `business-critic` KB checks.

### `v3.1.0` — Business Research, Strategy & Deterministic Financial Modeling Suite
- **Business Rigor Protocol (`rules/30-domain-business-rigor.md`, `trigger: model_decision`, `0` rule-body startup tokens)**: Enforces `[VERIFIED]` / `[ESTIMATED]` / `[ASSUMED]` provenance tags (`UNKNOWN` guard), stale-data flags, `Hypothesis Ledger` non-resurrection, `.agents/rules/11-*` / PII redaction, `NON-BINDING PROPOSAL` disclaimers, and `S1` `<frontier-model> (High)` escalation.
- **Deterministic Business Calculator (`scripts/business_calc.py`, `379` LOC stdlib Python >=3.8)**: Adds `unit-economics` (GM-adjusted CAC payback, `churn=0` horizon guard, 5-row sensitivity matrix), `runway-pnl` (1..36-month `bear`/`base`/`bull`, `break_even_month`, `runway_months`, `peak_funding_need`, `NDR`), and `tam-sam-som` (bottom-up funnel + `>25%` top-down divergence check), rejecting `NaN` and zero-denominator inputs cleanly.
- **On-Demand `/kit-research` & `/kit-strategy` Skills (`skills/kit-{research,strategy}/`)**: Auto-triggered or manual workflows for 5-phase market/competitor/VoC research and Lean/JTBD/GTM/OKR/AARRR/Pre-Mortem planning + 3-scenario modeling, with optional zero-cost MCP bridges (`Tavily`, `Firecrawl`, `Semrush`, `Notion`, `Stripe`, `Google Sheets`, `Looker`, `Databricks`).
- **Context-Isolated `business-critic` & `13` `/kit-roles` Presets**: Adds read-only `agents/business-critic.md` (`[read_file, run_command, manage_task, send_message]`, zero `edit_file`/`write_file`, `>=80%` confidence filter) and 3 new role presets (`market-researcher.md`, `finance-modeler.md`, `business-critic.md`).

### `v3.0.0` — Organic Ideation & Full-Lifecycle Verification
- **Organic `/kit-brainstorm` (`Organic Ideation Gate`)**: Auto-triggers 4-stage ideation (`Elephant` `>=3` options -> `Goldfish` fresh-eyes challenge -> Adaptive Owner Gate -> `3-Gate Nygard ADR` / `generative_ui` / `HSDF`) across `rules/00`, `rules/01`, `spec-architect`, and `skills/kit-brainstorm/SKILL.md`.
- **Visual & Design Critique Gate (`rules/28`, `qa-user-tester`)**: Enforces 4 UI states (`empty`, `loading`, `error`, `overflow`), 3-viewport fit (`1920x1080`, `768x1024`, `375x667`), WCAG contrast, `CLS`, `generative_ui` prototyping, and live `browser` verification grounded in `BROWSER_HOST_FACTS`.
- **Fresh-Eyes `Goldfish Pass` (`public-surface-sync`)**: Audits updated `api:`, `user_docs:`, `README`, and `--help` surfaces from a zero-prior-context perspective.
- **Negative API Matrix, Supply-Chain Pre-Check & `Hypothesis Ledger` (`rules/20`, `rules/02`, `rules/03`, `security-auditor`, `incident-verifier`)**: Enforces `400/422/401/403/404/409/408/429/504` rejection contracts, lockfile/typosquatting/install-hook/CVE checks, Comparison Matrix, and `Non-Resurrection Rule` for `FALSIFIED` hypotheses.
- **`Pre-Push Changelog Gate` (`rules/00`)**: Verifies every `MINOR` and `MAJOR` (`patch == 0`) release updates the Changelog sections in `README.md`, `README.ru.md`, and `ru/README.md`.

### `v2.14.0` — Adaptive Domain-Owner Confirmation Gate & Synthesis Deliverables
- **Adaptive Domain-Owner Gate (`Phase 2.5`)**: Silently skips when researcher confidence is `>=90%`, or batches `2–5` unresolved ambiguities into a single `ask_question` checkpoint stamped `[Verified by Owner YYYY-MM-DD]`.
- **Post-`APPROVE` Synthesis Deliverables**: Produces `.agents/knowledge/BRIEF.md` (executive brief) and `DEEP-DIVE.md` (layered system guide) strictly from verified KB files.
- **Cold-Start Comprehension Audit**: Pairs Round 1 `Fact Critic` with Round 2 blind `Cold-Start Reader` + `Comprehension Assessor` verification.

### `v2.13.0` — Deep KB Onboarding (`--deep-kb` / `--init`)
- **Multi-Agent Deep KB Pipeline**: Coordinates `Index Surveyor` -> parallel `Code Researchers` (`<=60%` CPU/RAM) -> `KB Editor` to document undocumented codebases from scratch.
- **Two-Round Verification**: Enforces independent Round 1 factual accuracy against live code and Round 2 blind readability under `Zero-Fix-On-Audit`.
- **Structured Ambiguity Ledger**: Tracks `DEAD_VS_LIVE`, `UNDOCUMENTED_WHY`, `EXTERNAL_CONTRACT`, and `OWNERSHIP_BOUNDARY` flags in `UNRESOLVED_AMBIGUITIES`.

### `v2.12.0` — `/swarm` Stop Hook Guard & Orchestration Hardening
- **Deterministic `/swarm` `Stop` Hook (`swarm-stop-guard.py`)**: Prevents silent `NO_TOOL_CALL` coordinator stalls while staying zero-token on clean turns and fail-open on Q&A/summaries/workers.
- **Tool-First `open_board` & Context Rotation**: Enforces tool-first `/swarm` dispatch before emitting `open_board`, plus coordinator rotation/escalation above `~150K` tokens.
- **Defense-in-Depth & Subagent Reaping**: Integrates `swarm_monitor` and proactive per-wave/`>=10–15` subagent cleanup rules.

### `v2.11.0` — Post-`APPROVE` Public Surface Sync & Zero-Waste Gate
- **Conditional Public Surface Sync**: Updates `external_surfaces:` (`api:`, `user_docs:`, `--help`) via preset `#10` (`public-surface-sync`) + mini `code-critic` review before commit.
- **Level A / Level B Zero-Waste Gate**: Skips at `0` tokens when `external_surfaces: none` or when accepted diffs are strictly internal.
- **Bootstrap Auto-Detection**: Discovers and populates `external_surfaces:` automatically during `/kit-bootstrap`.

### `v2.10.0` — Watchdog Hardening, Quote-Aware Shell Guard & Bidirectional Drift Protocol
- **Persistent Session `mpm-live-watch.py` (`10..20`)**: Introduces `--checkpoint`, `--after-epoch`, sliding `12: ERROR_LOOP`, hybrid `19: NO_WRITE_TILT` (`--deliverable`), and `20: WRITE_REWRITE_LOOP`.
- **Quote-Aware Shell Lexer (`shell_tokens.py`)**: Accurately parses statements, heredocs, and redirections for `PreToolUse` safety checks.
- **Bidirectional `JUSTIFICATION_CHECK`**: Replaces blind drift kills with a 1-turn proof gate (`1x EXTEND` vs `kill` + `PROMOTE_MAKER`).

<details>
<summary>Older Minor & Major Releases (v2.0.0 – v2.9.0)</summary>

- **`v2.9.0`**: `/kit-roles` (`role_preset:` boot contracts across all 3 engines), tool-masked `agents/{code-critic,incident-verifier,security-auditor}.md`, and `/kit-architecture` deep stack packs.
- **`v2.8.0`**: Unified `S1`/`S2` sensitive-domain `<frontier-model> (High)` lock, `/kit-orchestration` (Tracks 4–6), `Wiki Analyst pro`, and `/swarm` `open_board` echo.
- **`v2.7.0`**: Lightweight Prod Incident Troubleshooting Flow (`Collector -> Validator/Analyst -> Strong Reviewer`).
- **`v2.6.0`**: `Background Task Drain`, `Post-Acceptance Subagent Reap`, `exit 18` orphaned-task watchdog, and `shell_heredoc_write` shield.
- **`v2.5.0`**: Post-Task Hierarchical Wiki Sync (`run_workflow` 3-agent background pipeline in `wiki_sync_workflow.py`).
- **`v2.4.0`**: Zero-polling continuous `mpm-live-watch` (`exit 16`/`17`, `--follow-children`) and `600s` emergency fallback timer.
- **`v2.3.0`**: Portable `mpm-py` shim (`uv`/`virtualenv`/`conda`/`pyenv`), `--doctor`/`--migrate` CLI, and pre-v2 migration guide.
- **`v2.2.0`**: Pre-Dispatch `T1` trivial opt-in, Hard Veto Gate, and `PROMOTE_REVIEWER`.
- **`v2.1.0`**: Contract-First `DISPATCH`, frozen `acceptance_checks`, and Pre-Dispatch `T3` escalation.
- **`v2.0.0`**: `PreToolUse` Deletion Shield (`hooks.json`), `mpm-git-guard.py`, continuous OS watchdog, and local-branch `teamwork` commits.

</details>

---

## 11. Credits, Attribution & MIT License

### Conceptual Inspiration & Acknowledgements
- **[Bob Matsuoka (`@bobmatnyc`)](https://github.com/bobmatnyc)** and contributors to [**`claude-mpm`**](https://github.com/bobmatnyc/claude-mpm), [**`claude-mpm-agents`**](https://github.com/bobmatnyc/claude-mpm-agents), and [**`claude-mpm-skills`**](https://github.com/bobmatnyc/claude-mpm-skills) — for pioneering Caveman table-driven prompt compression, Hybrid Structured Delegation Format (HSDF), 5-phase systematic debugging, context-isolated `code-critic` review with confidence filtering, anti-tautology test inspection, bounded typed memory schemas, and 7-section session handoff logs.
- **Michael Nygard** — for lightweight Architecture Decision Records (ADRs), adapted here with a 3-gate creation filter.
- **Bertrand Meyer** — for Design by Contract preconditions, postconditions, and invariants informing the 3-Level Contract Testing Pyramid.

### License
Released under the [MIT License](LICENSE). Copyright (c) 2026 Contributors.
