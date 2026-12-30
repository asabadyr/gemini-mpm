---
name: kit-bootstrap
description: "Bootstrap, refresh, or migrate a repository's Antigravity Project Adapter (--lite for small libs/CLIs, --full for production/multi-service workspaces, --migrate for lossless cross-agent rule migration, --deep-kb for multi-agent Deep KB Onboarding with Adaptive Owner Confirmation Gate, Two-Round Fact + Cold-Start verification, and BRIEF.md + DEEP-DIVE.md deliverables, --greenfield for empty workspaces with 0 source, manifest, or instruction/rule files and no .git) by scanning stack manifests, legacy rules, and git history."
---

# `/kit-bootstrap` — Project Adapter Scaffolder & Migrator (`--lite` | `--full` | `--migrate` | `--deep-kb` | `--greenfield`)

Scaffold, smart-merge, or losslessly migrate into a thin **Tier-2 Project Adapter** (`GEMINI.md` or `AGENTS.md`, `.agents/rules/10-*`, `.agents/knowledge/*`) in ~90 seconds while leaving **Tier-1 Universal Core** rules inside the global `agy-mpm-core` plugin.

## Execution Modes & Auto-Switch
- **`--lite`**: Single library, CLI, script collection, or small utility (`<5` modules, no cluster/cloud rollout traps).
- **`--full`**: Production service, multi-repo/monorepo, K8s/cloud infra, or confidential client/multi-tenant workload.
- **`--migrate`**: Lossless discovery, triage, and consolidation of pre-existing rules and cross-agent instruction files.
- **`--deep-kb`**: Multi-agent Deep KB Onboarding (alias `/kit-wiki-sync --init`) for large existing codebases, hybrid repos, or business/GTM/client-ops workspaces with zero prior AI docs/memory. Runs `--full`/`--migrate` scaffold first if missing, then executes [`./references/deep-kb-onboarding.md`](./references/deep-kb-onboarding.md) (Surveyor classifying `workspace_profile` -> parallel `Code` / domain `Researchers` logging `UNRESOLVED_AMBIGUITIES` -> **Phase 2.5 Adaptive Owner Gate** [silent skip at `>=90%` confidence; else 1 batched confirmation `<90%`, tagged `[Verified by Owner YYYY-MM-DD]`] -> `KB Editor` -> **Round 1 Fact Critic** [+ mandatory `<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py` & `business-critic` for `hybrid`/`business-repo`] + **Round 2 Blind Cold-Start Reader & Comprehension Assessor** -> **Post-APPROVE `.agents/knowledge/BRIEF.md` + `DEEP-DIVE.md`**).
- **`--greenfield`**: Empty workspace (0 source, manifest, or instruction/rule files and no `.git`). Distinguishes two sub-paths:
  - *Pure adapter init*: scaffold a minimal `--lite` adapter and offer `git init` after 1 batched `ask_question`.
  - *Product/project intro* asking for market research, architecture, BRD, or plan: launch **parallel Mode 3 `invoke_subagent(TypeName="self", Model="flash"|"pro")`** discovery tracks (`Model="flash"` for quick discovery / `Model="pro"` for deep synthesis; in Mode 2 use `<frontier-model> (Medium)` since Mode 3 only accepts `flash_lite|flash|pro|inherit`; note `TypeName="research"` runs offline with NO web access, and native `/swarm` requires explicit user `/swarm` due to `disable-model-invocation: true`) — do **NOT** run all web searches inline in the Main Agent.
- **Auto-Switch Guard**: If any existing instruction or rule files (`GEMINI.md`, `CLAUDE.md`, `.cursorrules`, `.agents/rules/*.md`, etc.) are detected during discovery, `/kit-bootstrap` **automatically upgrades to `--migrate` mode first** to prevent accidental overwrites or duplicate rule injection! Otherwise, if `<workspace>` is empty (0 source, manifest, or instruction/rule files and no `.git`), auto-switch to **`--greenfield`**.

---

