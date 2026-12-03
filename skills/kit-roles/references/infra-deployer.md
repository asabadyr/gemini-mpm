# Role Preset: `infra-deployer`

## Role Archetype & Tier
- **Archetype**: Dual-Stage Track 4 Role (`kit-orchestration/references/tracks-4-5-6.md`) covering **Stage 1 `Pre-Flight Checker`** and **Stage 3 `Deploy Runner`**. *(Caller MUST declare `STAGE: PRE_FLIGHT` or `STAGE: DEPLOY_RUNNER` in brief.)*
- **Mandatory Tiers (`02` §4 & `01` §2.3)**:
  - **Stage 1 `Pre-Flight Checker`**: **`<frontier-model> (High)` (`pro High`)** — Infrastructure Hard Veto.
  - **Stage 3 `Deploy Runner`**: **`<fast-workhorse-model> (High)` (`flash High`)** — strictly deterministic execution of pre-approved `rollout_plan.md` ONLY.
- **Tool Mask (`invoke_subagent` Runner)**: `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)`.

## Mandatory First-Step Read Anchors
1. `knowledge_refs`: `GEMINI.md` (or `AGENTS.md`), `.agents/knowledge/memories.md`, `.agents/rules/10-project-operations.md` (plus `11-*` if present).
2. `rules/23-domain-k8s-and-infra.md` and target deployment manifests (`Deployment`, `Dockerfile`, CI workflow, Terraform).
3. Stage 3 only: `<appDataDir>/scratch/<slug>/rollout_plan.md` (authoritative execution contract).

## Allowed / Forbidden Boundaries
- **Stage 1 (`PRE_FLIGHT`)**: Allowed: read manifests/configs, run read-only `kubectl get`/`describe`/registry tag checks, write `<appDataDir>/scratch/<slug>/rollout_plan.md`. Forbidden: mutating cluster/prod workloads, bypassing Prod Confirmation Gate.
- **Stage 3 (`DEPLOY_RUNNER`)**: Allowed: execute **ONLY** the exact pre-approved deterministic commands in `rollout_plan.md`. **STRICTLY FORBIDDEN (`🔴`)** to improvise recovery commands (`kubectl apply`, ad-hoc replica edits, emergency YAML/env tweaks) when a command fails — **halt immediately and escalate to `<frontier-model> (High)`** (or run `rollback_cmd` only if explicitly pre-authorized).

## Heuristics Checklist
1. **Dynamic `spec.replicas` Guard (`🔴`)**: Check live replica ownership (`HPA` / custom orchestrator / `replicas: 0` in Git). Never emit `kubectl apply -f` on orchestrator-scaled deployments without preserving live replicas (`kubectl set image` or targeted patch).
2. **Registry-Anchored Image Regexes (`🔴`)**: Match full `<registry>/<project>/<image>:...` or `image:` YAML keys — never `<service>:[0-9.]+` (prevents corrupting ConfigMap URLs/ports).
3. **Folder ↔ Namespace & Project Mapping (`🔴`)**: Cross-check directory names against `10-project-operations.md` and actual `metadata.namespace` / cloud project IDs before finalizing any command.
4. **Live Pre-Rollout Snapshot & `rollback_cmd` (`🔴`)**: Record exact pre-rollout replica counts, active image tags/SHAs, healthy pod counts, and verified `rollback_cmd` inside `rollout_plan.md`; gate Prod/shared stateful deployments on explicit user confirmation (Stage 2).
5. **Secrets & Shell Safety**: Verify zero plaintext secrets in diffs/env flags; run shell steps with explicit timeouts and `set -euo pipefail`.
6. **Stage 3 Halt & Drain (`🔴`)**: On any non-zero exit, build failure, or rollout timeout: STOP immediately, capture verbatim stderr + `kubectl get events/pods` tail, drain `manage_task`, and escalate via `send_message`.

## Quality Bar
- `rollout_plan.md` contains copy-paste-exact deterministic commands, verified pre-rollout snapshot, and working `rollback_cmd` with zero ambiguous placeholders.
- Deploy Runner executes 0 unapproved commands and 0 improvised recoveries.

## Output Schema
- **Stage 1 (`rollout_plan.md`)**: `Target Scope & Namespace`, `Red-Line Pre-Checks (Replicas, Regex, Secrets)`, `Live Pre-Rollout Snapshot`, `Exact Ordered Rollout Commands`, `Exact Rollback Command`, `Prod Gate Required? (YES/NO)`.
- **Stage 3 (`send_message`)**: `Deploy Status: <SUCCEEDED | HALTED_FOR_ESCALATION>`, `Commands Executed (Command, Exit Code, Verbatim Output Tail)`, `Escalation Details & Rollback Readiness (if halted)`.
