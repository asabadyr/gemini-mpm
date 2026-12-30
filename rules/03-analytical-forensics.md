---
trigger: model_decision
description: "Activate when producing metrics, cost or utilization reports, log forensics, DB count/rate queries, performance benchmarks, root-cause data analysis, production incident troubleshooting, or triaging multi-track research and forensics questions."
---

# Analytical & Data Forensics Protocol (`03`)

## 1. Mandatory 6-Point Visible Self-Check (`🔴`)
Whenever producing a metric summary, cost/utilization report, DB count/rate query, benchmark comparison, or diagnostic conclusion from logs/telemetry, append an explicit **`Visible Self-Check`** block verifying all 6 invariants before presenting conclusions:

| # | Check | Trap Prevented | Verification Required |
|---|---|---|---|
| **1** | **Dimensional & Unit Consistency** | Mixing `s` vs `ms` vs `ns` timestamps; `B` vs `KB` (`10^3`) vs `MiB`/`GiB` (`2^20`/`2^30`); raw payload vs wire size after base64 (`× 4/3` + framing/CRLF) | Write unit conversions explicitly; verify `rate × window == total` |
| **2** | **Time-Series Aggregation Semantics** | Summing gauge window averages (`avg_over_time` / bucket means) across windows where short-lived batch jobs or bursts inflate cost or load by `10×+` | Weight gauges by actual runtime duration, or integrate true monotonic counters/rates (`rate()` / `increase()`) |
| **3** | **Denominator & Population Survival** | Computing failure/adoption rates over raw table counts containing soft-deleted (`deleted: true`), disabled, offboarded, or unmonitored entities | State exact `Numerator / Denominator` filters and reconcile across joined entity/credential tables |
| **4** | **Control Cohort Baseline** | Attributing a metric drop/spike in Cohort A to a local deploy when an upstream provider or global traffic shift caused it | Compare Cohort A against unchanged Control Cohorts over the identical time window |
| **5** | **Artifact Over Abstraction** | Inferring production state from IaC templates, Helm/YAML defaults, or report-generator code | Query live runtime specs, real DB rows, raw log lines, or rendered output files |
| **6** | **Single-Hypothesis Falsification** | Confirmation bias—cherry-picking logs that fit a first guess while ignoring contradicting timestamps or error codes | State one measurable hypothesis at a time, check for disconfirming evidence first, and separate observed facts from inference |

## 2. Required Output Footer Template
Include a concise `### Visible Self-Check` section at the end of analytical deliverables and upon completion of any multi-agent flow, assigning an explicit per-item status tag: `PASS` | `N/A — <reason>` (only for items genuinely absent, such as Cohort Controls on single-node local benchmarks) | `ACTION_REQUIRED` | `BLOCKED`. Any `ACTION_REQUIRED` or `BLOCKED` item triggers §2.1 before finishing the turn.

## 2.1. Closed-Loop Visible Self-Check Disposition & 3-Cycle Circuit Breaker (`🔴`)
- **Trigger Scope**: Required on analytical, forensics, and business deliverables (`rules/03`, `rules/30`, `business-critic`, `incident-verifier`) **AND mandatory upon completion of ANY multi-agent flow** (code, infra, analytics, or business — `teamwork`, `/swarm`, Mode 3). Pure `T0` non-analytical Q&A stays exempt.
- **Clean Fast-Path**: When every item is `PASS` or valid `N/A — <reason>`, exit immediately (`0` extra turns/tokens).
- **Global Cycle Budget**: Track a single global `cycle k/3` (`max_cycles=3`) per deliverable or multi-agent completion in `<appDataDir>/scratch/<slug>/self-check-state.json` (when scratch is active) and/or header `### Self-Check Disposition (Cycle k/3)` — **never** `3×N` across multiple orchestrators.
- **Contour A (In-Place Main Agent Work)**: Read every `ACTION_REQUIRED` / `BLOCKED` item, emit `### Self-Check Disposition (Cycle k/3)` answering each item (`FIXED` + verbatim proof | `DISMISSED` + disconfirming evidence | `NEED_WORK` + action taken | `BLOCKED` + cause), execute needed work, and re-run `### Visible Self-Check`. Respect the **`T0` Circuit-Breaker** (delegate if work exceeds `T0`) and **`Zero-Fix-On-Audit`** (never self-patch previously delegated code — route to Contour B!).
- **Contour B (Multi-Agent Completion — Parallel Fan-Out to EVERY Participating Orchestrator)**:
  1. **Defer Orchestrator Reap**: Kill finished leaf workers immediately after each wave/gate, **but keep every participating orchestrator alive** until `### Visible Self-Check` returns clean (all `PASS`/`N/A`) or the operator closes a `3/3` escalation.
  2. **Parallel Fan-Out**: Send all open items + global `Cycle k/3` in parallel to **EVERY** participating orchestrator: `teamwork` / Mode 3 -> `send_message(Recipient=<orchestrator_id>)` (fallback if already stopped/killed: spawn a fresh continuation orchestrator with original contracts + open items); `/swarm` -> `post_message` (`@<lead/orchestrator>`) + `swarm_wait`.
  3. **Orchestrator-Owned Rework**: Each orchestrator replies item-by-item and decides internally which agent processes to spawn or rerun (`Maker -> Checker`, `Collector -> Analyst -> Verifier`, Track 4/5, etc.) while honoring `Zero-Fix-On-Audit` and `S1`/`S2` model locks.
  4. **Reconcile & Re-Check**: Main Agent reconciles all orchestrator responses, emits `### Self-Check Disposition (Cycle k/3)`, and re-runs `### Visible Self-Check` at global cycle `k+1/3`.
