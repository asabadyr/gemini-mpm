---
name: kit-orchestration
description: "On-demand orchestration playbooks for Track 4 (Deployment & Infra Rollout), Track 5 (Data, Schema & Stateful Migration), Track 6 (Deep Cross-Repo & Transcript Forensics), and /swarm vs teamwork vs Mode 3 routing."
---

# `kit-orchestration` — Operational Tracks, Forensics & Engine Routing

Progressive-disclosure companion to `rules/01-orchestration.md`, `rules/02-code-debug-and-critic.md`, and `rules/03-analytical-forensics.md`. Load the targeted reference file below when an operational track or multi-agent engine playbook applies.

## 6-Track + Wiki Sync Architecture Map

| Track | Scope & Entry Trigger | Authoritative Location |
|---|---|---|
| **Track 1: Feature / Refactor Coding** | Code/test edits, bugfixes, chunked God-file splits | `01-orchestration.md` + `02-code-debug-and-critic.md` (`Maker -> code-critic`) |
| **Track 2: Multi-Track R&D & Stat Forensics** | `>=2` analytical questions, math/stat scripts, cluster/DB metrics | `03-analytical-forensics.md` §4 (Parallel Analysts + `frontier High` Verifier) |
| **Track 3: Prod Incident Troubleshooting** | Active runtime anomalies, missing telemetry, live service errors | `03-analytical-forensics.md` §5 (`Collector -> Validator/Analyst -> Verifier`) |
| **Track 4: Deployment & Infra Rollout** | Docker/Cloud Build, K8s/GKE/Helm/Terraform rollouts, secrets, >30–60s deploy+verify | [`references/tracks-4-5-6.md`](./references/tracks-4-5-6.md#track-4-deployment--infra-rollout) |
| **Track 5: Data, Schema & Stateful Migration** | SQL/Mongo/ClickHouse DDL, TTL/index changes, non-ephemeral backfills, parity rewrites | [`references/tracks-4-5-6.md`](./references/tracks-4-5-6.md#track-5-data-schema--stateful-migration) |
| **Track 6: Deep Cross-Repo / Transcript Forensics** | Multi-repo audits (`>5` repos), multi-MB `transcript.jsonl` or log archaeology | [`references/tracks-4-5-6.md`](./references/tracks-4-5-6.md#track-6-deep-cross-repo--transcript-forensics) |
| **Post-Task Wiki Sync** | Sync `.agents/knowledge/` after `APPROVE` / `PASS` | `04-memory-knowledge-adr.md` §5 + `/kit-wiki-sync` (`Wiki Analyst = pro`) |

---

## Quick Engine & Escalation Router

1. **Deterministic 1–3 File Fixes -> Route AWAY from `teamwork` (`🔴`)**:
   - Built-in `TypeName="teamwork"` uses an immutable internal pipeline (`Sentinel -> interviewer -> orchestrator -> ...`). Use **Mode 3 `invoke_subagent`** (`Maker -> code-critic`) or **`/swarm`** for deterministic 1–3 file fixes so small changes skip multi-hop verification overhead.
2. **Multi-File Campaigns (`>=3` Files / Cross-Module)**:
   - Use **`/swarm`** when the user invoked `/swarm` (live Swarm UI board + `open_board` echo + `swarm_pane`), or **`teamwork`** with `[skip-interview]` when requirements are `>=90%` clear. See [`references/swarm-and-teamwork.md`](./references/swarm-and-teamwork.md).
3. **Sensitive Domains (`S1` / `S2` Floor Escalator in `02` §4)**:
   - Any diff or task touching Concurrency/Locks, Security/Auth/Crypto/Tenant, Financial/Trading/Risk Math & Lookahead, Data/Storage DDL & Backfills, Stateful Infra/Pre-Flight/Post-Deploy Verify, Outbound Irreversible Side-Effects, or Guards/Hooks locks **Maker + Checker to `<frontier-model> (High)` (`pro High`)**. `S2` is strictly a one-way upward floor — zero hits never authorize downgrades to `T1`.
4. **Universal Subagent Hygiene (`🔴`)**:
   - Pass `knowledge_refs:` (`GEMINI.md`/`AGENTS.md`, `00-INDEX.md`, `memories.md`, topic docs) and `<appDataDir>/scratch/<slug>/` in every brief/DISPATCH.
   - Makers drain non-daemon `manage_task` before `send_message`; parents reap finished/waiting children via `manage_subagents(Action="kill")` after `APPROVE`.
   - Zero `schedule(...)` timers on root Main Agent chat; use `mpm-live-watch.py` (`10..19`) strictly per mode (`01` §2.3 & §6).