## Mandatory Safety & Anti-Duplication Rules (`🔴`)
1. **Zero Duplicate Rule Injection (`realpath` Invariant)**: Antigravity deduplicates rules strictly by resolved physical path (`realpath`), and Global + Workspace rules are **cumulative**. **NEVER** `cp` Universal Core rules (`00..04`, `20..28`) into `<workspace>/.agents/rules/` while `agy-mpm-core` is enabled! (If setting up a shared team repo for coworkers without the plugin, either symlink via `ln -s` locally or advise toggling `[agy-mpm-core](customization://agy-mpm-core)` off.)
2. **Lossless Backup Gate**: Before modifying or creating any adapter file, copy every existing or discovered instruction file preserving relative paths into `<appDataDir>/brain/<conversation-id>/scratch/rule-migration-backup/`.
3. **Never Revert Dirty Working Trees**: Inspect `git status -s` read-only; never discard or stage pre-existing user changes.
4. **Reference-Aware Reading Protocol (`🟡`)**: Adhere to `Read-Once` (no duplicate unchanged reads) and hand off exact `read_anchors` in subagent briefs (`Explorer -> Developer`). Real code references (`imports`, base classes, interfaces, callers/callees) and codebase-wide similarity/DRY analysis are **explicitly unrestricted**.

---

## Step 1: Fast Read-Only Workspace & Rule Discovery

### 1. Git Topology Check
- Check whether `<workspace>/.git` exists (`Single/Monorepo Git Root`) or whether `.git` directories live inside child folders `<workspace>/*/.git` (`Multi-Repo Non-Git Umbrella` — critical for `Workspace: inherit` subagent protocol!).

### 2. Stack, Toolchain & External Surface Scan
- Check indicator files: `package.json` + lockfile, `tsconfig.json`, `pyproject.toml` / `uv.lock`, `go.mod`, `Cargo.toml`, `Makefile` / `.mise.toml` / `Taskfile.yml`, `Dockerfile` / `docker-compose.yml`, Kubernetes YAML / Helm / Terraform `.tf`, and CI configs (`.github/workflows/`, `.gitlab-ci.yml`, `bitbucket-pipelines.yml`, etc.).
- **Business / Hybrid Workspace Detection (`workspace_profile:`)**: Scan for non-code/commercial knowledge roots (`pitch/`, `financials/`, `pricing/`, `gtm/`, `sales/`, `customers/`, `proposals/`, `qbr*`, `sla*`, `clients/`, `finance/`, `*.csv`, `*.xlsx`) alongside or in place of code manifests to classify `workspace_profile: code | hybrid | business-repo` (adapting `--deep-kb` slices and `business-critic` checks accordingly).
- **Auto-Detect `external_surfaces:` (`v2.11.0`)**: Scan paths/manifests for external APIs (`openapi*`, `swagger*`, `proto/`, `graphql/`, REST/gRPC/gateway routes) and user-facing docs (`docs/`, in-app `help*`, `onboarding*`, `i18n/` locales, integration guides, CLI `--help`) to set `external_surfaces: api: ... | user_docs: ...` or `external_surfaces: none`.
- Run `git log --oneline -20` (on root `.git` or 2–3 primary sub-repos) to infer branch/release conventions.

### 3. Exhaustive Legacy & Cross-Agent Rule Discovery
Scan for all instruction and agent rule files across the workspace:
- **Antigravity / Gemini**: `GEMINI.md`, `AGENTS.md` (root & nested subdirs), `.agents/rules/*.md`, legacy `.agents/workflows/*.md`.
- **Claude Code**: `CLAUDE.md`, `.claude/**`.
- **Cursor**: `.cursorrules`, `.cursor/rules/**`.
- **Windsurf / Codeium**: `.windsurfrules`.
- **OpenAI / Codex / Other Agents**: `CODEX.md`, `.remember/**`.
- **General Docs**: AI/agent instruction sections in `CONTRIBUTING.md`.

### 4. Mode Determination
- If user explicitly specified `--migrate` OR if any instruction/rule files from Step 1.3 were found, proceed in **`--migrate` mode** (takes precedence over `--greenfield`).
- Else if `<workspace>` is **empty (0 source, manifest, or instruction/rule files and no `.git`)**, auto-switch to **`--greenfield`** (minimal `--lite` + `git init` offer for pure adapter init; parallel Mode 3 `invoke_subagent(TypeName="self", Model="flash"|"pro")` tracks for product/project intros requesting market research, architecture, BRD, or plan — `Model="flash"` for quick discovery / `Model="pro"` for deep synthesis; `<frontier-model> (Medium)` in Mode 2; never `TypeName="research"`, which has no network access).
- Otherwise, pick `--lite` (small app/library) or `--full` (multi-module, cluster, or cloud deployment).

