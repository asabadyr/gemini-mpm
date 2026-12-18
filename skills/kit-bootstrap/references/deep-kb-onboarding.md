# Deep KB Onboarding (`/kit-bootstrap --deep-kb` | `/kit-wiki-sync --init`)

Onboard large existing repositories that have **zero prior AI memory or documentation** into a verified hierarchical `.agents/knowledge/` knowledge base backed by live-code citations, an **Adaptive Domain-Owner Confirmation Gate (`Phase 2.5`)**, a **Mandatory Two-Round Fact + Cold-Start Comprehension Gate (`🔴`)**, and **Post-APPROVE Human-Readable Deliverables (`BRIEF.md` & `DEEP-DIVE.md`)**.

```mermaid
flowchart TD
    P0["Phase 0: Scaffold & Git Topology"] --> P1["Phase 1: Index Surveyor (kb_map.json)"]
    P1 --> P2["Phase 2: Wave 1 Code Researchers (disjoint slices + UNRESOLVED_AMBIGUITIES)"]
    P2 --> P25["Phase 2.5: Adaptive Domain-Owner Gate (<90% conf)"]
    P25 -->|">=90% silent skip / Owner confirmed"| P3["Phase 3: KB Editor Synthesis (<24 KB docs, <=4 KB memory)"]
    P3 --> R1["Round 1: Fact Critic vs Live Code (pro High)"]
    R1 -->|BLOCK| E1["KB Editor Fix (pro High)"] --> R1
    R1 -->|APPROVE| R2A["Round 2A: Blindfolded Cold-Start Reader (flash Med)"]
    R2A --> R2B["Round 2B: Comprehension Assessor vs Code (pro High)"]
    R2B -->|BLOCK UNDERSTANDING_GAP| E2["Reap Reader + Optional 1x Owner Follow-Up + KB Editor Clarify (pro High)"] --> R1D["Round 1 Delta Fact Audit"] --> R2A
    R2B -->|APPROVE| P5["Phase 5: Post-APPROVE BRIEF.md & DEEP-DIVE.md"]
    P5 --> P6["Phase 6: Secret Scan, Task Drain, Subagent Reap & Report"]
```

---

## Shared Constraints & Watchdog Setup (`🔴`)
- **Doc-Only Mutation Boundary**: Onboarding workers MUST NEVER modify application source code, tests, CI/deploy configs, or execute `git commit`, `push`, `checkout`, `reset`, or `rm` on repo files.
- **Shared Scratch Directory**: Store all intermediate manifests (`kb_map.json`, `slice_<k>.md`, `owner_confirmations.md`) in `<appDataDir>/scratch/<slug>/` (NOT `brain/<parent-uuid>/scratch/`, where child `write_file`/`edit_file` calls are blocked).
- **Zero-Fix-On-Audit (`🔴`)**: Once Phase 3 starts, **NEITHER Main Agent NOR Orchestrator edits KB or onboarding docs directly** to patch Round 1/Round 2 findings or synthesize Phase 5 deliverables—route every synthesis/fix to `KB Editor` (`pro High`) and re-verify.
- **Watchdog (Mode 3)**: Launch one persistent silent `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-live-watch.py` (`WaitMsBeforeAsync=500`, `--parent-transcript <self.jsonl> --follow-children --checkpoint <scratch>/watch-state.json`); verify `manage_task(list)` holds a live watchdog before sleeping, and `kill` it on completion.

---

## Phase 0 — Precondition: Adapter Scaffold & Topology (`🔴`)
1. **Check Existing Adapter**: Inspect `<workspace>/.agents/knowledge/` and `<workspace>/GEMINI.md` (or `AGENTS.md`).
   - If either is missing, execute `/kit-bootstrap --full` (automatically upgraded to `--migrate` if pre-existing `CLAUDE.md`, `.cursorrules`, or `.agents/rules/*.md` are found) to establish the base adapter, `.gitignore` hygiene (`.agents/handoffs/`, `.agents/teamwork/`), and `external_surfaces:`.
2. **Verify `<workspace>/.git` Topology**:
   - **Git Root (`<workspace>/.git` exists)**: Capture baseline via `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>` when using `Workspace="inherit"`, or isolate Phase 3/5 doc writes via `Workspace="share"` (`read-only` explorers stay `"inherit"`).
   - **Non-Git Multi-Repo Umbrella (`*/*/.git`)**: MUST use `Workspace="inherit"` across all waves with strictly disjoint `scope_allowlist` paths (never pass `"share"` or `"branch"` at umbrella root).

