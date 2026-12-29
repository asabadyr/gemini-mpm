---
trigger: model_decision
description: "Activate when writing or refactoring code, designing modules, refactoring giant/duplicated files, applying OOP/design patterns, debugging errors or test failures, reviewing diffs, or dispatching Maker and Adversarial Checker (Code Critic) subagents."
---

# Code Hygiene, 5-Phase Debugging & Adversarial Critic (`02`)

## 1. Engineering Constraints, Modularity & Architecture (`🔴`)

### 1.1. Core Call-Chain & Constraint Principles
| Principle | Enforcement |
|---|---|
| **Ban Import-Time Side Effects** | Module top-level imports **MUST NEVER** open DB/network sockets, spawn background loops/threads, read unguarded secrets, or mutate disk/env |
| **Provided Artifacts Are Constraints** | Existing tests, fixtures (`conftest.py`, seed data), and public schemas are binding contracts: fix production code when existing tests fail—**NEVER** weaken assertions, delete failing tests, or shadow fixtures unless specs explicitly changed |
| **Whole Call-Chain Walk** | Trace `Entrypoint -> Caller/Orchestrator -> Callee -> DB/External Side-Effect -> Return/Error Handling` end-to-end before coding or approving a fix |
| **Contracts Before Bodies** | Specify preconditions, postconditions, invariants, and error surfaces before writing bodies (skip ceremony only on `<=20` LOC non-auth/crypto hotfixes) |
| **Safe Bounded Multi-Core Batching (`🟡`)** | For slow CPU-bound local test/batch scripts (`>15–30s` independent items), shard across `<=60%` CPU & free RAM (`cpu_cap = max(1, math.floor((os.cpu_count() or 2) * 0.6))`, `spawn`, `OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`, swarm budget split across concurrent workers, disjoint outputs, deterministic merge) per `20`/`21`—never `pytest -n auto` or `(os.cpu_count() or 2) - 1` |

### 1.2. Production Mainline vs Prototype/Scratch Calibration
| Context / Scope | Allowed Architecture & Enforcement |
|---|---|
| **Production Mainline**<br>*(DEFAULT whenever ambiguous)* | `src/`, `app/`, `pkg/`, `internal/`, `lib/`, services. Requires full SOLID/OOP/DI boundaries, hard LOC & complexity caps, zero copy-paste duplication, proven design patterns over ad-hoc branching, full `code-critic` enforcement. |
| **Prototype / Scratch / One-Off** | `scratch/`, `scripts/oneoff*`, user-labeled throwaway PoC/spike. Single cohesive file (`<200-300` LOC) allowed without speculative factories/DI; **MUST NEVER** be imported by or merged into mainline production code without modularization. **Repo-Root Scratch Ban**: NEVER create scratch/spike/helper scripts in repository root—use `<scratch_dir>` (e.g. `<appDataDir>/scratch/<slug>/` or `mktemp -d`); track any required repo-root additions in `created_paths.txt` (never blanket cleanup). |

### 1.3. Hard Modularity, Size & Complexity Caps (Mainline Code)
| Scope | Thresholds & Guardrails |
|---|---|
| **File** | Plan modular split at **`400` LOC**, hard cap **`600` LOC** (ban `600+` LOC God files). |
| **Class / Struct / UI Component** | **`<=300` LOC** (`<=200` LOC for UI components), strict Single Responsibility (`SRP`). |
| **Function / Method** | Target **`<=30` LOC**, hard cap **`50` LOC**; Cyclomatic Complexity **`<=10`**; Max nesting depth **`<=3`** (enforce guard clauses / early returns over arrow-spaghetti). |

### 1.4. Search-Before-Create & DRY Deduplication
| Principle | Action |
|---|---|
| **Search First & One Implementation** | Grep/search existing modules, helpers, and services *before* writing new code; **One Implementation Per Feature** (delete superseded inline/dead code immediately). |
| **Consolidation Thresholds** | Extract reusable functions/collaborators when **`2+` blocks share `>80%` similarity** in the same domain, when shared logic is **`>=30` LOC**, or **`>50%` structural similarity** across modules. |
| **Anti-Wrong-DRY Guard** | Never merge distinct business domains that merely share incidental 5-line shapes, and never merge test-only helpers into production modules. |

### 1.5. OOP, SOLID, Composition & Code-Smell Patterns
Apply to solve concrete smells, never speculative YAGNI; cross-reference `/kit-architecture`.