---

## Step 2: Lossless Backup & 4-Bucket Triage Matrix

When in `--migrate` mode (or refreshing an existing adapter):

### 1. Lossless Backup Gate
Copy every discovered instruction file preserving its relative path into:
`<appDataDir>/brain/<conversation-id>/scratch/rule-migration-backup/`
*(e.g., `scratch/rule-migration-backup/GEMINI.md`, `scratch/rule-migration-backup/.cursor/rules/api.md`).*

### 2. 4-Bucket Triage Matrix
Categorize discovered rules across 4 buckets and formulate the triage summary:

| Bucket | Content Type | Migration Action | Target Destination |
|---|---|---|---|
| **Bucket 1: Universal Core Duplicates** | Generic guardrails, clean-code/LOC/DRY/OOP rules, 3-strike stop, item-by-item coverage, dirty-tree git protection, secret patterns, maker-checker ladders, test anti-tautology | **DROP / OMIT** (already provided globally by `agy-mpm-core` `00..04`, `20..28`) to save prompt budget | Omitted from repo adapter |
| **Bucket 2: Behavioral Conflicts** | Rules conflicting with core safety (e.g. auto-committing without staging, bypassing verification, altering untouched WIP, mock-only test mandates) | **HIGHLIGHT & RESOLVE** via user question (default to keeping safe core behavior while accommodating true repo-specific needs) | Reconciled in adapter |
| **Bucket 3: Always-On Identity & Red Lines** | Repo purpose, directory/sub-project map, single-path canonical commands (`install`, `lint`, `typecheck`, `test`, `build`), top 3–5 non-negotiable `🔴` Red Lines, project-specific Subagent/teamwork Velocity-Optimized 5-Role Matrix (`Orchestrator`, `Researcher/Analyst`, `Developer/Tester`, `Reviewers of all kinds`, `Task Setter/Interviewer`), `S1`/`S2` sensitive-domain `<frontier-model> (High)` lock (`02` §4), Track 4–6 `/kit-orchestration` routing (Deploy/Rollout, Schema/Backfills at `<frontier-model> (High)`, Cross-Repo/Transcript Forensics), deterministic 1–3 file routing away from `teamwork` (`Mode 3` / `/swarm`), `/swarm` + `open_board` preference when live multi-worker UI visibility matters, Tool-First `/swarm` `open_board` sequencing (`swarm add/model/post_message` + `swarm_wait` BEFORE launch prose + `open_board`) + `swarm_pane` + `hooks.json` `Stop` guard (`swarm-stop-guard.py`) + `swarm_monitor` (`~15m` dormancy note) + `/swarm` context rotation (`~150K` tokens / `~250–300` steps / post-compaction -> `/kit-handoff pause` or `/compact` + `pro High` coordinator), Pre-Execution Complexity Triage (`T0 Simple Q&A` vs `teamwork`/`swarm` Research/Audit & `T0` Circuit-Breaker), Promote-on-Review ladder, Milestone Child Visibility & nested `teamwork` leaf `conversation://<id>` links (inspect descendant transcripts on status checks instead of treating `waiting_for_dependents` `Sentinel` silence as a hang), single persistent mpm-live-watch (--checkpoint --follow-children, codes 10..20 incl. sliding ERROR_LOOP 12, hybrid NO_WRITE_TILT 19 --no-write-sec/--deliverable, WRITE_REWRITE_LOOP 20) + pre-sleep manage_task(list) check + JUSTIFICATION_CHECK drift protocol + 600s emergency fallback strictly in background orchestrators (0 timers on root Main Agent; note Antigravity default Queue Mode queues follow-ups while child runs—use Send Now Alt+M, Send Immediately in Settings, /btw, or Split View Cmd+D), subagent background task drain (manage_task list+kill before handoff), proactive per-wave & `>= 10–15` threshold subagent reaping (manage_subagents kill on finished non-rework/stale entries, NEVER killing active teamwork Sentinel while grandchildren run), strict zero-repo-write boundary for code-critic, safe <=60% CPU/RAM bounded parallelism (ban `pytest -n auto`, `1/K` swarm split, 4 BLAS `*_NUM_THREADS=1` vars), and Pre-Wave Snapshot + Scope-Escape Kill Switch | **MIGRATE & CONDENSE** into a clean, thin always-on instruction file | `<workspace>/GEMINI.md` (or shared `<workspace>/AGENTS.md`) without frontmatter (`~1.8–3.8 KB`) |
| **Bucket 4: Ops, Subdir Rules, Lore & Workflows** | CI/CD pipelines, K8s/cloud rollouts, namespace maps, secret scripts, DB traps, sub-project specifics, compliance/confidentiality, persistent architectural lore | **SPLIT & STRUCTURE** into specialized rules, knowledge base, or modern skills | `.agents/rules/10-project-operations.md` (`model_decision`), optional `11-project-confidentiality.md` (`always_on`), optional `12-<subproject>.md` (`trigger: glob` + `globs: "**/<subdir>/**"`), `.agents/knowledge/{00-INDEX,memories,active-tasks,postmortems}.md`; convert `.agents/workflows/*.md` to `.agents/skills/<name>/SKILL.md` |