---

## Phase 1 — Index Surveyor (`<fast-workhorse-model> (High)`, Read-Only)
Dispatch one Index Surveyor (`Model="flash"`, `Effort: High`, `role_preset: "skills/kit-roles/references/code-researcher.md"`; in Mode 3, `define_subagent(..., EnableWriteTools=true, EnableSubagentTools=false)` scoped to write ONLY `<appDataDir>/scratch/<slug>/kb_map.json`):
- **Bounded Discovery ONLY (Zero Full Multi-MB Reads)**: Run `rg --files`, inspect package/build manifests (`package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`, `Dockerfile`, K8s/CI configs), business/commercial folders (`pitch/`, `financials/`, `pricing/`, `gtm/`, `sales/`, `customers/`, `proposals/`, `qbr*`, `sla*`, `clients/`, `finance/`), tabular models (`.csv`/`.xlsx`), `git log --oneline -30`, service/CLI/API entrypoints, and `rg -n` type/route/schema signatures. Classify `"workspace_profile": "code | hybrid | business-repo"`.
- **Scrub & Partition**: Redact any discovered secret/PII (`<REDACTED:TYPE>`). Partition the codebase (and/or business domains for `hybrid` / `business-repo` workspaces) into **`3–8` disjoint code and/or business slices** in `<appDataDir>/scratch/<slug>/kb_map.json`:
  ```json
  {
    "slug": "<repo-slug>",
    "topology": "git_root | multi_repo_umbrella",
    "workspace_profile": "code | hybrid | business-repo",
    "slices": [
      {
        "slice_id": "slice_1",
        "name": "<subsystem_or_business_domain>",
        "slice_type": "code | business",
        "scope_allowlist": ["<dir_or_repo>/**"],
        "s1_sensitive": true,
        "entrypoints": ["<path:symbol_or_doc_sheet>"],
        "read_anchors": ["<path:start-end | symbol | key_refs>"],
        "cross_links": ["<shared queues, DBs, RPC/REST or pricing/GTM/client contracts>"]
      }
    ]
  }
  ```
- **Reap**: Verify `kb_map.json` exists and covers all active top-level modules and business domains, drain `manage_task(list)`, and call `manage_subagents(Action="kill", ConversationIds=[surveyor_id])`.

---

## Phase 2 — Parallel Deep Analysis (`Code & Business Researchers`, Wave 1)
Dispatch parallel `Researchers` on the `3–8` disjoint slices from `kb_map.json`:
1. **Bounded Parallelism (`🟡`)**: Cap concurrent workers at `workers = min(max(1, floor(cpu_count * 0.6)), len(slices), ram_cap)`. Batch excess slices cleanly.
2. **Tier & `S1`/`S2` Lock (`02` §4)**:
   - For `slice_type: "code"` slices, inject `role_preset: "skills/kit-roles/references/code-researcher.md"`; for `slice_type: "business"` slices (in `hybrid` / `business-repo` workspaces), inject the matching domain preset (`skills/kit-roles/references/finance-modeler.md`, `market-researcher.md`, `gtm-growth-strategist.md`, or `client-success-lead.md` covering `pricing-unit-economics`, `market-icp`, `gtm-funnel`, or `client-ops-sla` slices) along with `read_anchors` from `kb_map.json`.
   - Default tier: `<frontier-model> (Medium)` (`pro Medium`, or `flash Medium` only for small non-`S1` utility slices).
   - **`S1` Hard Lock (`🔴`)**: Any slice with `s1_sensitive: true` or touching auth/crypto/tenant boundaries, concurrency/locks, DDL/migrations/schemas, financial/unit-economics modeling (`finance-modeler.md` / `pricing-unit-economics`), pricing/SLA terms, outbound senders, or meta-safety hooks MUST run at **`<frontier-model> (High)` (`Model="pro"`, `Effort: High`)**.