| Code Smell / Structural Defect | Required Design Pattern / Architecture Fix |
|---|---|
| Deep Inheritance | **Composition over Inheritance** (inheritance depth `<=2`; prefer interfaces/`Protocol`/traits + injected collaborators). |
| Hidden Side-Effects / Global State | **Constructor/Parameter Dependency Injection (DI)** (ban instantiating concrete DB/HTTP/SDK clients or mutating global state inside domain classes). |
| `3+` repeated `if/elif`/`switch` branches on type/provider/status | **Strategy / Polymorphic Handler Registry / Dispatch Map**. |
| Domain logic coupled to SQL/ORM/NoSQL queries | **Repository**. |
| External 3rd-party API/SDK models leaking into domain | **Adapter / Anti-Corruption Layer (ACL)**. |
| Complex multi-variant object creation | **Factory / Builder**. |
| Cyclic service dependencies (`A -> B -> C -> A`) | **Domain Events / Pub-Sub**. |
| Cascading slow upstream failures | **Circuit Breaker / Bulkhead + Timeout**. |
| Cross-cutting logging/caching/retry/auth | **Decorator / Middleware** instead of copy-pasted wrappers. |

## 2. HSDF Delegation Prompt Template (`🟡`)
Structure subagent prompts with compact headers + exact paths/errors (never compress file paths, line numbers, tool names, or stack traces):
```yaml
tier: T1 | T2a | T2b | T3
role_profile: "<role-profile: e.g. fast-workhorse High | frontier Medium | frontier High>" # optional exact role profile (teamwork/swarm)
Effort: Low | Medium | High
task: "<one-sentence objective>"
scope_allowlist: ["exact/path/file1.ts", "exact/path/file1.test.ts"]
knowledge_refs: ["GEMINI.md", ".agents/knowledge/00-INDEX.md", ".agents/knowledge/memories.md"]
external_contracts_verified: ["<service/sdk: live endpoint or official docs URL @ version (YYYY-MM-DD)>"] # optional; required when touching external APIs/SDKs
read_anchors: ["exact/path/file1.ts:120-185 (Class.method -> ref)"] # optional exact line/symbol anchors
file_contracts: # Per-File Acceptance Checklist (touchpoints, boundary specs, schema keys)
  - path: "exact/path/file1.ts"
    touchpoints: ["sibling branch 1 (e.g. registration)", "sibling branch 2 (e.g. drop/cleanup handler)"]
    boundary_specs: ["exact HTTP/error codes (e.g. 400 vs clamp)", "None/NaN/empty input handling"]
    schema_keys: ["exact JSON keys", "CSV/XLSX columns"]
acceptance_checks: # Frozen Stage 3.5 Gate (pre-written immutable commands/assertions + lint/typecheck; NEVER weaken/bypass)
  - "<immutable test/verification command or test file outside worker write scope>"
  - "<mandatory linter/typecheck command>"
scratch_dir: "<appDataDir>/scratch/<slug>/" # shared multi-agent scratch path (never parent brain/<uuid>/)
contracts: ["<pre/postconditions, invariants, untouched constraints>"]
forbidden_ops: ["edits outside scope_allowlist", "git checkout/reset/clean", "destructive shell/DB/cluster ops"] # optional explicit red lines
observable: "<exact command/HTTP/DB/file output that proves runtime behavior>"
return: ["git diff --stat", "verbatim lint/typecheck/test stdout", "observable proof"]
context: |
  <concise background, relevant .agents/knowledge/ pointers, raw error logs>
```