---

## Step 3: Single Confirmation via `ask_question`

Present a structured discovery summary and call `ask_question` **once** before touching workspace files:

1. **Adapter Profile & Migration Plan**:
   - For `--migrate`: List discovered files, Bucket 1 dropped duplicates, Bucket 2 resolved conflicts, and proposed Bucket 3 & 4 files.
   - For fresh `--lite` or `--full`: Present topology, detected stack, canonical commands, and proposed red lines.
2. **Repo Collaboration Mode Selection**:
   - `(Recommended) Solo / Antigravity repo`: Commit thin Project Adapter directly to Git.
   - `Personal overlay on shared repo`: Add `GEMINI.md` and `.agents/` to `.git/info/exclude` ONLY when `<workspace>/.git` exists as a real Git directory (never create a fake `.git/info/exclude` in a non-git multi-repo umbrella root, where root adapter files are already outside child git repos!) to keep zero footprint in team VCS.
   - `Multi-tool team (Claude + Cursor + Antigravity)`: Create shared root `AGENTS.md` + `.agents/rules/10-*` and maintain lightweight pointer files for other tools.
   - `Team repo with existing .agents/rules/`: Warn about `realpath` cumulative rule injection; recommend keeping repo rules and toggling `[agy-mpm-core](customization://agy-mpm-core)` off for this workspace, never copying core files.
3. **Include `11-project-confidentiality.md`?**: (`always_on` non-disclosure rules for private/client/cloud workloads).
4. **Role -> Exact Model + Effort Matrix & Watchdog Controls**: Confirm preservation or definition of the Velocity-Optimized 5-Role Matrix (`Orchestrator`, `Researcher/Analyst`, `Developer/Tester`, `Reviewers of all kinds`, `Task Setter/Interviewer`) for `teamwork`/`swarm`, `S1`/`S2` sensitive-domain `<frontier-model> (High)` lock (`02` §4), Track 4–6 `/kit-orchestration` routing, deterministic 1–3 file routing away from `teamwork` (`Mode 3` / `/swarm`), `/swarm` + `open_board` preference when live UI worker visibility matters, Tool-First `/swarm` `open_board` sequencing (`swarm add/model/post_message` + `swarm_wait` BEFORE launch prose + `open_board`) + `swarm_pane` + `hooks.json` `Stop` guard (`swarm-stop-guard.py`) + `swarm_monitor` (`~15m` dormancy note) + `/swarm` rotation (`~150K` tokens / `~250–300` steps / post-compaction -> `/kit-handoff pause` or `/compact` + `pro High` coordinator), Pre-Execution Complexity Triage & `T0` Circuit-Breaker, single persistent mpm-live-watch (--checkpoint --follow-children, codes 10..20 incl. sliding ERROR_LOOP 12, hybrid NO_WRITE_TILT 19 --no-write-sec/--deliverable, WRITE_REWRITE_LOOP 20) + pre-sleep manage_task(list) check + JUSTIFICATION_CHECK drift protocol + 600s emergency fallback strictly in background orchestrators (0 timers on root Main Agent; note Antigravity default Queue Mode queues follow-ups while child runs—use Send Now Alt+M, Send Immediately in Settings, /btw, or Split View Cmd+D), subagent background task drain, proactive per-wave & `>= 10–15` threshold subagent reaping (excluding active `teamwork` `Sentinel`), strict zero-repo-write boundary for code-critic, milestone child & nested `teamwork` leaf links, and pre-wave snapshot controls when configuring multi-agent workflows.