3. **Citation & Read Discipline**:
   - Enforce `Read-Once`, `Grep-Before-Read` (`>400` LOC), and real call-chain reference tracing (`imports`, callers/callees, schemas).
   - Write findings to `<appDataDir>/scratch/<slug>/slice_<k>.md`. **Every factual claim** (file paths, symbols, ports, routes, DB collections/tables, env flags, retry/timeout constants, failure modes, or commercial/SLA metrics) **MUST cite observed `file:start-end` or exact symbol**; label `[OBSERVED]` vs `[INFERRED]`; strictly scrub secrets, tenant/client names, and personal PII (`<REDACTED:TYPE>`, honoring `.agents/rules/11-*` and `30` §4).
4. **Unresolved Ambiguity Logging (No Mid-Scan Interruptions `🔴`)**:
   - Workers MUST NOT interrupt the user during Phase 2 code scanning.
   - Instead, each researcher records unresolvable code or business questions under an explicit **`## UNRESOLVED_AMBIGUITIES`** section in `<appDataDir>/scratch/<slug>/slice_<k>.md` (or writes `NONE` if `>= 90%` confident with zero blockers), tagging every item with one category, checked paths, and candidate hypotheses:
     * `DEAD_VS_LIVE` — competing modules or services where static code/configs leave unclear which path is active
     * `UNDOCUMENTED_WHY` — counter-intuitive workaround, magic business constant, or manual gate lacking `git log` / comment rationale
     * `EXTERNAL_CONTRACT` — external webhook, partner SLA, or out-of-repo cron/scheduler behavior
     * `OWNERSHIP_BOUNDARY` — monorepo/multi-repo service boundary, deploy approval gate, or confidentiality scope
5. **Proactive Reap (`🔴`)**: As soon as Wave 1 finishes and all `slice_<k>.md` deliverables (including `## UNRESOLVED_AMBIGUITIES`) are verified on disk, drain `manage_task(list)` and immediately reap every Wave 1 researcher via `manage_subagents(Action="kill", ConversationIds=[...])`.

---

## Phase 2.5 — Adaptive Domain-Owner Confirmation Gate (Strictly Before Phase 3)
Before `KB Editor` synthesizes `.agents/knowledge/`, the Orchestrator runs one deterministic triage gate over all Wave 1 outputs:
1. **Deduplicate & Assess Confidence**: Aggregate and deduplicate `## UNRESOLVED_AMBIGUITIES` across every `slice_*.md` file, scoring overall confidence across core lifecycles, live-vs-dead subsystems, external contracts, and ownership boundaries (`>= 90%` vs `< 90%`).
2. **Anti-Nanny / Zero-Spam Invariant (`🔴`)**: If overall confidence is **`>= 90%`** across core flows and boundaries with zero critical ambiguities -> **SKIP silently (`0` user questions)** and proceed directly to Phase 3.
3. **Adaptive Batched Checkpoint (`< 90%` confidence / critical ambiguities)**:
   - Present **one batched, compact hypothesis-confirmation checkpoint** (`2–5` specific items via `ask_question` or a structured `"Verified X; ambiguous between A and B — please confirm/correct"` prompt) BEFORE `KB Editor` runs.
   - Save confirmed answers (redacted for secrets/PII) in `<appDataDir>/scratch/<slug>/owner_confirmations.md`.
4. **Owner-Truth Tagging**: Every confirmed user/owner truth MUST be tagged inside `.agents/knowledge/` (and preserved in Phase 5 deliverables) as **`[Verified by Owner YYYY-MM-DD]`**.

---

## Phase 3 — Hierarchical KB Synthesis (`KB Editor`)
Dispatch a `KB Editor` (`Model="flash"`, `Effort: Medium` — or `Model="pro"`, `Effort: High` upfront for `S1`-heavy architectures, auto-promoting to `pro High` on any Phase 4 `BLOCK`) with `Workspace="share"` (or `"inherit"` scoped strictly to adapter/KB markdown paths), supplying `<scratch>/kb_map.json`, `<scratch>/slice_*.md`, and `<scratch>/owner_confirmations.md` (when Phase 2.5 triggered):
- **Target Artifacts**:
  1. `.agents/knowledge/architecture/overview.md` — System topology, Mermaid `flowchart` / `sequenceDiagram` (quote labels containing `()`/`[]`/`<>`/`%`), end-to-end request/data lifecycles, external interfaces, and cross-slice contracts.
  2. `.agents/knowledge/architecture/data-and-invariants.md` — Storage engines, schemas/collections/indices, auth/crypto/tenant boundaries, concurrency/idempotency rules, silent-failure & data-divergence traps.
  3. `.agents/knowledge/services/<subsystem>.md` — Deep dives per subsystem/slice (entrypoints, state, env/config, error paths, build/test/deploy notes).
  4. `.agents/knowledge/00-INDEX.md` — Master KB sitemap, **Chronological Authority Matrix**, and `> **Last Consolidated / Verified:** YYYY-MM-DD` header across all generated docs.
  5. `.agents/knowledge/memories.md` — Seeded **5-section FIFO schema** (`CRITICAL` 20 no-evict, `Environment` 15, `Decisions` 20, `Patterns` 20, `Gotchas` 15), single-line `- [YYYY-MM-DD] <fact>` entries, strictly **`<=4,096 B` (`<=4 KB`)**.
  6. Refine `<workspace>/GEMINI.md` (NO YAML frontmatter, `external_surfaces:`, canonical commands, directory map, `🔴` red lines) and `.agents/rules/10-project-operations.md` (`trigger: model_decision`) if Wave 1 uncovered missing operational traps.
