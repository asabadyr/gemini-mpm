---
trigger: model_decision
description: "Activate when producing metrics, cost or utilization reports, log forensics, DB count/rate queries, performance benchmarks, root-cause data analysis, or triaging multi-track research and forensics questions."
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
Include a concise `### Visible Self-Check` section at the end of analytical deliverables covering items `1–6` (mark `N/A — <reason>` only for items genuinely absent, such as Cohort Controls on single-node local benchmarks).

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
   - In `swarm`, dispatch parallel Analysts on `<frontier-model> (Medium)` pinned per track (`workspace: "inherit"`).
   - In `teamwork`, assign `teamwork_explorer` / `teamwork_worker` per track with immutable acceptance checks and contracts in `DISPATCH.md`.

3. **Mandatory Adversarial Verification (`Verifier / Critic`)**:
   - **NEVER** present findings to the user without independent adversarial challenge.
   - Dispatch an adversarial Verifier (`code-critic` or dedicated reviewer subagent) on `<frontier-model> (High)` with explicit instructions to:
     * **Falsify optimistic conclusions**: Actively seek disconfirming data and edge-case exceptions.
     * **Audit statistical rigor**: Verify sample sizes, survivorship bias (Check #3), time-series weighting (Check #2), and unit conversions (Check #1).
     * **Verify raw evidence directly**: Audit probe outputs and script logs (`Artifact Over Abstraction`, Check #5) rather than trusting summary claims.

4. **Synthesis & Evidence Standard**:
   - The final report must cite verbatim tool output for every numerical claim, append the mandatory 6-point `Visible Self-Check`, and strictly separate observed facts from analytical inferences.