- **Red-Line Rule (`🔴`)**: **NEVER** end a turn promising clarifying questions (e.g., *"answer a few questions"*) without actually emitting the **`ask_question`** tool call (or, only if `ask_question` is unavailable, list numbered `?` questions directly).

Wait for user response before writing any workspace files.

---

## Step 4: Scaffold & Populate Project Adapter

Read templates from `./resources/` and write concrete repo values (zero `{{...}}` or `<...>` placeholders left behind!):

### A. Core Adapter Files
1. **`<workspace>/GEMINI.md`** (from [`./resources/GEMINI.lite.md`](./resources/GEMINI.lite.md) or [`./resources/GEMINI.full.md`](./resources/GEMINI.full.md), or `<workspace>/AGENTS.md` for multi-tool setups):
   - **Plain Markdown ONLY — NO YAML frontmatter** (must not contain `---` metadata header).
   - Target `~1.8–3.8 KB`: Workspace Identity + `agy-mpm-core` adapter note, **`external_surfaces: api: ... | user_docs: ...`** (or **`external_surfaces: none`**, populating `{{EXTERNAL_SURFACES}}` from Step 1.2), Top 3–5 `🔴` Project Red Lines (Git & Subagent/`teamwork` Topology with Velocity-Optimized 5-Role Matrix, `S1`/`S2` sensitive-domain `<frontier-model> (High)` lock, Track 4–6 `/kit-orchestration` routing, deterministic 1–3 file routing away from `teamwork`, `/swarm` + `open_board` preference for live UI visibility, Tool-First `/swarm` `open_board` sequencing + `swarm_pane` + `Stop` guard `swarm-stop-guard.py` + `swarm_monitor` [`~15m` dormancy] + `>150K`/`~250–300`-step rotation & `pro High` escalation, Pre-Execution Triage & `T0` Circuit-Breaker, Lightweight Prod Incident Flow `03` §5, Promote-on-Review, Zero-Fix-On-Audit, Milestone Child Visibility & nested leaf `conversation://<id>` links, single persistent `mpm-live-watch` + `JUSTIFICATION_CHECK` + 600s fallback in background orchestrators / 0 root timers / Queue Mode `Send Now` `Alt+M`, background task drain & proactive per-wave / `>=10–15` threshold reap [excluding active `Sentinel`], strict zero-repo-write `code-critic`, `<=60%` CPU/RAM bounded parallelism, Pre-Wave Snapshot, `Read-Once` + `read_anchors` + `/kit-roles` `role_preset:`, conditional `Post-APPROVE Public Surface Sync` per `01` §4, and async `/kit-wiki-sync` [`Wiki Analyst = pro`] per `04` §5), Directory/Sub-Project Map table, Single-Path Canonical Commands, and `.agents/knowledge/` links.
2. **`<workspace>/.agents/knowledge/memories.md`** (from [`./resources/memories.template.md`](./resources/memories.template.md)):
   - Seed with 3–5 verified facts discovered in Step 1 (topology, test runner, deploy target) under the standard 5-section FIFO header (`CRITICAL`, `Environment`, `Decisions`, `Patterns`, `Gotchas`, `<=4 KB`).