- **Hard Synthesis Caps**:
  - Preserve `[Verified by Owner YYYY-MM-DD]` tags on confirmed non-code/business/ops truths alongside `[OBSERVED]` live-code citations.
  - Every `.agents/knowledge/**/*.md` and `.agents/rules/*.md` file MUST be **`<24,000 B`** (`wc -c`; split oversized subsystems rather than exceeding cap).
  - **`0` secrets/PII** (`mpm-git-guard.py secret-scan` clean).
  - **`0` duplication** with global `agy-mpm-core` rules (`00..04`, `20..28`).

---

## Phase 4 — Mandatory Two-Round Verification (`🔴`, `Zero-Fix-On-Audit`)

### Round 1 — Fact-Checking & Coverage Audit (`Fact Critic` + `business-critic`)
Spawn context-isolated **`code-critic`** (`Model="pro"`, `Effort: High`) — **strip Maker reasoning/prose**; pass ONLY `<scratch>/kb_map.json`, generated/updated KB/adapter files, `<scratch>/slice_*.md` citation pointers, and `<scratch>/owner_confirmations.md` (if present). For `workspace_profile: hybrid | business-repo`, ALSO dispatch mandatory **`TypeName="business-critic"`** (`Model="pro"`, `Effort: High`, read-only) covering business, financial, GTM, and client slices:
1. **Live-Code & Tabular Verification (`Artifact Over Abstraction`)**: Spot-check and verify cited file paths, line ranges, symbol names, ports, DB tables/collections, env/config flags, CLI commands, and constants directly against live repository files. For `hybrid` / `business-repo` slices, `business-critic` independently re-runs `<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py` to verify unit-economics/sizing/runway numbers, provenance tags (`[VERIFIED]/[ESTIMATED]/[ASSUMED]`), `NON-BINDING PROPOSAL` markers, and `.agents/rules/11-*` / PII scrubbing.
2. **Owner-Tag Adjudication**: Respect **`[Verified by Owner YYYY-MM-DD]`** claims for non-code/business/ops context (e.g., partner SLAs, deprecation intent, out-of-repo cron cadence, ownership/confidentiality scope) without demanding code proof; **HOWEVER, STILL issue `BLOCK` if an owner-tagged claim directly contradicts live executable code or raw tabular data**.
3. **Coverage Audit**: Verify `0` unmapped subsystems or business domains from `kb_map.json` (100% slice coverage + cross-slice seams documented).
4. **Schema, Size & Hygiene Gates**: Verify every doc/rule `<24,000 B`, `memories.md <=4,096 B` (`<=4 KB`) with 5 FIFO sections, `00-INDEX.md` Chronological Authority Matrix + `Last Consolidated / Verified: YYYY-MM-DD`, `GEMINI.md` has zero YAML frontmatter, `0` core-rule duplication, and `0` secret hits (`mpm-git-guard.py secret-scan`).
- **Gate**: Round 1 MUST emit **`VERDICT: APPROVE`** from all invoked critics (`Fact Critic`, plus `business-critic` for `hybrid`/`business-repo`) before Round 2 starts. On `BLOCK`, route structured findings to `KB Editor` (`pro High`) and re-run Round 1. Reap critics via `manage_subagents(kill)` upon `APPROVE`.

### Round 2 — Blind Cold-Start Comprehension Stress-Test (2A + 2B)
Truthful isolated facts can still fail to teach an unfamiliar agent how the system works together. Round 2 tests real cold-start comprehension:

#### Step 2A: Blindfolded `Cold-Start Reader` (`Model="flash"`, `Effort: Medium`)
Spawn a brand-new context-isolated `Cold-Start Reader` (via `define_subagent(..., EnableWriteTools=false, EnableSubagentTools=false)` in Mode 3, or strict prompt isolation):
- **STRICT BLINDFOLD RULE (`🔴`)**: Permitted **ONLY** to read `GEMINI.md` (or `AGENTS.md`), `.agents/rules/10-*` / `11-*`, and `.agents/knowledge/**`. **STRICTLY FORBIDDEN** from reading ANY application source code, tests, Docker/K8s/CI manifests, `git log`, or `<appDataDir>/scratch/<slug>/` (`kb_map.json`, `slice_*.md`, `owner_confirmations.md`)!
- Return inline via `send_message` structured answers to **5 concrete cross-cutting prompts**:
  1. **End-to-End Request / Data Lifecycle**: Trace a primary request/message/job from ingress through processing, storage/persistence, and egress/side-effects (naming exact components, queues/DBs, and crypto/auth boundaries).
  2. **Top 3 Silent-Failure / Data-Divergence / Security Traps & Guards**: Identify the 3 highest-risk failure modes or operational footguns and the exact invariants/guards preventing them.
  3. **Canonical Build, Test, Deploy & Ops Red Lines**: State exact local lint/test commands, build/rollout workflow, and irreversible/destructive operations to avoid.
  4. **Feature Placement & Downstream Sync Impact**: Given a realistic cross-cutting change scenario (e.g., adding a new domain field, tenant rule, or endpoint), state which modules change, what downstream consumers/migrations/jobs are affected, and which `external_surfaces` or sibling docs need sync.
  5. **Explicit `COMPREHENSION_GAPS`**: List every ambiguity, contradiction, missing cross-link, implicit assumption, or unanswerable hop encountered (or `NONE`).

#### Step 2B: `Comprehension Assessor` (`code-critic`, `Model="pro"`, `Effort: High`)
Spawn context-isolated **`code-critic`** (`Model="pro"`, `Effort: High`) receiving ONLY: (a) the Cold-Start Reader's verbatim 5-part report, (b) `<scratch>/kb_map.json`, and (c) read-only access to **live source code & KB**:
1. **Blindfold Integrity Check**: Confirm the Reader cited only adapter/KB files and did NOT inspect source, tests, infra, or `<scratch>/`.
2. **Mental-Model Fidelity vs Live Code**: Grade answers (1)–(4) against actual codebase truth and evaluate (5) `COMPREHENSION_GAPS`. Any inaccurate mental model, hallucinated hop forced by vague/under-specified docs, missed critical subsystem/trap, or actionable `COMPREHENSION_GAPS` blocking safe edits => **`VERDICT: BLOCK (ROUND 2)`** (`Category: UNDERSTANDING_GAP`) with exact doc-clarification directives.
- **Rework & Uncached Re-Test Loop (`🔴`)**:
  - Immediately reap the contaminated `Cold-Start Reader` (`manage_subagents(kill)` — **NEVER** reuse via `send_message`!).
  - **Single External-Knowledge Owner Follow-Up (`🔴`)**: If an `UNDERSTANDING_GAP` is caused specifically by missing external/business knowledge absent from the repository (not vague prose), the Orchestrator may perform **at most 1 concise owner follow-up** (`1–3` focused questions), tagging confirmed answers `[Verified by Owner YYYY-MM-DD]`.
  - Dispatch `KB Editor` (`pro High`) to add clarifying architecture diagrams, explicit cross-links, invariants, contracts, or follow-up owner truths.
  - Run **Round 1 Delta Fact Audit** on modified KB files (`code-critic` `pro High`), then spawn a **BRAND-NEW uncached `Cold-Start Reader`** (`flash Medium`) for a fresh Round 2 pass until **BOTH Round 1 AND Round 2 emit `VERDICT: APPROVE`**.
- Reap `Cold-Start Reader` and `Comprehension Assessor` via `manage_subagents(kill)` once Round 2 emits `VERDICT: APPROVE`.

---

