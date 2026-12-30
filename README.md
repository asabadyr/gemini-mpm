<img src="assets/logo.svg" width="88" align="right" alt="agy-mpm-kit logo" />

# `gemini-mpm` (`agy-mpm-core`)

**Portable Multi-Agent Engineering, Context-Isolated Code Review & Zero-Overhead Rule Kit for Google Antigravity (IDE, Antigravity 2.0 App & `agy` CLI)**

**[🇬🇧 English](README.md) | [🇷🇺 Русский](README.ru.md)**

`v4.6.0` · **MIT License** · **Native PreToolUse + Stop Hooks & 0 Daemon Overhead** · **`~7.5K` EN / `~9.3K` RU Startup Tokens (`20K` Budget)** · **EN + RU Editions**

> **Full documentation lives in the [GitHub Wiki](https://github.com/asabadyr/gemini-mpm/wiki)** — Quick Start Guide, Architecture & Token Budget, Orchestration & Roles, Safety Hooks & Privacy, Business Suite, Installation Topologies, and complete Changelog (EN + RU).

---

`gemini-mpm` (`agy-mpm-kit`) packages multi-agent engineering discipline, market & financial rigor, and deterministic safety hooks into **100% native Google Antigravity primitives**—with zero daemon overhead or external CLI wrappers. Install once globally, scaffold thin per-repo adapters in ~90 seconds, and keep architecture, verification, and predictable model routing across every repository at **`~7.5K` EN / `~9.3K` RU startup tokens** (`~37.4%` of the `20K` budget in EN; `rules/30` adds `0` rule-body startup tokens via `model_decision`), with native **EN + RU editions** and the bundled zero-dependency [`companions/landscape/`](companions/landscape/) sidecar panel.

---

## Why `gemini-mpm`?

1. **Closed-Loop `Visible Self-Check` + `3/3` Circuit Breaker**
   Open `ACTION_REQUIRED` / `BLOCKED` items on analytical deliverables or completed multi-agent flows (`teamwork`, `/swarm`, Mode 3) drive automatic in-place resolution (`Contour A`, direct follow-up obeying inline fast-path `T0` & no-self-patching `Zero-Fix-On-Audit`) or parallel fan-out to participating orchestrators (`Contour B`, orchestrator follow-up), backed by a global `3/3` breaker (`ask_question`) and deterministic `Stop`-hook enforcement.
2. **Asymmetric Maker-Checker + `DELTA_CHECK` Re-Reviews**
   Four context-isolated, read-only critics (`code-critic`, `security-auditor`, `incident-verifier`, `business-critic`) enforce `Zero-Fix-On-Audit` (no self-patching after review) and `>=80%` confidence filtering. Post-rework audits scope to `prev_findings` + `rework_diff` (`DELTA_CHECK`) or `SKIP` untouched domains, reserving `FULL_RESET` for architecture/contract rewrites.
3. **Native `PreToolUse` Deletion Shield, `Stop` Hook & Zero-Token Telemetry**
   Stdlib `hooks.json` guards block `rm`, `git clean`, `git reset --hard`, `git push --force`, and unsafe heredocs/inline Python via AST & quote-aware shell inspection before execution, paired with `mpm-live-watch.py` (`--checkpoint`, exit codes `10..20`) and the zero-token `agy-mpm-landscape` UI sidecar.
4. **Live Source & Freshness Gate + Business Suite**
   Bans stale training-memory claims for external APIs, SDKs, pricing, and market data (`[Verified Live YYYY-MM-DD]`), while `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, and `scripts/business_calc.py` deliver provenance-tagged unit economics, 3-scenario P&L, and commercial workflows gated by `business-critic`.
5. **Reviewer-Only Audit Trailers, `review-config` & `/kit-bugreport`**
   `mpm-git-guard.py` supports per-project `review-config` opt-in (`unset | on | off`) for `Reviewed-By-Model` / `Review-Verdict` trailers while always recording sanitized entries to `.agents/audit/review-log.jsonl` (gitignored); `/kit-bugreport` packages 2-step preview-gated, redacted reports for `gemini-mpm` itself.

---

## Visual Preview

![PreToolUse Deletion Shield & Doctor Live Output](assets/demo-pretooluse-guard.gif)

*Deterministic stdlib `PreToolUse` guard blocking `git clean`, `git push --force`, and `shell_heredoc_write` before execution, paired with `--doctor` and `320` Python verification tests across `tests/`.*

![AGY MPM Kit Pipeline](assets/demo-orchestration-cycle.png)

*Full-lifecycle multi-agent pipeline: organic `/kit-brainstorm` + `--deep-kb` → bounded `Wave 1` (`<=60%` CPU/RAM) → context-isolated `code-critic` → `Post-APPROVE` Public Surface Sync & `Pre-Push Changelog Gate`.*

---

## 3-Tier Loading & Token Budget (`~7.5K` EN / `~9.3K` RU of `20K`)

Instead of loading a monolithic prompt into every turn, `gemini-mpm` splits instructions into three native Antigravity tiers:

```text
Tier 1 (~7.5K EN / ~9.3K RU of 20K budget)
  ├── rules/00..01 (always_on: Core Guardrails, Orchestration)
  └── rules/02..04 (model_decision, description-only at startup: Maker-Checker, Forensics, Knowledge)
Tier 2 (0 startup tokens — lazy glob & model_decision triggers)
  ├── rules/20..28 (9 language & stack packs: Tests/Contracts, Python, TS/JS, Go, Rust, SQL, K8s, JVM/.NET, UI)
  └── rules/30     (Business & Financial Rigor — model_decision, 0 rule-body startup tokens)
Tier 3 (0 startup tokens — invoked on demand)
  ├── skills/kit-*/ (14 workflows + 15 role presets + Track 4–7 playbooks)
  └── agents/*.md   (4 read-only tool-masked critics)
Hooks & Companions (0 chat tokens — OS-level enforcement & live UI)
  └── hooks.json + scripts/* + companions/landscape/ (agy-mpm-landscape sidecar)
```

---

## 2-Minute Quick Start

**1-Command CLI Install (EN edition, no `git clone`):**

```bash
agy plugin install https://github.com/asabadyr/gemini-mpm
```

**Full Installer (Single-Symlink `EN`/`RU` Switching, Python Pinning & `agy-mpm-landscape`):**

```bash
git clone https://github.com/asabadyr/gemini-mpm.git ~/Projects/gemini-mpm
cd ~/Projects/gemini-mpm

./install.sh --lang en                  # Default EN core + agy-mpm-landscape UI sidecar
# ./install.sh --lang ru                # Native Russian core + agy-mpm-landscape
# ./install.sh --lang en --no-landscape # Core rules/hooks only (skip UI sidecar)
./install.sh --doctor                   # Verify symlinks, Python shim & guard/landscape health
```

> `./install.sh --lang en|ru` manages a single active edition symlink (`agy-mpm-core`) to prevent double-loading, pins the resolved Python interpreter (`~/.gemini/config/agy-mpm-core.env`) for GUI Dock launches, and symlinks `companions/landscape/` unless `--no-landscape` is passed. Restart the Antigravity App once after enabling `agy-mpm-landscape`. Need a quick tour or model sync? Run `/kit-help` anytime or `/kit-models refresh` to force-refresh the 7-day model registry.

### Which Command Should I Run First?

| Existing Project State | Recommended Command | What Happens on Step 1 |
|---|---|---|
| **Large project with NO AI docs/memory** | `/kit-bootstrap --deep-kb` | Read-only scan -> 1 confirmation -> `Index Surveyor` + `Code Researchers` + `Phase 2.5` Owner Gate + 2-round KB verification + `BRIEF.md` / `DEEP-DIVE.md` |
| **Project with existing AI rules** (`CLAUDE.md`, `.cursorrules`, `GEMINI.md`) | `/kit-bootstrap --migrate` | Backs up legacy rules to `scratch/rule-migration-backup/` and migrates losslessly without silent overwrites (`--migrate --deep-kb` adds verified KB) |
| **Small library / CLI** (`<5` modules) | `/kit-bootstrap --lite` | Scaffolds a minimal `GEMINI.md` + `.agents/` adapter after read-only discovery & 1 confirmation |
| **Already bootstrapped repo needing a deep KB** | `/kit-wiki-sync --init` | Runs the full Deep KB Onboarding pipeline directly on top of your existing adapter |

### Day-to-Day Slash Commands (`14` Skills)

| Command | Purpose |
|---|---|
| `/kit-bootstrap` | Onboard repos (`--lite`, `--full`, `--migrate`, `--deep-kb`, `--greenfield`) with `external_surfaces:` detection |
| `/kit-brainstorm` | 4-stage ideation (`Elephant` diverge -> `Goldfish` fresh-eyes -> Owner Gate -> `3-Gate Nygard ADR` / `HSDF`) |
| `/kit-architecture` | God-file audit (`>400/600` LOC), DRY extraction, SOLID/OOP patterns & 12-stack deep guides |
| `/kit-orchestration` | Tracks 4–7 playbooks (Deploy, Schema/Backfills, Deep Forensics, Business Campaigns) & `teamwork`/`/swarm` |
| `/kit-roles` | `15` portable `role_preset:` boot contracts + `define_subagent` tool-mask recipes |
| `/kit-wiki-sync` | 3-agent background doc/KB sync (`Analyst -> Editor <-> Reviewer`), plus `--init` Deep KB alias |
| `/kit-handoff` | Pause/resume sessions via redacted `.agents/handoffs/LATEST.md` & distill `/learn` lessons |
| `/kit-models` | Manage the 3-slot model registry (`refresh`, `status`, `approve`, `override`, `clear`) with `7d` TTL |
| `/kit-help` | Plain-language guide to all `14` skills grouped by goal (`/kit-help [start\|code\|models\|business\|safety]`) |
| `/kit-research` | 5-phase market, competitor, pricing & VoC research with `[VERIFIED]` tags & `business-critic` gate |
| `/kit-strategy` | Lean/BMC Canvas, JTBD, OKRs/AARRR, Pre-Mortem & 3-scenario P&L via `scripts/business_calc.py` |
| `/kit-gtm` | ICP/Anti-ICP tiering, `ICE`/`RICE` channels, `MEDDPICC`/`BANT` pipeline & 4-week launch plan |
| `/kit-clients` | 30/60/90 `TTFV` onboarding, `Green`/`Yellow`/`Red` Health Score, Save Play, QBR & `Scope-Guard` |
| `/kit-bugreport` | 2-step preview-gated, redacted bug-report packer for confirmed `gemini-mpm` plugin defects |

See the full [Quick Start Guide](https://github.com/asabadyr/gemini-mpm/wiki/Quick-Start-Guide) for `--migrate`, GUI Dock Python pinning, `--doctor`, and `--check-projects`.

---

## Documentation & Full Guides (GitHub Wiki)

Detailed architecture diagrams, token budgets, 15 role presets, hook internals, and installation topologies live in the bilingual GitHub Wiki:

| Guide | Topics Covered |
|---|---|
| **[Home & Overview](https://github.com/asabadyr/gemini-mpm/wiki)** | Core philosophy, key capabilities, audience routing, skill/agent quick reference, and EN/RU map |
| **[Quick Start Guide](https://github.com/asabadyr/gemini-mpm/wiki/Quick-Start-Guide)** | CLI/full install, `/kit-bootstrap` modes, `--deep-kb` pipeline, `--doctor`, day-to-day commands |
| **[Architecture & Token Budget](https://github.com/asabadyr/gemini-mpm/wiki/Architecture-and-Token-Budget)** | Monolith vs tiered loading, `~7.5K` EN / `~9.3K` RU budget breakdown, 3-level contract pyramid, `S1`/`S2` matrix |
| **[Orchestration & Roles](https://github.com/asabadyr/gemini-mpm/wiki/Orchestration-and-Roles)** | 3 execution modes, `teamwork`/`/swarm`, `Closed-Loop Visible Self-Check`, `DELTA_CHECK`, 15 `/kit-roles` presets |
| **[Safety Hooks & Privacy](https://github.com/asabadyr/gemini-mpm/wiki/Safety-Hooks-and-Privacy)** | `PreToolUse` Deletion Shield, AST/shell guards, `Stop` hook, `mpm-live-watch`, `review-config`/`review-log`, `/kit-bugreport` |
| **[Business Suite](https://github.com/asabadyr/gemini-mpm/wiki/Business-Suite)** | `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, Track 7, `business_calc.py`, `business-critic` |
| **[Installation Topologies & Customization](https://github.com/asabadyr/gemini-mpm/wiki/Installation-Topologies-and-Customization)** | 4 multi-project topologies (`realpath`), `mpm-py` runtime pinning, custom stack rules (`29-*`), `<24KB` caps |
| **[Changelog](https://github.com/asabadyr/gemini-mpm/wiki/Changelog)** | Complete release history from `v2.0.0` through `v4.4.x` |

---

## Compact Capability Map

| Layer | Components | Highlights |
|---|---|---|
| **Rules** | `rules/00..04`, `20..28`, `30` | Caveman-compressed (table-compressed) core (`00..04`), `9` zero-idle `glob` domain packs (`20..28`), `model_decision` business rigor (`30`, `0` startup rule-body tokens) |
| **Skills (`14`)** | `skills/kit-*/` | `/kit-bootstrap`, `/kit-brainstorm`, `/kit-architecture`, `/kit-orchestration`, `/kit-roles` (`15` presets), `/kit-handoff`, `/kit-wiki-sync`, `/kit-models`, `/kit-help`, `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, `/kit-bugreport` |
| **Critics (`4`)** | `agents/*.md` | Tool-masked read-only reviewers: `code-critic`, `security-auditor`, `incident-verifier`, `business-critic` (`>=80%` confidence filter) |
| **Hooks & Tools** | `hooks.json`, `scripts/`, `companions/landscape/` | `destructive-cmd-guard.py` + AST/shell scanners, `swarm-stop-guard.py`, `mpm-live-watch.py`, `mpm-git-guard.py`, `business_calc.py`, `mpm-bugreport.py`, `agy-mpm-landscape` UI sidecar |
| **Editions** | `plugin.json`, `ru/plugin.json` | Native EN + RU editions (`agy-mpm-core v4.6.0; agy-mpm-core-ru v4.6.0; MIT`), single-symlink switching via `./install.sh --lang en\|ru` |

For native Russian plugin details see [`ru/README.md`](ru/README.md); for the zero-dependency live subagent/ETA panel see [`companions/landscape/`](companions/landscape/).

### Context-Isolated Read-Only Critics (`agents/`, `4` Agents)

| Critic Agent | Scope & Responsibility | Guardrails |
|---|---|---|
| `code-critic` | Audits diffs, call chains, test quality, and standing rules | Read/run-only (`0` repo writes), `>=80%` confidence filter, `DELTA_CHECK` |
| `security-auditor` | Audits OWASP, STRIDE, multi-tenant isolation, and supply-chain lockfiles/CVEs | Read/run-only (`0` repo writes), `>=80%` confidence filter |
| `incident-verifier` | Verifies Stage 3 incident & Track 6 forensics against raw `evidence.md` | Read/run-only (`0` repo writes), 6-point analytical check |
| `business-critic` | Audits market research, pricing, financial models, and PII/SLA exposure | Read/run-only (`0` repo writes), `business_calc.py` math verification |

---

## Upgrading, Diagnostics & Test Verification

```bash
git pull origin main && ./install.sh --lang en   # Refresh symlinks after pulling updates
./install.sh --status                             # Show active edition, Python pin & landscape status
./install.sh --doctor                             # Validate hooks, shims & run landscape node --test
./install.sh --check-projects ~/Projects/*        # Audit existing repo adapters for compatibility
python3 -m unittest discover -s tests -p "test_*.py"  # Run all 320 Python guard & contract tests
```

---

## Changelog

> **Changelog Policy**: Records **MAJOR (`X.0.0`)** and **MINOR (`x.Y.0`)** milestones; single bugfixes and **PATCH (`x.y.Z`, `Z > 0`)** releases are excluded (full history in the [Changelog Wiki](https://github.com/asabadyr/gemini-mpm/wiki/Changelog)).

### `v4.6.0` — Built-In Lazy Model Refresh, `/kit-models` & `/kit-help`
- **Built-In 7-Day Lazy Refresh & `install.sh` Integration**: Initializes `~/.gemini/config/mpm-models.json` during install/migrate and checks registry freshness (`[OK]`/`[INFO]`/`[WARN]`) in `--doctor`, refreshing lazily when stale (`7d` TTL) across `320` Python tests.
- **`/kit-models` Skill (`refresh` | `status` | `approve` | `override` | `clear`)**: Exposes force live catalog refresh, slot status inspection, explicit `frontier` upgrade approvals, and per-slot overrides via `scripts/mpm-models.py`.
- **`/kit-help` Skill & Post-Install Onboarding Card**: Adds a goal-grouped plain-language guide to all `14` skills (`/kit-help [topic]`) plus quick-command onboarding prompts in `install.sh` and `/kit-bootstrap`.

### `v4.5.0` — Dynamic 3-Slot Model Registry (`mpm-models.py`)
- **Zero-Hardcoded-Model 3-Slot Architecture (`FAST` / `WORKHORSE` / `FRONTIER`)**: Replaces static model literals across EN + RU `rules/`, `skills/`, and `agents/` with portable tier slots and fail-closed `FRONTIER` locks for `S1`/`S2` and critic roles.
- **Pure-Stdlib Registry CLI (`scripts/mpm-models.py`)**: Manages `~/.gemini/config/mpm-models.json` (`init | ingest | approve | override | resolve | status | diff`) with a `7d` TTL, transitive `replaces` deprecation resolution, and `user_overrides`.
- **Verification Coverage (`tests/test_mpm_models.py`)**: Adds `13` unit and security tests (`319` total Python tests) covering schema validation, fail-closed locks, and override/deprecation resolution.

### `v4.4.0` — Per-Project Trailer Opt-In & Always-On Local Review Log (`review-config`, `review-log`)
- **Per-Project Opt-In (`scripts/mpm-git-guard.py review-config`)**: Atomically reads and persists `.agents/mpm-config.json` (`unset | on | off`), rejecting malformed inputs and symlink escapes while reporting `audit_gitignored` without mutating `.gitignore`.
- **Always-On Local Audit Log (`scripts/mpm-git-guard.py review-log`)**: Appends sanitized reviewer-only JSONL records to `.agents/audit/review-log.jsonl` (gitignored) with `--query` filtering (`--commit`, `--role`, `--limit`) and ask-once governance in `rules/00` & `rules/02`.

### `v4.3.0` — Reviewer-Only Audit Trailers (`mpm-git-guard.py review-trailer`)
- **Pure-Stdlib `review-trailer` CLI**: Validates and emits sanitized RFC-822/Git trailers (`Reviewed-By-Model`, `Review-Verdict: APPROVE`, optional `Review-Round`) with strict reviewer role allowlisting and `SECRET_PATTERNS` scanning.
- **Reviewer-Only Governance (`rules/00`, `rules/02`, EN + RU)**: Records approving reviewer model/effort on authorized commits, PRs, and merges while strictly banning maker/worker/orchestrator metadata.

### `v4.2.0` — Secure Anonymous Bug-Report Packer (`/kit-bugreport`)
- **2-Step Preview-Gated Packer (`skills/kit-bugreport`, `scripts/mpm-bugreport.py`)**: Triggers manually or on confirmed `gemini-mpm` defects, redacting secrets, paths, emails, IPs, and project names into a full Markdown preview requiring `--confirmed` before submission.
- **Flexible Delivery (`companions/bugreport-worker/`, `.github/ISSUE_TEMPLATE/bug_report.yml`)**: Supports optional anonymous encrypted submission (`AGY_MPM_BUGREPORT_URL`), pre-filled GitHub Issue URLs, `gh issue create`, or clipboard handoff.

### `v4.1.0` — Bundled `agy-mpm-landscape` Companion & Auto-Install
- **Zero-Dependency UI Sidecar ([`companions/landscape/`](companions/landscape/))**: Read-only Node.js ESM auxiliary pane monitoring `brain/` transcripts and `.system_generated/swarm/` trees with wave-scoped range ETAs and zero chat token cost.
- **Unified Installer (`install.sh`)**: Automatically symlinks both `agy-mpm-core` and `agy-mpm-landscape` (opt-out via `--no-landscape`) and extends `--status`, `--doctor`, and `--uninstall`.

<details>
<summary>Older Minor &amp; Major Releases (v2.0.0 – v4.0.0)</summary>

- **`v4.0.0` / `v3.4.0`**: Closed-loop `Visible Self-Check` (`Contour A`/`B`, `3/3` breaker, `Stop` guard), `DELTA_CHECK` / `SKIP` / `FULL_RESET`, event-driven range `ETA`, AST inline-Python & denoised watchdog (`mpm-live-watch.py`).
- **`v3.0.0` – `v3.3.0`**: Live Source & Freshness Gate, Business Suite (`/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, Track 7, `business_calc.py`, `business-critic`), organic `/kit-brainstorm`, Visual & Design Critique Gate (`rules/28`), and `Pre-Push Changelog Gate`.
- **`v2.0.0` – `v2.14.0`**: `PreToolUse` Deletion Shield, `mpm-git-guard.py`, `Post-APPROVE` Public Surface Sync, `/swarm` `Stop` hook, `--deep-kb` / `--init` with `Phase 2.5` Owner Gate & `BRIEF.md` / `DEEP-DIVE.md`, `/kit-roles`, and `run_workflow` `/kit-wiki-sync`.

</details>

---

## Credits, Attribution & MIT License

- **[Bob Matsuoka (`@bobmatnyc`)](https://github.com/bobmatnyc)** and contributors to [**`claude-mpm`**](https://github.com/bobmatnyc/claude-mpm), [**`claude-mpm-agents`**](https://github.com/bobmatnyc/claude-mpm-agents), and [**`claude-mpm-skills`**](https://github.com/bobmatnyc/claude-mpm-skills) — for pioneering Caveman table-driven prompt compression, Hybrid Structured Delegation Format (HSDF), 5-phase systematic debugging, context-isolated `code-critic` review with confidence filtering, anti-tautology test inspection, bounded typed memory schemas, and 7-section session handoff logs.
- **Michael Nygard** — for lightweight Architecture Decision Records (ADRs), adapted here with a 3-gate creation filter.
- **Bertrand Meyer** — for Design by Contract preconditions, postconditions, and invariants informing the 3-Level Contract Testing Pyramid.

Released under the [MIT License](LICENSE). Copyright (c) 2026 Contributors.