3. **Git Integration & `>= 2.12.2` Migration Checklist**:
   - If `Personal overlay` selected: append `GEMINI.md`, `AGENTS.md`, and `.agents/` to `<workspace>/.git/info/exclude` ONLY when `<workspace>/.git` exists as a real Git directory (never create a fake `.git/info/exclude` in a non-git multi-repo umbrella root, where root adapter files are already outside child git repos!).
   - If `Solo / Team` selected and `<workspace>/.git` exists: append `.agents/handoffs/` and `.agents/teamwork/` to `<workspace>/.gitignore` (idempotently ensuring both directories are present while preserving existing lines).
   - **v2.8.0–v2.12.2 Migration Checklist (`--migrate`)**:
     * **Proactive Per-Wave Subagent Reaping & Nested `teamwork` Visibility (`v2.12.2`)**: Verify adapters reflect proactive per-wave/`>= 10–15` threshold `manage_subagents(kill)` reaping (do not wait for final `APPROVE`; keep ONLY active `running` workers or `WARM_FIX`-paused makers; kill `waiting_for_dependents` ONLY on stuck/finished workers and NEVER active `teamwork` `Sentinel` with live grandchildren), nested leaf `[Role](conversation://<child-id>)` links in `teamwork` updates + descendant transcript checks on `waiting_for_dependents` status queries, and recommending `/swarm` (`open_board`) when live multi-worker UI visibility matters.
     * **`/swarm` Coordinator `Stop` Hook, Tool-First Sequencing & Context Rotation (`v2.12.0`)**: Verify adapters reflect Tool-First `/swarm` `open_board` sequencing (`swarm add/model/post_message` + `swarm_wait` BEFORE launch prose + `open_board`), `hooks.json` flat `Stop` hook (`./scripts/mpm-py ./scripts/swarm-stop-guard.py`, zero clean-turn tokens, coordinator-only via `swarm.json` + `members.json`), `swarm_monitor` defense-in-depth (`~15m` dormancy note), and `🟡` session rotation (`/kit-handoff pause` + fresh session or `/compact` above `~150K` context tokens, `~250–300` steps, or post-compaction, plus `pro High` coordinator escalation).
     * **Conditional `Post-APPROVE Public Surface Sync` (`v2.11.0`)**: Auto-detect external APIs (OpenAPI/Swagger/REST/gRPC/GraphQL) and user-facing docs (help, onboarding, `i18n/`, integration guides, CLI `--help`), declare **`external_surfaces: api: ... | user_docs: ...`** (or **`external_surfaces: none`**) in `GEMINI.md`, and wire `01` §4 Level A/B zero-waste skip gate + `public-surface-sync` (`kit-roles` #10) synchronously after core `code-critic APPROVE` (before local commit and async `/kit-wiki-sync`).
     * **Bounded `<=60%` CPU/RAM Multi-Core Parallelism (`v2.10.1`)**: Verify test/batch runners cap workers at `<=60%` CPU (`cpu_cap = max(1, math.floor((os.cpu_count() or 2) * 0.6))`) & `<=60%` free RAM (`ram_cap`), pin `OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`, split `60%` budget across concurrent `swarm` workers (`cpu_cap // active_heavy_workers`), and ban `pytest -n auto` / `(os.cpu_count() or 2) - 1` (`--maxWorkers=60%`, `cargo test -j <cpu_cap>`, `go test -p <cpu_cap>`).
     * **Persistent Session Watchdog, `exit 20` & Bidirectional Drift Protocol (`v2.10.0` / `v2.10.1`)**: Verify adapters reference single persistent `mpm-live-watch.py` (`--parent-transcript <self.jsonl> --follow-children --checkpoint <scratch>/watch-state.json`), pre-sleep `manage_task(list)` check on Mode 3 / `PROMOTE_MAKER`, `--deliverable` for Collectors/Analysts (no `--read-tilt 999`), codes `10..20` (`20: WRITE_REWRITE_LOOP`, sliding `12: ERROR_LOOP`, hybrid `19: NO_WRITE_TILT`, JSON-decoded `18: ORPHANED_CHILD_TASKS`, safe intra-command `mktemp -d` cleanup `11`), `JUSTIFICATION_CHECK` drift protocol (`10,11,14..18` immediate kill vs `12,13,19,20` 1x `EXTEND` w/ `--after-epoch` or `kill` + `PROMOTE_MAKER`), and `600s` emergency fallback strictly in background orchestrators with `0` `schedule` timers on root Main Agent.
     * **Role Pre-Tuning Library (`/kit-roles`), Tool-Masked Agents & Deep Stack Packs (`v2.9.0`)**: Verify adapters reference `/kit-roles` (`role_preset:` boot contracts across `/swarm`, `teamwork`, and `invoke_subagent`), tool-masked read-only verifiers (`code-critic`, `incident-verifier`, `security-auditor`), and `/kit-architecture` deep stack packs (`stack-deep-dives.md`).
     * **Sensitive-Domain Frontier Lock, Tracks 4–6 & Swarm UI Echo (`v2.8.0`)**: Verify adapters reflect unified `S1`/`S2` sensitive-domain `<frontier-model> (High)` lock (`02` §4), `/kit-orchestration` Tracks 4–6 (Deployment & Infra Rollout with Pre-Flight + Prod Gate + deterministic Deploy Runner halt-on-error + `frontier High` Verify; Schema/Backfills at `frontier High`; Cross-Repo/Transcript Forensics with redacted `search_targets.json`), deterministic 1–3 file routing away from `TypeName="teamwork"` (immutable graph) to Mode 3 or `/swarm`, mandatory verbatim `/swarm` `open_board` echo + `swarm_pane`, Stage 1 `Data Collector` bounded queries & PII/secret scrubbing (`03` §5), and `Wiki Analyst` upgraded to `pro`.
     * **Production Incident Troubleshooting Flow (`v2.7.0`)**: Verify incident troubleshooting uses the lightweight sequential pipeline (`03` §5: `Data Collector` [facts only into `scratch/<slug>/evidence.md`, 0 sweeps/sub-workers] -> `Validator & Root-Cause Analyst` [Gate A completeness with max 2 re-collect loops, Gate B targeted `Grep-Before-Read` code lookups] -> `Strong Reviewer / Verifier` [audits evidence accuracy & production invariants]), preventing heavy uncoordinated parallel sweeps and blind multi-service 50-file scans before raw cluster/DB facts are collected.
     * **Pre-Execution Complexity Triage & T0 Circuit-Breaker (`v2.6.1`)**: Verify instructions enforce 1-step triage before tool execution: `T0` is strictly restricted to simple Q&A (1 wave `<=3` quick reads; zero scripts/probes/tracing); multi-track research (`>=2` questions), compute/stat forensics (scripts/probes), or large audits (`>400` LOC) route immediately to Mode 2 (`teamwork` / `swarm`) + adversarial Checker, aborting inline execution via `T0 Circuit-Breaker` if round 1 exceeds `<=3` reads.
     * **PreToolUse & Stop Hooks + Shell-Heredoc Write Shield (`v2.6.0` / `v2.12.0`)**: Verify `hooks.json` executes via the portable `./scripts/mpm-py` wrapper (which pins `Python >= 3.8` stdlib-only in `~/.gemini/config/agy-mpm-core.env` or kit `.venv`, preventing breakage when project `.venv`s activate or when launching from GUI IDE Dock with empty `PATH`), intercepting destructive commands (`PreToolUse`), enforcing `force_ask` on `shell_heredoc_write` outside temp/scratch, and guarding `/swarm` coordinator exits (`Stop` -> `swarm-stop-guard.py`).
     * **Gitignore Hygiene**: Ensure `.agents/teamwork/` and `.agents/handoffs/` are both ignored in `.gitignore`.
     * **Post-Approve Deploy/Verify Delegation (`v2.6.2`)**: Verify heavy post-`APPROVE` operations (`build / Cloud Build / docker build / kubectl rollout / multi-route live verify` >30–60s) run via delegated `Deploy/Verify Runner` subagent rather than running inline in Main Agent.
     * **Strict Zero-Repo-Write Boundary for Code Critic (`v2.6.2`)**: Verify `code-critic` enforces read-only audit posture with zero file creation/redirection (`>` / `tee`) in repo working tree via `run_command` (stdout diffs or `/tmp/` only).
     * **Background Task Drain & Proactive Per-Wave Subagent Reap (`v2.6.0` / `v2.12.2`)**: Verify subagent workflows mandate `Background Task Drain` (`manage_task list+kill` before handoff) and proactive per-wave/`>= 10–15` threshold `manage_subagents(kill)` reaping (reap finished non-rework/stale entries immediately instead of waiting for final `APPROVE`; kill `waiting_for_dependents` ONLY on stuck/finished workers, never active `teamwork` `Sentinel` while grandchildren run) to avoid UI `~20`-entry truncation and parent queue locks.
     * **Zero-Fix-On-Audit (`v2.4.2`)**: Verify Main Agent and background orchestrators never directly edit source code, tests, or configuration after Checker `BLOCK`/`WARN`; always obey `Rework Routing` (`WARM_FIX` to existing Maker, `PROMOTE_MAKER` to fresh promoted Maker) and re-audit until `APPROVE`.
     * **Post-Task Wiki Sync (`v2.5.0`)**: In repositories with `.agents/knowledge/`, verify post-task wiki sync triggers non-blocking `run_workflow` (`<mpm-scripts>/wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) after task `APPROVE` / `PASS` via `/kit-wiki-sync` (Analyst -> Editor <-> Reviewer 3-agent flow per `04` §5).
     * **Honest Queue & Send Now Guidance (`v2.5.1`)**: Note that while removing timers from root Main Agent prevents artificial wakeups, Antigravity's default Queue Mode queues follow-up messages while child subagents/`teamwork` run. Advise users to click **`Send Now`** (`Alt+M`) on a queued message, set **`Send Immediately`** under `Settings > Conversations > Queued Messages`, ask side questions via **`/btw <question>`**, or use Split View (`Cmd+D` / `Cmd+Shift+D`); note that updating Antigravity App to `>= v2.36.0` (from `v2.34.0`) fixes `Send Now` draft/focus bugs.
     * **Multi-Project Check Reminder**: Remind the user they can audit all existing local repositories at once by running `./install.sh --check-projects ~/Projects/*` from the kit repository.

### B. Extended Files for `--full` and `--migrate`
1. **`<workspace>/.agents/rules/10-project-operations.md`** (from [`./resources/10-project-operations.template.md`](./resources/10-project-operations.template.md)):
   - `trigger: model_decision` — CI/CD pipelines, K8s/cloud rollout commands, namespace maps, secret retrieval scripts, and analytical query traps.
2. **`<workspace>/.agents/rules/11-project-confidentiality.md`** *(when selected)* (from [`./resources/11-project-confidentiality.template.md`](./resources/11-project-confidentiality.template.md)):
   - `trigger: always_on` — cloud project isolation, tenant/client/PII redaction, internal stack confidentiality.
3. **Sub-Project Rules `<workspace>/.agents/rules/12-<subproject>.md`** *(if needed)*:
   - `trigger: glob` + `globs: "**/packages/backend/**"` — use Antigravity's exact plural YAML frontmatter key with a single quoted comma-separated string, mandatory `**/` prefix, and zero `{a,b}` braces (NEVER singular `glob:`!).
4. **Knowledge Base Files `<workspace>/.agents/knowledge/{00-INDEX.md, active-tasks.md, postmortems.md}`** (from [`./resources/00-INDEX.template.md`](./resources/00-INDEX.template.md), [`./resources/active-tasks.template.md`](./resources/active-tasks.template.md), [`./resources/postmortems.template.md`](./resources/postmortems.template.md)):
   - Create missing files. If `00-INDEX.md` already exists, smart-merge authority tables and knowledge links.
5. **Convert Legacy Workflows**:
   - If legacy `.agents/workflows/<name>.md` files were found, migrate them into `.agents/skills/<name>/SKILL.md` with proper frontmatter (`name`, `description`).

---

## Step 5: Mandatory Lossless Verification Gate (`code-critic`)

When migrating from existing rule files or smart-merging:
1. Invoke the adversarial **`code-critic`** subagent (`Model="pro"` or `inherit`, `Effort: High`):
   - Supply the backup directory path `<appDataDir>/brain/<conversation-id>/scratch/rule-migration-backup/` and the newly generated adapter files.
   - Task: Audit all migrated adapter files against the pre-migration originals to verify:
     - **0 project-specific invariants or red lines dropped.**
     - **0 canonical commands, test scripts, or rollout commands omitted.**
     - **0 critical regexes, namespace mappings, or architectural links lost.**
     - **0 Universal Core duplicates injected into `.agents/rules/`.**
2. If `code-critic` returns `BLOCK` or `WARN` for missing invariants, patch the adapter files and re-verify before completing.

---

## Step 6: Verify & Report
1. Verify exact file sizes with `wc -c`: confirm every `.agents/rules/*.md` is `<24,000` bytes.
2. Verify frontmatter syntax (`GEMINI.md` must have **no** frontmatter; rules must have valid `trigger:`).
3. Check `git status -s` to verify clean staging boundary.
4. Present clickable `file://` links to all created/updated adapter files and a concise post-migration summary.
5. **Required Post-Bootstrap Quick-Reference (`--lite` | `--full` | `--migrate` | `--deep-kb` | `--greenfield`)**: End every `/kit-bootstrap` completion report (regardless of mode) with this concise quick-reference snippet:
   - `/kit-help` — plain-language guide to all plugin commands
   - `/kit-models status` / `/kit-models refresh` — check or force-refresh the 3-slot model registry
   - `/kit-brainstorm` / `/kit-architecture audit` / `/kit-handoff` — key daily workflows