## Phase 5 — Human-Readable Onboarding Deliverables (Strictly Post-APPROVE)
- **Hard Gate (`🔴`)**: Trigger **ONLY AFTER BOTH Round 1 (`Fact Critic`) AND Round 2 (`Comprehension Assessor`) return `VERDICT: APPROVE`**.
- Dispatch `KB Editor` (`Model="pro"`, `Effort: High` or `flash Medium` on simple repos, keeping Doc-Only + `Zero-Fix-On-Audit` boundaries) to synthesize **two clean human-first deliverables** directly from the verified `.agents/knowledge/` graph (stamped `> **Generated from verified KB:** YYYY-MM-DD`, preserving `[Verified by Owner YYYY-MM-DD]` tags, registered in `.agents/knowledge/00-INDEX.md`, **`<24,000 B`** each, **`0` secrets**, and **zero contradiction** with the approved KB):
  1. **`.agents/knowledge/BRIEF.md`** *(Executive & Architecture Brief)*:
     - System purpose & domain essence
     - Repo/monorepo subsystem map (explicitly marking live vs legacy status)
     - Core tech stack, patterns & architectural idioms
     - Top engineering Red Lines & invariants
     - Canonical run/test/deploy commands
  2. **`.agents/knowledge/DEEP-DIVE.md`** *(Detailed Layered System Guide)*:
     - Service types & entrypoints (APIs, workers, crons, CLI/UI)
     - Data & state layer (stores, schemas, ID/timestamp types, migrations, caches, concurrency/locks)
     - External services & integrations (3rd-party APIs, webhooks, timeouts/retries, secrets, failure modes)
     - Cross-service interactions & E2E data flows (ingress -> broker/queue -> processor -> persistence -> outbound)
     - Operational layer (CI/CD, environments, observability, owner-verified operational caveats)
     - *(For `hybrid` / `business-repo` workspaces)*: adapt `BRIEF.md` & `DEEP-DIVE.md` sections to include market/ICP positioning, pricing & unit-economics baseline (`business_calc.py`-verified), GTM pipeline/channel playbooks, client onboarding/SLA/retention rules, and `NON-BINDING PROPOSAL` markers where commercial drafts exist.
- **Delta Consistency Audit**: Verify zero contradiction between `BRIEF.md`, `DEEP-DIVE.md`, updated `00-INDEX.md`, and the approved KB (via lightweight `Fact Critic` delta check when needed, obeying `Zero-Fix-On-Audit`), then reap `KB Editor` (and any critic) via `manage_subagents(kill)`.

---

## Phase 6 — Final Checks, Task Drain, Subagent Reap & Report
1. **Deterministic Gate Checks**:
   - `wc -c` across `GEMINI.md`, `.agents/rules/*.md`, `.agents/knowledge/**/*.md` (including `BRIEF.md` and `DEEP-DIVE.md`): confirm all rules/docs `<24,000 B`, `memories.md <=4,096 B` (`<=4 KB`), and `GEMINI.md` has zero YAML frontmatter.
   - Verify `BRIEF.md` and `DEEP-DIVE.md` carry `> **Generated from verified KB:** YYYY-MM-DD`, preserve `[Verified by Owner YYYY-MM-DD]` tags where applicable, and appear in `00-INDEX.md`.
   - `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py secret-scan --repo . --files <generated_and_modified_md_files>` (`0` hits).
   - `git status -s`: confirm zero unintended edits to source/tests/infra or pre-existing user WIP.
2. **Task Drain & Subagent Reap Checklist (`🔴`)**:
   - [ ] `manage_task(list)` reports `0` non-daemon tasks (`kill` any `mpm-live-watch.py` or helper tasks).
   - [ ] `manage_subagents(list)` confirms all temporary Surveyors, Wave 1 Researchers, KB Editors, Critics, Readers, and Assessors are reaped (`manage_subagents(Action="kill", ConversationIds=[...])`).
3. **Report (Human-First Handoff)**:
   - **Lead with clickable `file://` links to [`BRIEF.md`] and [`DEEP-DIVE.md`] first (alongside [`00-INDEX.md`])**, rather than dumping the raw multi-file KB tree!
   - Follow concisely with Phase 2.5 confirmation status (`skipped >=90%` vs confirmed items count), slice coverage, Round 1 (`Fact Critic`) + Round 2 (`Cold-Start Reader` + `Comprehension Assessor`) verdicts, and secondary links (`GEMINI.md`, `memories.md`, `architecture/*.md`, `services/*.md`).
