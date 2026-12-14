# {{PROJECT_NAME}} — Root Workspace & Project Adapter

{{TWO_SENTENCE_WORKSPACE_OVERVIEW}}

> **Rule Profile (`Full` Adapter + `agy-mpm-core v2.12.2`)**: Universal MPM guardrails (`00..04`, `20..28`), `/kit-bootstrap`, `/kit-architecture`, `/kit-handoff`, `/kit-wiki-sync`, `/kit-orchestration`, `/kit-roles`, and read-only verifiers (`code-critic`, `incident-verifier`, `security-auditor`) load from global plugin `agy-mpm-core`. Project CI/CD, rollout, and ops runbooks live in [`.agents/rules/10-project-operations.md`](file://{{WORKSPACE_PATH}}/.agents/rules/10-project-operations.md) (and confidentiality boundaries in [`.agents/rules/11-project-confidentiality.md`](file://{{WORKSPACE_PATH}}/.agents/rules/11-project-confidentiality.md) when enabled).
> **External Public Surfaces (`Post-APPROVE Sync`)**: `external_surfaces: {{EXTERNAL_SURFACES}}` <!-- e.g. `api: openapi.yaml, proto/ | user_docs: docs/help/, i18n/` OR `none` -->

---

## 1. Top Project-Critical Red Lines (`🔴`)
1. **{{RED_LINE_1_TITLE}}**: {{RED_LINE_1_SUMMARY}}
2. **{{RED_LINE_2_TITLE}}**: {{RED_LINE_2_SUMMARY}}
3. **{{RED_LINE_3_TITLE}}**: {{RED_LINE_3_SUMMARY}}
4. **Git & Subagent/Teamwork Topology**: {{GIT_AND_ORCHESTRATION_RED_LINE}} <!-- Workspace git structure, explicit-path staging, Velocity-Optimized 5-Role Matrix (Orchestrator, Researcher/Analyst, Developer/Tester, Reviewers of all kinds, Task Setter/Interviewer) & Promote-on-Review ladder, S1/S2 sensitive-domain frontier High lock (02 §4), Track 4-6 /kit-orchestration routing (Deploy/Rollout, Schema/Backfills at frontier High, Cross-Repo/Transcript Forensics), route deterministic 1-3 file fixes away from teamwork (Mode 3 / /swarm), prefer /swarm + open_board when live UI worker visibility matters, Tool-First /swarm open_board sequencing (swarm add/model/post_message + swarm_wait BEFORE launch prose + open_board) + swarm_pane + hooks.json Stop guard (swarm-stop-guard.py) + swarm_monitor (~15m dormancy defense-in-depth) + /swarm rotation (>150K tokens / ~250-300 steps / post-compaction -> /kit-handoff pause or /compact + pro High coordinator), Pre-Execution Complexity Triage (T0 Simple Q&A vs teamwork/swarm Research/Audit & T0 Circuit-Breaker), Lightweight Production Incident Troubleshooting Flow (03 §5: bounded Collector -> Validator/Analyst -> Strong Reviewer), Zero-Fix-On-Audit (never self-edit after Checker BLOCK/WARN; obey Rework Routing), Milestone Child Visibility & nested teamwork leaf conversation:// links (inspect descendant transcripts on status checks instead of treating waiting_for_dependents Sentinel silence as a hang), single persistent mpm-live-watch (--checkpoint --follow-children, codes 10..20 incl. sliding ERROR_LOOP 12, hybrid NO_WRITE_TILT 19 --no-write-sec/--deliverable, WRITE_REWRITE_LOOP 20) + pre-sleep manage_task(list) check + JUSTIFICATION_CHECK drift protocol + 600s emergency fallback strictly in background orchestrators (0 timers on root Main Agent; note Antigravity default Queue Mode queues follow-ups while child runs—use Send Now Alt+M, Send Immediately in Settings, /btw, or Split View Cmd+D), subagent background task drain (manage_task list+kill before handoff), proactive per-wave & >=10-15 threshold subagent reaping (manage_subagents kill on finished non-rework/stale entries, NEVER killing active teamwork Sentinel while grandchildren run), strict zero-repo-write boundary for code-critic, safe <=60% CPU/RAM bounded parallelism (ban pytest -n auto, 1/K swarm split, OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1 in v2.10.1), and Pre-Wave Snapshot + Scope-Escape Kill Switch if configured -->
5. **Confidentiality & Secrets**: {{CONFIDENTIALITY_OR_SECRET_RED_LINE}}

---

## 2. Directory / Sub-Project Map

| Component / Path | Artifact / Runtime | Deploy Branch | Role |
|---|---|---|---|
| [`{{COMPONENT_1}}`](file://{{WORKSPACE_PATH}}/{{COMPONENT_1}}) | `{{ARTIFACT_1}}` | `{{BRANCH_1}}` | {{ROLE_1}} |
| [`{{COMPONENT_2}}`](file://{{WORKSPACE_PATH}}/{{COMPONENT_2}}) | `{{ARTIFACT_2}}` | `{{BRANCH_2}}` | {{ROLE_2}} |

---

## 3. Canonical Commands

| Scope | Lint / Typecheck | Test | Build / Rollout Reference |
|---|---|---|---|
| `{{SCOPE_1}}` | `{{LINT_1}}` | `{{TEST_1}}` | See [`.agents/rules/10-project-operations.md`](file://{{WORKSPACE_PATH}}/.agents/rules/10-project-operations.md) |

---

## 4. Hierarchical Knowledge Repository (`.agents/knowledge/`)

> **Subagent & `teamwork` Boot (`🔴`)**: Pass `knowledge_refs:` (`GEMINI.md`, `00-INDEX.md`, `memories.md`, relevant doc paths) and `role_preset:` (`/kit-roles` preset path) in every `Prompt` / `DISPATCH.md` / `brief`; workers MUST read them first before broad code scans. Practice `Read-Once` and pass exact `read_anchors` across delegations; following real code references (`imports`, callers/callees, interfaces) and codebase similarity/DRY audits is unrestricted. After core `code-critic APPROVE`, run conditional `Post-APPROVE Public Surface Sync` (`01` §4 `Level A/B` gate -> `public-surface-sync`) before local commit, then launch async wiki sync (`run_workflow` `/kit-wiki-sync`, `WaitMsBeforeAsync=0` per `04` §5).

Consult [`.agents/knowledge/00-INDEX.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/00-INDEX.md) and [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md) before broad codebase exploration:
- **Master Index & Authority Matrix**: [`.agents/knowledge/00-INDEX.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/00-INDEX.md)
- **Bounded Project Memory (`FIFO`)**: [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md)
- **Project Operations & CI/CD Rules**: [`.agents/rules/10-project-operations.md`](file://{{WORKSPACE_PATH}}/.agents/rules/10-project-operations.md)
- **Active Tasks & Postmortems**: [`.agents/knowledge/active-tasks.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/active-tasks.md), [`.agents/knowledge/postmortems.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/postmortems.md)