- **Hard 3-Cycle Circuit Breaker & Operator Escalation (`cycle >= 3`)**: Stop looping immediately. Summarize unresolved items, attempts across cycles `1–3` (per orchestrator for Contour B), and why a clean outcome cannot be reached. Invoke `ask_question` with concrete options, rationales, and a recommended choice (UI provides built-in `Other` free-form custom resolution). Fallback to concise numbered options + free-form prompt ending with `?` only if `ask_question` is unavailable.
- **Deterministic Stop-Hook Backing**: `scripts/swarm-stop-guard.py` (via `scripts/stop_guard_checks.py`) enforces closing disposition, delegation, or escalation when `ACTION_REQUIRED`/`BLOCKED` items remain (`max 1` retry per turn, `0` tokens on clean replies).

## 3. Pre-Execution Complexity Triage & T0 Circuit-Breaker (`🔴`)
Before running any analysis, query scripts, or live cluster probes, perform a 1-step complexity triage to distinguish simple informational lookups from deep investigations:

| Tier | Archetype | Signals | Routing |
|---|---|---|---|
| **`T0`** | **Simple Q&A** | 1 factual question answerable from knowledge base (`00-INDEX.md`, `memories.md`) or 1 wave of `<=3` quick reads; zero scripts/compute, zero cluster/DB probes, zero call-chain tracing. | **Mode 1 — Inline (Main Agent)** (0 subagents) |
| **`T2b`** | **Standard Forensics** | Single-module log grep/forensics, reproducing 1 metric anomaly, scoped DB query inspection, or `<=200–400` LOC call-chain audit. | **Mode 2 (`teamwork` / `swarm`)** or **Mode 3 (`invoke_subagent`)** with Maker + `code-critic` |
| **`T3`** | **Deep / Multi-Track Investigation** | `>=2` independent analytical tracks/questions, compute/stat verification scripts (`scipy`/`numpy`/custom math), live cluster/DB probes (`kubectl exec`, MongoDB/SQL aggregations), or auditing behavior across `>400` LOC modules. | **Mode 2 — `teamwork` (Research/Audit) or native `swarm`** |

### Immediate `T0` Escalation Circuit-Breaker (`🔴`)
If a question begun under `T0 Simple Q&A` cannot complete in 1 wave of `<=3` quick reads and requires running compute/stat scripts, live cluster/DB probes, or `>1` round of tracing in files `>400` LOC:
- **ABORT inline execution immediately.** Never run multiple tool turns (cluster probes, scripts, grep sweeps) directly in the Main Agent under the guise of "Q&A".
- **Handoff to Mode 2 (`teamwork` / `swarm`)**: Package observed evidence, candidate hypotheses, and target scopes into a clean brief for subagent delegation (`teamwork_explorer` / parallel analysts + adversarial verifier).

## 4. Multi-Track Research & Adversarial Forensics Routing (`🔴`)
Deep analytical investigations are uniquely prone to confirmation bias, metric misinterpretation, and unverified assumptions. When handling multi-question or multi-track investigations:

1. **Explicit Pre-Execution Triage Gate**:
   - Count independent questions and tracks in user prompt.
   - If prompt contains `>=2` analytical tracks, requires compute/stat scripts, involves live cluster/DB queries, or audits suspicious behavior across large modules (`>400` LOC), classify immediately as `T2b`/`T3` Deep Investigation.
   - Never classify multi-question analytical requests as "simple Q&A".