### 2.1. Pre-Handoff Anti-Facade Self-Audit & Contract-Allowlist Parity (`🟡`)
Before reporting completion or handing off to Checker, Maker **MUST** run:
1. **Working-Tree Parity & Contract-Allowlist Alignment**: Confirm `git status -s` stays strictly within `baseline + scope_allowlist`. Orchestrators MUST list any authorized helper split file explicitly in `scope_allowlist` (never mention optional helper files in `contracts`/`context` while omitting them from `scope_allowlist`). Prefer incremental `edit_file` updates over repeated full `write_file` overwrites (`mpm-live-watch.py` flags `>=3` same-path `write_file` overwrites + `>=2` failures/oscillation via `exit 20: WRITE_REWRITE_LOOP`).
2. **Anti-Facade Check**: Check that zero hardcoded verdicts, mock numbers, or placeholder metrics exist in report/summary generators or deliverables.
3. **Frozen Gate Execution**: Execute all `acceptance_checks` verbatim (confirming test count `> 0`, zero silent skips on target code, and passing lint/typecheck). Maker **MUST NEVER** weaken, rewrite, or bypass frozen `acceptance_checks`!
4. **Background Task Drain (`🔴`) & `JUSTIFICATION_CHECK`**: Before sending the final `send_message` report or handing off to Checker, Maker **MUST** call `manage_task(Action="list")` and `kill` every leftover non-daemon background task so the subagent never blocks in `state: "waiting_for_dependents"`. If Orchestrator sends a `JUSTIFICATION_CHECK`, reply in `<=5` lines via `send_message` ONLY (`0` extra reads/writes/commands). Before yielding after Mode 3 / `PROMOTE_MAKER` dispatch, Orchestrator MUST verify `manage_task(list)` holds a live `--checkpoint` watchdog.
5. **External API Live-Contract, Dependency & Negative-Contract Pre-Check**: Before designing, implementing, or modifying code touching an external HTTP/WS/RPC/chain API, webhook, auth/signing schema, or newly added/bumped SDK, verify **(a)** live API version/schema endpoint (if reachable, e.g., `/version`, OpenAPI/GraphQL, official status), **(b)** latest official SDK repo/release/changelog (protocol version, signing/auth payloads, deprecations, breaking migrations — **never** trust training memory!), and **(c)** pinned manifest/lockfile version vs upstream changelog, recording `[Verified Live YYYY-MM-DD]` in `external_contracts_verified` (offline `TypeName="research"` emits `LIVE_CHECK_REQUIRED`; unverified claims tagged `UNKNOWN`). Also verify manifest-to-lockfile hash/version parity, typosquatting & install-hook safety, ecosystem vulnerability audit (`pip-audit` / `npm audit` / `cargo audit` / `govulncheck` if installed), and the `rules/20` Negative API Contract Matrix (`400/422`, `401/403`, `404`, `409`, bounded timeout/rate-limit with zero partial state mutation) before Checker handoff.

## 3. 5-Phase Systematic Debugging Gate (`🔴`)
Never guess-and-patch. Walk all 5 phases sequentially:
| Phase | Required Action | Anti-Pattern Banned |
|---|---|---|
| **1. Reproduce** | Trigger failure deterministically on demand and capture verbatim error/state | Editing code before observing a reproducible failure |
| **2. Isolate** | Narrow fault boundary via `git bisect`, minimal input, or binary search across layers | Changing multiple variables at once |
| **3. Root Cause** | Trace corrupted value/state backward through callers to the exact origin invariant break | Stopping at the crash line instead of where bad state entered |
| **4. Fix Cause** | Repair the broken invariant at its source and verify all callers in the call chain | Symptom-masking `try/catch`, null-coalescing over corrupt state, arbitrary sleeps, or blind retries |
| **5. Regression Test** | Add a deterministic test that **fails without the fix** and passes with the fix | Closing a bug fix without regression coverage |

## 4. Context-Isolated Adversarial Checker (`code-critic`) Protocol (`🔴`)
- **Anchoring-Bias Isolation**: Dispatch `code-critic` (or independent `pro`/`inherit` Checker) with **ONLY**:
  1. User requirement & acceptance criteria,
  2. Interface/data contracts,
  3. `git diff` / `git status -s` & touched files,
  4. Verbatim lint/typecheck/test output,
  5. Exact **runtime observable** to verify.
  **STRIP** the Maker's narrative rationale, excuses, and commit prose so the Critic evaluates evidence unanchored.
