---
name: kit-orchestration
description: "On-demand orchestration playbooks for Track 4 (Deployment & Infra Rollout), Track 5 (Data, Schema & Stateful Migration), Track 6 (Deep Cross-Repo & Transcript Forensics), Track 7 (Multi-Track Business, Strategy & Revenue Campaigns), and /swarm vs teamwork vs Mode 3 routing."
---

# `kit-orchestration` — Operational Tracks, Forensics & Engine Routing

Progressive-disclosure companion to `rules/01-orchestration.md`, `rules/02-code-debug-and-critic.md`, and `rules/03-analytical-forensics.md`. Load the targeted reference file below when an operational track or multi-agent engine playbook applies.

## 7-Track + Wiki Sync Architecture Map

| Track | Scope & Entry Trigger | Authoritative Location |
|---|---|---|
| **Track 1: Feature / Refactor Coding** | Code/test edits, bugfixes, chunked God-file splits | `01-orchestration.md` + `02-code-debug-and-critic.md` (Survey `<fast-model> (Medium)` / Deep Analysis `<frontier-model> (Medium)` -> Maker `<workhorse-model> (High)` -> `code-critic` `<frontier-model> (High)`) |
| **Track 2: Multi-Track R&D & Stat Forensics** | `>=2` analytical questions, math/stat scripts, cluster/DB metrics | `03-analytical-forensics.md` §4 (Data Collector `<fast-model> (Medium)` / Deep Analysts `<frontier-model> (Medium)` + `<frontier-model> (High)` Verifier) |
| **Track 3: Prod Incident Troubleshooting** | Active runtime anomalies, missing telemetry, live service errors | `03-analytical-forensics.md` §5 (`Collector` `<fast-model> (Medium)` [`Low` 1–2 sources / `High` complex] -> `Validator/Analyst` `<frontier-model> (Medium)` -> `Verifier` `<frontier-model> (High)`) |
| **Track 4: Deployment & Infra Rollout** | Docker/Cloud Build, K8s/GKE/Helm/Terraform rollouts, secrets, >30–60s deploy+verify | [`references/tracks-4-5-6.md`](./references/tracks-4-5-6.md#track-4-deployment--infra-rollout) |
| **Track 5: Data, Schema & Stateful Migration** | SQL/Mongo/ClickHouse DDL, TTL/index changes, non-ephemeral backfills, parity rewrites | [`references/tracks-4-5-6.md`](./references/tracks-4-5-6.md#track-5-data-schema--stateful-migration) |
| **Track 6: Deep Cross-Repo / Transcript Forensics** | Multi-repo audits (`>5` repos), multi-MB `transcript.jsonl` or log archaeology | [`references/tracks-4-5-6.md`](./references/tracks-4-5-6.md#track-6-deep-cross-repo--transcript-forensics) |
| **Track 7: Business & Revenue Campaigns** | Multi-track `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients` campaigns | [`references/track-7-business.md`](./references/track-7-business.md) (`market-researcher` collection `<fast-model> (Medium)` / synthesis `<frontier-model> (Medium)`; `gtm`/`clients` `<frontier-model> (Medium)`; `finance-modeler` & `business-critic` `<frontier-model> (High)`) |
| **Post-Task Wiki Sync** | Sync `.agents/knowledge/` after `APPROVE` / `PASS` | `04-memory-knowledge-adr.md` §5 + `/kit-wiki-sync` (`Wiki Analyst = pro`) |

---

## Quick Engine & Escalation Router

1. **Deterministic 1–3 File Fixes -> Route AWAY from `teamwork` (`🔴`)**:
   - Built-in `TypeName="teamwork"` uses an immutable internal pipeline (`Sentinel -> interviewer -> orchestrator -> ...`). Use **Mode 3 `invoke_subagent`** (`Maker -> code-critic`) or **`/swarm`** for deterministic 1–3 file fixes so small changes skip multi-hop verification overhead.
2. **Multi-File Campaigns (`>=3` Files / Cross-Module)**:
   - Use **`/swarm`** when the user invoked `/swarm` or when real-time UI board visibility across multiple parallel workers matters (obeying `disable-model-invocation: true`, live Swarm UI board + `open_board` echo + `swarm_pane`), or **`teamwork`** with `[skip-interview]` when requirements are `>=90%` clear. Capability slots (`FAST` `<fast-model>` for data/log collection & bounded inventory, `WORKHORSE` `<workhorse-model>` for coding/tests/orchestration, `FRONTIER` `<frontier-model>` for Reviewers, `S1`/`S2`, Track 5, `Promote-on-Review`, and deep synthesis/validation) resolve dynamically via `scripts/mpm-models.py` (`~/.gemini/config/mpm-models.json`, TTL `7d`). See [`references/swarm-and-teamwork.md`](./references/swarm-and-teamwork.md).
3. **Sensitive Domains (`S1` / `S2` Floor Escalator in `02` §4)**:
   - Any diff or task touching Concurrency/Locks, Security/Auth/Crypto/Tenant, Financial/Trading/Risk Math & Lookahead, Data/Storage DDL & Backfills, Stateful Infra/Pre-Flight/Post-Deploy Verify, Outbound Irreversible Side-Effects, or Guards/Hooks locks **Maker + Checker to `<frontier-model> (High)` (`pro High`)**. `S2` is strictly a one-way upward floor — zero hits never authorize downgrades to `T1`.
4. **Universal Subagent Hygiene (`🔴`)**:
   - Pass `knowledge_refs:` (`GEMINI.md`/`AGENTS.md`, `00-INDEX.md`, `memories.md`, topic docs), `role_preset:` (`/kit-roles`), and `<appDataDir>/scratch/<slug>/` in every brief/DISPATCH. Require `Sentinel` / `teamwork_orchestrator` to surface direct clickable `[Role](conversation://<child-id>)` links to executing leaf workers / `code-critic` (not only top-level `Sentinel`); on status/phase checks when `Sentinel` sits silently in `waiting_for_dependents`, inspect descendant `invoke_subagent` transcripts (`Sentinel -> teamwork_orchestrator -> active leaf workers/critics`) and report `[Leaf Role](conversation://<id>)` + latest step timestamp rather than treating `Sentinel` silence as a hang.
   - Makers drain non-daemon `manage_task` before `send_message`. Do NOT wait until final `APPROVE` to reap finished subagents (`<CONTEXT_SUMMARY>` and UI Subagents panel truncate around `~20` entries, hiding live workers behind stale `idle`/`unspecified` records): kill finished non-rework subagents via `manage_subagents(Action="kill", ConversationIds=[...])` immediately after each completed wave/gate (and before spawning `PROMOTE_MAKER`), keeping alive ONLY active `running` workers or `WARM_FIX`-paused makers, and sweep stale `idle`/`unspecified` entries whenever `manage_subagents(Action="list")` reaches `>= 10–15` entries. Kill `waiting_for_dependents` children ONLY when stuck/finished with report delivered or orphaned — **NEVER** kill an active `teamwork` `Sentinel` while its grandchildren are still executing! **Defer orchestrator reap** until `### Visible Self-Check` closes clean or the operator resolves a `3/3` escalation.
   - **Closed-Loop `Visible Self-Check` (`03` §2.1)**: Mandatory upon completion of **ANY** multi-agent flow (`teamwork`, `/swarm`, Mode 3 — code, infra, analytics, business). Clean (`PASS` / valid `N/A`) exits immediately (`0` extra turns). For open `ACTION_REQUIRED`/`BLOCKED` items, fan out open items + global `Cycle k/3` in parallel to **every** participating orchestrator (`send_message` for `teamwork`/Mode 3 with fresh continuation fallback if already stopped/killed; `post_message` `@<lead/orchestrator>` + `swarm_wait` for `/swarm`). Each orchestrator owns internal rework under `Zero-Fix-On-Audit` and `S1`/`S2` locks; at global `3/3`, stop looping and escalate via `ask_question`.
   - Zero `schedule(...)` timers on root Main Agent chat; `/swarm` coordinator root is protected deterministically by `hooks.json` `Stop` (`./scripts/mpm-py ./scripts/swarm-stop-guard.py`, catching omitted `swarm(add)`/`swarm_wait` at zero clean-turn cost, paired with optional `swarm_monitor` defense-in-depth noting its `~15m` dormancy window). Enforce tool-first `open_board` sequencing (`swarm(add)`/`swarm_wait` before launch text + `open_board`) and rotate/escalate `/swarm` coordinators at `>150K` tokens / `~250–300` steps / post-compaction (`swarm-and-teamwork.md`). For Mode 3 / `PROMOTE_MAKER` / background orchestrators, launch **one** persistent session watchdog (`mpm-live-watch.py --parent-transcript <self.jsonl> --follow-children --checkpoint <scratch>/watch-state.json`, passing `--deliverable` for Collectors/Analysts instead of `--read-tilt 999`) and verify `manage_task(list)` holds a live watchdog before ending any Mode 3 / `PROMOTE_MAKER` turn (`01` §2.3 & §6, codes `10..20`).
   - Route alerts via Bidirectional Drift Protocol: immediate `kill` on hard codes (`10, 11, 14..18`); 1-turn `JUSTIFICATION_CHECK` on soft loops/tilt (`12, 13, 19, 20`) -> 1x `EXTEND` (`--after-epoch <now> --checkpoint`) or `kill` + `PROMOTE_MAKER`.

---

## Role Pre-Tuning & Tool-Masked Agents (`/kit-roles`)

Use the 2-layer Role Pre-Tuning system from [`/kit-roles`](../kit-roles/SKILL.md) to eliminate cold-start drift across all 3 engines:

1. **Portable `role_preset:` Boot Contract (All 3 Engines: `teamwork`, `/swarm`, `invoke_subagent`)**:
   - Inject `role_preset: "skills/kit-roles/references/<role>.md"` alongside `knowledge_refs:` in `DISPATCH.md`, `swarm{add}` `brief`, and Mode 3 HSDF prompts.
   - Available presets: `spec-architect`, `code-researcher`, `incident-collector`, `incident-verifier`, `infra-deployer`, `deploy-verifier`, `dba-parity-critic`, `security-auditor`, `qa-user-tester`, `public-surface-sync`, `market-researcher`, `finance-modeler`, `gtm-growth-strategist`, `client-success-lead`, `business-critic`.
2. **Hard Tool-Masked Built-Ins & `define_subagent` (`invoke_subagent` Only)**:
   - Built-in read-only verifiers (`agents/code-critic.md`, `agents/incident-verifier.md`, `agents/security-auditor.md`, `agents/business-critic.md`) restrict `tools` to `[read_file, run_command, manage_task, send_message]` (zero `edit_file`/`write_file`, zero repo-tree writes).
   - For bounded execution roles (`incident-collector`, `index-surveyor`, `deploy-runner`, `spec-architect`), pair `role_preset:` with `define_subagent(..., EnableSubagentTools=false)` per `/kit-roles` §4.