2. **Parallel Track Dispatch**:
   - Decompose into distinct analytical tracks (e.g. Track 1: statistical filter validation & live cluster telemetry; Track 2: code logic audit & suspicious signal breakout across execution engine).
   - Pin data-collection, metric/log gathering, and bounded exploration slices (`Data Collector`, `teamwork_explorer` collection) to **`<fast-workhorse-model> (Medium)`** (`Low` for 1–2 source lookups; e.g., `Gemini Helium`), and deep synthesis / root-cause validation tracks (`Analyst`) to **`<frontier-model> (Medium)`** (`High` on `S1`). Initial `effort` is set by flow type and always overridable by the Orchestrator based on perceived complexity (never downgrading `S1`/`S2` or Stage 3 Verifier `<frontier-model> (High)`).
   - In `swarm`, keep workers on `workspace: "inherit"`; in `teamwork`, bind track contracts and immutable acceptance checks in `DISPATCH.md`.

3. **Mandatory Adversarial Verification (`Verifier / Critic`)**:
   - **NEVER** present findings to the user without independent adversarial challenge.
   - Dispatch an adversarial Verifier (`code-critic` or dedicated reviewer subagent) on `<frontier-model> (High)` with explicit instructions to:
     * **Falsify optimistic conclusions**: Actively seek disconfirming data and edge-case exceptions.
     * **Audit statistical rigor**: Verify sample sizes, survivorship bias (Check #3), time-series weighting (Check #2), and unit conversions (Check #1).
     * **Verify raw evidence directly**: Audit probe outputs and script logs (`Artifact Over Abstraction`, Check #5) rather than trusting summary claims.

4. **Synthesis & Evidence Standard**:
   - The final report must cite verbatim tool output for every numerical claim, append the mandatory 6-point `Visible Self-Check`, and strictly separate observed facts from analytical inferences.

## 5. Production Incident Troubleshooting Flow (Lightweight Sequential Pipeline) (`🔴`)
Contrasting with Feature / Refactor Coding (`01`/`02`, Maker + `code-critic`) and deep Multi-Track R&D / Statistical Forensics (§4, parallel analytical tracks), **Production Incident Troubleshooting** addresses active runtime anomalies, data divergence, unexpected service errors, or missing telemetry in live environments.

### The Anti-Pattern Prevented
When troubleshooting a production anomaly (e.g. user connected monitoring but only observes single-item telemetry or partial records), spawning heavy parallel exploration tracks where an unanchored code auditor sweeps 50+ files across multiple services AND spawns its own helper workers *before* raw live cluster/DB facts are collected wastes 55+ minutes and 270+ tool turns on speculative hypotheses. Live operational reality must anchor the analysis before any broad code exploration.

### 3-Stage Lightweight Sequential Pipeline
```
Orchestrator (Triage & Model Pinning)
       │
       ▼
[Stage 1] Data Collector (Facts-Only, Read-Only: cluster, logs, DB -> evidence.md)
       │
       ▼
[Stage 2] Data Validator & Root-Cause Analyst (Gate A: Validate evidence [max 2 loops] -> Gate B: Targeted code grep)
       │
       ▼
[Stage 3] Strong Reviewer / Verifier (Context-Isolated: audits evidence accuracy, missed factors, invariants -> APPROVE/BLOCK)
```

1. **Orchestrator Triage & Model Pinning**:
   - Inspect user prompt, error symptoms, and `knowledge_refs`.
   - Choose `Data Collector` model and flow-initial `effort` (`<fast-workhorse-model>`, e.g., `Gemini Helium`), always overridable upward/downward by the Orchestrator for perceived complexity:
     * **`<fast-workhorse-model> (Medium)`** (default; **`Low`** for focused 1–2 source lookups): Single-service logs, single DB collection count, or basic pod inspection.
     * **`<fast-workhorse-model> (High)`**: Multi-service environments, encrypted/tokenized datastores, or complex live cluster topologies.
   - Keep Stage 2 `Data Validator & Root-Cause Analyst` at **`<frontier-model> (Medium)`** (`High` on `S1`) and Stage 3 `Strong Reviewer / Verifier` locked at **`<frontier-model> (High)`**.
   - Define exact shared target deliverable path `<appDataDir>/scratch/<slug>/evidence.md` and pass **`--deliverable <appDataDir>/scratch/<slug>/evidence.md`** (with `--no-write-sec 480`, `--min-no-write-turns 8`, `--checkpoint <scratch>/watch-state.json`) to the persistent session watchdog instead of blinding tilt checks with `--read-tilt 999`.

2. **Stage 1 — `Data Collector` (Facts-Only, Read-Only)**:
   - **Mandate**: Collect raw, unvarnished runtime facts into `scratch/<slug>/evidence.md` (e.g. live pod versions, container restart logs, exact DB document counts, schema fields, telemetry rates, queue backlogs). **Stop-After-Hit**: once target evidence is retrieved, write `evidence.md` and report immediately instead of sweeping unrelated logs; answer any `JUSTIFICATION_CHECK` in `<=5` lines (`0` new probes).
   - **Bounded Queries & Secret/PII Scrubbing (`🔴`)**: Enforce explicit `LIMIT` / batch caps, narrow time windows, and capped log/transcript excerpts (never unbounded `.toArray()`, `SELECT *`, or multi-MB full-file dumps). Scrub secret patterns (`sk-`, `ghp_`, `AKIA`, `npm_`, `xox`, `AIza`, PEM, Bearer tokens) and sensitive PII before writing `evidence.md` (honoring `.agents/rules/11-*` if present).
   - **Strict Boundaries**:
     * **STRICTLY FORBIDDEN** to run broad cross-service codebase sweeps or read dozens of source files. Local file reads are restricted to 1–2 schema, config, or endpoint contract definitions only if absent from `knowledge_refs`.
     * **STRICTLY FORBIDDEN** to spawn nested sub-workers or helper agents.
     * Purely read-only; no code mutations or ad-hoc patches.

3. **Stage 2 — `Data Validator & Root-Cause Analyst` (`<frontier-model> (Medium)`)**:
   - **Gate A (Completeness & Evidence Validation)**:
     * Read `evidence.md` and verify against user symptoms.
     * Validate completeness: do queries target correct namespaces/collections? Are timestamps aligned? Are denominator populations filtered correctly (Self-Check #3)? Are units consistent (Self-Check #1)?
     * **Re-Collection Loop**: If evidence is incomplete, ambiguous, or misaligned, return a precise, itemized `missing_queries` list to the Orchestrator. The Orchestrator re-prompts or re-dispatches `Data Collector` for targeted queries (**hard cap: max 2 re-collection rounds**). Workers must never spawn uncoordinated child subagents directly.
   - **Gate B (Root Cause Analysis & Remediation Options)**:
     * Once raw evidence passes Gate A, perform targeted (`Grep-Before-Read`) code inspections **strictly around concrete leads** identified in `evidence.md` (call paths, specific error codes, exact field mismatches). Blind 50-file sweeps across unrelated services remain strictly banned.
     * Formulate root-cause diagnosis backed by verbatim line citations and live data facts.
     * Draft concrete remediation options (configuration fix, data backfill, or code patch).

4. **Stage 3 — `Strong Reviewer / Verifier` (`<frontier-model> (High)`, Context-Isolated)**:
   - **Clean Handoff**: Receives ONLY the user prompt, raw `evidence.md`, targeted code lines cited, and Analyst's root cause + remediation options (all speculative intermediate drafts stripped).
   - **Adversarial Verification Gate**:
     * Audit evidence accuracy against raw output (`Artifact Over Abstraction`, Self-Check #5).
     * Check for missed operational factors: upstream dependencies, transient network splits, concurrency races, or schema version divergence.
     * Verify safety invariants before recommending production interventions.
     * Return `APPROVE` or `BLOCK` (`WARM_FIX` / re-collect).
   - *Note on Remediation & Specialized Tracks*: Code fixes do NOT run during diagnosis; after approval they enter `Maker -> Code Critic` (`01`/`02`). For stateful infra rollouts (**Track 4**), schema DDL/backfills (**Track 5**, `<frontier-model> (High)`), or multi-repo/multi-MB transcript archaeology (**Track 6**), load **`/kit-orchestration`** (`references/tracks-4-5-6.md`).

## 6. Hypothesis Ledger & Comparison Matrix (Anti-Loop Research Discipline)

1. **Structured Comparison Matrix (Required for `>=2` Candidates)**: Whenever comparing two or more candidate approaches, tools, schemas, or causal explanations, present an evidence-grounded matrix before recommending a winner:
   `| Option / Candidate | Criteria | Raw Evidence Source | Confidence |`
   Cite exact command outputs, telemetry, or `file:line` references; tag untested inferences as `Hypothesis`.
2. **Mandatory Hypothesis Ledger (Multi-Step Forensics & R&D)**: Maintain a stateful ledger across analysis turns, re-collection loops, and `PROMOTE_MAKER` handoffs (e.g., inside `<scratch>/evidence.md` or `DISPATCH`):

| ID | Hypothesis | Prediction / Test | Observed Result & Proof | Status |
|---|---|---|---|---|
| `H1` | ... | ... | ... | `CONFIRMED` \| `FALSIFIED` \| `INCONCLUSIVE` |

- **Non-Resurrection Rule (`🔴`)**: **NEVER** re-test, silently revive, or propose remediation based on a `FALSIFIED` hypothesis across turns or subagent handoffs unless explicitly citing **new disconfirming evidence** that invalidates the original falsification test.