- **Confidence Filter & Verdict Matrix**:
  - Report **only** findings with **`>=80%` confidence** (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`).
  - **`CRITICAL` or `HIGH` finding** (Correctness, Call-Chain, Architecture/DRY/Modularity, Concurrency, Tests, Git/Deletion Hygiene, Security) => **mandatory `VERDICT: BLOCK`** → route localized mechanical slips via warm `send_message` (`WARM_FIX`); escalate invariant/structural defects or bounced retries via **`PROMOTE_MAKER`** (fresh `+1/+2` tier unanchored Maker / `swarm{model}` / `teamwork` `iterN+1` `<frontier-model> (High)` per `01` §2.2–§2.3 & `/kit-orchestration`; Reviewers stay `<frontier-model> (High)` except `T1` Opt-In).
  - **Explicit Checker BLOCK Triggers (`🔴`)**: Flag any self-weakened acceptance script/test, hardcoded facade metric/verdict, missed sibling touchpoint in modified files (per `file_contracts`), or linter/typecheck failure (`>=80%` confidence) => **mandatory `HIGH`/`CRITICAL` `BLOCK`**.
  - **`MEDIUM` / `LOW` only** => `VERDICT: WARN` (or `APPROVE` when clean).
- **Zero-Fix-On-Audit & Mandatory Rework Routing (`🔴`)**:
  Once a task enters delegation (`Maker -> Checker` via `invoke_subagent`, `teamwork`, or `swarm`), **NEITHER the Main Agent NOR an Orchestrator/Coordinator may directly edit source code, tests, or configuration to fix Checker `BLOCK` or `WARN` findings**.
  - **Ban on `T0` Rationalization**: The `T0` Inline (`<20` LOC) rule NEVER applies to audit rework—even if findings appear to be small typos, single-line assertion adjustments, or isolated import fixes—unless the user explicitly commands the Main Agent in-turn to patch directly. Self-patching by Main Agent or Orchestrator breaks context boundaries, bypasses verification rigor, and triggers compilation/test loops.
  - **Mandatory `Rework Routing` Execution**: Always execute Checker's designated rework routing:
    1. `WARM_FIX`: Route ONLY to the existing Maker via `send_message(Recipient=conversationId)`.
    2. `PROMOTE_MAKER`: Spawn a fresh promoted Maker (`+1/+2` model tiers) with an unanchored handoff (stripped failed narratives). Never downgrade to `WARM_FIX` or attempt direct self-edits.
    3. `PROMOTE_REVIEWER`: Escalate Reviewer to `<frontier-model> (High)` upon detecting code/logic diffs or Hard Veto touchpoints.
  - **Mandatory Round-Trip Re-Audit**: After every rework cycle, re-dispatch the Checker until reaching an explicit `VERDICT: APPROVE` (or non-blocking cosmetic `WARN`) before reporting task completion to the user.
  - **Staged Base-Code vs Post-Sync Audit (`Post-APPROVE Public Surface Sync`)**: During base-code review (when `Post-APPROVE Public Surface Sync` is staged next per `01` §4 and the prompt did not demand inline doc/help updates), do NOT `BLOCK` solely on un-updated downstream help or API-doc files; during post-sync mini-audit, verify 100% parity between the accepted core `git diff` and updated `external_surfaces:` (`api:` / `user_docs:` / `i18n/` / `--help`), zero mutations to already-approved core logic, and passing doc/contract checks.
- **`S1` Unified Sensitive-Domain `frontier High` Escalation & Hard Veto Matrix (`🔴`)**:
  Unconditionally lock **Maker + Reviewer to `<frontier-model> (High)` (`pro High`), ZERO `T1`/`T2` downgrade**, for ALL diffs or tasks touching these **6 sensitive domains**:
  1. **Concurrency, Lifecycle & Locks**: `Mutex`, `RwLock`, `asyncio.Lock`, `Semaphore`, shutdown hooks, signal/reconnect loops, worker teardown.
  2. **Security, Auth, Crypto & Tenant Boundaries**: JWT/sessions, RBAC, tenant scoping (`tenantId`, `companyId`), encryption/key paths, `.env`/secrets/PII, subprocess/shell/SQL query builders.
  3. **Financial, Trading, Execution & Risk Math**: order sizing, position/leverage/margin limits, slippage/fees/PnL, risk guards, rate limits, batch-vs-streaming parity, dedup keys, non-causal lookahead checks.
  4. **Data, Storage & Stateful Infrastructure**: SQL/Mongo/ClickHouse schemas, migrations, DDL, non-ephemeral backfills (NO `workhorse` backfill loophole — Track 5), indices, TTLs, ORM transactional bounds, K8s/Docker/Terraform/CI-CD/reverse-proxy/PVCs/RBAC/NetworkPolicy/Secret Manager (*only* Track 4 deterministic `Deploy Runner` runs `workhorse High` with strict halt-and-escalate on failure; Pre-Flight & Post-Deploy Verify stay `frontier High`).
  5. **Outbound Irreversible External Side-Effects**: compliance/customer email/message senders, live exchange order/settlement APIs, IAM/DNS/billing/Secret Manager mutations.
  6. **Meta-Safety, Guards & Hooks**: `hooks.json`, `destructive-cmd-guard.py`, `mpm-git-guard.py`, `mpm-live-watch.py`, `00-core-guardrails.md`.
- **`S2` One-Way Upward Floor Escalator & `T1` Trivial Opt-In Gate (`🔴`)**:
  - **One-Way Floor Rule (`S2`)**: During triage/`Explorer`, any path/import/diff-hunk match (`auth|jwt|crypto|tenant|RwLock|Mutex|ALTER TABLE|kubectl|replicas|order_size|risk_limit|smtp|secret`) **unconditionally forces `<frontier-model> (High)`**. Because omission bugs (e.g., forgetting `tenantId` or an auth guard) leave **zero keyword hits**, `S2` is strictly a **one-way upward floor** — zero hits NEVER authorize downgrading domain/API/DB handlers to `T1`!
  - **Strict `T1` Opt-In (`<fast-workhorse-model> (Low)` / `flash_lite Low` + `<frontier-model> (Low)` Reviewer)**: Permitted ONLY when ALL 4 pass: (1) pure non-executable docs, comments, copy, translations, or static metadata bumps (`<=3–5` files; `<20` LOC single-file goes to `T0`), (2) ZERO runtime logic, API, parser, SQL, or state diffs, (3) ZERO `S1` Hard Vetoes, (4) deterministic automated `acceptance_checks` (`json.load`, `wc -c`, `grep`, markdown lint). Any lowered Reviewer seeing runtime logic or `S1` diffs MUST **`BLOCK`** with **`Rework Routing: PROMOTE_REVIEWER -> <frontier-model> (High)`** (+ `PROMOTE_MAKER`).
- **Gate 6 — Deletion Shield & Local-Commit Audit (`🔴`)**:
  Run `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py audit --repo . --baseline <scratch>` (where `<mpm-scripts> = ${AGY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}/agy-mpm-core/scripts`) and verify `git diff --diff-filter=D`: any unapproved deletion of tracked files or missing baseline untracked files is a **`CRITICAL` `BLOCK`**. For completed `teamwork` runs, verify that commits are staged via explicit paths, verified clean via `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py secret-scan`, and made **strictly to local branch with zero unexpected push**.
- **Reviewer-Only Audit Trailers (Commit / PR / Merge) & Local Log (`🟡`)**:
  After Checker `APPROVE`, check `.agents/mpm-config.json` via `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py review-config --repo .`: if **`unset`**, ask the user once whether to include reviewer-only trailers in commit/PR/merge messages or keep them local-only, then persist with `review-config --trailers on|off`. If **`on`**, generate trailers via `review-trailer --reviewer "<role>:<model>:<effort>" --verdict APPROVE [--round N]` (repeat `--reviewer` for e.g. `code-critic` + `security-auditor`; `--format json` emits safe `git_args`; format: `Reviewed-By-Model: <role> | <model> (<effort>)`, `Review-Verdict: APPROVE`, optional `Review-Round: <N>`, auditable via `git log --format='%(trailers:key=Reviewed-By-Model)'`). If **`off`**, keep commit/PR/merge messages free of AI trailers. **Always** (both `on` and `off`) append the local reviewer-only entry via `review-log --repo . --reviewer "<role>:<model>:<effort>" --verdict APPROVE [--round N]` to `.agents/audit/review-log.jsonl` (keep `.agents/audit/` in `.gitignore`; query via `review-log --query [--commit <prefix>] [--role <role>] [--limit N]`). **Strict Ban**: **NEVER** record maker/implementer/worker/orchestrator model, tier, effort, or narrative in commits, PR descriptions, merges, or logs. In Mode 3 coarse routing when exact model/effort isn't exposed, record the actual dispatched alias + effort header (e.g. `pro (High)`) — never fabricate exact names.
- **Mandatory OWASP + Multi-Tenant Security Escalation Triggers**:
  Any diff touching **auth/JWT/sessions**, **crypto/key handling**, **SQL/NoSQL query construction**, **shell/subprocess exec**, **file paths/uploads**, **deserialization**, or **tenant isolation boundaries** automatically triggers an explicit injection, authz-bypass, secret-exposure, and cross-tenant data-leak audit inside Checker review (`CRITICAL`/`HIGH` => `BLOCK`).
