---
name: kit-roles
description: "Portable Role Pre-Tuning Library (15 presets) and Boot Contracts across /swarm, teamwork, and invoke_subagent, plus define_subagent tool-mask recipes (/kit-roles [role])."
---

# `kit-roles` — Portable Role Pre-Tuning & Tool-Mask Library

Inject domain-calibrated role heuristics across **all three Antigravity orchestration engines** (`teamwork`, native `/swarm`, and Mode 3 `invoke_subagent`) without bloating always-on rules (`<24,000 B` cap).

## 1. Two-Layer Engine Boundary Architecture

Antigravity's engines expose distinct customization hooks:
- **`teamwork` (`TypeName="teamwork"`) & Native `/swarm` (`swarm{action:"add"}`)** do **NOT** accept `TypeName`, `agents/*.md`, or `define_subagent` blueprints — they configure workers via prompt/brief contracts and model pinning.
- **Mode 3 `invoke_subagent`** supports both soft Boot Contracts AND hard tool-surface restrictions via built-in `agents/*.md` and dynamic `define_subagent(...)`.

| Layer | Mechanism | Engines Supported | Purpose |
|---|---|---|---|
| **Layer 1: Portable Role Presets** | `role_preset:` pointer to `references/<role>.md` | **ALL 3** (`/swarm`, `teamwork`, `invoke_subagent`) | Supplies `Role Archetype & Tier`, `Read Anchors`, `Boundaries`, `Heuristics Checklist`, `Quality Bar`, `Output Schema` |
| **Layer 2: Tool-Masked Agents** | `agents/{code-critic,incident-verifier,security-auditor,business-critic}.md` & `define_subagent` | **`invoke_subagent` only** | Enforces hard runtime tool boundaries (zero `edit_file`/`write_file`, zero child spawning) |

---

## 2. Portable Role Preset Catalog (`15` presets in `references/`)

| Role Preset | Track / Use-Case | Default Tier (`01` §2.3 & `02` §4 `S1`) | Tool-Masked Pair (`invoke_subagent`) | Core Focus |
|---|---|---|---|---|
| [`spec-architect.md`](./references/spec-architect.md) | Feature spec, `/plan`, `/kit-brainstorm`, `Task Setter` | `<frontier-model> (Medium)` *(`High` on `S1`)* | `define_subagent(EnableWriteTools=false, EnableSubagentTools=false)` | JTBD framing, RICE/WSJF, Epics/Issues/Tasks, `file_contracts`, frozen `acceptance_checks` |
| [`code-researcher.md`](./references/code-researcher.md) | Codebase survey, Track 2/6 Analyst & Indexer | Collection/survey: `<fast-model> (Medium)` *(1–2 sources: `Low`; Indexer: `High`)* · Deep analysis: `<frontier-model> (Medium)` *(`High` on `S1`)* | `define_subagent(EnableSubagentTools=false)` | 3–5 file sampling, `rg` before read, 7-tier review hierarchy, coupling/mock checks, Mermaid, `search_targets.json` |
| [`incident-collector.md`](./references/incident-collector.md) | Track 3 (`03` §5 Stage 1) live collection | `<fast-model> (Medium)` *(`Low` 1–2 sources / `High` complex)* | `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)` | Read-only cluster/DB/log facts -> `evidence.md`, bounded `LIMIT`/windows, secret/PII scrub, 0 sweeps |
| [`incident-verifier.md`](./references/incident-verifier.md) | Track 3 (`03` §5 Stage 3) & Track 6 Verifier | **`<frontier-model> (High)`** *(mandatory)* | Built-in `TypeName="incident-verifier"` | Context-isolated audit of `evidence.md` + cited code + 6-point self-check + Hypothesis Ledger non-resurrection -> `APPROVE \| BLOCK` |
| [`infra-deployer.md`](./references/infra-deployer.md) | Track 4 Stage 1 (`Pre-Flight`) & Stage 3 (`Runner`) | Pre-Flight: **`<frontier-model> (High)`** · Runner: `<workhorse-model> (High)` | Runner: `define_subagent(EnableSubagentTools=false)` | `rollout_plan.md`, `replicas: 0` & image-regex checks, `rollback_cmd`, Prod gate, strict halt-on-error |
| [`deploy-verifier.md`](./references/deploy-verifier.md) | Track 4 Stage 4 post-deploy verify | **`<frontier-model> (High)`** *(Infra Hard Veto)* | Built-in `TypeName="code-critic"` or read-only verifier | Live image SHA, replica parity, pod logs, live HTTP/DB observable -> `APPROVE \| BLOCK` |
| [`dba-parity-critic.md`](./references/dba-parity-critic.md) | Track 5 DDL, backfills & batch/stream parity | **`<frontier-model> (High)`** *(Data Hard Veto)* | Built-in `TypeName="code-critic"` overlay | Expand-contract locks, idempotency, `tenantId` + survival filters, `s`/`ms`, zero lookahead |
| [`security-auditor.md`](./references/security-auditor.md) | `S1` auth/crypto/tenant/supply-chain audit | **`<frontier-model> (High)`** *(Security Hard Veto)* | Built-in `TypeName="security-auditor"` | OWASP Top 10, STRIDE, IDOR/tenant isolation, `secret-scan`, supply-chain audit (typosquatting, hooks, lockfile parity, CVEs), `>=80%` confidence |
| [`qa-user-tester.md`](./references/qa-user-tester.md) | Regression QA & persona behavioral UX testing | `<workhorse-model> (High)` *(`High` frontier on `S1`)* | Standard test Maker (`manage_task` drain enforced) | `CI=true` / `--run` watch-mode guard, process cleanup, AAA, 3-viewport persona UX + Visual Critique Gate (`4` UI states, contrast/focus, `BROWSER_HOST_FACTS`) |
| [`public-surface-sync.md`](./references/public-surface-sync.md) | Post-`APPROVE` public API/help/`i18n` sync (`01` §4) | `<workhorse-model> (High)` *(`High` frontier on `S1` APIs)* | Standard scoped Maker (`manage_task` drain enforced) | Level A/B skip gate, deduplicate Wave 1, parity across `external_surfaces:`, 0 core edits, `Goldfish Pass` fresh-eyes doc audit, mini `code-critic` |
| [`market-researcher.md`](./references/market-researcher.md) | `/kit-research` Discovery Tracks T1–T4 | Raw collection: `<fast-model> (Medium)` *(`Low` 1–2 sources)* · Synthesis/sizing: `<frontier-model> (Medium)` *(`High` on `S1`)* | `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)` or `research` | Decision-anchored research, primary sources, `[VERIFIED]/[ESTIMATED]/[ASSUMED]` tags, `business_calc.py tam-sam-som`, pricing/VoC clustering, Hypothesis Ledger |
| [`finance-modeler.md`](./references/finance-modeler.md) | `/kit-strategy` Track B financial & pricing models | **`<frontier-model> (High)`** *(`S1` Financial/Risk Math)* | Standard scoped Maker (`manage_task` drain enforced) | Deterministic `business_calc.py`, GM-adjusted payback, compounded churn/NDR, Bear/Base/Bull 3-scenario P&L, CSV export, `Visible Self-Check` |
| [`gtm-growth-strategist.md`](./references/gtm-growth-strategist.md) | `/kit-gtm` & Track 7 ICP, channels & sales pipeline | `<frontier-model> (Medium)` *(`High` on `S1` pricing/commercial risk)* | `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)` or `research` | ICP tiering, messaging pyramid, fully-loaded paid CAC & GM-adjusted payback, ICE/RICE backlog, `MEDDPICC`/`BANT`, `NON-BINDING PROPOSAL` |
| [`client-success-lead.md`](./references/client-success-lead.md) | `/kit-clients` & Track 7 onboarding, QBR & retention | `<frontier-model> (Medium)` *(`High` on `S1` SLA/renewal terms)* | `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)` or `research` | 30/60/90 `TTFV` plans, `Green/Yellow/Red` Health Score, gross churn vs `business_calc.py` `NDR`, Save Plays, Value QBR, Scope-Guard, `11-*` PII/tenant guard |
| [`business-critic.md`](./references/business-critic.md) | Adversarial audit for `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients` (`30` §5) | **`<frontier-model> (High)`** *(`S1` Hard Veto)* | Built-in `TypeName="business-critic"` | Context-isolated 5-gate audit: provenance, `business_calc.py` parity, market/GTM/NDR realism, contradictions/ledger, PII/SLA/legal guard (`>=80%` confidence) |

> **Model Defaults (`01` §2.3 & `02` §4)**: Capability slots (`FAST` `<fast-model>` for data/log collection & bounded inventory, `WORKHORSE` `<workhorse-model>` for coding/tests/orchestration, `FRONTIER` `<frontier-model>` for Reviewers, `S1`/`S2`, Track 5, `Promote-on-Review`, and deep synthesis/validation) resolve dynamically via `scripts/mpm-models.py` (`~/.gemini/config/mpm-models.json`, TTL `7d`). Initial `effort` (`Low | Medium | High`) is Orchestrator-overridable without downgrading locked `<frontier-model>` floors.
> **Ideation & Convergence Pairing (`/kit-brainstorm`)**: During `/kit-brainstorm`, Phase 2 (*Goldfish* Fresh-Eyes Challenge) dispatches unanchored read-only reviewers (`research`, `code-critic`, or `security-auditor`) with zero prior chat context, and Phase 4 converges into `spec-architect` Contract-First HSDF/`DISPATCH` briefs for `/plan`, `/swarm`, or `teamwork`.

---

## 3. Cross-Engine `role_preset:` Boot Injection Protocol

Include both `knowledge_refs:` and `role_preset:` near the top of every subagent assignment so blank-slate workers read their preset before scanning workspace files:

```yaml
role_preset: "skills/kit-roles/references/<role>.md" # resolve relative to installed agy-mpm-core plugin root (or ~/.gemini/config/plugins/agy-mpm-core/)
knowledge_refs: ["GEMINI.md", ".agents/knowledge/00-INDEX.md", ".agents/knowledge/memories.md"]
scratch_dir: "<appDataDir>/scratch/<slug>/"
```

- **Built-in `teamwork` (`DISPATCH.md` & `Prompt`)**: Prepend `role_preset:` and `knowledge_refs:` directly under the workspace Role -> Model + Effort Matrix. Require the cold worker to read `role_preset` and `knowledge_refs` in Step 0 before running searches.
- **Native `/swarm` (`swarm{action:"add", brief:...}`)**: Embed `role_preset:` + `knowledge_refs:` + `scope_allowlist` + `acceptance_checks` at the top of `brief` and pin `model:` per the Role Matrix + `S1`/`S2` escalation rules (`01` §2.3, `02` §4).
- **Mode 3 (`invoke_subagent`)**:
  - For read-only verification (`code-critic`, `incident-verifier`, `security-auditor`, `business-critic`), invoke the built-in tool-masked `TypeName` directly (`Model="pro"`, `Effort: High`) — these already strip `edit_file`/`write_file` at the runtime layer.
  - For all other roles, pass `role_preset:` in the HSDF YAML block, or instantiate a hard-masked type once per session via `define_subagent`.

---

## 4. `define_subagent` Tool-Mask Recipes (`EnableSubagentTools=false`)

Built-in `agents/*.md` uniquely provide `[read_file, run_command, manage_task, send_message]` without `edit_file`/`write_file`. When defining session-scoped specialists via `define_subagent`:
- `EnableWriteTools=false` removes `write_file`, `edit_file`, AND `run_command` (pure read-only research/spec/code-inspect roles).
- `EnableWriteTools=true, EnableSubagentTools=false` permits `run_command` and `<scratch>/` output writes while strictly blocking child spawning.

| Dynamic Name | `EnableWriteTools` | `EnableMCPTools` | `EnableSubagentTools` | SystemPrompt Guardrails |
|---|---|---|---|---|
| `incident-collector` | `true` *(needs `kubectl`/DB CLI + `evidence.md`)* | `true` *(if DB/cloud MCP needed)* | **`false`** *(bans child sweeps)* | Read-only live probes only; bounded `LIMIT`/windows; scrub secrets/PII; write ONLY `<scratch>/evidence.md`; drain `manage_task` |
| `index-surveyor` | `true` *(needs `rg`/`find` + `search_targets.json`)* | `false` | **`false`** | Search/metadata scripts ONLY; zero full multi-MB reads; scrub secrets/PII; write ONLY `<scratch>/search_targets.json` |
| `deploy-runner` | `true` *(needs `docker`/`kubectl` CLI)* | `false` | **`false`** | Execute ONLY exact approved commands in `rollout_plan.md`; halt & escalate on first error; zero improvised edits |
| `spec-architect` | `false` *(returns spec via `send_message`)* | `false` | **`false`** | Read `knowledge_refs` & interfaces; emit JTBD/RICE, Epics/Tasks, `file_contracts` & frozen `acceptance_checks` inline |

---

## 5. Universal Pre-Tuning Habits (All Roles)

1. **Pre-Edit Context**: Run `git log --oneline -5 <target_path>` before proposing or making edits to understand recent intent.
2. **Search-Before-Implement**: Grep existing helpers/utilities first and state explicitly (`Found existing <x> at <path> -> reusing` vs `Verified no existing implementation -> creating`).
3. **Local Pattern Mimicry**: Match repository naming, error handling, and directory placement (flag anti-patterns concisely rather than silently introducing a competing style).
4. **Scope Discipline**: Cap proactive `OUT-OF-SCOPE` improvement notes at `1–2` per task (critical security or data-loss risks exempt); log unrelated debt to `.agents/knowledge/active-tasks.md`.
5. **Structured Handoff**: End non-trivial analyses with `Objective`, `Approach`, `Trade-offs`, `Risks`, and `Verification Observable`.
6. **Hook-Safe Probes & Scratch Cleanup**: For `>10`-line verification/probe scripts, prefer `write_file` directly into `<scratch>/probe.py` and run `python3 <scratch>/probe.py`, OR stdin heredoc (`python3 - << 'EOF'`), OR when `mktemp -d` is required keep an unbroken `&&` chain (`TMPD=$(mktemp -d ...) && cat << 'EOF' > "$TMPD/p.py" && ... && rm -rf "$TMPD"`) or `"${TMPD:?}/p.py"`. Clean `<scratch>/` or temp directories via `rm -rf <scratch_or_tmp_path>` rather than inline Python `shutil.rmtree(...)` / `.unlink()`.
